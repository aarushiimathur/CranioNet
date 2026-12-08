// src/pages/MultiViewPage.tsx
// Shows real per-view predictions from WebSocket messages.
// Reads scan_id from router state (passed from ResultsPage).
// Falls back to mock data if no live scan is active.

import { useLocation } from "react-router-dom";
import { useEffect, useMemo } from "react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import PredictionCard from "@/components/PredictionCard";
import { useWebSocket } from "@/lib/api";
import { mockView1, mockView2, mockView3, mockView4 } from "@/data/mockData";
import type { PredictionItem } from "@/data/mockData";

// Convert backend prediction dict to PredictionItem array
function predsToItems(
  preds: Record<string, any> | null,
  labelMap: Record<string, { name: string; description: string; labels: string[] }>
): PredictionItem[] {
  if (!preds) return [];
  return Object.entries(preds)
    .filter(([k]) => !k.endsWith("_proba") && !k.endsWith("_enc") && !k.endsWith("error"))
    .filter(([, v]: [string, any]) => !v?.error)
    .map(([key, val]: [string, any]) => {
      const meta = labelMap[key] ?? { name: key, description: "", labels: [] };
      return {
        name:           meta.name,
        description:    meta.description,
        predictedLabel: String(val?.label ?? "—"),
        confidence:     val?.confidence ?? 0,
        labels:         meta.labels,
      };
    });
}

// Metadata for each label key
const V1_META: Record<string, any> = {
  v1_nasal_width:  { name: "Nasal Width",        description: "How broad or narrow the nose region appears",      labels: ["narrow","medium","broad"] },
  v1_nasal_height: { name: "Nasal Height",        description: "Vertical proportion of the nasal region",          labels: ["narrow","medium","broad"] },
  v1_facial_width: { name: "Facial Width",        description: "Overall width of the face in frontal view",        labels: ["narrow","medium","broad"] },
  v1_midface_proj: { name: "Midface Projection",  description: "How prominent or flat the midface appears",        labels: ["narrow","medium","broad"] },
};
const V2_META: Record<string, any> = {
  v2_mandible_width:  { name: "Mandibular Width", description: "How broad or narrow the jaw appears",    labels: ["narrow","medium","broad"] },
  v2_chin_projection: { name: "Chin Projection",  description: "How prominent the chin appears",        labels: ["recessed","moderate","prominent"] },
};
const V3_META: Record<string, any> = {
  v3_prognathism:   { name: "Prognathism",    description: "How much the jaw projects forward",          labels: ["flat","moderate","projected","severe"] },
  v3_nasal_profile: { name: "Nasal Profile",  description: "Side-angle profile of the nasal structure",  labels: ["low_angle","mid_angle","high_angle"] },
};
const V4_META: Record<string, any> = {
  v4_preservation: { name: "Preservation Class", description: "How well-preserved the skull appears", labels: ["good","partial","poor"] },
};

const MultiViewPage = () => {
  const location = useLocation();
  const state    = location.state as { scanId?: string; filename?: string } | null;
  const scanId   = state?.scanId;

  const { connect, getViewPredictions, isDone } = useWebSocket();

  useEffect(() => { if (scanId) connect(scanId); }, [scanId, connect]);

  const v1 = useMemo(() => predsToItems(getViewPredictions(1), V1_META), [getViewPredictions]);
  const v2 = useMemo(() => predsToItems(getViewPredictions(2), V2_META), [getViewPredictions]);
  const v3 = useMemo(() => predsToItems(getViewPredictions(3), V3_META), [getViewPredictions]);
  const v4 = useMemo(() => predsToItems(getViewPredictions(4), V4_META), [getViewPredictions]);

  // Fall back to mock data if no live scan
  const view1 = v1.length > 0 ? v1 : mockView1;
  const view2 = v2.length > 0 ? v2 : mockView2;
  const view3 = v3.length > 0 ? v3 : mockView3;
  const view4 = v4.length > 0 ? v4 : mockView4;

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="flex-1 py-10 md:py-16">
        <div className="container mx-auto px-4">
          <div className="mb-8">
            <h1 className="font-display text-3xl md:text-4xl font-bold mb-1">Multi-View Analysis</h1>
            <p className="text-muted-foreground">
              {scanId
                ? isDone ? "Real predictions from pipeline" : "Live pipeline results"
                : "Demo data — upload a scan to see real results"}
            </p>
          </div>

          <div className="grid md:grid-cols-2 gap-6">
            <PredictionCard title="View 1 — Frontal / Facial Structure" subtitle="Frontal morphology analysis panel" items={view1} accentClass="border-l-primary" />
            <PredictionCard title="View 2 — Jaw / Lower Face"          subtitle="Jaw and chin structure analysis"  items={view2} accentClass="border-l-navy"  />
            <PredictionCard title="View 3 — Side Profile"              subtitle="Lateral skull profile analysis"   items={view3} accentClass="border-l-gold"  />
            <PredictionCard title="View 4 — Preservation / Quality"    subtitle="Scan quality and preservation"   items={view4} accentClass="border-l-green-500" />
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default MultiViewPage;
