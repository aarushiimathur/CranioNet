"""
backend/routers/websocket.py
=============================
WS /api/ws/{scan_id}

Frontend opens this connection immediately after upload.
Stays open while the pipeline runs, receiving one message
per stage. Closes automatically when pipeline_complete
or pipeline_failed is received.

If the frontend reconnects mid-pipeline (e.g. page refresh),
it gets the latest scan status via GET /api/scan/{id} first,
then reconnects here to receive remaining messages.
"""

from __future__ import annotations

from fastapi            import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.websocket   import manager
from ..models.database  import AsyncSessionLocal, get_scan

router = APIRouter(tags=["websocket"])


@router.websocket("/api/ws/{scan_id}")
async def websocket_endpoint(
    ws:      WebSocket,
    scan_id: str,
) -> None:
    """
    WebSocket endpoint for real-time pipeline progress.

    On connect:
      1. Register the connection
      2. Send current scan status immediately (for reconnect support)
      3. Stay open — runner.py broadcasts messages via manager

    On disconnect:
      Remove from registry silently
    """

    # Register connection
    await manager.connect(scan_id, ws)

    try:
        # Send current scan status on connect
        # Useful if frontend reconnects after a page refresh mid-pipeline
        async with AsyncSessionLocal() as db:
            scan = await get_scan(db, scan_id)

        if scan is None:
            await manager.send_to(scan_id, ws, {
                "stage":   "error",
                "scan_id": scan_id,
                "status":  "error",
                "data":    {"message": f"Scan {scan_id} not found."},
            })
            return

        # Send current state so frontend can restore UI on reconnect
        await manager.send_to(scan_id, ws, {
            "stage":   "connected",
            "scan_id": scan_id,
            "status":  "ok",
            "data":    {
                "scan_status": scan.status,
                "message":     (
                    "Pipeline already complete — fetch results from GET /api/scan/{id}"
                    if scan.status == "complete"
                    else "Connected. Waiting for pipeline updates."
                ),
            },
        })

        # Keep connection alive — wait for client messages or disconnect
        # runner.py pushes messages via manager.broadcast(),
        # not through this receive loop
        while True:
            data = await ws.receive_text()

            # Accept a ping from the frontend to keep the connection alive
            if data == "ping":
                await ws.send_text("pong")

    except WebSocketDisconnect:
        pass

    finally:
        manager.disconnect(scan_id, ws)
