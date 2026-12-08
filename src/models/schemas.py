"""
backend/models/schemas.py
=========================
Pydantic v2 schemas for all API request and response bodies.

Used by FastAPI for:
  - automatic request validation
  - automatic response serialisation
  - auto-generated OpenAPI docs at /docs
"""

from __future__ import annotations

from datetime import datetime
from typing   import Any
from uuid     import UUID

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────
# LANDMARK
# ─────────────────────────────────────────────────────────────

class LandmarkOut(BaseModel):
    """One projected landmark — returned by GET /api/scan/{id}/landmarks."""
    landmark_id : UUID
    scan_id     : UUID
    name        : str
    x           : float
    y           : float
    z           : float
    region      : str | None = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# VIEW PREDICTION
# ─────────────────────────────────────────────────────────────

class LabelPrediction(BaseModel):
    """One label's prediction result from a classifier."""
    label      : str
    confidence : float = Field(ge=0.0, le=1.0)
    all_proba  : dict[str, float]
    model_used : str = "random_forest"


class ViewPredictions(BaseModel):
    """All label predictions for one view."""
    predictions : dict[str, LabelPrediction]
    error       : str | None = None


# ─────────────────────────────────────────────────────────────
# SCAN — full detail response
# ─────────────────────────────────────────────────────────────

class ScanOut(BaseModel):
    """
    Full scan result — returned by GET /api/scan/{scan_id}.
    All label fields are None while status == 'processing'.
    """
    scan_id          : UUID
    filename         : str
    upload_time      : datetime
    status           : str                  # processing / complete / failed

    # Alignment quality
    alignment_status : str  | None = None
    icp_fitness      : float| None = None
    icp_rmse         : float| None = None
    mean_dist_mm     : float| None = None

    # View 1 — Facial Structural
    v1_nasal_width   : str | None = None
    v1_nasal_height  : str | None = None
    v1_facial_width  : str | None = None
    v1_midface_proj  : str | None = None

    # View 2 — Mandibular Structural
    v2_mandible_width  : str | None = None
    v2_chin_projection : str | None = None

    # View 3 — Facial Morphological
    v3_prognathism   : str | None = None
    v3_nasal_profile : str | None = None

    # View 4 — Preservation
    preservation_class : str | None = None

    # Mask simulation
    mask_applied : str | None = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# SCAN — list item (history page)
# ─────────────────────────────────────────────────────────────

class ScanListItem(BaseModel):
    """
    Lightweight scan summary — returned by GET /api/scans.
    Used to populate the scan history table.
    """
    scan_id          : UUID
    filename         : str
    upload_time      : datetime
    status           : str
    alignment_status : str | None = None
    mean_dist_mm     : float | None = None
    preservation_class : str | None = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# UPLOAD RESPONSE
# ─────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    """
    Returned immediately after POST /api/upload.
    Frontend uses scan_id to open the WebSocket.
    """
    scan_id  : UUID
    filename : str
    message  : str = "Upload received. Pipeline started."


# ─────────────────────────────────────────────────────────────
# MASK REQUEST / RESPONSE
# ─────────────────────────────────────────────────────────────

VALID_MASKS = {
    "mandible_off", "zygo_crush", "random_spot",
    "nasal_gone", "facial_lower", "hemi_left", "hemi_right", "severe",
}

class MaskRequest(BaseModel):
    """Body for POST /api/scan/{scan_id}/mask."""
    mask_type : str = Field(
        ...,
        description=f"One of: {', '.join(sorted(VALID_MASKS))}",
    )

    def validate_mask(self) -> None:
        if self.mask_type not in VALID_MASKS:
            raise ValueError(
                f"Invalid mask_type '{self.mask_type}'. "
                f"Choose from: {sorted(VALID_MASKS)}"
            )


class MaskResponse(BaseModel):
    """Returned by POST /api/scan/{scan_id}/mask."""
    scan_id   : UUID
    mask_type : str
    message   : str = "Mask applied. Pipeline rerunning affected views."


# ─────────────────────────────────────────────────────────────
# WEBSOCKET MESSAGES
# ─────────────────────────────────────────────────────────────

class WSMessage(BaseModel):
    """
    Schema for every WebSocket message sent from runner.py.
    Frontend parses these to update the UI.

    stage values
    ------------
    conversion_complete
    alignment_complete
    landmarks_complete
    features_complete
    view1_complete
    view2_complete
    view3_complete
    view4_complete
    pipeline_complete
    pipeline_failed
    db_warning
    """
    stage   : str
    scan_id : str
    status  : str                   # ok / warning / error
    data    : dict[str, Any] = {}


# ─────────────────────────────────────────────────────────────
# DELETE RESPONSE
# ─────────────────────────────────────────────────────────────

class DeleteResponse(BaseModel):
    """Returned by DELETE /api/scan/{scan_id}."""
    scan_id : UUID
    deleted : bool
    message : str
