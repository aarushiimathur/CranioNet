"""
pipeline/landmarks.py
=====================
Landmark functions extracted from research/main.py.
Handles loading from Slicer .mrk.json, applying transforms,
and projecting onto the target mesh surface.
"""

import json
from pathlib import Path
import numpy as np
import open3d as o3d


# ─────────────────────────────────────────────────────────────
# LOAD
# ─────────────────────────────────────────────────────────────
def load_landmarks(json_path: str | Path) -> dict[str, np.ndarray]:
    """
    Parse a 3D Slicer .mrk.json fiducial file.
    Returns only landmarks whose positionStatus == 'defined'.

    Parameters
    ----------
    json_path : path to .mrk.json file

    Returns
    -------
    dict  {label: np.ndarray shape (3,)}  — positions in LPS mm
    """
    with open(json_path, "r") as f:
        data = json.load(f)

    landmarks = {}
    for pt in data["markups"][0]["controlPoints"]:
        if pt["positionStatus"] == "defined":
            landmarks[pt["label"]] = np.array(pt["position"], dtype=np.float64)

    if not landmarks:
        raise ValueError(f"No defined landmarks found in {json_path}")

    return landmarks


# ─────────────────────────────────────────────────────────────
# TRANSFORM
# ─────────────────────────────────────────────────────────────
def transform_landmarks(
    landmarks: dict[str, np.ndarray],
    T: np.ndarray,
) -> dict[str, np.ndarray]:
    """
    Apply a 4x4 homogeneous transform to every landmark position.

    Parameters
    ----------
    landmarks : dict {label: (3,) array}
    T         : (4, 4) ndarray — transform matrix

    Returns
    -------
    dict {label: (3,) array} — transformed positions
    """
    return {
        name: (T @ np.append(point, 1.0))[:3]
        for name, point in landmarks.items()
    }


# ─────────────────────────────────────────────────────────────
# PROJECT TO SURFACE
# ─────────────────────────────────────────────────────────────
def project_to_surface(
    landmarks: dict[str, np.ndarray],
    target_mesh: o3d.geometry.TriangleMesh,
    missing_threshold: float = 15.0,  # mm
) -> tuple[dict[str, np.ndarray], dict[str, bool]]:
    """
    Project landmarks onto mesh surface + detect missing regions.

    Returns:
        projected_landmarks
        missing_flags  ← NEW
    """
    scene  = o3d.t.geometry.RaycastingScene()
    t_mesh = o3d.t.geometry.TriangleMesh.from_legacy(target_mesh)
    scene.add_triangles(t_mesh)

    fallback_pcd  = target_mesh.sample_points_uniformly(500_000)
    fallback_tree = o3d.geometry.KDTreeFlann(fallback_pcd)
    fallback_pts  = np.asarray(fallback_pcd.points)

    projected = {}
    missing_flags = {}

    for name, point in landmarks.items():
        query   = o3d.core.Tensor([point], dtype=o3d.core.Dtype.Float32)
        result  = scene.compute_closest_points(query)
        closest = result["points"].numpy()[0]

        if not np.isfinite(closest).all():
            _, idx, _ = fallback_tree.search_knn_vector_3d(point, 1)
            closest = fallback_pts[idx[0]]

        # 🔥 NEW: detect missing regions
        dist = np.linalg.norm(point - closest)
        missing_flags[name] = dist > missing_threshold

        projected[name] = closest

    return projected, missing_flags

# ─────────────────────────────────────────────────────────────
# FULL LANDMARK PIPELINE  (single call for runner.py)
# ─────────────────────────────────────────────────────────────
def run_landmark_mapping(
    template_landmark_path: str | Path,
    T_final:                np.ndarray,
    unknown_mesh:           o3d.geometry.TriangleMesh,
) -> dict:
    """
    Full robust landmark pipeline (aligned with new main.py)
    """

    template_landmarks  = load_landmarks(template_landmark_path)

    # STEP 1: Transform using FINAL transform
    mapped_landmarks = transform_landmarks(template_landmarks, T_final)

    # STEP 2: Project + detect missing
    projected_landmarks, missing_flags = project_to_surface(
        mapped_landmarks,
        unknown_mesh
    )

    return {
        "template_landmarks":  template_landmarks,
        "mapped_landmarks":    mapped_landmarks,
        "projected_landmarks": projected_landmarks,
        "missing_flags":       missing_flags,  # 🔥 NEW
    }
# ─────────────────────────────────────────────────────────────
# SERIALISE FOR API / DB
# ─────────────────────────────────────────────────────────────

# Region map — matches the colour coding in SkullViewer.jsx
LANDMARK_REGIONS: dict[str, str] = {
    "n":    "nasal",
    "g":    "nasal",
    "ns":   "nasal",
    "al_l": "nasal",
    "al_r": "nasal",
    "pr":   "nasal",
    "or_l": "orbital",
    "or_r": "orbital",
    "zy_l": "zygomatic",
    "zy_r": "zygomatic",
    "go_l": "mandible",
    "go_r": "mandible",
    "gn":   "mandible",
    "po":   "mandible",
    "me":   "mandible",
}


def landmarks_to_records(
    projected: dict[str, np.ndarray],
    scan_id:   str,
    missing_flags: dict[str, bool] = None
) -> list[dict]:
    """
    Convert projected landmarks into a list of dicts ready to insert
    into the landmarks DB table.

    Parameters
    ----------
    projected : dict {label: (3,) array}
    scan_id   : UUID string of the parent scan

    Returns
    -------
    list of dicts matching the landmarks table schema
    """
    records = []
    for name, coords in projected.items():
        records.append({
            "scan_id": scan_id,
            "name":    name,
            "x":       float(coords[0]),
            "y":       float(coords[1]),
            "z":       float(coords[2]),
            "region":  LANDMARK_REGIONS.get(name, "other"),
            "is_missing": missing_flags.get(name, False) if missing_flags else False
        })
    return records
