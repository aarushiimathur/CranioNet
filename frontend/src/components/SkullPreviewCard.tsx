import { useMemo, useEffect, useState } from "react";

interface Props {
  scan?: any;
  landmarks?: { name: string; position: [number, number, number]; missing?: boolean }[];
}

const SkullPreviewCard = ({ scan, landmarks }: Props) => {
  const [modelLoaded, setModelLoaded] = useState(false);
  const [modelError, setModelError] = useState(false);
  const [urlStatus, setUrlStatus] = useState<"checking" | "ok" | "fail" | "idle">("idle");

  // ── DEBUG ────────────────────────────────────────────────
  useEffect(() => {
    console.log("=== SkullPreviewCard DEBUG ===");
    console.log("scan prop:", scan);
    console.log("scan keys:", scan ? Object.keys(scan) : "scan is null");
  }, [scan]);

  // ── Load model-viewer ─────────────────────────────────────
  useEffect(() => {
    if (!customElements.get("model-viewer")) {
      const script = document.createElement("script");
      script.type = "module";
      script.src = "https://ajax.googleapis.com/ajax/libs/model-viewer/3.4.0/model-viewer.min.js";
      document.head.appendChild(script);
      script.onload = () => setModelLoaded(true);
    } else {
      setModelLoaded(true);
    }
  }, []);

  // ── Build correct model URL ───────────────────────────────
  const { modelUrl, detectedField } = useMemo(() => {
    if (!scan) return { modelUrl: null, detectedField: null };

    // ✅ PRIORITY: use correct backend field
    if (scan.file_path) {
      const url = scan.file_path.startsWith("http")
        ? scan.file_path
        : `http://127.0.0.1:8000${scan.file_path}`;

      console.log("✅ Using file_path:", url);
      return { modelUrl: url, detectedField: "file_path" };
    }

    // ⚠️ Fallback (not ideal but kept for safety)
    const fallbackFields = [
      "file_name", "filename", "original_file_name",
      "file", "stl_file", "stl_path", "path",
      "model_url", "mesh_url", "url", "scan_file"
    ];

    for (const key of fallbackFields) {
      if (scan[key]) {
        const val = scan[key];
        const url = val.startsWith("http")
          ? val
          : `http://127.0.0.1:8000/uploads/${val}`;

        console.warn(`⚠️ Using fallback "${key}" → ${url}`);
        return { modelUrl: url, detectedField: key };
      }
    }

    console.error("❌ No valid file path found in scan:", scan);
    return { modelUrl: null, detectedField: null };
  }, [scan]);

  // ── Check backend URL ─────────────────────────────────────
  useEffect(() => {
    if (!modelUrl) return;

    setUrlStatus("checking");

    fetch(modelUrl, { method: "HEAD" })
      .then((res) => {
        if (res.ok) {
          console.log("✅ Backend reachable:", modelUrl);
          setUrlStatus("ok");
        } else {
          console.error("❌ Backend returned:", res.status);
          setUrlStatus("fail");
        }
      })
      .catch((err) => {
        console.error("❌ Backend unreachable:", err);
        setUrlStatus("fail");
      });
  }, [modelUrl]);

  const showModel = modelUrl && modelLoaded && !modelError && urlStatus === "ok";

  // ── Debug message ─────────────────────────────────────────
  const debugMsg = useMemo(() => {
    if (!scan)
      return { text: "❌ No scan data received", color: "#f97316" };

    if (!modelUrl)
      return { text: "❌ No valid file_path from backend", color: "#ef4444" };

    if (urlStatus === "checking")
      return { text: `⏳ Checking: ${modelUrl}`, color: "#facc15" };

    if (urlStatus === "fail")
      return { text: `❌ Backend error (404 or server not running)`, color: "#ef4444" };

    if (urlStatus === "ok" && !modelLoaded)
      return { text: "⏳ Loading viewer...", color: "#facc15" };

    if (showModel)
      return { text: `✅ Model loaded successfully`, color: "#22c55e" };

    return { text: "⚠️ Unknown state", color: "#f97316" };
  }, [scan, modelUrl, urlStatus, modelLoaded, showModel]);

  return (
    <div className="rounded-2xl border-2 border-primary/20 bg-card p-6 h-full flex flex-col">

      {/* Header */}
      <div className="flex justify-between mb-4">
        <h3 className="font-bold text-lg">3D Skull Preview</h3>
        <span className="text-xs text-green-500">Live</span>
      </div>

      {/* Debug banner */}
      <div style={{
        marginBottom: 8,
        padding: "6px",
        border: `1px solid ${debugMsg.color}`,
        color: debugMsg.color,
        fontSize: 11
      }}>
        {debugMsg.text}
        {detectedField && <div>Using: scan.{detectedField}</div>}
      </div>

      {/* Viewer */}
      <div className="flex-1 min-h-[260px]" style={{ background: "#0f1318" }}>
        {showModel ? (
          // @ts-ignore
          <model-viewer
            src={modelUrl}
            auto-rotate
            camera-controls
            style={{ width: "100%", height: "100%" }}
            onError={() => setModelError(true)}
          />
        ) : (
          <div className="flex items-center justify-center h-full text-sm text-gray-400">
            {urlStatus === "fail"
              ? "❌ Fix backend (file_path / uploads)"
              : "Loading..."}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="text-xs text-center mt-2">
        {landmarks?.length ?? 68} landmarks • 3D mesh
      </div>
    </div>
  );
};

export default SkullPreviewCard;