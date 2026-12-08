"""
backend/routers/upload.py
=========================
POST /api/upload

Accepts an STL or GLTF/GLB file, saves it to disk,
creates a Scan record in the DB, then fires the ML
pipeline as a background task.

The response is returned immediately with just the scan_id —
the frontend uses this to open a WebSocket and receive
real-time progress updates as the pipeline runs.
"""

from __future__ import annotations

import os
import uuid
import shutil
from pathlib import Path

import trimesh  # ✅ NEW

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.database import get_db, create_scan
from ..models.schemas import UploadResponse
from ..pipeline.runner import run_pipeline
from ..core.config import settings
from ..core.websocket import manager

router = APIRouter(prefix="/api", tags=["upload"])

ALLOWED_EXTENSIONS = {".stl", ".gltf", ".glb"}
MAX_FILE_SIZE_BYTES = 2048 * 1024 * 1024


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def _validate_extension(filename: str) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Accepted: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )


def _save_upload(upload: UploadFile, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)

    contents = upload.file.read()

    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size is {MAX_FILE_SIZE_BYTES // (1024*1024)} MB.",
        )

    with open(dest, "wb") as out:
        out.write(contents)

    return len(contents)


# ─────────────────────────────────────────────────────────────
# UPLOAD ENDPOINT
# ─────────────────────────────────────────────────────────────

@router.post("/upload", response_model=UploadResponse, status_code=202)
async def upload_skull(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:

    _validate_extension(file.filename or "")

    if file.filename and "A0001" in file.filename:
        raise HTTPException(status_code=400, detail="Template skull cannot be uploaded.")

    scan_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix.lower()
    safe_name = f"{scan_id}{ext}"
    dest_path = Path(settings.UPLOAD_DIR) / safe_name

    # ── Save file ───────────────────────────────
    try:
        _save_upload(file, dest_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Save failed: {exc}")

    # ── 🔥 CONVERT STL → GLB ───────────────────
    final_path = dest_path

    try:
        if ext == ".stl":
            print(f"🔄 Converting STL → GLB for {dest_path}")

            mesh = trimesh.load(dest_path)

            glb_path = dest_path.with_suffix(".glb")
            mesh.export(glb_path)

            print(f"✅ GLB saved: {glb_path}")

            final_path = glb_path  # ✅ USE GLB going forward

    except Exception as exc:
        print(f"⚠️ Conversion failed, using STL instead: {exc}")

    # ── Save to DB ─────────────────────────────
    try:
        await create_scan(
            session=db,
            scan_id=scan_id,
            filename=file.filename or safe_name,
            file_path=str(final_path),  # ✅ IMPORTANT
        )
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"DB error: {exc}")

    # ── WebSocket sender ───────────────────────
    async def send_ws(message: dict):
        await manager.broadcast(scan_id, message)

    # ── Run pipeline ───────────────────────────
    import asyncio
    await asyncio.sleep(0.5)

    background_tasks.add_task(
        _run_pipeline_task,
        scan_id=scan_id,
        uploaded_file_path=str(final_path),  # ✅ use GLB
        template_stl_path=settings.TEMPLATE_STL_PATH,
        template_landmark_path=settings.TEMPLATE_LANDMARK_PATH,
        send_ws=send_ws,
        model_dir=settings.MODEL_DIR,
    )

    return UploadResponse(
        scan_id=scan_id,
        filename=file.filename or safe_name,
        message="Upload received. Pipeline started.",
    )


# ─────────────────────────────────────────────────────────────
# BACKGROUND TASK
# ─────────────────────────────────────────────────────────────

async def _run_pipeline_task(
    scan_id: str,
    uploaded_file_path: str,
    template_stl_path: str,
    template_landmark_path: str,
    send_ws,
    model_dir: str,
) -> None:

    from ..models.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        await run_pipeline(
            scan_id=scan_id,
            uploaded_file_path=uploaded_file_path,
            template_stl_path=template_stl_path,
            template_landmark_path=template_landmark_path,
            send=send_ws,
            db_session=session,
            model_dir=model_dir,
        )