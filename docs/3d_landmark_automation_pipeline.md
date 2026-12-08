# 2. 3D Landmark Automation & Feature Extraction Pipeline

The landmark automation pipeline transforms raw, unaligned 3D cranial surface meshes into standardized landmark coordinates and scale-normalized morphometric feature vectors.

---

## 2.1 End-to-End Pipeline Flow

```text
Raw 3D Skull Mesh (.stl / .ply)
        │
        ▼
[Step 1] Mesh Loading & Topological Repair (Trimesh + PyVista)
        │
        ▼
[Step 2] Point Cloud Conversion & Voxel Downsampling (Open3D)
        │
        ▼
[Step 3] Rigid Template Alignment via ICP (Open3D)
        │
        ▼
[Step 4] Transformation Application & KDTree Vertex Snapping
        │
        ▼
[Step 5] Landmark Coordinate Export (landmarks.csv)
        │
        ▼
[Step 6] Euclidean Distances, Angular Geometry & Ratio Normalization
        │
        ▼
[Step 7] Morphometric Feature Table Export (skull_dataset_final.csv)
```

---

## 2.2 Step-by-Step Technical Breakdown

### Step 1: Mesh Loading & Repair (`Trimesh` + `PyVista`)
- **What happens:** Raw `.stl` or `.ply` skull files are loaded into memory and checked for mesh defects such as duplicate vertices, degenerate faces, disconnected noise fragments, or inverted surface normals.
- **Why it is needed:** Real-world 3D scans frequently contain scanning artifacts around delicate structures (such as the nasal cavity, orbital floors, or dentition) that can skew point sampling and nearest-neighbor searches if left unrepaired.

### Step 2: Point Cloud Conversion & Downsampling (`Open3D`)
- **What happens:** The repaired polygonal surface mesh is converted into an unstructured 3D point cloud (`Open3D`), representing the skull exterior as discrete $(x, y, z)$ coordinates rather than connected triangular faces. The point cloud is then uniformly downsampled.
- **Why it is needed:**
  - Operating directly on dense triangulated meshes is computationally expensive and sensitive to irregular mesh tessellation.
  - Downsampling equalizes point density across the cranial surface, preventing high-vertex-density areas (like teeth) from biasing registration while dramatically accelerating alignment speed.

### Step 3: Rigid Template Alignment via Iterative Closest Point (`ICP`)
- **What happens:** A canonical reference skull template (with pre-annotated ground-truth landmarks) is registered to the target skull point cloud using **Iterative Closest Point (ICP)** in `Open3D`. ICP iteratively computes the optimal rigid transformation matrix $\mathbf{T} = [\mathbf{R} \mid \mathbf{t}]$ (3D rotation $\mathbf{R}$ and translation $\mathbf{t}$) that minimizes point-to-point Euclidean distances between the template and target point clouds.
- **Why it is needed:**
  - Removes arbitrary scanner orientation and positional offsets across specimens.
  - Because ICP is strictly rigid (rotation + translation only), it aligns spatial pose **without warping or distorting the target skull's true anatomical proportions**.

### Step 4: Landmark Transformation & `KDTree` Nearest-Vertex Snapping
- **What happens:**
  1. The rigid transformation matrix $\mathbf{T}$ learned during ICP is applied directly to the 15 canonical template landmark coordinates.
  2. Because individual skulls vary in biological shape, the transformed template landmarks sit very close to—but not necessarily *on*—the target skull's surface.
  3. A **3D KDTree** spatial index is constructed over the target skull's mesh vertices, and a nearest-neighbor query maps each transformed landmark to its closest physical vertex on the target skull surface.
- **Why it is needed:** Ensures every mapped landmark lies strictly on the target skull's anatomical surface while preserving topological correspondence across all 15 points.

### Step 5: Coordinate Persistence
- **What happens:** The snapped $(x, y, z)$ coordinates for all 15 landmarks (`al_l`, `al_r`, `g`, `n`, `ns`, `or_l`, `or_r`, `zy_l`, `zy_r`, `gn`, `go_l`, `go_r`, `me`, `po`, `pr`) are exported per specimen into structured CSV records (`landmarks.csv`).

### Step 6: Morphometric Feature Extraction & Normalization
- **What happens:** From the 15 3D landmark coordinates, quantitative osteometric descriptors are computed:
  1. **Linear Euclidean Distances:** For any two landmarks $\mathbf{p}_a = (x_a, y_a, z_a)$ and $\mathbf{p}_b = (x_b, y_b, z_b)$:
     $$d(\mathbf{p}_a, \mathbf{p}_b) = \sqrt{(x_a - x_b)^2 + (y_a - y_b)^2 + (z_a - z_b)^2}$$
     Key linear measurements include:
     - **Nasal Width:** $d(\text{al\_l}, \text{al\_r})$
     - **Facial (Bizygomatic) Width:** $d(\text{zy\_l}, \text{zy\_r})$
     - **Upper Face Height:** $d(\text{n}, \text{ns})$ (or $d(\text{n}, \text{pr})$)
     - **Lower Face Height:** $d(\text{ns}, \text{gn})$ (or $d(\text{pr}, \text{gn})$)
     - **Mandibular (Bigonial) Width:** $d(\text{go\_l}, \text{go\_r})$
     - **Chin Height:** $d(\text{pr}, \text{me})$ / $d(\text{gn}, \text{me})$
  2. **Scale-Normalized Ratios:** Dimensionless indices divide regional dimensions by reference facial dimensions so large and small skulls are compared fairly:
     $$\text{Face Height Ratio} = \frac{\text{Upper Face Height}}{\text{Lower Face Height}}$$
     $$\text{Nose-Face Ratio} = \frac{\text{Nose Width}}{\text{Facial Width}}$$
  3. **Angular & Curvature Descriptors:** Relative 3D angles between midline landmarks (`g`, `n`, `ns`, `pr`, `po`, `gn`) capture anterior projection (facial prognathism) and nasal profile contour independently of linear size.

### Step 7: Final Classification Dataset Construction
- **What happens:** All extracted continuous features and quantile/anthropometric trait labels are compiled into `skull_dataset_final.csv`, forming the input matrix for the multi-view classification and fusion pipeline.