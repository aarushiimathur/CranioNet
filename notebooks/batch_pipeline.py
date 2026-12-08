"""
Batch Skull Landmark Pipeline v3
==================================
Fixes from v2:
  - sn (subnasale) now included in regions and features
  - pr (prosthion) explicitly listed in landmark table
  - random_spot only picks landmarks that affect at least one feature
  - nasal_height added as a feature (n → sn)
  - LANDMARK_REGIONS updated to match the full 12-landmark set
  - FEATURE_DEPENDENCIES updated accordingly

Landmark table (all 12):
  g    Face       Facial Structural / Morphological
  n    Face       Facial Structural / Morphological
  sn   Nose       Facial Structural
  al_l Nose       Facial Structural
  al_r Nose       Facial Structural
  zy_l Zygomatic  Facial Structural
  zy_r Zygomatic  Facial Structural
  go_l Mandible   Mandibular Structural
  go_r Mandible   Mandibular Structural
  me   Chin       Mandibular Structural / Morphological
  pr   Chin       Mandibular Structural / Morphological
  gn   Chin       Mandibular Structural / Morphological

Pipeline: Scale → PCA+RANSAC → Multiscale ICP → Project → Mask → CSV
"""

import json
import csv
import copy
import random
from pathlib import Path

import numpy as np
import open3d as o3d


# ─────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────

DATASET_PATH  = Path(r"D:\02_Projects\PBL-2\A0001-A0020")
LANDMARK_JSON = r"D:\02_Projects\PBL-2\A0001_Template_Landmark.mrk.json"

OUTPUT_LANDMARKS = "all_landmarks.csv"
OUTPUT_FEATURES  = "all_features.csv"
OUTPUT_MASKED    = "all_features_masked.csv"
OUTPUT_LOG       = "alignment_log.csv"

VOXEL_SIZE             = 2.0
RANSAC_DIST_MULTIPLIER = 1.5
ICP_MAX_CORRESPONDENCE = [10.0, 6.0, 4.0]

SKIP_TEMPLATE = True
SKULL_LIMIT   = 10   # set to None to process all

# Mask sampling weights — reflect archaeological damage frequency
MASK_DISTRIBUTION = {
    "none":         0.30,
    "facial_lower": 0.15,
    "mandible_off": 0.15,
    "nasal_gone":   0.10,
    "zygo_crush":   0.10,
    "hemi_left":    0.07,
    "hemi_right":   0.07,
    "severe":       0.03,
    "random_spot":  0.03,
}

# ── All 12 landmarks by anatomical region ──
LANDMARK_REGIONS = {
    "nasal":    ["sn", "al_l", "al_r"],               # nasal aperture
    "midface":  ["g", "n", "sn", "al_l", "al_r"],     # full midface
    "zygo":     ["zy_l", "zy_r"],                      # zygomatic arches
    "mandible": ["go_l", "go_r", "me", "pr", "gn"],   # full mandible
    "chin":     ["me", "pr", "gn"],                    # chin region
    "left":     ["al_l", "zy_l", "go_l"],              # left landmarks
    "right":    ["al_r", "zy_r", "go_r"],              # right landmarks
    "vault":    ["g", "n"],                            # forehead/vault only
}

# ── Feature → landmarks it depends on ──
# If ANY of these are missing → feature becomes NaN
FEATURE_DEPENDENCIES = {
    "nasal_width":       ["al_l", "al_r"],
    "nasal_height":      ["n", "sn"],
    "facial_width":      ["zy_l", "zy_r"],
    "mandible_width":    ["go_l", "go_r"],
    "chin_height":       ["gn", "me"],
    "upper_face_h":      ["n", "pr"],
    "lower_face_h":      ["pr", "gn"],
    "prognathism_angle": ["g", "n", "pr"],
    "nose_face_ratio":   ["al_l", "al_r", "zy_l", "zy_r"],
    "face_height_ratio": ["n", "pr", "gn"],
}

# Landmarks that actually affect at least one feature (for random_spot)
FEATURE_LINKED_LANDMARKS = set()
for deps in FEATURE_DEPENDENCIES.values():
    FEATURE_LINKED_LANDMARKS.update(deps)


# ─────────────────────────────────────────────────────────────
# MASKING ENGINE
# ─────────────────────────────────────────────────────────────

def get_missing_landmarks(mask_type: str) -> set:
    """
    Returns set of landmark names missing for a given damage pattern.
    Reflects real archaeological taphonomy — not random.
    """
    if mask_type == "none":
        return set()

    elif mask_type == "facial_lower":
        # Lower face below orbits lost — nasal aperture + prosthion gone
        return set(LANDMARK_REGIONS["nasal"] + ["pr"])

    elif mask_type == "mandible_off":
        # Mandible detached at condyles — all mandibular landmarks lost
        return set(LANDMARK_REGIONS["mandible"])

    elif mask_type == "nasal_gone":
        # Nasal bones shattered — all nasal region landmarks lost
        return set(LANDMARK_REGIONS["nasal"])

    elif mask_type == "zygo_crush":
        # Zygomatic arches crushed — bizygomatic width unreadable
        return set(LANDMARK_REGIONS["zygo"])

    elif mask_type == "hemi_left":
        # Left hemisphere damage
        return set(LANDMARK_REGIONS["left"])

    elif mask_type == "hemi_right":
        # Right hemisphere damage
        return set(LANDMARK_REGIONS["right"])

    elif mask_type == "severe":
        # Only vault survives — everything else lost
        all_lm = set()
        for region in LANDMARK_REGIONS.values():
            all_lm.update(region)
        return all_lm - set(LANDMARK_REGIONS["vault"])

    elif mask_type == "random_spot":
        # Minor damage — one random landmark that actually affects a feature
        return {random.choice(list(FEATURE_LINKED_LANDMARKS))}

    return set()


def apply_feature_mask(features: dict, missing_landmarks: set) -> dict:
    """Propagate NaN to features whose landmarks are missing."""
    masked = features.copy()
    for feat, deps in FEATURE_DEPENDENCIES.items():
        if any(lm in missing_landmarks for lm in deps):
            masked[feat] = float("nan")
    return masked


def apply_landmark_mask(landmarks: dict, missing_landmarks: set) -> dict:
    """Mark missing landmark coordinates as NaN."""
    masked = {}
    for name, pt in landmarks.items():
        if name in missing_landmarks:
            masked[name] = np.array([float("nan")] * 3)
        else:
            masked[name] = pt
    return masked


def sample_mask_type() -> str:
    types   = list(MASK_DISTRIBUTION.keys())
    weights = list(MASK_DISTRIBUTION.values())
    return random.choices(types, weights=weights, k=1)[0]


# ─────────────────────────────────────────────────────────────
# LOAD TEMPLATE (deep copy per skull — never mutate master)
# ─────────────────────────────────────────────────────────────

template_path         = list(DATASET_PATH.rglob("A0001_clear.stl"))[0]
_template_mesh_master = o3d.io.read_triangle_mesh(str(template_path))
_template_mesh_master.compute_vertex_normals()

def get_fresh_template():
    return copy.deepcopy(_template_mesh_master)


# ─────────────────────────────────────────────────────────────
# LANDMARK LOADER
# ─────────────────────────────────────────────────────────────

def load_landmarks(path: str) -> dict:
    with open(path) as f:
        data = json.load(f)
    lms = {}
    for pt in data["markups"][0]["controlPoints"]:
        if pt["positionStatus"] == "defined":
            lms[pt["label"]] = np.array(pt["position"])
    return lms

template_landmarks = load_landmarks(LANDMARK_JSON)
print(f"Template landmarks loaded: {list(template_landmarks.keys())}")


# ─────────────────────────────────────────────────────────────
# PREPROCESSING
# ─────────────────────────────────────────────────────────────

def preprocess(mesh, voxel_size):
    pcd = mesh.sample_points_uniformly(100_000)
    pcd = pcd.voxel_down_sample(voxel_size)
    pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    pcd.estimate_normals(
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 2, max_nn=30)
    )
    pcd.orient_normals_consistent_tangent_plane(30)
    return pcd

def preprocess_with_fpfh(mesh, voxel_size):
    pcd  = preprocess(mesh, voxel_size)
    fpfh = o3d.pipelines.registration.compute_fpfh_feature(
        pcd,
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 5, max_nn=100),
    )
    return pcd, fpfh


# ─────────────────────────────────────────────────────────────
# ALIGNMENT
# ─────────────────────────────────────────────────────────────

def build_scale_transform(template_mesh, target_mesh):
    src_pcd  = preprocess(template_mesh, VOXEL_SIZE)
    tgt_pcd  = preprocess(target_mesh,   VOXEL_SIZE)
    src_diag = np.linalg.norm(src_pcd.get_max_bound() - src_pcd.get_min_bound())
    tgt_diag = np.linalg.norm(tgt_pcd.get_max_bound() - tgt_pcd.get_min_bound())
    scale    = tgt_diag / src_diag
    center   = np.array(template_mesh.get_center())
    T        = np.eye(4)
    T[0,0] = T[1,1] = T[2,2] = scale
    T[:3, 3] = center - scale * center
    return T, scale


def pca_transform(pcd):
    pts    = np.asarray(pcd.points)
    center = pts.mean(axis=0)
    cov    = np.cov((pts - center).T)
    _, vecs = np.linalg.eigh(cov)
    vecs   = vecs[:, ::-1]
    T      = np.eye(4)
    T[:3, :3] = vecs.T
    T[:3, 3]  = -vecs.T @ center
    return T


def global_alignment(template_mesh, target_mesh):
    coarse_vox  = VOXEL_SIZE * 3
    dist_thresh = coarse_vox * RANSAC_DIST_MULTIPLIER

    tmpl_pcd, tmpl_fpfh = preprocess_with_fpfh(template_mesh, coarse_vox)
    tgt_pcd,  tgt_fpfh  = preprocess_with_fpfh(target_mesh,   coarse_vox)

    T_tmpl = pca_transform(tmpl_pcd)
    T_tgt  = pca_transform(tgt_pcd)

    flips = [
        np.diag([ 1,  1,  1, 1.0]),
        np.diag([-1, -1,  1, 1.0]),
        np.diag([-1,  1, -1, 1.0]),
        np.diag([ 1, -1, -1, 1.0]),
    ]

    best_fitness, best_transform = -1.0, None

    for flip in flips:
        init = np.linalg.inv(T_tgt) @ flip @ T_tmpl
        tmp  = copy.deepcopy(tmpl_pcd)
        tmp.transform(init)

        result = o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
            tmp, tgt_pcd, tmpl_fpfh, tgt_fpfh,
            mutual_filter=True,
            max_correspondence_distance=dist_thresh,
            estimation_method=o3d.pipelines.registration.TransformationEstimationPointToPoint(False),
            ransac_n=4,
            checkers=[
                o3d.pipelines.registration.CorrespondenceCheckerBasedOnEdgeLength(0.9),
                o3d.pipelines.registration.CorrespondenceCheckerBasedOnDistance(dist_thresh),
            ],
            criteria=o3d.pipelines.registration.RANSACConvergenceCriteria(4_000_000, 500),
        )

        if result.fitness > best_fitness:
            best_fitness   = result.fitness
            best_transform = result.transformation @ init

    return best_transform, best_fitness


def multiscale_icp(template_mesh, target_mesh, init_transform):
    scales  = [
        (VOXEL_SIZE * 4, ICP_MAX_CORRESPONDENCE[0],  50),
        (VOXEL_SIZE * 2, ICP_MAX_CORRESPONDENCE[1], 100),
        (VOXEL_SIZE,     ICP_MAX_CORRESPONDENCE[2], 300),
    ]
    current = init_transform
    for vox, dist, iters in scales:
        src    = preprocess(template_mesh, vox)
        tgt    = preprocess(target_mesh,   vox)
        result = o3d.pipelines.registration.registration_icp(
            src, tgt, dist, current,
            o3d.pipelines.registration.TransformationEstimationPointToPlane(),
            criteria=o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=iters),
        )
        current = result.transformation
    return current, result.fitness, result.inlier_rmse


def assess_alignment(template_mesh, target_mesh, transform):
    src = template_mesh.sample_points_uniformly(50_000)
    tgt = target_mesh.sample_points_uniformly(50_000)
    src.transform(transform)
    dists = np.asarray(src.compute_point_cloud_distance(tgt))
    return {
        "mean":      round(float(dists.mean()), 3),
        "median":    round(float(np.median(dists)), 3),
        "hausdorff": round(float(dists.max()), 3),
    }


def align_skull(target_mesh):
    template_mesh  = get_fresh_template()
    T_scale, scale = build_scale_transform(template_mesh, target_mesh)
    template_mesh.transform(T_scale)
    T_ransac, ransac_fitness         = global_alignment(template_mesh, target_mesh)
    T_icp, icp_fitness, icp_rmse     = multiscale_icp(template_mesh, target_mesh, T_ransac)
    T_final = T_icp @ T_scale
    quality = assess_alignment(get_fresh_template(), target_mesh, T_final)
    quality.update({
        "scale_factor":   round(scale, 4),
        "ransac_fitness": round(ransac_fitness, 4),
        "icp_fitness":    round(icp_fitness, 4),
        "icp_rmse":       round(icp_rmse, 3),
    })
    return T_final, quality


# ─────────────────────────────────────────────────────────────
# LANDMARK PROJECTION
# ─────────────────────────────────────────────────────────────

def project_landmarks(landmarks, target_mesh, T_final):
    scene  = o3d.t.geometry.RaycastingScene()
    t_mesh = o3d.t.geometry.TriangleMesh.from_legacy(target_mesh)
    scene.add_triangles(t_mesh)

    fallback_pcd  = target_mesh.sample_points_uniformly(500_000)
    fallback_tree = o3d.geometry.KDTreeFlann(fallback_pcd)
    fallback_pts  = np.asarray(fallback_pcd.points)

    projected = {}
    for name, pt in landmarks.items():
        pt_trans = (T_final @ np.append(pt, 1.0))[:3]
        query    = o3d.core.Tensor([pt_trans], dtype=o3d.core.Dtype.Float32)
        result   = scene.compute_closest_points(query)
        closest  = result["points"].numpy()[0]

        if not np.isfinite(closest).all():
            _, idx, _ = fallback_tree.search_knn_vector_3d(pt_trans, 1)
            closest   = fallback_pts[idx[0]]

        projected[name] = closest

    return projected


# ─────────────────────────────────────────────────────────────
# FEATURE EXTRACTION
# ─────────────────────────────────────────────────────────────

def euclidean(a, b):
    return round(float(np.linalg.norm(a - b)), 4)

def extract_features(lms):
    nasal_w  = euclidean(lms["al_l"], lms["al_r"])
    nasal_h  = euclidean(lms["n"],    lms["sn"])      # nasion → subnasale
    facial_w = euclidean(lms["zy_l"], lms["zy_r"])
    mand_w   = euclidean(lms["go_l"], lms["go_r"])
    chin_h   = euclidean(lms["gn"],   lms["me"])
    upper_fh = euclidean(lms["n"],    lms["pr"])       # nasion → prosthion
    lower_fh = euclidean(lms["pr"],   lms["gn"])       # prosthion → gnathion

    # Prognathism angle at nasion (g → n → pr)
    n_pt  = lms["n"]
    v1    = lms["g"]  - n_pt
    v2    = lms["pr"] - n_pt
    cos_a = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-8)
    prog  = round(float(np.degrees(np.arccos(np.clip(cos_a, -1, 1)))), 4)

    return {
        "nasal_width":       nasal_w,
        "nasal_height":      nasal_h,
        "facial_width":      facial_w,
        "mandible_width":    mand_w,
        "chin_height":       chin_h,
        "upper_face_h":      upper_fh,
        "lower_face_h":      lower_fh,
        "prognathism_angle": prog,
        "nose_face_ratio":   round(nasal_w  / facial_w if facial_w else 0.0, 4),
        "face_height_ratio": round(upper_fh / lower_fh if lower_fh else 0.0, 4),
    }


# ─────────────────────────────────────────────────────────────
# CSV WRITER
# ─────────────────────────────────────────────────────────────

def save_csv(data, filename):
    if not data:
        return
    keys = list(data[0].keys())
    with open(filename, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(data)
    print(f"   ✔ Saved: {filename}  ({len(data)} rows)")


# ─────────────────────────────────────────────────────────────
# MAIN BATCH LOOP
# ─────────────────────────────────────────────────────────────

all_landmarks = []
all_features  = []
all_masked    = []
alignment_log = []

skull_files = sorted(DATASET_PATH.rglob("*_clear.stl"))
if SKIP_TEMPLATE:
    skull_files = [p for p in skull_files if "A0001" not in p.name]
if SKULL_LIMIT:
    skull_files = skull_files[:SKULL_LIMIT]

print(f"\nFound {len(skull_files)} skulls to process.")
print(f"Mask distribution: { {k: f'{v*100:.0f}%' for k, v in MASK_DISTRIBUTION.items()} }\n")

mask_counts = {k: 0 for k in MASK_DISTRIBUTION}

for skull_path in skull_files:
    print(f"{'='*60}")
    print(f"Processing: {skull_path.name}")

    try:
        target_mesh = o3d.io.read_triangle_mesh(str(skull_path))
        target_mesh.compute_vertex_normals()

        # Alignment
        T_final, quality = align_skull(target_mesh)
        print(f"   Scale: {quality['scale_factor']:.4f}  |  "
              f"RANSAC: {quality['ransac_fitness']:.4f}  |  "
              f"ICP: {quality['icp_fitness']:.4f}  |  "
              f"Mean dist: {quality['mean']:.2f} mm")

        if quality["mean"] > 5.0:
            print(f"   ⚠️  WARNING: Poor alignment — run through diagnostic script")

        # Project all landmarks onto target surface
        projected = project_landmarks(template_landmarks, target_mesh, T_final)

        # Extract features (ground truth)
        features = extract_features(projected)

        # Sample mask and apply
        mask_type       = sample_mask_type()
        missing_lms     = get_missing_landmarks(mask_type)
        masked_features = apply_feature_mask(features, missing_lms)
        mask_counts[mask_type] += 1

        nan_count = sum(1 for v in masked_features.values()
                        if isinstance(v, float) and np.isnan(v))
        print(f"   Mask: {mask_type:<15} | "
              f"Missing landmarks: {len(missing_lms)} | "
              f"NaN features: {nan_count}/{len(features)}")

        # ── Landmark row: clean XYZ + missing flag per landmark ──
        lm_row = {"skull": skull_path.name}
        for name, pt in projected.items():
            lm_row[f"{name}_x"]       = round(pt[0], 4)
            lm_row[f"{name}_y"]       = round(pt[1], 4)
            lm_row[f"{name}_z"]       = round(pt[2], 4)
            lm_row[f"{name}_missing"] = name in missing_lms

        # ── Feature row: ground truth ──
        feat_row = {"skull": skull_path.name}
        feat_row.update(features)

        # ── Masked row: model input (X) with NaNs ──
        masked_row = {
            "skull":             skull_path.name,
            "mask_type":         mask_type,
            "missing_landmarks": "|".join(sorted(missing_lms)) if missing_lms else "none",
        }
        masked_row.update(masked_features)

        # ── Log row ──
        log_row = {"skull": skull_path.name, "mask_type": mask_type}
        log_row.update(quality)
        log_row["missing_lm_count"]  = len(missing_lms)
        log_row["nan_feature_count"] = nan_count

        all_landmarks.append(lm_row)
        all_features.append(feat_row)
        all_masked.append(masked_row)
        alignment_log.append(log_row)

    except Exception as e:
        print(f"   ❌ FAILED: {e}")
        alignment_log.append({
            "skull": skull_path.name, "mask_type": "ERROR",
            "mean": "ERROR", "median": "ERROR", "hausdorff": "ERROR",
            "scale_factor": "ERROR", "ransac_fitness": "ERROR",
            "icp_fitness": "ERROR", "icp_rmse": "ERROR",
            "missing_lm_count": "ERROR", "nan_feature_count": "ERROR",
        })
        continue

# ─────────────────────────────────────────────────────────────
# SAVE
# ─────────────────────────────────────────────────────────────

print(f"\n{'='*60}")
print("Saving CSVs...")
save_csv(all_landmarks, OUTPUT_LANDMARKS)
save_csv(all_features,  OUTPUT_FEATURES)
save_csv(all_masked,    OUTPUT_MASKED)
save_csv(alignment_log, OUTPUT_LOG)

# ─────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────

print(f"\n{'='*60}")
print("BATCH COMPLETE — Summary")
print(f"{'='*60}")

means = [r["mean"] for r in alignment_log if isinstance(r.get("mean"), float)]
if means:
    print(f"\nAlignment ({len(means)} skulls):")
    print(f"  Avg mean dist : {sum(means)/len(means):.2f} mm")
    print(f"  Best / Worst  : {min(means):.2f} mm / {max(means):.2f} mm")
    poor = [r["skull"] for r in alignment_log
            if isinstance(r.get("mean"), float) and r["mean"] > 5.0]
    if poor:
        print(f"  ⚠️  Poor alignments: {poor}")
        print(f"  → Run these through diagnostic_alignment.py individually")

print(f"\nMask distribution (actual vs target):")
total = sum(mask_counts.values())
for mask, count in mask_counts.items():
    target_pct = MASK_DISTRIBUTION[mask] * 100
    actual_pct = count / total * 100 if total else 0
    bar = "█" * count
    print(f"  {mask:<15} {count:>3} ({actual_pct:.1f}% vs {target_pct:.0f}% target)  {bar}")

print(f"""
Output files:
  all_landmarks.csv        → raw XYZ per landmark + missing flags
  all_features.csv         → ground truth labels (Y for ML)
  all_features_masked.csv  → model input with NaNs (X for ML)
  alignment_log.csv        → quality metrics per skull

ML notes:
  - Features: nasal_width, nasal_height, facial_width, mandible_width,
               chin_height, upper_face_h, lower_face_h, prognathism_angle,
               nose_face_ratio, face_height_ratio  (10 total)
  - Landmarks: g, n, sn, al_l, al_r, zy_l, zy_r, go_l, go_r, me, pr, gn (12 total)
  - NaN-aware models recommended: XGBoost, RandomForest with imputation,
    or neural net with mask tokens
  - For 500+ skulls: re-run with different random.seed() for mask variety
""")