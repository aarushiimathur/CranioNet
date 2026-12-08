// src/hooks/useWebSocket.ts
// Real-time pipeline event streaming from FastAPI WebSocket.

import { useState, useEffect, useRef, useCallback } from "react";

const WS_BASE = "ws://localhost:8000/api/ws";

export interface WSMessage {
  stage: string;
  scan_id: string;
  status: "ok" | "warning" | "error";
  data: Record<string, any>;
}

// Maps WebSocket stage names to ProcessingStage IDs in mockData
export const STAGE_MAP: Record<string, string> = {
  conversion_complete: "conversion",
  alignment_complete:  "alignment",
  landmarks_complete:  "landmarks",
  features_complete:   "features",
  view1_complete:      "view1",
  view2_complete:      "view2",
  view3_complete:      "view3",
  view4_complete:      "view4",
  fusion_complete:     "fusion",
  pipeline_complete:   "pipeline",
  pipeline_failed:     "pipeline",
};

export function useWebSocket() {
  const [messages, setMessages]     = useState<WSMessage[]>([]);
  const [completedStages, setCompleted] = useState<Set<string>>(new Set());
  const [activeStage, setActive]    = useState<string | null>(null);
  const [isConnected, setConnected] = useState(false);
  const [isDone, setDone]           = useState(false);
  const [hasFailed, setFailed]      = useState(false);
  const wsRef  = useRef<WebSocket | null>(null);
  const pingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const connect = useCallback((scanId: string) => {
    if (wsRef.current) wsRef.current.close();
    setMessages([]);
    setCompleted(new Set());
    setActive(null);
    setDone(false);
    setFailed(false);

    const ws = new WebSocket(`${WS_BASE}/${scanId}`);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send("ping");
      }, 20000);
    };

    ws.onmessage = (event) => {
      if (event.data === "pong") return;
      try {
        const msg: WSMessage = JSON.parse(event.data);
        setMessages((prev) => [...prev, msg]);

        const stageId = STAGE_MAP[msg.stage];
        if (stageId) {
          setActive(stageId);
          if (msg.status !== "error") {
            setCompleted((prev) => new Set([...prev, stageId]));
          }
        }

        if (msg.stage === "pipeline_complete") {
          setDone(true);
          setActive(null);
          if (pingRef.current) clearInterval(pingRef.current);
        }
        if (msg.stage === "pipeline_failed") {
          setFailed(true);
          setDone(true);
          if (pingRef.current) clearInterval(pingRef.current);
        }
      } catch (e) {
        console.error("WS parse error:", e);
      }
    };

    ws.onclose = () => {
      setConnected(false);
      if (pingRef.current) clearInterval(pingRef.current);
    };
    ws.onerror = () => setConnected(false);
  }, []);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    if (pingRef.current) clearInterval(pingRef.current);
  }, []);

  useEffect(() => () => { wsRef.current?.close(); }, []);

  // ── Derived helpers ──────────────────────────────────────

  const getViewPredictions = useCallback((viewNum: number) => {
    const msg = [...messages].reverse()
      .find((m) => m.stage === `view${viewNum}_complete`);
    return msg?.data?.predictions ?? null;
  }, [messages]);

  const getFusionPredictions = useCallback(() => {
    const msg = [...messages].reverse()
      .find((m) => m.stage === "fusion_complete");
    return msg?.data?.predictions ?? null;
  }, [messages]);

  const getAlignment = useCallback(() => {
    const msg = messages.find((m) => m.stage === "alignment_complete");
    return msg?.data ?? null;
  }, [messages]);

  const getLandmarks = useCallback(() => {
    const msg = messages.find((m) => m.stage === "landmarks_complete");
    return msg?.data?.landmarks ?? null;
  }, [messages]);

  return {
    messages, completedStages, activeStage,
    isConnected, isDone, hasFailed,
    connect, disconnect,
    getViewPredictions, getFusionPredictions,
    getAlignment, getLandmarks,
  };
}
