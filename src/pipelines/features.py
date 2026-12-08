"""
pipeline/features.py
====================
Computes per-view geometric features from projected landmark coordinates.

Confirmation status per view
-----------------------------
View 1 (Aarushi)  — CONFIRMED from view1_final_v2.ipynb
    MODEL_FEATURES = [nasal_width_norm, nasal_height_norm,
                      facial_width_norm, orbital_width_norm]
    Normalisation  = divide by dist(zy_l, zy_r)
    scale_ref_dist_norm excluded (zero variance — always 1.0)

View 2 (Tanmay)   — ASSUMED — notebook not yet uploaded
    Formulas are geometric best-guesses. Must be confirmed.
    See TODO comments in extract_view2().

View 3 (Kashvi)   — ASSUMED — notebook not yet uploaded
    Prognathism angle formula is estimated.
    Must be confirmed before models are trained.
    See TODO comments in extract_view3().

View 4 (Prisha)   — CONFIRMED from View4_Preservation_FINALFINAL.ipynb
    Region intact flags derived from landmark presence.
    Model B+ features confirmed.

Normalisation
-------------
All raw distances divided by scale_ref_dist = dist(zy_l, zy_r).
Angular features (View 3) — normalisation method still unconfirmed.

View 4 preservation flags
--------------------------
At runtime there is no CSV mask column — flags are inferred from
whether landmarks in each anatomical region projected successfully
(non-NaN) after ICP alignment.
"""

from __future__ import annotations
import numpy as np


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────

def _d(lm: dict, a: str, b: str) -> float | None:
    """Euclidean distance between two landmarks. Returns None if either is missing."""
    if a not in lm or b not in lm:
        return None
    pa, pb = np.asarray(lm[a], dtype=float), np.asarray(lm[b], dtype=float)
    if not (np.isfinite(pa).all() and np.isfinite(pb).all()):
        return None
    return float(np.linalg.norm(pa - pb))


def _angle_deg(lm: dict, a: str, vertex: str, b: str) -> float | None:
    """
    Angle in degrees at `vertex` formed by points a–vertex–b.
    Returns None if any point is missing.
    """
    for k in (a, vertex, b):
        if k not in lm:
            return None
    va = np.asarray(lm[a],      dtype=float) - np.asarray(lm[vertex], dtype=float)
    vb = np.asarray(lm[b],      dtype=float) - np.asarray(lm[vertex], dtype=float)
    if not (np.isfinite(va).all() and np.isfinite(vb).all()):
        return None
    cos_a = np.clip(
        np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-12),
        -1.0, 1.0
    )
    return float(np.degrees(np.arccos(cos_a)))


def _safe_div(num: float | None, denom: float | None) -> float | None:
    """Divide two values, returning None on missing or zero denominator."""
    if num is None or denom is None or denom < 1e-9:
        return None
    return float(num / denom)


# ─────────────────────────────────────────────────────────────
# SCALE REFERENCE
# ─────────────────────────────────────────────────────────────

def compute_scale_ref(lm: dict) -> float | None:
    """
    scale_ref_dist = dist(zy_l, zy_r)
    This is the normalisation denominator for ALL views.
    Returns None if either zygomatic landmark is missing.
    """
    return _d(lm, "zy_l", "zy_r")


# ─────────────────────────────────────────────────────────────
# VIEW 1 — Facial Structural  (Aarushi)
# Features: nasal_width_norm, nasal_height_norm,
#           facial_width_norm, orbital_width_norm
# Labels:   v1_nasal_width, v1_nasal_height,
#           v1_facial_width, v1_midface_proj
# ─────────────────────────────────────────────────────────────

def extract_view1(lm: dict) -> dict:
    """
    Compute View 1 normalised features from projected landmarks.

    Confirmed from view1_final_v2.ipynb (Aarushi):
      MODEL_FEATURES = [
          'nasal_width_norm',
          'nasal_height_norm',
          'facial_width_norm',
          'orbital_width_norm',
      ]
      scale_ref_dist_norm is EXCLUDED from training —
      it equals 1.0 for every skull (self-normalised), zero variance.

    Landmarks used: zy_l, zy_r, al_l, al_r, ns, n, or_l, or_r

    Returns dict — values may be None if a landmark is missing.
    SimpleImputer (strategy='median') in classify.py handles NaN
    at prediction time, matching training behaviour.
    """
    scale = compute_scale_ref(lm)           # dist(zy_l, zy_r)

    # Raw measurements — confirmed from pbl2_feature_extraction.ipynb
    facial_width  = _d(lm, "zy_l", "zy_r")  # bizygomatic width
    nasal_width   = _d(lm, "al_l", "al_r")  # alar width
    nasal_height  = _d(lm, "n",    "ns")    # nasion → nasospinale
    orbital_width = _d(lm, "or_l", "or_r")  # inter-orbital width

    return {
        # ── MODEL_FEATURES (fed to classifier) ──────────────
        "nasal_width_norm":   _safe_div(nasal_width,   scale),
        "nasal_height_norm":  _safe_div(nasal_height,  scale),
        "facial_width_norm":  _safe_div(facial_width,  scale),
        "orbital_width_norm": _safe_div(orbital_width, scale),
        # ── Raw values (stored in DB, not fed to classifier) ─
        "_raw_facial_width":  facial_width,
        "_raw_nasal_width":   nasal_width,
        "_raw_nasal_height":  nasal_height,
        "_raw_orbital_width": orbital_width,
        "_scale_ref_dist":    scale,
    }


# ─────────────────────────────────────────────────────────────
# VIEW 2 — Mandibular Structural  (Tanmay)
# Features: mandible_width_norm, chin_height_norm,
#           lower_face_h_norm, mandible_face_ratio_norm,
#           chin_face_ratio_norm
# Labels:   v2_mandible_width, v2_chin_projection
#
# TODO: Tanmay to confirm normalisation and upload notebook.
#       Using scale_ref_dist (zy_l–zy_r) as denominator for now —
#       consistent with View 1. If Tanmay used a different reference,
#       update _safe_div calls below.
# ─────────────────────────────────────────────────────────────

def extract_view2(lm: dict) -> dict:
    """
    Compute View 2 normalised features from projected landmarks.

    Landmarks used: go_l, go_r, me, gn, n, ns (sn)
    """
    scale = compute_scale_ref(lm)

    # Raw measurements — from pbl2_feature_extraction.ipynb
    mandible_width  = _d(lm, "go_l", "go_r")    # bigonial width
    chin_height     = _d(lm, "me",   "gn")       # menton → gnathion
    lower_face_h    = _d(lm, "ns",   "gn")       # nasospinale → gnathion
                                                  # NOTE: notebook used 'sn'
                                                  # which maps to 'ns' here

    # Ratios
    mandible_face_ratio = _safe_div(mandible_width, _d(lm, "zy_l", "zy_r"))
    chin_face_ratio     = _safe_div(chin_height,    _d(lm, "zy_l", "zy_r"))

    return {
        "mandible_width_norm":      _safe_div(mandible_width, scale),
        "chin_height_norm":         _safe_div(chin_height,    scale),
        "lower_face_h_norm":        _safe_div(lower_face_h,   scale),
        "mandible_face_ratio_norm": mandible_face_ratio,
        "chin_face_ratio_norm":     chin_face_ratio,
        # Raw values
        "_raw_mandible_width":  mandible_width,
        "_raw_chin_height":     chin_height,
        "_raw_lower_face_h":    lower_face_h,
        "_scale_ref_dist":      scale,
    }


# ─────────────────────────────────────────────────────────────
# VIEW 3 — Facial Morphological  (Kashvi)
# Features: prognathism_angle_norm, nasal_profile_raw_norm,
#           upper_lower_ratio_norm, orbital_nasal_ratio_norm,
#           nose_face_ratio_norm
# Labels:   v3_prognathism, v3_nasal_profile
#
# TODO: Kashvi to upload notebook confirming:
#   1. Exact angle formula for prognathism_angle
#      (suspected: angle at n between pr and g, or n–sn–pr)
#   2. nasal_profile_raw definition
#   3. Whether _norm means divided by scale_ref or raw angle value
#
# Current implementation uses best geometric estimate.
# Will update once notebook is confirmed.
# ─────────────────────────────────────────────────────────────

def extract_view3(lm: dict) -> dict:
    """
    Compute View 3 normalised features from projected landmarks.

    Landmarks used: n, pr, g, ns, al_l, al_r, zy_l, zy_r, or_l, or_r
    """
    scale = compute_scale_ref(lm)

    # Prognathism angle — angle at n between g (glabella) and pr (prosthion)
    # Literature uses facial angle; thresholds 165°/175° in Kashvi's notebook
    prognathism_angle = _angle_deg(lm, "g", "n", "pr")

    # Nasal profile — angle at ns between n (nasion) and pr (prosthion)
    nasal_profile_raw = _angle_deg(lm, "n", "ns", "pr")

    # Upper/lower face ratio
    upper_face_h    = _d(lm, "n",   "ns")
    lower_face_h    = _d(lm, "ns",  "gn")
    upper_lower_ratio = _safe_div(upper_face_h, lower_face_h)

    # Orbital/nasal ratio
    orbital_width   = _d(lm, "or_l", "or_r")
    nasal_width     = _d(lm, "al_l", "al_r")
    orbital_nasal_ratio = _safe_div(orbital_width, nasal_width)

    # Nose/face ratio
    facial_width    = _d(lm, "zy_l", "zy_r")
    nose_face_ratio = _safe_div(nasal_width, facial_width)

    # For angular features, normalisation means dividing by scale_ref
    # (angles are already dimensionless but the CSV has _norm suffix —
    #  update here once Kashvi confirms)
    return {
        "prognathism_angle_norm":   _safe_div(prognathism_angle, scale),
        "nasal_profile_raw_norm":   _safe_div(nasal_profile_raw, scale),
        "upper_lower_ratio_norm":   upper_lower_ratio,       # already a ratio
        "orbital_nasal_ratio_norm": orbital_nasal_ratio,     # already a ratio
        "nose_face_ratio_norm":     nose_face_ratio,         # already a ratio
        # Raw values
        "_raw_prognathism_angle": prognathism_angle,
        "_raw_nasal_profile":     nasal_profile_raw,
        "_raw_upper_lower_ratio": upper_lower_ratio,
        "_scale_ref_dist":        scale,
    }


# ─────────────────────────────────────────────────────────────
# VIEW 4 — Preservation / Integrity  (Prisha)
# Features: preservation_score, n_intact_regions,
#           nasal_region_intact, midface_region_intact,
#           zygo_region_intact, mandible_region_intact,
#           vault_region_intact, is_complete, icp_fitness, icp_rmse
# Label:    v4_preservation (good / partial / poor)
#
# Region landmark mapping — from View4_Preservation_FINALFINAL.ipynb
# A region is "intact" if ALL its key landmarks projected successfully.
# ─────────────────────────────────────────────────────────────

# Which landmarks must be present for each region to count as intact
REGION_LANDMARKS: dict[str, list[str]] = {
    "nasal":    ["al_l", "al_r", "ns", "pr"],
    "midface":  ["n", "or_l", "or_r"],
    "zygo":     ["zy_l", "zy_r"],
    "mandible": ["go_l", "go_r", "gn", "me"],
    "vault":    ["g", "po"],
}


def _region_intact(lm: dict, region: str) -> int:
    """
    Returns 1 if all landmarks for the region are present and finite,
    0 otherwise. Matches the binary region_intact columns in the CSV.
    """
    required = REGION_LANDMARKS.get(region, [])
    for key in required:
        if key not in lm:
            return 0
        pt = np.asarray(lm[key], dtype=float)
        if not np.isfinite(pt).all():
            return 0
    return 1


def compute_preservation_score(lm: dict) -> float:
    """
    preservation_score = fraction of the 5 regions that are intact.
    Matches Prisha's dataset formula — scalar in [0.0, 1.0].
    """
    n_regions = len(REGION_LANDMARKS)
    n_intact  = sum(_region_intact(lm, r) for r in REGION_LANDMARKS)
    return round(n_intact / n_regions, 4)


def extract_view4(
    lm:            dict,
    icp_fitness:   float | None = None,
    icp_rmse:      float | None = None,
    alignment_status: str | None = None,
) -> dict:
    """
    Compute View 4 features from projected landmarks + alignment metrics.

    Parameters
    ----------
    lm               : projected landmark dict
    icp_fitness      : from run_alignment() quality output
    icp_rmse         : from run_alignment() quality output
    alignment_status : 'good' | 'marginal' | 'poor' — derived from icp_fitness

    Returns dict matching Model B+ feature set:
        region flags + n_intact_regions + is_complete + icp_fitness + icp_rmse
    """
    nasal_intact    = _region_intact(lm, "nasal")
    midface_intact  = _region_intact(lm, "midface")
    zygo_intact     = _region_intact(lm, "zygo")
    mandible_intact = _region_intact(lm, "mandible")
    vault_intact    = _region_intact(lm, "vault")

    n_intact = nasal_intact + midface_intact + zygo_intact + mandible_intact + vault_intact
    preservation_score = round(n_intact / len(REGION_LANDMARKS), 4)

    # is_complete: 1 only if ALL 5 regions intact
    is_complete = 1 if n_intact == len(REGION_LANDMARKS) else 0

    # Derive alignment_status from icp_fitness if not provided
    if alignment_status is None and icp_fitness is not None:
        if icp_fitness >= 0.7:
            alignment_status = "good"
        elif icp_fitness >= 0.4:
            alignment_status = "marginal"
        else:
            alignment_status = "poor"

    return {
        # Model B features (region flags)
        "nasal_region_intact":    nasal_intact,
        "midface_region_intact":  midface_intact,
        "zygo_region_intact":     zygo_intact,
        "mandible_region_intact": mandible_intact,
        "vault_region_intact":    vault_intact,
        "n_intact_regions":       n_intact,
        "is_complete":            is_complete,
        # Model B+ extras (alignment quality)
        "icp_fitness":            icp_fitness,
        "icp_rmse":               icp_rmse,
        # Scalar preservation score (Model A — kept for reference)
        "preservation_score":     preservation_score,
        # Alignment status string (for label assignment logic)
        "_alignment_status":      alignment_status,
    }


# ─────────────────────────────────────────────────────────────
# COMBINED EXTRACTOR — called by runner.py
# ─────────────────────────────────────────────────────────────

def extract_all_features(
    projected_landmarks: dict,
    missing_flags: dict[str, bool] = None,   
    icp_fitness:         float | None = None,
    icp_rmse:            float | None = None,
    alignment_status:    str | None = None,
) -> dict:
    """
    Run all 4 view feature extractors and return a combined dict.

    Parameters
    ----------
    projected_landmarks : output of landmarks.project_to_surface()
    icp_fitness         : from align.run_alignment()
    icp_rmse            : from align.run_alignment()
    alignment_status    : 'good' | 'marginal' | 'poor'

    Returns
    -------
    dict with all features, organised by view prefix.
    Keys starting with '_' are raw/diagnostic values — not fed to models.
    """
    
    if missing_flags:
        filtered_landmarks = {
            name: pt for name, pt in projected_landmarks.items()
            if not missing_flags.get(name, False)
        }
    else:
        filtered_landmarks = projected_landmarks
    
    v1 = extract_view1(filtered_landmarks)
    v2 = extract_view2(filtered_landmarks)
    v3 = extract_view3(filtered_landmarks)
    v4 = extract_view4(
        filtered_landmarks,
        icp_fitness=icp_fitness,
        icp_rmse=icp_rmse,
        alignment_status=alignment_status,
    )

    return {
        "view1": v1,
        "view2": v2,
        "view3": v3,
        "view4": v4,
    }
