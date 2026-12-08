"""
backend/app.py
==============
FastAPI application entry point.

Run with:
    uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib    import Path

from fastapi                 import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses       import JSONResponse

from .core.config     import settings
from .models.database import create_tables
from .routers         import upload, scans, websocket, mask


# ─────────────────────────────────────────────────────────────
# LIFESPAN  (startup + shutdown)
# ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Create required directories
    for folder in [settings.UPLOAD_DIR, settings.MODEL_DIR]:
        Path(folder).mkdir(parents=True, exist_ok=True)

    # Create DB tables
    try:
        await create_tables()
        db_ok = True
    except Exception as exc:
        print("\n  WARNING: Database connection failed: " + str(exc))
        print("     Check DATABASE_URL in .env and run: docker-compose up -d\n")
        db_ok = False

    # Verify template files
    template_stl_ok = Path(settings.TEMPLATE_STL_PATH).exists()
    template_lm_ok  = Path(settings.TEMPLATE_LANDMARK_PATH).exists()

    # Startup summary
    print("\n" + "=" * 55)
    print("  CRANIAL TWIN API  —  startup check")
    print("=" * 55)

    db_status  = "OK"     if db_ok           else "FAILED"
    stl_status = "OK"     if template_stl_ok else "MISSING — " + settings.TEMPLATE_STL_PATH
    lm_status  = "OK"     if template_lm_ok  else "MISSING — " + settings.TEMPLATE_LANDMARK_PATH

    print("  DB tables     : " + db_status)
    print("  Template STL  : " + stl_status)
    print("  Landmark JSON : " + lm_status)
    print("  Upload dir    : " + settings.UPLOAD_DIR)
    print("  Model dir     : " + settings.MODEL_DIR)

    model_files = sorted(Path(settings.MODEL_DIR).glob("*.pkl"))
    if model_files:
        print("  Model pkls    : " + str([f.name for f in model_files]))
    else:
        print("  Model pkls    : NONE FOUND — views will return warnings until")
        print("                  team members drop pkl files into trained_models/")

    print("=" * 55 + "\n")

    yield   # server runs here


# ─────────────────────────────────────────────────────────────
# APP
# ─────────────────────────────────────────────────────────────

app = FastAPI(
    title       = settings.APP_TITLE,
    version     = settings.APP_VERSION,
    description = "Backend API for the Cranial Twin — automated multi-view cranial classification.",
    lifespan    = lifespan,
    docs_url    = "/docs",
    redoc_url   = "/redoc",
)
from fastapi.staticfiles import StaticFiles
app.mount("/uploads", StaticFiles(directory="backend/uploads"), name="uploads")


# ─────────────────────────────────────────────────────────────
# MIDDLEWARE
# ─────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins     = settings.CORS_ORIGINS,
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)


# ─────────────────────────────────────────────────────────────
# ROUTERS
# ─────────────────────────────────────────────────────────────

app.include_router(upload.router)
app.include_router(scans.router)
app.include_router(websocket.router)
app.include_router(mask.router)


# ─────────────────────────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────────────────────────

@app.get("/health", tags=["health"])
async def health_check() -> JSONResponse:
    return JSONResponse({"status": "ok", "version": settings.APP_VERSION})


@app.get("/", tags=["health"])
async def root() -> JSONResponse:
    return JSONResponse({
        "message": "Cranial Twin API is running.",
        "docs":    "/docs",
        "health":  "/health",
    })
