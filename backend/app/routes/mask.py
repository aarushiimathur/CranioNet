"""
backend/routers/mask.py
=======================
POST /api/scan/{scan_id}/mask

Applies a damage mask to an existing scan and reruns
only the affected views. Results are streamed back via
the existing WebSocket channel for that scan_id.

How masking works at runtime
-----------------------------
We don't re-run alignment (expensive). Instead we:
1. Load the already-projected landmarks from the DB
2. Set landmarks in the damaged region to NaN
3. Re-extract features → re-classify all 4 views
4. Update DB with new label values
5. Stream results via WebSocket

The mask_applied column in the DB records which mask
was last simulated.
"""

from __future__ import annotations

import numpy as np
from fastapi                import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.database  import get_db, get_scan, get_landmarks, update_scan
from ..models.schemas   import MaskRequest, MaskResponse, VALID_MASKS
from ..core.websocket   import manager

router = APIRouter(prefix="/api", tags=["mask"])


# ─────────────────────────────────────────────────────────────
# WHICH LANDMARKS EACH MASK REMOVES
# Mirrors the masking logic from the training dataset generation
# ─────────────────────────────────────────────────────────────

MASK_LANDMARK_REMOVAL: dict[str, list[str]] = {
    "mandible_off":  ["go_l", "go_r", "gn", "me", "po"],
    "zygo_crush":    ["zy_l", "zy_r"],
    "random_spot":   ["al_l", "ns"],
    "nasal_gone":    ["al_l", "al_r", "ns", "pr", "n"],
    "facial_lower":  ["gn", "me", "go_l", "go_r", "al_l", "al_r"],
    "hemi_left":     ["al_l", "go_l", "zy_l", "or_l"],
    "hemi_right":    ["al_r", "go_r", "zy_r", "or_r"],
    "severe":        ["al_l", "al_r", "ns", "pr", "zy_l", "zy_r",
                      "go_l", "go_r", "gn", "me"],
}


# ─────────────────────────────────────────────────────────────
# MASK ENDPOINT
# ─────────────────────────────────────────────────────────────

@router.post("/scan/{scan_id}/mask", response_model=MaskResponse, status_code=202)
async def apply_mask(
    scan_id:          str,
    body:             MaskRequest,
    background_tasks: BackgroundTasks,
    db:               AsyncSession = Depends(get_db),
) -> MaskResponse:
    """
    Apply a damage mask to an existing completed scan
    and rerun classification on all 4 views.

    Results stream back via WS /api/ws/{scan_id}.
    """
    # Validate mask type
    if body.mask_type not in VALID_MASKS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid mask_type. Choose from: {sorted(VALID_MASKS)}",
        )

    # Verify scan exists and is complete
    scan = await get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")
    if scan.status != "complete":
        raise HTTPException(
            status_code=400,
            detail=f"Scan status is '{scan.status}'. Mask can only be applied to completed scans.",
        )

    # Fetch landmark rows from DB
    landmark_rows = await get_landmarks(db, scan_id)
    if not landmark_rows:
        raise HTTPException(
            status_code=400,
            detail="No landmarks found for this scan. Cannot apply mask.",
        )

    # Build send function for WebSocket
    async def send_ws(message: dict) -> None:
        await manager.broadcast(scan_id, message)

    # Fire background task
    background_tasks.add_task(
        _run_masked_pipeline,
        scan_id       = scan_id,
        mask_type     = body.mask_type,
        landmark_rows = landmark_rows,
        icp_fitness   = scan.icp_fitness,
        icp_rmse      = scan.icp_rmse,
        alignment_status = scan.alignment_status,
        send_ws       = send_ws,
        db_session    = None,   # gets its own session inside
    )

    return MaskResponse(
        scan_id   = scan_id,
        mask_type = body.mask_type,
        message   = "Mask applied. Pipeline rerunning affected views.",
    )


# ─────────────────────────────────────────────────────────────
# BACKGROUND TASK
# ─────────────────────────────────────────────────────────────

async def _run_masked_pipeline(
    scan_id:          str,
    mask_type:        str,
    landmark_rows:    list,
    icp_fitness:      float | None,
    icp_rmse:         float | None,
    alignment_status: str | None,
    send_ws,
    db_session,
) -> None:
    """
    Apply mask → re-extract features → re-classify → update DB → broadcast results.
    """
    from ..models.database  import AsyncSessionLocal, update_scan
    from ..pipeline.features import extract_all_features
    from ..pipeline.classify import (
        predict_view1, predict_view2,
        predict_view3, predict_view4,
    )
    from ..core.config import settings

    async def emit(stage: str, status: str, data: dict) -> None:
        await send_ws({
            "stage":   stage,
            "scan_id": scan_id,
            "status":  status,
            "data":    data,
        })

    await emit("mask_started", "ok", {"mask_type": mask_type})

    # 1. Rebuild landmark dict from DB rows
    landmarks = {
        row.name: np.array([row.x, row.y, row.z])
        for row in landmark_rows
    }

    # 2. Apply mask — set removed landmarks to NaN
    removed = MASK_LANDMARK_REMOVAL.get(mask_type, [])
    masked_landmarks = {}
    for name, coords in landmarks.items():
        if name in removed:
            masked_landmarks[name] = np.array([np.nan, np.nan, np.nan])
        else:
            masked_landmarks[name] = coords

    await emit("mask_applied", "ok", {
        "mask_type":        mask_type,
        "removed_landmarks": removed,
        "remaining":        len(landmarks) - len(removed),
    })

    # 3. Re-extract features with masked landmarks
    try:
        features = extract_all_features(
            masked_landmarks,
            icp_fitness=icp_fitness,
            icp_rmse=icp_rmse,
            alignment_status=alignment_status,
        )
    except Exception as exc:
        await emit("pipeline_failed", "error", {
            "stage":   "feature_extraction",
            "message": str(exc),
        })
        return

    # 4. Re-classify all 4 views
    model_path = lambda v: f"{settings.MODEL_DIR}/view{v}_model.pkl"
    view_results = {}

    for view_num, predict_fn, feat_key in [
        (1, predict_view1, "view1"),
        (2, predict_view2, "view2"),
        (3, predict_view3, "view3"),
        (4, predict_view4, "view4"),
    ]:
        stage = f"view{view_num}_complete"
        try:
            result = predict_fn(features[feat_key], model_path=model_path(view_num))
            view_results[f"view{view_num}"] = result
            await emit(stage, "ok", {"view": view_num, "predictions": result})
        except FileNotFoundError as exc:
            view_results[f"view{view_num}"] = {"error": str(exc)}
            await emit(stage, "warning", {"view": view_num, "message": str(exc)})
        except Exception as exc:
            view_results[f"view{view_num}"] = {"error": str(exc)}
            await emit(stage, "error", {"view": view_num, "message": str(exc)})

    # 5. Update DB
    def best_label(vr: dict, key: str) -> str | None:
        if not vr or "error" in vr:
            return None
        entry = vr.get(key)
        return entry.get("label") if entry else None

    v1, v2, v3, v4 = (view_results.get(f"view{i}", {}) for i in range(1, 5))

    async with AsyncSessionLocal() as session:
        await update_scan(session, scan_id, {
            "mask_applied":       mask_type,
            "v1_nasal_width":     best_label(v1, "v1_nasal_width"),
            "v1_nasal_height":    best_label(v1, "v1_nasal_height"),
            "v1_facial_width":    best_label(v1, "v1_facial_width"),
            "v1_midface_proj":    best_label(v1, "v1_midface_proj"),
            "v2_mandible_width":  best_label(v2, "v2_mandible_width"),
            "v2_chin_projection": best_label(v2, "v2_chin_projection"),
            "v3_prognathism":     best_label(v3, "v3_prognathism"),
            "v3_nasal_profile":   best_label(v3, "v3_nasal_profile"),
            "preservation_class": best_label(v4, "v4_preservation"),
        })

    # 6. Done
    await emit("pipeline_complete", "ok", {
        "scan_id":   scan_id,
        "mask_type": mask_type,
        "views":     view_results,
    })
