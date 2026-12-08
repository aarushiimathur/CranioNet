# 3. Multi-View Classification, Fusion 

Instead of training a single flat classifier on all landmarks simultaneously, CranioNet decomposes cranial profiling into **four specialized analytical views**, followed by a **multi-view fusion & explainable AI (SHAP) layer**.

## 3.1 Conceptual Architecture

```
Scale-Normalized Morphometric Features (skull_dataset_final.csv)
        │
        ├──► [View 1: Facial Structural Model]      ──► Nasal Width, Facial Width, Midface Projection
        ├──► [View 2: Mandibular Structural Model]  ──► Jaw Breadth, Chin Projection
        ├──► [View 3: Facial Morphological Model]   ──► Facial Prognathism, Nasal Profile Shape
        └──► [View 4: Preservation / Integrity]     ──► Landmark Completeness % & Integrity Status
                        │
                        ▼
        [Multi-View Fusion & Gating Engine]
          • Checks View 4 completeness mask (e.g., MANDIBLE_OFF)
          • Suppresses unreliable view outputs if region is missing
          • Combines valid view probabilities/predictions
                        │
                        ▼
        [Explainability Layer (SHAP)]
          • Per-view feature attributions
          • Fusion-level global & local explanations
                        │
                        ▼
        Structured Multi-Label Cranial Profile (JSON / UI Report)

```

## 3.2 Detailed Breakdown of Each Analytical View

### View 1: Facial Structural View

* **Anatomical Scope:** Upper and midfacial skeletal framework (`g`, `n`, `ns`, `al_l`, `al_r`, `or_l`, `or_r`, `zy_l`, `zy_r`).

* **Objective:** Quantify proportional skeletal dimensions of the midface independently of the lower jaw.

* **Input Features:** Nasal aperture width and height, bizygomatic facial width, midface projection distances, `Nose-Face Ratio`, and `Face Height Ratio`.

* **Predicted Attributes (Multi-Class):**

  * **Nasal Width:** `Narrow` / `Medium` / `Broad`

  * **Facial Width:** `Narrow` / `Medium` / `Wide`

  * **Midface Projection:** Categorical projection class

* **Target Accuracy Benchmark:** `85–92%`

### View 2: Mandibular Structural View

* **Anatomical Scope:** Lower jaw and chin complex (`gn`, `go_l`, `go_r`, `me`, `po`, `pr`).

* **Objective:** Characterize mandibular breadth and anterior chin prominence without entanglement from upper-facial proportions.

* **Input Features:** Bigonial width ($d(\text{go\_l}, \text{go\_r})$), chin height, mandibular length/projection ratios.

* **Predicted Attributes (Multi-Class):**

  * **Jaw (Mandibular) Breadth:** `Narrow` / `Medium` / `Broad`

  * **Chin Projection:** `Retruded` / `Moderate` / `Prominent`

* **Target Accuracy Benchmark:** `82–90%`

### View 3: Facial Morphological View

* **Anatomical Scope:** Midline and facial profile landmarks (`g`, `n`, `ns`, `pr`, `po`, `gn`, `or_l`, `or_r`).

* **Objective:** Capture qualitative shape, curvature, and angular protrusion rather than linear size.

* **Input Features:** Subnasal and alveolar projection angles, nasofrontal/nasal bridge curvature metrics, and relative sagittal profile angles.

* **Predicted Attributes (Multi-Class):**

  * **Facial Prognathism:** `Flat` (orthognathic) / `Moderate` (mesognathic) / `Projected` (prognathic)

  * **Nasal Profile Shape:** `Straight` / `Convex` / `Concave`

* **Serialized Models:** `view3_nasal.pkl`, `view3_prognathism.pkl`

* **Target Accuracy Benchmark:** `78–88%`

### View 4: Preservation & Integrity Assessment View

* **Anatomical Scope:** All 15 canonical cranial landmarks.

* **Objective:** Evaluate specimen completeness and detect missing anatomical regions prior to trusting downstream trait predictions.

* **Input Features:** Binary landmark visibility/presence mask, regional completeness ratios (facial vs. mandibular availability), and structural integrity indicators.

* **Predicted Attributes:**

  * **Preservation Level:** `Good` / `Moderate` / `Poor`

  * **Diagnostic Metadata:** Exact percentage of intact landmarks (e.g., `9/15 = 60%`) and explicit list of missing landmarks.

* **Serialized Model:** `view4_rf_final.pkl` (Random Forest classifier)

* **Target Accuracy Benchmark:** `90%+`

## 3.3 Multi-View Fusion Pipeline

The **Fusion Pipeline** aggregates outputs across Views 1–4 into a coherent, reliable cranial report rather than treating predictions in isolation:

1. **Completeness-Aware Gating (Partial-Skull Handling):**

   * View 4 inspects the active landmark mask first.

   * During simulated archaeological degradation (such as `MANDIBLE_OFF`, where `gn`, `go_l`, `go_r`, `me`, `po`, `pr` are masked out), the fusion layer detects that mandibular landmarks are unavailable and **suppresses View 2 outputs** rather than outputting a corrupted prediction.

   * Intact views (such as View 1) continue operating normally on the remaining 9 facial landmarks.

2. **Cross-View Aggregation & Meta-Classification:**

   * For intact regions, view-level feature representations and predicted class probabilities are combined in the fusion module (`models/fusion/`) to resolve cross-regional dependencies (for example, distinguishing true alveolar prognathism from mandibular retrusion).

3. **Structured Profile Synthesis:**

   * Outputs are formatted into a human-readable, multi-label cranial profile mirroring forensic osteological reporting standards.

### Simulated Robustness Evaluation

* Because the MUG500+ training set consists of complete skulls, CranioNet evaluates archaeological readiness by systematically masking anatomical subsets (e.g., `view1_robustness_f1.csv`, `view4_robustness_f1_kashvi.csv`) and tracking F1-score stability across progressive landmark loss.