// src/pages/UploadPage.tsx
// Wired to real backend: POST /api/upload → navigate to /results with scan_id

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Info } from "lucide-react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import UploadDropzone from "@/components/UploadDropzone";
import SkullPreviewCard from "@/components/SkullPreviewCard";
import { Button } from "@/components/ui/button";

const UploadPage = () => {
  const navigate = useNavigate();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Called by UploadDropzone when user selects a file
  // We intercept it here to call the real API before navigating
  const handleFile = async (file: File) => {
    setError(null);
    setUploading(true);
    try {
      const { uploadSkull } = await import("@/lib/api");
      const res = await uploadSkull(file);
      // Navigate to results page, passing scan_id + filename in state
      navigate("/results", { state: { scanId: res.scan_id, filename: res.filename } });
    } catch (err: any) {
      setError(err.message || "Upload failed. Is the backend running at localhost:8000?");
      setUploading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="flex-1 py-10 md:py-16">
        <div className="container mx-auto px-4 max-w-5xl">
          <div className="text-center mb-10">
            <h1 className="font-display text-3xl md:text-4xl font-bold mb-2">Upload 3D Scan</h1>
            <p className="text-muted-foreground">Upload your skull scan file to begin analysis</p>
          </div>

          <div className="max-w-2xl mx-auto mb-8">
            {/* Pass our real handler — UploadDropzone calls onFileReady(file) */}
            <UploadDropzone onFileReady={handleFile} uploading={uploading} />
          </div>

          {error && (
            <div className="max-w-2xl mx-auto mb-6 px-4 py-3 rounded-xl border border-destructive/40 bg-destructive/10 text-sm text-destructive text-center">
              {error}
            </div>
          )}

          <div className="rounded-2xl border border-border bg-card premium-shadow p-5 mb-8 max-w-2xl mx-auto">
            <div className="flex items-start gap-3">
              <Info className="h-5 w-5 text-primary mt-0.5 shrink-0" />
              <div>
                <h4 className="font-semibold text-sm mb-1">Processing Information</h4>
                <p className="text-xs text-muted-foreground leading-relaxed">
                  After upload, the file will be converted, aligned, and processed through the multi-view
                  analysis pipeline. You can track real-time progress on the Results page.
                </p>
              </div>
            </div>
          </div>

          <div className="max-w-4xl mx-auto">
            <SkullPreviewCard />
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default UploadPage;
