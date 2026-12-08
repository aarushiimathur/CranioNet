// src/pages/ScansPage.tsx
// Fetches real scan history from GET /api/scans
// Delete calls DELETE /api/scan/{id}

import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import ScanHistoryList from "@/components/ScanHistoryList";
import { getAllScans, deleteScan } from "@/lib/api";
import type { ScanRecord as ApiScan } from "@/lib/api";
import type { ScanRecord } from "@/data/mockData";

// Convert backend ScanRecord → mockData ScanRecord shape for ScanHistoryList
function toDisplayRecord(s: ApiScan): ScanRecord & { scan_id: string } {
  return {
    id:     s.scan_id,
    scan_id: s.scan_id,
    name:   s.filename,
    date:   s.upload_time
              ? new Date(s.upload_time).toLocaleDateString()
              : "—",
    status: s.status === "complete"   ? "completed"
          : s.status === "processing" ? "processing"
          : s.status === "failed"     ? "failed"
          : "pending",
  };
}

const ScansPage = () => {
  const navigate = useNavigate();
  const [scans,   setScans]   = useState<(ScanRecord & { scan_id: string })[]>([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState<string | null>(null);

  useEffect(() => {
    getAllScans()
      .then((data) => setScans(data.map(toDisplayRecord)))
      .catch(() => setError("Could not load scans. Is the backend running?"))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string) => {
    try {
      await deleteScan(id);
      setScans((prev) => prev.filter((s) => s.scan_id !== id));
    } catch {
      alert("Delete failed.");
    }
  };

  const handleView = (scan: ScanRecord & { scan_id: string }) => {
    if (scan.status === "completed") {
      navigate("/results", { state: { scanId: scan.scan_id, filename: scan.name } });
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="flex-1 py-10 md:py-16">
        <div className="container mx-auto px-4 max-w-5xl">
          <div className="mb-8">
            <h1 className="font-display text-3xl md:text-4xl font-bold mb-2">Scan History</h1>
            <p className="text-muted-foreground">View and manage all your uploaded skull scans</p>
          </div>

          {error && (
            <div className="mb-6 px-4 py-3 rounded-xl border border-destructive/40 bg-destructive/10 text-sm text-destructive">
              {error}
            </div>
          )}

          {loading ? (
            <div className="text-center py-16 text-muted-foreground">Loading scans...</div>
          ) : (
            <ScanHistoryList
              scans={scans}
              onDelete={handleDelete}
              onView={handleView}
            />
          )}
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default ScansPage;
