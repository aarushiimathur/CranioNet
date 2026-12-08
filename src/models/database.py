"""
backend/models/database.py
==========================
SQLAlchemy ORM models and DB session setup.

Tables
------
scans      — one row per uploaded skull scan
landmarks  — one row per projected landmark per scan

Usage
-----
from backend.models.database import get_db, Scan, Landmark

Environment variable required in .env:
    DATABASE_URL=postgresql+asyncpg://user:password@localhost/cranial
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing   import AsyncGenerator

from sqlalchemy                  import (
    Column, String, Float, Integer,
    DateTime, ForeignKey, Enum, text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio         import (
    AsyncSession, AsyncEngine,
    create_async_engine, async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase, relationship
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://cranial:cranial@localhost/cranial",
)


# ─────────────────────────────────────────────────────────────
# ENGINE + SESSION
# ─────────────────────────────────────────────────────────────

engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    echo=False,          # set True locally to log SQL statements
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency — yields one DB session per request."""
    async with AsyncSessionLocal() as session:
        yield session


# ─────────────────────────────────────────────────────────────
# BASE
# ─────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ─────────────────────────────────────────────────────────────
# SCAN TABLE
# ─────────────────────────────────────────────────────────────

class Scan(Base):
    __tablename__ = "scans"

    # ── Identity ─────────────────────────────────────────────
    scan_id   = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    filename  = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)

    # ── Timestamps ───────────────────────────────────────────
    upload_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow, nullable=False)

    # ── Pipeline status ───────────────────────────────────────
    status = Column(
        Enum("processing", "complete", "failed", name="scan_status"),
        default="processing",
        nullable=False,
    )
    failure_reason = Column(String(100), nullable=True)

    # ── Alignment quality ─────────────────────────────────────
    alignment_status = Column(String(50),  nullable=True)   # good/marginal/poor
    icp_fitness      = Column(Float,       nullable=True)
    icp_rmse         = Column(Float,       nullable=True)
    mean_dist_mm     = Column(Float,       nullable=True)

    # ── View 1 labels — Facial Structural (Aarushi) ──────────
    v1_nasal_width  = Column(String(20), nullable=True)   # narrow/medium/broad
    v1_nasal_height = Column(String(20), nullable=True)
    v1_facial_width = Column(String(20), nullable=True)
    v1_midface_proj = Column(String(20), nullable=True)

    # ── View 2 labels — Mandibular Structural (Tanmay) ───────
    v2_mandible_width  = Column(String(20), nullable=True)
    v2_chin_projection = Column(String(20), nullable=True)

    # ── View 3 labels — Facial Morphological (Kashvi) ────────
    v3_prognathism  = Column(String(20), nullable=True)   # flat/moderate/projected
    v3_nasal_profile = Column(String(20), nullable=True)  # low_angle/mid_angle/high_angle

    # ── View 4 label — Preservation (Prisha) ─────────────────
    preservation_class = Column(String(20), nullable=True)  # good/partial/poor

    # ── Mask simulation ───────────────────────────────────────
    mask_applied = Column(String(50), nullable=True)        # null if no mask

    # ── Relationship ──────────────────────────────────────────
    landmarks = relationship(
        "Landmark",
        back_populates="scan",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        """Serialise to plain dict for API responses."""
        return {
            "scan_id":          str(self.scan_id),
            "filename":         self.filename,
            "upload_time":      self.upload_time.isoformat() if self.upload_time else None,
            "status":           self.status,
            "alignment_status": self.alignment_status,
            "icp_fitness":      self.icp_fitness,
            "icp_rmse":         self.icp_rmse,
            "mean_dist_mm":     self.mean_dist_mm,
            "v1_nasal_width":   self.v1_nasal_width,
            "v1_nasal_height":  self.v1_nasal_height,
            "v1_facial_width":  self.v1_facial_width,
            "v1_midface_proj":  self.v1_midface_proj,
            "v2_mandible_width":   self.v2_mandible_width,
            "v2_chin_projection":  self.v2_chin_projection,
            "v3_prognathism":      self.v3_prognathism,
            "v3_nasal_profile":    self.v3_nasal_profile,
            "preservation_class":  self.preservation_class,
            "mask_applied":        self.mask_applied,
        }


# ─────────────────────────────────────────────────────────────
# LANDMARK TABLE
# ─────────────────────────────────────────────────────────────

class Landmark(Base):
    __tablename__ = "landmarks"

    landmark_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    scan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name   = Column(String(50),  nullable=False)   # n, g, al_l, ...
    x      = Column(Float,       nullable=False)
    y      = Column(Float,       nullable=False)
    z      = Column(Float,       nullable=False)
    region = Column(String(50),  nullable=True)    # nasal/orbital/zygomatic/mandible

    scan = relationship("Scan", back_populates="landmarks")

    def to_dict(self) -> dict:
        return {
            "landmark_id": str(self.landmark_id),
            "scan_id":     str(self.scan_id),
            "name":        self.name,
            "x":           self.x,
            "y":           self.y,
            "z":           self.z,
            "region":      self.region,
        }


# ─────────────────────────────────────────────────────────────
# DB HELPER FUNCTIONS  (called by runner.py)
# ─────────────────────────────────────────────────────────────

async def create_scan(
    session:   AsyncSession,
    scan_id:   str,
    filename:  str,
    file_path: str,
) -> Scan:
    """
    Insert a new Scan row with status='processing'.
    Called by upload router immediately after file is saved.
    """
    scan = Scan(
        scan_id   = uuid.UUID(scan_id),
        filename  = filename,
        file_path = file_path,
        status    = "processing",
    )
    session.add(scan)
    await session.commit()
    await session.refresh(scan)
    return scan


async def update_scan(
    session: AsyncSession,
    scan_id: str,
    updates: dict,
) -> None:
    """
    Update an existing Scan row with pipeline results.
    Called by runner.py after all views complete.
    """
    from sqlalchemy import update as sa_update

    stmt = (
        sa_update(Scan)
        .where(Scan.scan_id == uuid.UUID(scan_id))
        .values(**updates)
    )
    await session.execute(stmt)
    await session.commit()


async def fail_scan(
    session:        AsyncSession,
    scan_id:        str,
    failure_reason: str,
) -> None:
    """
    Mark a Scan as failed. Called by runner.py on unrecoverable errors.
    """
    await update_scan(session, scan_id, {
        "status":         "failed",
        "failure_reason": failure_reason,
    })


async def insert_landmarks(
    session: AsyncSession,
    records: list[dict],
) -> None:
    """
    Bulk-insert landmark rows.
    Records come from landmarks.landmarks_to_records().
    """
    rows = [
        Landmark(
            scan_id = uuid.UUID(r["scan_id"]),
            name    = r["name"],
            x       = r["x"],
            y       = r["y"],
            z       = r["z"],
            region  = r["region"],
        )
        for r in records
    ]
    session.add_all(rows)
    await session.commit()


async def get_scan(
    session: AsyncSession,
    scan_id: str,
) -> Scan | None:
    """Fetch one Scan by ID. Returns None if not found."""
    from sqlalchemy import select
    result = await session.execute(
        select(Scan).where(Scan.scan_id == uuid.UUID(scan_id))
    )
    return result.scalar_one_or_none()


async def get_all_scans(session: AsyncSession) -> list[Scan]:
    """Fetch all scans ordered by upload time descending."""
    from sqlalchemy import select
    result = await session.execute(
        select(Scan).order_by(Scan.upload_time.desc())
    )
    return result.scalars().all()


async def get_landmarks(
    session: AsyncSession,
    scan_id: str,
) -> list[Landmark]:
    """Fetch all landmarks for one scan."""
    from sqlalchemy import select
    result = await session.execute(
        select(Landmark).where(Landmark.scan_id == uuid.UUID(scan_id))
    )
    return result.scalars().all()


async def delete_scan(
    session: AsyncSession,
    scan_id: str,
) -> bool:
    """
    Delete a Scan and its landmarks (cascade).
    Returns True if a row was deleted, False if not found.
    """
    from sqlalchemy import delete as sa_delete
    result = await session.execute(
        sa_delete(Scan).where(Scan.scan_id == uuid.UUID(scan_id))
    )
    await session.commit()
    return result.rowcount > 0


# ─────────────────────────────────────────────────────────────
# TABLE CREATION  (run once on startup / via Alembic)
# ─────────────────────────────────────────────────────────────

async def create_tables() -> None:
    """
    Create all tables if they don't exist.
    Called from app.py on startup for development.
    In production use Alembic migrations instead.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
