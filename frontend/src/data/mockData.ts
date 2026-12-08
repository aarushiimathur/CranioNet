// ============================================================
// MOCK DATA — Replace with FastAPI REST calls later
// WebSocket events should update processingStages in real-time
// ============================================================

export interface ScanRecord {
  id: string;
  name: string;
  date: string;
  status: "completed" | "processing" | "failed" | "pending";
}

export interface ProcessingStage {
  id: string;
  label: string;
  status: "pending" | "active" | "completed" | "error";
}

export interface PredictionItem {
  name: string;
  description: string;
  predictedLabel: string;
  confidence: number;
  labels: string[];
}

export interface FusionItem {
  name: string;
  predictedLabel: string;
  confidence: number;
  helperText: string;
}

export const mockScans: ScanRecord[] = [
  { id: "SCN-001", name: "Skull_Sample_A.stl", date: "2026-03-20", status: "completed" },
  { id: "SCN-002", name: "Cranium_B_Fragment.stl", date: "2026-03-18", status: "completed" },
  { id: "SCN-003", name: "Specimen_C.stl", date: "2026-03-22", status: "processing" },
  { id: "SCN-004", name: "Archaeological_D.stl", date: "2026-03-15", status: "failed" },
  { id: "SCN-005", name: "Forensic_E.stl", date: "2026-03-24", status: "pending" },
];

// Processing stages — later driven by WebSocket events
export const mockProcessingStages: ProcessingStage[] = [
  { id: "conversion", label: "Conversion Complete", status: "completed" },
  { id: "alignment", label: "Alignment Complete", status: "completed" },
  { id: "landmarks", label: "Landmarks Complete", status: "completed" },
  { id: "features", label: "Features Complete", status: "completed" },
  { id: "view1", label: "View 1 Complete", status: "active" },
  { id: "view2", label: "View 2 Complete", status: "pending" },
  { id: "view3", label: "View 3 Complete", status: "pending" },
  { id: "view4", label: "View 4 Complete", status: "pending" },
  { id: "fusion", label: "Fusion Complete", status: "pending" },
  { id: "pipeline", label: "Pipeline Complete", status: "pending" },
];

export const mockView1: PredictionItem[] = [
  { name: "Nasal Width", description: "How broad or narrow the nose region appears", predictedLabel: "Medium", confidence: 0.87, labels: ["Narrow", "Medium", "Broad"] },
  { name: "Nasal Height", description: "Vertical proportion of the nasal region", predictedLabel: "High", confidence: 0.92, labels: ["Low", "Medium", "High"] },
  { name: "Facial Width", description: "Overall width of the face in frontal view", predictedLabel: "Broad", confidence: 0.78, labels: ["Narrow", "Medium", "Broad"] },
  { name: "Midface Projection", description: "How prominent or flat the midface appears", predictedLabel: "Moderate", confidence: 0.84, labels: ["Flat", "Moderate", "Projected"] },
];

export const mockView2: PredictionItem[] = [
  { name: "Mandibular Width", description: "How broad or narrow the jaw/mandible appears", predictedLabel: "Broad", confidence: 0.81, labels: ["Narrow", "Medium", "Broad"] },
  { name: "Chin Projection", description: "How prominent the chin appears", predictedLabel: "Medium", confidence: 0.76, labels: ["Narrow", "Medium", "Broad"] },
];

export const mockView3: PredictionItem[] = [
  { name: "Prognathism", description: "How much the facial/jaw region projects forward", predictedLabel: "Moderate", confidence: 0.89, labels: ["Flat", "Moderate", "Projected", "Severe"] },
  { name: "Nasal Profile", description: "Side-angle/profile type of the nasal structure", predictedLabel: "Mid Angle", confidence: 0.83, labels: ["Low Angle", "Mid Angle", "High Angle"] },
];

export const mockView4: PredictionItem[] = [
  { name: "Preservation Class", description: "How well-preserved or complete the skull/scan appears", predictedLabel: "Good", confidence: 0.95, labels: ["Good", "Partial", "Poor"] },
];

export const mockFusion: FusionItem[] = [
  { name: "Fusion Mandible", predictedLabel: "Broad", confidence: 0.88, helperText: "Combined mandibular structure assessment across views" },
  { name: "Fusion Chin", predictedLabel: "Medium", confidence: 0.82, helperText: "Integrated chin projection analysis" },
  { name: "Fusion V1 Nasal Width", predictedLabel: "Medium", confidence: 0.91, helperText: "Multi-view nasal width consensus" },
  { name: "Fusion V3 Prognathism", predictedLabel: "Moderate", confidence: 0.86, helperText: "Fused prognathism assessment from lateral views" },
  { name: "Fusion V4 Preservation", predictedLabel: "Good", confidence: 0.94, helperText: "Overall scan quality from combined analysis" },
];

export const mockAlignmentSummary = {
  method: "ICP + PCA Registration",
  iterations: 250,
  convergenceError: 0.0012,
  status: "Aligned",
};

export const mockLandmarkSummary = {
  totalDetected: 68,
  totalExpected: 72,
  confidence: 0.94,
};

export const mockPreservationSummary = {
  overallScore: 0.87,
  classification: "Good",
  intactRegions: 14,
  totalRegions: 16,
};
