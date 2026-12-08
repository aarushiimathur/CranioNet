"""
backend/routers/scans.py
========================
Read endpoints for scan results.

GET /api/scans                      — list all scans (history page)
GET /api/scan/{scan_id}             — full result for one scan
GET /api/scan/{scan_id}/landmarks   — landmark coords for 3D viewer
DELETE /api/scan/{scan_id}          — delete scan + file from disk
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi                import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.database  import (
    get_db, get_scan, get_all_scans,
    get_landmarks, delete_scan,
)
from ..models.schemas   import (
    ScanOut, ScanListItem, LandmarkOut, DeleteResponse,
)

router = APIRouter(prefix="/api", tags=["scans"])


# ─────────────────────────────────────────────────────────────
# LIST ALL SCANS
# ─────────────────────────────────────────────────────────────

@router.get("/scans", response_model=list[ScanListItem])
async def list_scans(
    db: AsyncSession = Depends(get_db),
) -> list[ScanListItem]:
    """
    Return all scans ordered by upload time (newest first).
    Used by the Scan History page.
    """
    scans = await get_all_scans(db)
    return [ScanListItem.model_validate(s) for s in scans]


# ─────────────────────────────────────────────────────────────
# GET ONE SCAN (full results)
# ─────────────────────────────────────────────────────────────

@router.get("/scan/{scan_id}")
async def get_scan_result(
    scan_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Return full results for one scan including all view labels.
    ALSO inject correct file_path for frontend (UUID-based).
    """

    scan = await get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")

    # Convert DB object → dict
    scan_data = ScanOut.model_validate(scan).model_dump()

    # 🔥 CRITICAL FIX: override file_path for frontend
    if scan.file_path:
        filename = Path(scan.file_path).name  # extract UUID filename
        scan_data["file_path"] = f"/uploads/{filename}"

    return scan_data


# ─────────────────────────────────────────────────────────────
# GET LANDMARKS
# ─────────────────────────────────────────────────────────────

@router.get("/scan/{scan_id}/landmarks", response_model=list[LandmarkOut])
async def get_scan_landmarks(
    scan_id: str,
    db:      AsyncSession = Depends(get_db),
) -> list[LandmarkOut]:
    """
    Return all landmark coordinates for one scan.
    Called by SkullViewer.jsx to render dots on the 3D skull.

    Response includes x, y, z and region (nasal/orbital/
    zygomatic/mandible) for colour-coding in Three.js.
    """
    # Verify scan exists
    scan = await get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")

    if scan.status == "processing":
        raise HTTPException(
            status_code=202,
            detail="Landmarks not ready yet — pipeline still running.",
        )

    landmarks = await get_landmarks(db, scan_id)
    return [LandmarkOut.model_validate(lm) for lm in landmarks]


# ─────────────────────────────────────────────────────────────
# SERVE STL FILE  (for Three.js STLLoader)
# ─────────────────────────────────────────────────────────────

@router.get("/scan/{scan_id}/file")
async def get_skull_file(
    scan_id: str,
    db:      AsyncSession = Depends(get_db),
):
    """
    Serve the uploaded STL file for this scan.
    Called by SkullViewer.jsx STLLoader to render the 3D mesh.
    """
    from fastapi.responses import FileResponse

    scan = await get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")

    # file_path is always an STL (convert.py ensures this)
    stl_path = Path(scan.file_path)
    if not stl_path.exists():
        # Try the .stl version if original was GLTF
        stl_path = stl_path.with_suffix(".stl")

    if not stl_path.exists():
        raise HTTPException(
            status_code=404,
            detail="STL file not found on server. It may have been deleted.",
        )

    return FileResponse(
        path         = str(stl_path),
        media_type   = "application/octet-stream",
        filename     = f"{scan_id}.stl",
    )


# ─────────────────────────────────────────────────────────────
# DELETE SCAN
# ─────────────────────────────────────────────────────────────

@router.delete("/scan/{scan_id}", response_model=DeleteResponse)
async def delete_scan_record(
    scan_id: str,
    db:      AsyncSession = Depends(get_db),
) -> DeleteResponse:
    """
    Delete a scan record from the DB and its STL file from disk.
    Landmarks are deleted automatically via CASCADE.
    """
    # Fetch before delete to get file path
    scan = await get_scan(db, scan_id)
    if scan is None:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found.")

    file_path = scan.file_path

    # Delete from DB
    deleted = await delete_scan(db, scan_id)

    # Delete file from disk
    if file_path:
        for path in [file_path, str(Path(file_path).with_suffix(".stl"))]:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass     # file already gone — not a fatal error

    return DeleteResponse(
        scan_id = scan_id,
        deleted = deleted,
        message = "Scan and associated files deleted." if deleted else "Scan not found.",
    )
