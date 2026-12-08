"""
Skull Alignment Pipeline - DIAGNOSTIC VERSION
==============================================
This version includes:
  - Better visualization at each step
  - Quality metrics and warnings
  - Alignment assessment
  - Helps debug why registration is failing
"""

import json
from pathlib import Path
import numpy as np
import open3d as o3d


# ─────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────
DATASET_PATH   = Path(r"D:\02_Projects\PBL-2\A0001-A0020")
TEMPLATE_PATH  = list(DATASET_PATH.rglob("A0001_clear.stl"))[0]
UNKNOWN_PATH   = list(DATASET_PATH.rglob("A0004_clear.stl"))[0]
LANDMARK_JSON  = r"D:\02_Projects\PBL-2\A0001_Template_Landmark.mrk.json"
TRANSFORM_OUT  = "final_transform.npy"

# TUNABLE PARAMETERS - adjust these if alignment is poor
VOXEL_SIZE     = 2.0   # Try 1.0, 2.0, 3.0, 4.0
RANSAC_DISTANCE_MULTIPLIER = 1.5  # Try 1.0 to 2.5
ICP_MAX_CORRESPONDENCE = [10.0, 6.0, 4.0]  # Distances for multiscale ICP


# ─────────────────────────────────────────────────────────────
# HELPER: COMPUTE ALIGNMENT QUALITY
# ─────────────────────────────────────────────────────────────
def assess_alignment(source_mesh, target_mesh, transform=None):
    """Compute Hausdorff distance and other quality metrics."""
    src_pcd = source_mesh.sample_points_uniformly(50000)
    tgt_pcd = target_mesh.sample_points_uniformly(50000)
    
    if transform is not None:
        src_pcd.transform(transform)
    
    # Compute distances
    dists = src_pcd.compute_point_cloud_distance(tgt_pcd)
    dists_np = np.asarray(dists)
    
    hausdorff = dists_np.max()
    mean_dist = dists_np.mean()
    median_dist = np.median(dists_np)
    
    return {
        'hausdorff': hausdorff,
        'mean': mean_dist,
        'median': median_dist,
        'std': dists_np.std()
    }


# ─────────────────────────────────────────────────────────────
# STEP 0 — LOAD & INSPECT MESHES
# ─────────────────────────────────────────────────────────────
def load_mesh(path: Path) -> o3d.geometry.TriangleMesh:
    mesh = o3d.io.read_triangle_mesh(str(path))
    mesh.compute_vertex_normals()
    return mesh


print("=" * 70)
print("DIAGNOSTIC SKULL ALIGNMENT")
print("=" * 70)

template_mesh = load_mesh(TEMPLATE_PATH)
unknown_mesh  = load_mesh(UNKNOWN_PATH)

print(f"\n📁 Template : {TEMPLATE_PATH.name}")
print(f"   Vertices : {len(template_mesh.vertices)}")
print(f"   Triangles: {len(template_mesh.triangles)}")
print(f"   Bounds   : {np.asarray(template_mesh.get_max_bound()) - np.asarray(template_mesh.get_min_bound())}")

print(f"\n📁 Unknown  : {UNKNOWN_PATH.name}")
print(f"   Vertices : {len(unknown_mesh.vertices)}")
print(f"   Triangles: {len(unknown_mesh.triangles)}")
print(f"   Bounds   : {np.asarray(unknown_mesh.get_max_bound()) - np.asarray(unknown_mesh.get_min_bound())}")

# Show initial alignment
initial_quality = assess_alignment(template_mesh, unknown_mesh)
print(f"\n📊 INITIAL MISALIGNMENT:")
print(f"   Mean distance   : {initial_quality['mean']:.2f} mm")
print(f"   Median distance : {initial_quality['median']:.2f} mm")
print(f"   Hausdorff dist  : {initial_quality['hausdorff']:.2f} mm")

print("\n👁️  VISUALIZING INITIAL STATE (Close window to continue)")
tmpl_init = o3d.geometry.TriangleMesh(template_mesh)
unk_init = o3d.geometry.TriangleMesh(unknown_mesh)
tmpl_init.paint_uniform_color([1, 0, 0])  # Red
unk_init.paint_uniform_color([0, 1, 0])   # Green
o3d.visualization.draw_geometries(
    [tmpl_init, unk_init],
    window_name="INITIAL STATE - Template (RED) vs Target (GREEN)",
)


# ─────────────────────────────────────────────────────────────
# STEP 1 — PREPROCESSING
# ─────────────────────────────────────────────────────────────
def preprocess(mesh: o3d.geometry.TriangleMesh,
               voxel_size: float = VOXEL_SIZE) -> o3d.geometry.PointCloud:
    pcd = mesh.sample_points_uniformly(100_000)
    pcd = pcd.voxel_down_sample(voxel_size)
    pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    pcd.estimate_normals(
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 2, max_nn=30)
    )
    pcd.orient_normals_consistent_tangent_plane(30)
    return pcd


def preprocess_with_fpfh(mesh: o3d.geometry.TriangleMesh, voxel_size: float):
    pcd  = preprocess(mesh, voxel_size)
    fpfh = o3d.pipelines.registration.compute_fpfh_feature(
        pcd,
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size * 5, max_nn=100),
    )
    return pcd, fpfh


# ─────────────────────────────────────────────────────────────
# STEP 2 — BUILD SCALE TRANSFORMATION
# ─────────────────────────────────────────────────────────────
def build_scale_transform(source_mesh: o3d.geometry.TriangleMesh,
                          target_mesh: o3d.geometry.TriangleMesh) -> np.ndarray:
    src_pcd = preprocess(source_mesh)
    tgt_pcd = preprocess(target_mesh)
    
    src_diag = np.linalg.norm(src_pcd.get_max_bound() - src_pcd.get_min_bound())
    tgt_diag = np.linalg.norm(tgt_pcd.get_max_bound() - tgt_pcd.get_min_bound())
    scale_factor = tgt_diag / src_diag
    
    center = np.array(source_mesh.get_center())
    
    T_scale = np.eye(4)
    T_scale[0, 0] = scale_factor
    T_scale[1, 1] = scale_factor
    T_scale[2, 2] = scale_factor
    T_scale[:3, 3] = center - scale_factor * center
    
    return T_scale, scale_factor


print("\n" + "=" * 70)
print("STEP 1 — Scale Normalization")
print("=" * 70)

T_scale, scale_factor = build_scale_transform(template_mesh, unknown_mesh)
print(f"   Scale factor: {scale_factor:.4f}")

if scale_factor < 0.5 or scale_factor > 2.0:
    print(f"   ⚠️  WARNING: Unusual scale factor! Skulls may be very different sizes.")

template_mesh.transform(T_scale)

scaled_quality = assess_alignment(template_mesh, unknown_mesh)
print(f"\n📊 AFTER SCALING:")
print(f"   Mean distance   : {scaled_quality['mean']:.2f} mm")
print(f"   Median distance : {scaled_quality['median']:.2f} mm")

print("\n👁️  VISUALIZING AFTER SCALING (Close window to continue)")
tmpl_scaled = o3d.geometry.TriangleMesh(template_mesh)
unk_scaled = o3d.geometry.TriangleMesh(unknown_mesh)
tmpl_scaled.paint_uniform_color([1, 0, 0])
unk_scaled.paint_uniform_color([0, 1, 0])
o3d.visualization.draw_geometries(
    [tmpl_scaled, unk_scaled],
    window_name="AFTER SCALING - Template (RED) vs Target (GREEN)",
)


# ─────────────────────────────────────────────────────────────
# STEP 3 — GLOBAL ALIGNMENT
# ─────────────────────────────────────────────────────────────
def pca_transform(pcd: o3d.geometry.PointCloud) -> np.ndarray:
    pts    = np.asarray(pcd.points)
    center = pts.mean(axis=0)
    cov    = np.cov((pts - center).T)
    _, vecs = np.linalg.eigh(cov)
    vecs   = vecs[:, ::-1]
    T      = np.eye(4)
    T[:3, :3] = vecs.T
    T[:3, 3]  = -vecs.T @ center
    return T


def global_alignment(template_mesh: o3d.geometry.TriangleMesh,
                     target_mesh:   o3d.geometry.TriangleMesh) -> np.ndarray:
    coarse_vox = VOXEL_SIZE * 3

    tmpl_pcd, tmpl_fpfh = preprocess_with_fpfh(template_mesh, coarse_vox)
    tgt_pcd,  tgt_fpfh  = preprocess_with_fpfh(target_mesh,   coarse_vox)

    print(f"\n   Coarse voxel size: {coarse_vox:.2f} mm")
    print(f"   Template PCD: {len(tmpl_pcd.points)} points")
    print(f"   Target PCD  : {len(tgt_pcd.points)} points")

    T_tmpl = pca_transform(tmpl_pcd)
    T_tgt  = pca_transform(tgt_pcd)

    flips = [
        np.diag([ 1,  1,  1, 1.0]),
        np.diag([-1, -1,  1, 1.0]),
        np.diag([-1,  1, -1, 1.0]),
        np.diag([ 1, -1, -1, 1.0]),
    ]

    best_fitness   = -1.0
    best_transform = None
    dist_thresh    = coarse_vox * RANSAC_DISTANCE_MULTIPLIER

    print(f"   RANSAC distance threshold: {dist_thresh:.2f} mm")
    print(f"\n   Testing {len(flips)} PCA flip orientations:")

    for i, flip in enumerate(flips):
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

        print(f"      Flip {i}: fitness={result.fitness:.4f}  inlier_rmse={result.inlier_rmse:.2f}")

        if result.fitness > best_fitness:
            best_fitness   = result.fitness
            best_transform = result.transformation @ init

    print(f"\n   ✓ Best RANSAC fitness: {best_fitness:.4f}")
    
    if best_fitness < 0.3:
        print(f"   ⚠️  WARNING: Low RANSAC fitness! Global alignment may have failed.")
        print(f"   Try increasing VOXEL_SIZE or RANSAC_DISTANCE_MULTIPLIER")
    
    return best_transform


print("\n" + "=" * 70)
print("STEP 2 — Global Alignment (PCA + RANSAC)")
print("=" * 70)

T_rigid_init = global_alignment(template_mesh, unknown_mesh)

global_quality = assess_alignment(template_mesh, unknown_mesh, T_rigid_init)
print(f"\n📊 AFTER GLOBAL ALIGNMENT:")
print(f"   Mean distance   : {global_quality['mean']:.2f} mm")
print(f"   Median distance : {global_quality['median']:.2f} mm")

print("\n👁️  VISUALIZING AFTER GLOBAL ALIGNMENT (Close window to continue)")
tmpl_global = o3d.geometry.TriangleMesh(template_mesh)
tmpl_global.transform(T_rigid_init)
unk_global = o3d.geometry.TriangleMesh(unknown_mesh)
tmpl_global.paint_uniform_color([1, 0, 0])
unk_global.paint_uniform_color([0, 1, 0])
o3d.visualization.draw_geometries(
    [tmpl_global, unk_global],
    window_name="AFTER GLOBAL ALIGNMENT - Template (RED) vs Target (GREEN)",
)


# ─────────────────────────────────────────────────────────────
# STEP 4 — MULTISCALE ICP REFINEMENT
# ─────────────────────────────────────────────────────────────
def multiscale_icp(template_mesh: o3d.geometry.TriangleMesh,
                   target_mesh:   o3d.geometry.TriangleMesh,
                   init_transform: np.ndarray) -> np.ndarray:
    scales = [
        (VOXEL_SIZE * 4, ICP_MAX_CORRESPONDENCE[0],  50),
        (VOXEL_SIZE * 2, ICP_MAX_CORRESPONDENCE[1], 100),
        (VOXEL_SIZE,     ICP_MAX_CORRESPONDENCE[2], 300),
    ]

    current_transform = init_transform

    for i, (vox, dist, iters) in enumerate(scales):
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
        print(f"   ICP stage {i+1}: vox={vox:.1f} dist={dist:.1f} → fitness={result.fitness:.4f} RMSE={result.inlier_rmse:.2f}")
        
        if result.fitness < 0.5:
            print(f"      ⚠️  Low fitness at this stage")

    return current_transform


print("\n" + "=" * 70)
print("STEP 3 — Multiscale ICP Refinement")
print("=" * 70)

T_rigid_final = multiscale_icp(template_mesh, unknown_mesh, T_rigid_init)

final_quality = assess_alignment(template_mesh, unknown_mesh, T_rigid_final)
print(f"\n📊 FINAL ALIGNMENT QUALITY:")
print(f"   Mean distance   : {final_quality['mean']:.2f} mm")
print(f"   Median distance : {final_quality['median']:.2f} mm")
print(f"   Hausdorff dist  : {final_quality['hausdorff']:.2f} mm")

if final_quality['mean'] > 5.0:
    print(f"\n   ⚠️  WARNING: High mean distance! Alignment quality is poor.")
    print(f"   Possible causes:")
    print(f"     - Skulls are anatomically very different")
    print(f"     - VOXEL_SIZE is too large (try smaller)")
    print(f"     - ICP got stuck in local minimum")
    print(f"     - Need better initial alignment")




# ─────────────────────────────────────────────────────────────
# STEP 5 — COMPOSE & SAVE
# ─────────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("STEP 4 — Compose Final Transform & Save")
print("=" * 70)

T_final = T_rigid_final @ T_scale
np.save(TRANSFORM_OUT, T_final)
print(f"   ✓ Saved: {TRANSFORM_OUT}")

template_mesh.transform(T_rigid_final)

print("\n👁️  VISUALIZING FINAL ALIGNMENT (Close window to continue)")
template_mesh.paint_uniform_color([1, 0, 0])
unknown_mesh.paint_uniform_color([0, 1, 0])
o3d.visualization.draw_geometries(
    [template_mesh, unknown_mesh],
    window_name="FINAL ALIGNMENT - Template (RED) vs Target (GREEN) - Should overlap!",
)


# ─────────────────────────────────────────────────────────────
# STEP 6 — TRANSFORM LANDMARKS
# ─────────────────────────────────────────────────────────────
def load_landmarks(json_path: str) -> dict[str, np.ndarray]:
    with open(json_path, "r") as f:
        data = json.load(f)
    landmarks = {}
    for pt in data["markups"][0]["controlPoints"]:
        if pt["positionStatus"] == "defined":
            landmarks[pt["label"]] = np.array(pt["position"])
    return landmarks


def transform_landmarks(landmarks: dict[str, np.ndarray],
                        T:         np.ndarray) -> dict[str, np.ndarray]:
    return {
        name: (T @ np.append(point, 1.0))[:3]
        for name, point in landmarks.items()
    }


print("\n" + "=" * 70)
print("STEP 5 — Transform Landmarks")
print("=" * 70)

template_landmarks = load_landmarks(LANDMARK_JSON)
print(f"   Loaded {len(template_landmarks)} landmarks")

mapped_landmarks = transform_landmarks(template_landmarks, T_final)


# ─────────────────────────────────────────────────────────────
# STEP 7 — PROJECT TO SURFACE
# ─────────────────────────────────────────────────────────────
def project_to_surface(landmarks:   dict[str, np.ndarray],
                       target_mesh: o3d.geometry.TriangleMesh) -> dict[str, np.ndarray]:
    scene   = o3d.t.geometry.RaycastingScene()
    t_mesh  = o3d.t.geometry.TriangleMesh.from_legacy(target_mesh)
    scene.add_triangles(t_mesh)

    fallback_pcd  = target_mesh.sample_points_uniformly(500_000)
    fallback_tree = o3d.geometry.KDTreeFlann(fallback_pcd)
    fallback_pts  = np.asarray(fallback_pcd.points)

    projected = {}

    for name, point in landmarks.items():
        query = o3d.core.Tensor([point], dtype=o3d.core.Dtype.Float32)
        result = scene.compute_closest_points(query)
        closest = result["points"].numpy()[0]

        if not np.isfinite(closest).all():
            print(f"      ⚠️  Raycasting failed for '{name}', using KD-tree")
            _, idx, _ = fallback_tree.search_knn_vector_3d(point, 1)
            closest = fallback_pts[idx[0]]

        projected[name] = closest

    return projected


print("\n" + "=" * 70)
print("STEP 6 — Project Landmarks onto Surface")
print("=" * 70)

projected_landmarks = project_to_surface(mapped_landmarks, unknown_mesh)

print(f"\n   Projected {len(projected_landmarks)} landmarks:")
for name, pt in projected_landmarks.items():
    print(f"      {name:6s}: ({pt[0]:7.2f}, {pt[1]:7.2f}, {pt[2]:7.2f})")


# ─────────────────────────────────────────────────────────────
# STEP 8 — VISUALIZE
# ─────────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("STEP 7 — Final Visualization")
print("=" * 70)

spheres = []
for name, point in projected_landmarks.items():
    sphere = o3d.geometry.TriangleMesh.create_sphere(radius=2.5)
    sphere.translate(point)
    sphere.paint_uniform_color([0, 0, 1])  # Blue
    spheres.append(sphere)

vis_mesh = o3d.geometry.TriangleMesh(unknown_mesh)
vis_mesh.paint_uniform_color([0.9, 0.9, 0.9])

print("\n👁️  FINAL RESULT - Landmarks should be at correct anatomical positions!")
o3d.visualization.draw_geometries(
    [vis_mesh] + spheres,
    window_name="FINAL - Projected Landmarks (BLUE) on Target Skull (GRAY)",
)

print("\n" + "=" * 70)
print("✓ DIAGNOSTIC COMPLETE")
print("=" * 70)
print(f"\nQuality Summary:")
print(f"  Initial mean distance  : {initial_quality['mean']:.2f} mm")
print(f"  Final mean distance    : {final_quality['mean']:.2f} mm")
print(f"  Improvement            : {initial_quality['mean'] - final_quality['mean']:.2f} mm")
print(f"\nIf landmarks are still wrong, the alignment itself failed.")
print(f"Try adjusting: VOXEL_SIZE, RANSAC_DISTANCE_MULTIPLIER, ICP_MAX_CORRESPONDENCE")