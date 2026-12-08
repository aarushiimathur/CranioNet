"""
pipeline/align.py
=================
Alignment functions extracted from research/main.py.
All Open3D visualisation windows and hardcoded paths have been removed.
Functions are pure input→output with no side effects.
"""

from pathlib import Path
import numpy as np
import open3d as o3d


# ─────────────────────────────────────────────────────────────
# TUNABLE PARAMETERS  (mirror research/main.py defaults)
# ─────────────────────────────────────────────────────────────
VOXEL_SIZE                  = 2.0
RANSAC_DISTANCE_MULTIPLIER  = 1.5
ICP_MAX_CORRESPONDENCE      = [10.0, 6.0, 4.0]


# ─────────────────────────────────────────────────────────────
# MESH I/O
# ─────────────────────────────────────────────────────────────
def load_mesh(path: str | Path) -> o3d.geometry.TriangleMesh:
    """Load an STL (or any Open3D-supported mesh) and compute vertex normals."""
    mesh = o3d.io.read_triangle_mesh(str(path))
    if not mesh.has_vertices():
        raise ValueError(f"Could not load mesh or mesh is empty: {path}")
    mesh.compute_vertex_normals()
    return mesh


# ─────────────────────────────────────────────────────────────
# QUALITY METRIC
# ─────────────────────────────────────────────────────────────
def assess_alignment(
    source_mesh: o3d.geometry.TriangleMesh,
    target_mesh: o3d.geometry.TriangleMesh,
    transform: np.ndarray | None = None,
) -> dict:
    """
    Compute Hausdorff, mean, median and std distance between two meshes.
    Optionally apply a 4x4 transform to source before measuring.

    Returns
    -------
    dict with keys: hausdorff, mean, median, std  (all in mm)
    """
    src_pcd = source_mesh.sample_points_uniformly(50_000)
    tgt_pcd = target_mesh.sample_points_uniformly(50_000)

    if transform is not None:
        src_pcd.transform(transform)

    dists    = np.asarray(src_pcd.compute_point_cloud_distance(tgt_pcd))
    return {
        "hausdorff": float(dists.max()),
        "mean":      float(dists.mean()),
        "median":    float(np.median(dists)),
        "std":       float(dists.std()),
    }


# ─────────────────────────────────────────────────────────────
# PREPROCESSING
# ─────────────────────────────────────────────────────────────
def preprocess(
    mesh: o3d.geometry.TriangleMesh,
    voxel_size: float = VOXEL_SIZE,
) -> o3d.geometry.PointCloud:
    """
    Sample → voxel downsample → remove outliers → estimate normals.
    Returns a clean PointCloud ready for registration.
    """
    pcd = mesh.sample_points_uniformly(100_000)
    pcd = pcd.voxel_down_sample(voxel_size)
    pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    pcd.estimate_normals(
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 2, max_nn=30)
    )
    pcd.orient_normals_consistent_tangent_plane(30)
    return pcd


def preprocess_with_fpfh(
    mesh: o3d.geometry.TriangleMesh,
    voxel_size: float,
) -> tuple[o3d.geometry.PointCloud, o3d.pipelines.registration.Feature]:
    """Preprocess mesh and compute FPFH feature descriptors."""
    pcd  = preprocess(mesh, voxel_size)
    fpfh = o3d.pipelines.registration.compute_fpfh_feature(
        pcd,
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 5, max_nn=100),
    )
    return pcd, fpfh


# ─────────────────────────────────────────────────────────────
# SCALE NORMALISATION
# ─────────────────────────────────────────────────────────────
def build_scale_transform(
    source_mesh: o3d.geometry.TriangleMesh,
    target_mesh: o3d.geometry.TriangleMesh,
) -> tuple[np.ndarray, float]:
    """
    Build a uniform scale matrix that resizes source to match target's
    bounding-box diagonal.

    Returns
    -------
    T_scale : 4x4 ndarray
    scale_factor : float
    """
    src_pcd = preprocess(source_mesh)
    tgt_pcd = preprocess(target_mesh)

    src_diag     = np.linalg.norm(src_pcd.get_max_bound() - src_pcd.get_min_bound())
    tgt_diag     = np.linalg.norm(tgt_pcd.get_max_bound() - tgt_pcd.get_min_bound())
    scale_factor = tgt_diag / src_diag

    center   = np.array(source_mesh.get_center())
    T_scale  = np.eye(4)
    T_scale[0, 0] = scale_factor
    T_scale[1, 1] = scale_factor
    T_scale[2, 2] = scale_factor
    T_scale[:3, 3] = center - scale_factor * center

    return T_scale, scale_factor


# ─────────────────────────────────────────────────────────────
# PCA ALIGNMENT
# ─────────────────────────────────────────────────────────────
def _pca_transform(pcd: o3d.geometry.PointCloud) -> np.ndarray:
    """Return a 4x4 transform that rotates pcd into its principal-axis frame."""
    pts    = np.asarray(pcd.points)
    center = pts.mean(axis=0)
    cov    = np.cov((pts - center).T)
    _, vecs = np.linalg.eigh(cov)
    vecs   = vecs[:, ::-1]
    T      = np.eye(4)
    T[:3, :3] = vecs.T
    T[:3, 3]  = -vecs.T @ center
    return T


# ─────────────────────────────────────────────────────────────
# GLOBAL ALIGNMENT  (PCA + RANSAC)
# ─────────────────────────────────────────────────────────────
def global_alignment(
    template_mesh: o3d.geometry.TriangleMesh,
    target_mesh:   o3d.geometry.TriangleMesh,
    voxel_size:    float = VOXEL_SIZE,
    ransac_dist_mult: float = RANSAC_DISTANCE_MULTIPLIER,
) -> tuple[np.ndarray, float]:
    """
    Coarse global alignment using PCA initialisation + RANSAC feature matching.
    Tests 4 PCA flip orientations and returns the best transform.

    Returns
    -------
    best_transform : 4x4 ndarray
    best_fitness   : float   (0–1, higher is better)
    """
    coarse_vox = voxel_size * 3
    tmpl_pcd, tmpl_fpfh = preprocess_with_fpfh(template_mesh, coarse_vox)
    tgt_pcd,  tgt_fpfh  = preprocess_with_fpfh(target_mesh,   coarse_vox)

    T_tmpl = _pca_transform(tmpl_pcd)
    T_tgt  = _pca_transform(tgt_pcd)

    flips = [
        np.diag([ 1,  1,  1, 1.0]),
        np.diag([-1, -1,  1, 1.0]),
        np.diag([-1,  1, -1, 1.0]),
        np.diag([ 1, -1, -1, 1.0]),
    ]

    best_fitness   = -1.0
    best_transform = None
    dist_thresh    = coarse_vox * ransac_dist_mult

    for flip in flips:
        init = np.linalg.inv(T_tgt) @ flip @ T_tmpl
        tmp  = o3d.geometry.PointCloud(tmpl_pcd)
        tmp.transform(init)

        result = o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
            tmp, tgt_pcd,
            tmpl_fpfh, tgt_fpfh,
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


# ─────────────────────────────────────────────────────────────
# MULTISCALE ICP REFINEMENT
# ─────────────────────────────────────────────────────────────
def multiscale_icp(
    template_mesh:  o3d.geometry.TriangleMesh,
    target_mesh:    o3d.geometry.TriangleMesh,
    init_transform: np.ndarray,
    voxel_size:     float = VOXEL_SIZE,
    icp_distances:  list[float] = ICP_MAX_CORRESPONDENCE,
) -> tuple[np.ndarray, list[dict]]:
    """
    Three-stage multiscale ICP refinement (coarse → medium → fine).

    Returns
    -------
    final_transform : 4x4 ndarray
    stage_log       : list of dicts with fitness + rmse per stage
    """
    scales = [
        (voxel_size * 4, icp_distances[0],  50),
        (voxel_size * 2, icp_distances[1], 100),
        (voxel_size,     icp_distances[2], 300),
    ]

    current_transform = init_transform
    stage_log = []

    for vox, dist, iters in scales:
        src = preprocess(template_mesh, vox)
        tgt = preprocess(target_mesh,   vox)

        result = o3d.pipelines.registration.registration_icp(
            src, tgt,
            dist,
            current_transform,
            o3d.pipelines.registration.TransformationEstimationPointToPlane(),
            criteria=o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=iters),
        )

        current_transform = result.transformation
        stage_log.append({
            "voxel_size": vox,
            "max_dist":   dist,
            "fitness":    float(result.fitness),
            "rmse":       float(result.inlier_rmse),
        })

    return current_transform, stage_log


# ─────────────────────────────────────────────────────────────
# FULL ALIGNMENT PIPELINE  (single call for runner.py)
# ─────────────────────────────────────────────────────────────
def run_alignment(
    template_path: str | Path,
    unknown_path:  str | Path,
) -> dict:
    """
    End-to-end alignment of template skull onto an unknown skull.

    Steps:
        1. Load both meshes
        2. Scale template to match unknown
        3. Global alignment (PCA + RANSAC)
        4. Multiscale ICP refinement
        5. Compose final transform

    Returns
    -------
    dict with keys:
        T_final         : 4x4 ndarray  — composed transform (scale + rigid)
        template_mesh   : transformed TriangleMesh
        unknown_mesh    : TriangleMesh (unchanged)
        quality         : dict  — hausdorff / mean / median / std (mm)
        icp_log         : list of per-stage dicts
        ransac_fitness  : float
        scale_factor    : float
        warnings        : list of str
    """
    warnings = []

    # 1. Load
    template_mesh = load_mesh(template_path)
    unknown_mesh  = load_mesh(unknown_path)

    # 2. Scale
    T_scale, scale_factor = build_scale_transform(template_mesh, unknown_mesh)
    if scale_factor < 0.5 or scale_factor > 2.0:
        warnings.append(
            f"Unusual scale factor {scale_factor:.3f} — skulls may be very different sizes."
        )
    template_mesh.transform(T_scale)

    # 3. Global alignment
    T_rigid_init, ransac_fitness = global_alignment(template_mesh, unknown_mesh)
    if ransac_fitness < 0.3:
        warnings.append(
            f"Low RANSAC fitness ({ransac_fitness:.3f}) — global alignment may be unreliable."
        )

    # 4. ICP refinement
    T_rigid_final, icp_log = multiscale_icp(template_mesh, unknown_mesh, T_rigid_init)

    # 5. Compose
    T_final = T_rigid_final @ T_scale

    # 6. Quality check
    quality = assess_alignment(template_mesh, unknown_mesh, T_rigid_final)
    if quality["mean"] > 5.0:
        warnings.append(
            f"High mean distance after ICP ({quality['mean']:.2f} mm) — alignment quality is poor."
        )

    # Apply final rigid to template for downstream use
    template_mesh.transform(T_rigid_final)

    return {
        "T_final":        T_final,
        "template_mesh":  template_mesh,
        "unknown_mesh":   unknown_mesh,
        "quality":        quality,
        "icp_log":        icp_log,
        "ransac_fitness": ransac_fitness,
        "scale_factor":   scale_factor,
        "warnings":       warnings,
    }
