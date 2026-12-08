// src/lib/api.ts
// All HTTP + WebSocket connections to the FastAPI backend.
// Base URL: http://localhost:8000
const BASE    = "http://127.0.0.1:8000";
const WS_BASE = "ws://127.0.0.1:8000/api/ws";

// ── Types ─────────────────────────────────────────────────────

export interface UploadResponse {
  scan_id: string;
  filename: string;
  message: string;
}

export interface ScanRecord {
  scan_id: string;
  filename: string;
  upload_time: string;
  status: "processing" | "complete" | "failed";
  alignment_status: string | null;
  mean_dist_mm: number | null;
  preservation_class: string | null;
  v1_nasal_width: string | null;
  v1_nasal_height: string | null;
  v1_facial_width: string | null;
  v1_midface_proj: string | null;
  v2_mandible_width: string | null;
  v2_chin_projection: string | null;
  v3_prognathism: string | null;
  v3_nasal_profile: string | null;
  icp_fitness: number | null;
  icp_rmse: number | null;
}

export interface LandmarkRecord {
  landmark_id: string;
  name: string;
  x: number;
  y: number;
  z: number;
  region: string;
}

export interface WSMessage {
  stage: string;
  scan_id: string;
  status: "ok" | "warning" | "error";
  data: Record<string, any>;
}

// ── REST calls ─────────────────────────────────────────────────

export async function uploadSkull(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/api/upload`, { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as any).detail || `Upload failed (${res.status})`);
  }
  return res.json();
}

export async function getScan(scanId: string): Promise<ScanRecord> {
  const res = await fetch(`${BASE}/api/scan/${scanId}`);
  if (!res.ok) throw new Error(`Scan not found: ${scanId}`);
  return res.json();
}

export async function getAllScans(): Promise<ScanRecord[]> {
  const res = await fetch(`${BASE}/api/scans`);
  if (!res.ok) throw new Error("Failed to fetch scans");
  return res.json();
}

export async function getLandmarks(scanId: string): Promise<LandmarkRecord[]> {
  const res = await fetch(`${BASE}/api/scan/${scanId}/landmarks`);
  if (!res.ok) throw new Error("Landmarks not ready");
  return res.json();
}

export function getSkullFileUrl(scanId: string): string {
  return `${BASE}/api/scan/${scanId}/file`;
}

export async function applyMask(scanId: string, maskType: string) {
  const res = await fetch(`${BASE}/api/scan/${scanId}/mask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mask_type: maskType }),
  });
  if (!res.ok) throw new Error("Mask apply failed");
  return res.json();
}

export async function deleteScan(scanId: string) {
  const res = await fetch(`${BASE}/api/scan/${scanId}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Delete failed");
  return res.json();
}

// ── WebSocket hook ─────────────────────────────────────────────

// Map WS stage → pipeline step index (0-9)
const STAGE_STEP: Record<string, number> = {
  connected:           0,
  conversion_complete: 1,
  alignment_complete:  2,
  landmarks_complete:  3,
  features_complete:   4,
  view1_complete:      5,
  view2_complete:      6,
  view3_complete:      7,
  view4_complete:      8,
  fusion_complete:     9,
  pipeline_complete:   9,
};

import { useState, useEffect, useRef, useCallback } from "react";

export function useWebSocket() {
  const [messages, setMessages]       = useState<WSMessage[]>([]);
  const [currentStep, setCurrentStep] = useState(-1);
  const [isConnected, setIsConnected] = useState(false);
  const [isDone, setIsDone]           = useState(false);
  const [hasFailed, setHasFailed]     = useState(false);
  const wsRef   = useRef<WebSocket | null>(null);
  const pingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const connect = useCallback((scanId: string) => {
    wsRef.current?.close();
    setMessages([]);
    setCurrentStep(-1);
    setIsDone(false);
    setHasFailed(false);

    const ws = new WebSocket(`${WS_BASE}/${scanId}`);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send("ping");
      }, 20000);
    };

    ws.onmessage = (e) => {
      if (e.data === "pong") return;
      try {
        const msg: WSMessage = JSON.parse(e.data);
        setMessages((prev) => [...prev, msg]);
        const step = STAGE_STEP[msg.stage];
        if (step !== undefined) setCurrentStep(step);
        if (msg.stage === "pipeline_complete") { setIsDone(true); setCurrentStep(9); }
        if (msg.stage === "pipeline_failed")   { setHasFailed(true); setCurrentStep(9); }
        if (pingRef.current) {
          if (msg.stage === "pipeline_complete" || msg.stage === "pipeline_failed")
            clearInterval(pingRef.current);
        }
      } catch {}
    };

    ws.onclose  = () => { setIsConnected(false); clearInterval(pingRef.current!); };
    ws.onerror  = () => setIsConnected(false);
  }, []);

  useEffect(() => () => { wsRef.current?.close(); }, []);

  // ── Derived helpers ───────────────────────────────────────

  const getStageData = useCallback((stage: string) =>
    messages.find((m) => m.stage === stage)?.data ?? null,
  [messages]);

  const getViewPredictions = useCallback((viewNum: number) =>
    getStageData(`view${viewNum}_complete`)?.predictions ?? null,
  [getStageData]);

  const getFusionPredictions = useCallback(() =>
    getStageData("fusion_complete")?.predictions ?? null,
  [getStageData]);

  const getAlignment = useCallback(() =>
    getStageData("alignment_complete"),
  [getStageData]);

  const getLandmarks = useCallback(() =>
    getStageData("landmarks_complete")?.landmarks ?? null,
  [getStageData]);

  return {
    messages, currentStep, isConnected, isDone, hasFailed,
    connect,
    getViewPredictions, getFusionPredictions,
    getAlignment, getLandmarks,
  };
}
