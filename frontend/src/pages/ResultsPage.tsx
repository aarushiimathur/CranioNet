import { useLocation, useNavigate, Link } from "react-router-dom";
import { useEffect, useMemo } from "react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import ProcessingTimeline from "@/components/ProcessingTimeline";
import FusionSummaryCard from "@/components/FusionSummaryCard";
import SkullPreviewCard from "@/components/SkullPreviewCard";
import { Button } from "@/components/ui/button";
import { Download, ArrowRight } from "lucide-react";
import { useWebSocket } from "@/lib/api";
import type { ProcessingStage, FusionItem } from "@/data/mockData";

const STAGE_DEFS: { id: string; label: string }[] = [
  { id: "conversion_complete", label: "Conversion" },
  { id: "alignment_complete", label: "Alignment" },
  { id: "landmarks_complete", label: "Landmarks" },
  { id: "features_complete", label: "Features" },
  { id: "view1_complete", label: "View 1" },
  { id: "view2_complete", label: "View 2" },
  { id: "view3_complete", label: "View 3" },
  { id: "view4_complete", label: "View 4" },
  { id: "fusion_complete", label: "Fusion" },
  { id: "pipeline_complete", label: "Complete" },
];

const ResultsPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state as { scanId?: string; filename?: string } | null;

  const scanId = state?.scanId;
  const filename = state?.filename || "unknown_scan.stl";

  const {
    messages,
    currentStep,
    isDone,
    hasFailed,
    connect,
    getFusionPredictions,
    getAlignment,
  } = useWebSocket();

  // Redirect if no scan
  useEffect(() => {
    if (!scanId) navigate("/upload");
  }, [scanId, navigate]);

  // Connect WebSocket
  useEffect(() => {
    if (scanId) connect(scanId);
  }, [scanId, connect]);

  // ── Pipeline stages ─────────────────────────
  const stages: ProcessingStage[] = useMemo(() => {
    const completedIds = new Set(messages.map((m) => m.stage));
    const failedIds = new Set(
      messages.filter((m) => m.status === "error").map((m) => m.stage)
    );

    return STAGE_DEFS.map((def, i) => {
      if (failedIds.has(def.id)) return { ...def, status: "error" as const };
      if (completedIds.has(def.id)) return { ...def, status: "completed" as const };
      if (i === currentStep + 1) return { ...def, status: "active" as const };
      return { ...def, status: "pending" as const };
    });
  }, [messages, currentStep]);

  // ── Fusion data ────────────────────────────
  const fusionPreds = getFusionPredictions();
  const fusionItems: FusionItem[] = useMemo(() => {
    if (!fusionPreds) return [];
    return Object.entries(fusionPreds)
      .filter(([, v]: [string, any]) => !v?.error)
      .map(([key, val]: [string, any]) => ({
        name: key.replace("fusion_", "Fusion ").replace(/_/g, " "),
        predictedLabel: String(val?.label ?? "—"),
        confidence: val?.confidence ?? 0,
        helperText: `${val?.model_used ?? ""} — multi-view fused assessment`,
      }));
  }, [fusionPreds]);

  // ── Alignment ──────────────────────────────
  const alignment = getAlignment();

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />

      <main className="flex-1 py-10 md:py-16">
        <div className="container mx-auto px-4">

          {/* Header */}
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-8">
            <div>
              <h1 className="font-display text-3xl md:text-4xl font-bold mb-1">
                Analysis Results
              </h1>
              <p className="text-muted-foreground">
                Scan:{" "}
                <span className="font-mono text-sm">
                  {scanId?.slice(0, 8) ?? "—"}
                </span>{" "}
                · {filename} ·{" "}
                <span className={isDone ? "text-green-500" : hasFailed ? "text-red-500" : "text-yellow-500"}>
                  {isDone ? "Complete" : hasFailed ? "Failed" : "Processing..."}
                </span>
              </p>
            </div>

            <div className="flex items-center gap-3">
              <Button asChild variant="outline" size="lg">
                <Link to="/multi-view" state={{ scanId, filename }}>
                  Multi-View Details
                  <ArrowRight className="h-4 w-4 ml-2" />
                </Link>
              </Button>
              <Button variant="navy" size="lg">
                <Download className="h-4 w-4 mr-2" />
                Export Report
              </Button>
            </div>
          </div>

          {/* Pipeline */}
          <div className="rounded-2xl border bg-card p-5 mb-8">
            <ProcessingTimeline stages={stages} />
          </div>

          {/* Alignment */}
          {alignment && (
            <div className="rounded-2xl border bg-card p-5 mb-8">
              <div className="flex gap-6 text-sm">
                <div>Status: <b>{alignment.alignment_status}</b></div>
                <div>ICP Fitness: <b>{alignment.icp_fitness?.toFixed(4)}</b></div>
                <div>Mean Dist: <b>{alignment.mean_dist_mm?.toFixed(2)} mm</b></div>
              </div>
            </div>
          )}

          {/* Main */}
          <div className="grid lg:grid-cols-12 gap-6">

            {/* LEFT */}
            <div className="lg:col-span-7">
              <FusionSummaryCard items={fusionItems} />
            </div>

            {/* RIGHT */}
            <div className="lg:col-span-5">
              {/* ✅ ONLY THIS FIX MATTERS */}
              <SkullPreviewCard scan={{ file_path: `/uploads/${scanId}.glb` }} />
            </div>

          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
};

export default ResultsPage;