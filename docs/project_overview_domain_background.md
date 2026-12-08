# 1. Project Overview, Problem Statement & Domain Background

## 1.1 Problem Statement
Traditional computational approaches to human cranial classification typically frame skull analysis as a single-label, monolithic classification problem (e.g., predicting a single binary or categorical demographic label from an entire 3D scan). While end-to-end 3D deep learning models (such as voxel or multi-view CNNs) achieve high accuracy on complete specimens, they suffer from three critical limitations in real-world forensic and archaeological workflows:

1. **Lack of Anatomical Interpretability:** Black-box global classifiers rarely explain *which* anatomical structures or morphometric relationships drove a decision, making them difficult to defend in forensic testimony or scholarly osteological reporting.
2. **Fragility to Incomplete Specimens:** Archaeological and forensic skulls are frequently fragmented, weathered, or missing major components (such as the mandible or facial bones). Models trained on holistic global representations often fail unpredictably or force hallucinated predictions when key regions are absent.
3. **Misalignment with Expert Reasoning:** Forensic anthropologists and bioarchaeologists do not assign a single global label in isolation; instead, they systematically evaluate independent anatomical regions (nasal aperture, zygomatic arch, mandible, facial profile, and taphonomic preservation) to build a structured osteobiographical profile.

**CranioNet** solves this by replacing monolithic classification with an automated, modular **multi-view morphometric and explainable AI (XAI) pipeline** that maps 3D anatomical landmarks, extracts scale-normalized geometric features, evaluates distinct cranial views independently, and fuses them into a transparent, structured cranial profile.

---

## 1.2 Target Users & Why This Matters

### Target Users
- **Forensic Anthropologists & Medico-Legal Investigators:** Professionals analyzing unidentified skeletal remains who require reproducible, quantitative, and courtroom-defensible morphological descriptions.
- **Bioarchaeologists & Physical Anthropologists:** Researchers cataloging excavated cranial collections where specimens vary widely in completeness and preservation state.
- **Virtual Anthropology & Craniofacial Researchers:** Academic teams studying population-level morphometric variation, geometric morphometrics, and explainable 3D medical/anatomical AI.

### Why It Is Important
- **Standardization & Reproducibility:** Manual caliper or digital landmark placement is time-consuming and prone to inter-observer error. Automating template registration and landmark mapping ensures consistent geometric measurements across large datasets.
- **Graceful Degradation on Partial Skulls:** By decoupling cranial analysis into independent anatomical views and explicitly tracking landmark completeness, the system can suppress unreliable outputs (e.g., disabling mandibular analysis when the jaw is absent) while preserving valid observations from intact regions.
- **Transparent Decision Support:** Integrating SHAP (SHapley Additive exPlanations) alongside classical and fusion ML models bridges the gap between high-throughput automation and human expert verification.

---

## 1.3 Cranial Anatomy & 15-Landmark Reference Framework

CranioNet relies on a standardized set of **15 osteometric landmarks** distributed across the neurocranium/viscerocranium (upper/midface) and the mandible (lower jaw). These landmarks capture key structural widths, heights, projections, and profile angles.

### Upper & Midfacial Landmarks (9 Points — View 1 & View 3)
| Code | Landmark Name | Anatomical Location & Significance |
| :--- | :--- | :--- |
| **`g`** | **Glabella** | Most prominent midline point on the frontal bone between the superciliary arches; upper facial reference. |
| **`n`** | **Nasion** | Midline intersection of the frontal and two nasal bones (frontonasal suture); anchors upper facial height and nasal root. |
| **`ns`** | **Nasospinale** | Lowest midline point on the inferior margin of the piriform (nasal) aperture; defines nasal height. |
| **`al_l` / `al_r`** | **Alare (Left & Right)** | Most lateral points on the margins of the piriform aperture; defines maximum nasal breadth. |
| **`or_l` / `or_r`** | **Orbitale (Left & Right)** | Lowest points on the inferior margins of the left and right orbits; defines midfacial horizontal plane. |
| **`zy_l` / `zy_r`** | **Zygion (Left & Right)** | Most lateral points on the zygomatic arches (cheekbones); defines maximum bizygomatic facial width. |

### Mandibular & Alveolar Landmarks (6 Points — View 2 & View 3)
| Code | Landmark Name | Anatomical Location & Significance |
| :--- | :--- | :--- |
| **`pr`** | **Prosthion** | Most anterior midline point on the alveolar process of the maxilla between the central incisors; key for facial prognathism. |
| **`gn`** | **Gnathion** | Most inferior midline point on the mandibular symphysis; anchors total and lower facial height. |
| **`me`** | **Menton** | Lowest point on the inferior border of the mandibular chin in the midline. |
| **`po`** | **Pogonion** | Most anterior midline point on the bony chin (mental protuberance); defines chin projection. |
| **`go_l` / `go_r`** | **Gonion (Left & Right)** | Most lateral, inferior, and posterior points at the mandibular angles; defines bigonial jaw breadth. |

---

## 1.4 High-Level Role of Landmark Automation

Raw 3D skull scans (`.stl` or `.ply` surface meshes) from datasets such as **MUG500+** contain tens of thousands of unindexed vertices in arbitrary coordinate orientations. Directly feeding raw meshes into classifiers conflates pose, scanner resolution, and overall skull size with true anatomical shape.

**Landmark automation** serves as the foundational bridge between raw 3D geometry and structured machine learning:
1. It standardizes mesh topology and aligns every specimen to a canonical anatomical template.
2. It automatically transfers the 15 expert-defined template landmarks onto each target skull surface.
3. It converts 3D coordinates into compact, interpretable, scale-normalized geometric descriptors (distances, ratios, and angles) ready for multi-view classification and SHAP explainability.