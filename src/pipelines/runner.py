from __future__ import annotations

import traceback
from pathlib import Path
from typing import Callable, Awaitable
import numpy as np

from .convert    import convert_to_stl
from .align      import run_alignment
from .landmarks  import run_landmark_mapping, landmarks_to_records
from .features   import extract_all_features
from .classify import (
    classify_view1, classify_view2,
    classify_view3, classify_view4, classify_fusion,
)

WSSender = Callable[[dict], Awaitable[None]]


def _alignment_status(icp_fitness: float) -> str:
    if icp_fitness >= 0.7:
        return "good"
    elif icp_fitness >= 0.4:
        return "marginal"
    return "poor"


async def run_pipeline(
    scan_id: str,
    uploaded_file_path: str,
    template_stl_path: str,
    template_landmark_path: str,
    send,
    db_session,
    model_dir: str,
):
    import asyncio

    import asyncio

    async def emit(stage: str, status: str, data: dict):
        await send({
            "stage": stage,
            "scan_id": scan_id,
            "status": status,
            "data": data,
        })
    await asyncio.sleep(0.5)  # 🔥 CRITICAL FIX

    from ..models.database import update_scan, insert_landmarks, fail_scan

    try:
        # ============================
        # 1. CONVERSION
        # ============================
        stl_path = convert_to_stl(uploaded_file_path)
        await emit("conversion_complete", "ok", {
            "original_path": uploaded_file_path,
            "stl_path": stl_path,
        })

        # ============================
        # 2. ALIGNMENT
        # ============================
        alignment = run_alignment(template_stl_path, stl_path)

        icp_fitness = alignment["ransac_fitness"]
        icp_rmse = alignment["quality"]["mean"]
        mean_dist_mm = alignment["quality"]["mean"]
        al_status = _alignment_status(icp_fitness)

        await emit("alignment_complete", "ok", {
            "icp_fitness": round(icp_fitness, 4),
            "icp_rmse": round(icp_rmse, 4),
            "mean_dist_mm": round(mean_dist_mm, 2),
            "alignment_status": al_status,
        })

        # ============================
        # 3. LANDMARKS
        # ============================
        lm_result = run_landmark_mapping(
            template_landmark_path,
            alignment["T_final"],
            alignment["unknown_mesh"],
        )

        projected = lm_result["projected_landmarks"]
        missing_flags = lm_result["missing_flags"]

        await emit("landmarks_complete", "ok", {
            "count": len(projected),
        })

        # ============================
        # 4. FEATURES
        # ============================
        features = extract_all_features(
            projected,
            missing_flags=missing_flags,  
            icp_fitness=icp_fitness,
            icp_rmse=icp_rmse,
            alignment_status=al_status,
        )

        await emit("features_complete", "ok", {})

        # ============================
        # 5–8. VIEWS
        # ============================
        view_results = {}

        async def run_view(stage, fn, *args, **kwargs):
            try:
                result = fn(*args, **kwargs)
                await emit(stage, "ok", {"predictions": result})
                return result
            except Exception as e:
                await emit(stage, "error", {"error": str(e)})
                return {"error": str(e)}

        v1 = await run_view(
            "view1_complete",
            classify_view1,
            features["view1"],
            model_path=str(Path(model_dir) / "view1_model.pkl"),
        )

        v2 = await run_view(
            "view2_complete",
            classify_view2,
            features["view2"],
            v1,
            mandible_path=str(Path(model_dir) / "svm_mandibular_width.pkl"),
            chin_path=str(Path(model_dir) / "rf_MODEL_chin_prediction.pkl"),
        )

        v3 = await run_view(
            "view3_complete",
            classify_view3,
            features["view3"],
            prog_path=str(Path(model_dir) / "view3_prognathism.pkl"),
            nasal_path=str(Path(model_dir) / "view3_nasal.pkl"),
        )

        v4 = await run_view(
            "view4_complete",
            classify_view4,
            features["view4"],
            model_path=str(Path(model_dir) / "view4_rf_final.pkl"),
        )

        view_results = {
            "view1": v1,
            "view2": v2,
            "view3": v3,
            "view4": v4,
        }

        # ============================
        # 9. FUSION
        # ============================
        all_feats = {}
        for f in features.values():
            all_feats.update(f)

        fusion = classify_fusion(
            all_feats,
            model_path=str(Path(model_dir) / "multi_view_system.pkl"),
        )

        await emit("fusion_complete", "ok", {"predictions": fusion})

        # ============================
        # 10. SAVE TO DB
        # ============================
        await update_scan(db_session, scan_id, {
            "status": "complete",
        })

        lm_records = landmarks_to_records(
            projected,
            scan_id,
            missing_flags
        )
        await insert_landmarks(db_session, lm_records)

        # ============================
        # DONE
        # ============================
        await emit("pipeline_complete", "ok", {
            "scan_id": scan_id,
        })

    except Exception as e:
        await emit("pipeline_failed", "error", {
            "error": str(e),
            "trace": traceback.format_exc(),
        })
        await fail_scan(db_session, scan_id, "pipeline_failed")