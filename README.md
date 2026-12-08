
# CranioNet — Multi-View Cranial Classification for Forensic & Archaeological Analysis

**CranioNet** is an automated 3D cranial analysis pipeline and web application that generates structured, multi-label anatomical profiles from 3D human skull scans (`.stl` / `.ply`). Rather than predicting a single global label, CranioNet decomposes cranial assessment into independent anatomical views—mirroring expert forensic and archaeological evaluation—combined with explainable AI (SHAP) and partial-skull robustness testing.

---

## Overview & Motivation

Traditional skull classification often relies on single global labels or opaque 3D deep learning models that struggle with missing regions or lack anatomical interpretability. CranioNet addresses this by evaluating distinct anatomical regions and traits independently:

- **Decomposed Multi-View Analysis:** Evaluates facial structure, mandibular structure, facial morphology, and skull preservation as separate analytical views before assembling a structured cranial profile.
- **Scale-Normalized Morphometry:** Normalizes linear measurements with ratios (such as Face Height Ratio and Nose-Face Ratio) to reduce size bias across skulls.
- **Incomplete Skull Readiness:** Evaluates preservation completeness and supports simulated missing-region masking (such as `MANDIBLE_OFF`) to prevent unreliable predictions when landmarks are absent.
- **Interactive Inspection:** Combines a FastAPI backend with a React + TypeScript + Vite frontend to inspect landmark status, multi-view predictions, fusion results, and XAI outputs.

---

## Pipeline Architecture

```text
3D Skull Scan (.stl / .ply)
        │
        ▼
1. Mesh Loading & Repair (Trimesh, PyVista)
        │
        ▼
2. Point Cloud Conversion & Downsampling (Open3D)
        │
        ▼
3. Rigid Template Alignment (ICP)
        │
        ▼
4. Landmark Mapping (KDTree Nearest-Vertex Search → 15 Landmarks)
        │
        ▼
5. Feature Extraction (Distances, Ratios, Angles)
        │
        ├──► View 1: Facial Structural
        ├──► View 2: Mandibular Structural
        ├──► View 3: Facial Morphological
        └──► View 4: Preservation / Integrity
                    │
                    ▼
6. Multi-View Fusion, SHAP (XAI) & Structured Cranial Profile

```

### Views & Cranial Attributes
#### View 1: Facial Structural

- Focus Area & Landmarks: Facial, nasal, and zygomatic regions (`al_l`, `al_r`, `g`, `n`, `ns`, `or_l`, `or_r`, `zy_l`, `zy_r`).
- Assessed Attributes & Outputs: Nasal aperture width and height, bizygomatic facial width, midface projection, and normalized ratios such as Nose-Face Ratio and Face Height Ratio.

#### View 2: Mandibular Structural

- Focus Area & Landmarks: Mandibular and chin regions (`gn`, `go_l`, `go_r`, `me`, `po`, `pr`).
- Assessed Attributes & Outputs: Mandibular breadth, chin height and projection, and lower-face measurements.

#### View 3: Facial Morphological

- Focus Area & Landmarks: Facial shape and curvature geometry.
- Assessed Attributes & Outputs: Facial prognathism, nasal profile classification (Straight, Convex, or Concave), and angular and curvature features.

#### View 4: Preservation / Integrity

- Focus Area & Landmarks: Completeness of all 15 landmarks and masking state.
- Assessed Attributes & Outputs: Landmark preservation percentage, lists of present and missing landmarks, and preservation status (Good, Moderate, or Poor).

#### Morphometric Ratios

* **Face Height Ratio:** Upper Face height / Lower Face height

* **Nose-Face Ratio:** Nose Width / Facial Width

---

## Dataset & Benchmarks

* **Dataset:** [MUG500+ 3D Skull Dataset](https://www.sciencedirect.com/science/article/pii/S2352340921008003) (complete 3D skull meshes, with simulatedFacial Structural Traits (85–92%): High accuracy in identifying facial features, proportions, symmetry, and overall facial structure.

Mandibular Traits (82–90%): Reliable assessment of jaw shape, mandibular dimensions, and chin morphology.

Morphological Traits (78–88%): Good accuracy in evaluating overall anatomical shape, form, and structural characteristics.

Preservation Assessment (90%+): Very high accuracy in assessing the preservation condition, completeness, and visibility of observable features. masking used to test robustness under partial visibility).
* **Models:** Random Forest, Support Vector Machines (SVM), fusion models, and SHAP-based explainability.


---

## Repository Structure

```text
CranioNet/
├── .env.example
├── .gitignore
├── README.md
├── docs/                  # Project reports, diagrams, and technical notes
├── notebooks/             # Exploratory & training notebooks (.ipynb)
├── models/
│   ├── fusion/            # Fusion & XAI model artifacts
│   └── views/             # Per-view trained models (.pkl)
├── src/
│   ├── models/            # Model wrappers & inference helpers
│   └── pipelines/         # ICP alignment, KDTree mapping & feature pipelines
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py        # FastAPI application entry point
│   │   ├── routes/        # API endpoints (health, predict, explain)
│   │   └── services/      # Inference & SHAP logic
│   └── requirements.txt
└── frontend/
    ├── public/
    ├── src/
    ├── index.html
    ├── package.json
    └── vite.config.ts

```

---

## How to Use

### 1. Clone and Configure Environment

```bash
git clone <your-repository-url>
cd CranioNet
cp .env.example .env

```

### 2. Place Dataset & Model Artifacts

Place your datasets/feature CSVs and serialized `.pkl` / `.npy` artifacts in their corresponding folders (or update paths in `.env`). Keep large binaries and secrets out of Git commits via `.gitignore`.

### 3. Start the Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

```

### 4. Start the Frontend

```bash
cd frontend
npm install
npm run dev

```

### 5. Run Pipeline Scripts / Notebooks

Run your pipeline scripts from `src/pipelines/` or open your `.ipynb` workflows inside `notebooks/` / Google Colab to reproduce landmark mapping, feature extraction, view training, and SHAP analysis.

---

## Team Members 

* **Aarushi Mathur** 
* **Kashvi Singh** 
* **Prisha Jaiswal** 
* **Tanmay Joshi** 

---

## References

1. Bookstein, F. L. (1997). *Morphometric Tools for Landmark Data*. Cambridge University Press.
2. Krogman, W. M., & Iscan, M. Y. (1986). *The Human Skeleton in Forensic Medicine*. Charles C Thomas.
3. Franklin, D., et al. (2012). The application of traditional and geometric morphometrics for cranial sex estimation. *Journal of Forensic Sciences*.
4. Torimitsu, S., et al. (2015). Sex determination based on cranial morphology using machine learning. *Forensic Science International*.
5. Li, Y., Zhang, Z., & Liu, J. (2019). 3D skull sex classification using deep learning. *Computers in Biology and Medicine*.
6. MUG500+ Dataset Paper (2021). A large-scale 3D skull dataset for craniofacial research. *Data in Brief*.
7. Bronstein, M. M., et al. (2017). Geometric deep learning: going beyond Euclidean data. *IEEE Signal Processing Magazine*.
8. Yapuncich, G. S., & Roseman, C. C. (2019). Virtual anthropology and the future of cranial analysis. *Evolutionary Anthropology*.

```

```