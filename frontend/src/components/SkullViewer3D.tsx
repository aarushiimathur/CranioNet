/**
 * SkullViewer3D.tsx
 * ─────────────────────────────────────────────────────────────────────────────
 * Drop-in replacement for the "No 3D model available" placeholder in ResultsPage.
 *
 * Features
 *  • Loads any STL file (binary or ASCII) via drag-and-drop OR prop URL
 *  • Renders skull mesh with MeshPhongMaterial (bone-white, double-sided)
 *  • Overlays landmark spheres — blue = OK, red = missing region
 *  • Orbit controls (rotate / zoom / pan) via pure Three.js (no extra deps)
 *  • Landmark labels on hover (raycasting)
 *  • "Live" pulse dot while loading / streaming
 *  • Falls back to a procedural skull silhouette when no file provided
 *
 * Props
 *  stlUrl?        – URL to an STL file served by your backend
 *  landmarks?     – array of { name, position: [x,y,z], missing?: boolean }
 *  width?         – CSS width string (default "100%")
 *  height?        – CSS height string (default "360px")
 *
 * Usage in ResultsPage
 *  import SkullViewer3D from "@/components/SkullViewer3D";
 *
 *  <SkullViewer3D
 *    stlUrl={`/api/mesh/${scanId}`}          // or undefined for demo mode
 *    landmarks={projectedLandmarks}
 *  />
 *
 * Dependencies  (all available in the project already)
 *  three  →  npm install three @types/three
 * ─────────────────────────────────────────────────────────────────────────────
 */

import React, { useEffect, useRef, useState, useCallback } from "react";
import * as THREE from "three";

// ─── Types ───────────────────────────────────────────────────────────────────
export interface Landmark {
  name: string;
  position: [number, number, number];
  missing?: boolean;
}

interface SkullViewer3DProps {
  stlUrl?: string;
  landmarks?: Landmark[];
  width?: string;
  height?: string;
}

// ─── STL Parser (handles binary + ASCII, no external loader needed) ───────────
function parseSTL(buffer: ArrayBuffer): THREE.BufferGeometry {
  // Try binary first
  const view = new DataView(buffer);
  const numTriangles = view.getUint32(80, true);
  const expectedSize = 84 + numTriangles * 50;

  if (buffer.byteLength === expectedSize && numTriangles > 0) {
    // Binary STL
    const positions = new Float32Array(numTriangles * 9);
    const normals   = new Float32Array(numTriangles * 9);

    let offset = 84;
    for (let i = 0; i < numTriangles; i++) {
      const nx = view.getFloat32(offset,      true);
      const ny = view.getFloat32(offset +  4, true);
      const nz = view.getFloat32(offset +  8, true);
      for (let v = 0; v < 3; v++) {
        const base = offset + 12 + v * 12;
        const idx  = i * 9 + v * 3;
        positions[idx]     = view.getFloat32(base,     true);
        positions[idx + 1] = view.getFloat32(base + 4, true);
        positions[idx + 2] = view.getFloat32(base + 8, true);
        normals[idx]     = nx;
        normals[idx + 1] = ny;
        normals[idx + 2] = nz;
      }
      offset += 50;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geo.setAttribute("normal",   new THREE.BufferAttribute(normals,   3));
    return geo;
  }

  // ASCII STL fallback
  const text   = new TextDecoder().decode(buffer);
  const verts: number[] = [];
  const norms: number[] = [];
  const vertRe = /vertex\s+([\d.eE+\-]+)\s+([\d.eE+\-]+)\s+([\d.eE+\-]+)/g;
  const normRe = /facet normal\s+([\d.eE+\-]+)\s+([\d.eE+\-]+)\s+([\d.eE+\-]+)/g;

  let nm: RegExpExecArray | null;
  const faceNormals: [number, number, number][] = [];
  while ((nm = normRe.exec(text)) !== null) {
    faceNormals.push([+nm[1], +nm[2], +nm[3]]);
  }

  let vm: RegExpExecArray | null;
  let fi = 0, vc = 0;
  while ((vm = vertRe.exec(text)) !== null) {
    verts.push(+vm[1], +vm[2], +vm[3]);
    if (fi < faceNormals.length) {
      norms.push(...faceNormals[fi]);
    }
    vc++;
    if (vc === 3) { vc = 0; fi++; }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(verts), 3));
  geo.setAttribute("normal",   new THREE.BufferAttribute(new Float32Array(norms), 3));
  return geo;
}

// ─── Demo skull (icosphere-like placeholder) ──────────────────────────────────
function buildDemoSkull(): THREE.BufferGeometry {
  // Simple elongated sphere approximating a skull silhouette
  const geo = new THREE.SphereGeometry(50, 32, 24);
  geo.scale(1.0, 1.2, 1.1);
  geo.translate(0, 8, 0);

  // Flatten the lower half slightly (jaw)
  const pos = geo.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i);
    if (y < -20) pos.setY(i, y * 0.6);
  }
  pos.needsUpdate = true;
  geo.computeVertexNormals();
  return geo;
}

// ─── Orbit Controls (minimal, embedded — no import needed) ───────────────────
function addOrbitControls(
  camera: THREE.PerspectiveCamera,
  domElement: HTMLElement,
  render: () => void
) {
  let isDragging = false;
  let isRightDrag = false;
  let lastX = 0, lastY = 0;
  let theta = 0, phi = Math.PI / 3;
  let radius = 200;
  const target = new THREE.Vector3(0, 0, 0);

  function updateCamera() {
    camera.position.set(
      target.x + radius * Math.sin(phi) * Math.sin(theta),
      target.y + radius * Math.cos(phi),
      target.z + radius * Math.sin(phi) * Math.cos(theta)
    );
    camera.lookAt(target);
    render();
  }
  updateCamera();

  domElement.addEventListener("mousedown", (e) => {
    isDragging = true;
    isRightDrag = e.button === 2;
    lastX = e.clientX;
    lastY = e.clientY;
    e.preventDefault();
  });

  window.addEventListener("mousemove", (e) => {
    if (!isDragging) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;

    if (isRightDrag) {
      // Pan
      const right = new THREE.Vector3();
      const up    = new THREE.Vector3();
      camera.getWorldDirection(right);
      right.cross(camera.up).normalize();
      up.copy(camera.up);
      target.addScaledVector(right, -dx * 0.15);
      target.addScaledVector(up,     dy * 0.15);
    } else {
      theta -= dx * 0.01;
      phi    = Math.max(0.05, Math.min(Math.PI - 0.05, phi - dy * 0.01));
    }
    updateCamera();
  });

  window.addEventListener("mouseup", () => { isDragging = false; });

  domElement.addEventListener("wheel", (e) => {
    radius = Math.max(50, Math.min(500, radius + e.deltaY * 0.3));
    updateCamera();
    e.preventDefault();
  }, { passive: false });

  domElement.addEventListener("contextmenu", (e) => e.preventDefault());

  return { updateCamera };
}

// ─── Main Component ───────────────────────────────────────────────────────────
const SkullViewer3D: React.FC<SkullViewer3DProps> = ({
  stlUrl,
  landmarks = [],
  width  = "100%",
  height = "360px",
}) => {
  const mountRef     = useRef<HTMLDivElement>(null);
  const rendererRef  = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef     = useRef<THREE.Scene | null>(null);
  const cameraRef    = useRef<THREE.PerspectiveCamera | null>(null);
  const frameRef     = useRef<number>(0);
  const meshRef      = useRef<THREE.Mesh | null>(null);

  const [status, setStatus]       = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [hoveredLM, setHoveredLM] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);

  // Landmark spheres map: name → mesh (for raycasting)
  const lmMeshes = useRef<Map<string, THREE.Mesh>>(new Map());

  // ── Setup Three.js scene ───────────────────────────────────────────────────
  useEffect(() => {
    if (!mountRef.current) return;
    const el = mountRef.current;

    const scene    = new THREE.Scene();
    scene.background = new THREE.Color(0x111418);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(45, el.clientWidth / el.clientHeight, 0.1, 2000);
    camera.position.set(0, 60, 200);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(window.devicePixelRatio);
    renderer.setSize(el.clientWidth, el.clientHeight);
    renderer.shadowMap.enabled = true;
    el.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // Lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.4));
    const key = new THREE.DirectionalLight(0xfff5e0, 0.9);
    key.position.set(100, 150, 100);
    key.castShadow = true;
    scene.add(key);
    const fill = new THREE.DirectionalLight(0xe8f4ff, 0.35);
    fill.position.set(-100, 50, -80);
    scene.add(fill);
    const rim = new THREE.PointLight(0xffeedd, 0.3, 600);
    rim.position.set(0, -100, 150);
    scene.add(rim);

    // Grid floor (subtle)
    const grid = new THREE.GridHelper(300, 20, 0x2a2f38, 0x1e2228);
    grid.position.y = -70;
    scene.add(grid);

    const render = () => renderer.render(scene, camera);
    addOrbitControls(camera, renderer.domElement, render);

    // Resize observer
    const ro = new ResizeObserver(() => {
      renderer.setSize(el.clientWidth, el.clientHeight);
      camera.aspect = el.clientWidth / el.clientHeight;
      camera.updateProjectionMatrix();
      render();
    });
    ro.observe(el);

    // Animate (subtle auto-rotate when idle)
    let autoAngle = 0;
    let lastInteract = Date.now();
    renderer.domElement.addEventListener("mousedown", () => { lastInteract = Date.now(); });
    renderer.domElement.addEventListener("wheel",     () => { lastInteract = Date.now(); });

    function animate() {
      frameRef.current = requestAnimationFrame(animate);
      if (meshRef.current && Date.now() - lastInteract > 3000) {
        autoAngle += 0.002;
        meshRef.current.rotation.y = autoAngle;
        // Sync landmark spheres
        lmMeshes.current.forEach((lm) => { lm.rotation.y = autoAngle; });
      }
      renderer.render(scene, camera);
    }
    animate();

    return () => {
      cancelAnimationFrame(frameRef.current);
      ro.disconnect();
      renderer.dispose();
      if (renderer.domElement.parentNode === el) {
        el.removeChild(renderer.domElement);
      }
    };
  }, []);

  // ── Load mesh ─────────────────────────────────────────────────────────────
  const loadGeometry = useCallback((geo: THREE.BufferGeometry) => {
    const scene = sceneRef.current;
    if (!scene) return;

    // Remove old mesh
    if (meshRef.current) {
      scene.remove(meshRef.current);
      meshRef.current.geometry.dispose();
    }

    geo.computeBoundingBox();
    geo.center();
    const bbox = geo.boundingBox!;
    const size = new THREE.Vector3();
    bbox.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z);
    const normalizeScale = 120 / maxDim;
    geo.scale(normalizeScale, normalizeScale, normalizeScale);

    const mat = new THREE.MeshPhongMaterial({
      color:     0xede8da,
      specular:  0x444444,
      shininess: 25,
      side:      THREE.DoubleSide,
    });

    const mesh = new THREE.Mesh(geo, mat);
    mesh.castShadow    = true;
    mesh.receiveShadow = true;
    scene.add(mesh);
    meshRef.current = mesh;

    setStatus("ready");
  }, []);

  const loadFromBuffer = useCallback((buf: ArrayBuffer) => {
    try {
      const geo = parseSTL(buf);
      loadGeometry(geo);
    } catch (e) {
      console.error("STL parse failed", e);
      setStatus("error");
    }
  }, [loadGeometry]);

  // Load from URL prop
  useEffect(() => {
    if (!stlUrl) {
      // Show demo skull
      loadGeometry(buildDemoSkull());
      setStatus("ready");
      return;
    }
    setStatus("loading");
    fetch(stlUrl)
      .then(r => { if (!r.ok) throw new Error(r.statusText); return r.arrayBuffer(); })
      .then(loadFromBuffer)
      .catch(() => {
        loadGeometry(buildDemoSkull());
        setStatus("error");
      });
  }, [stlUrl, loadFromBuffer, loadGeometry]);

  // ── Landmarks ─────────────────────────────────────────────────────────────
  useEffect(() => {
    const scene = sceneRef.current;
    if (!scene || status !== "ready") return;

    // Remove old landmark meshes
    lmMeshes.current.forEach(m => scene.remove(m));
    lmMeshes.current.clear();

    if (!landmarks.length) return;

    // Compute same normalisation used for mesh
    // (landmarks are already in skull space — just normalise if needed)
    landmarks.forEach(lm => {
      const geo    = new THREE.SphereGeometry(3, 12, 10);
      const color  = lm.missing ? 0xff3b3b : 0x3b82f6;
      const mat    = new THREE.MeshPhongMaterial({ color, emissive: color, emissiveIntensity: 0.3 });
      const sphere = new THREE.Mesh(geo, mat);

      // Scale landmark position to match the normalised mesh
      // (positions assumed in mm; mesh was scaled to fit 120-unit box)
      const NORM = 120 / 200; // assume skull ~200 mm diameter; adjust if needed
      sphere.position.set(
        lm.position[0] * NORM,
        lm.position[1] * NORM,
        lm.position[2] * NORM
      );
      sphere.userData.landmarkName = lm.name;

      scene.add(sphere);
      lmMeshes.current.set(lm.name, sphere);
    });
  }, [landmarks, status]);

  // ── Hover / raycasting ────────────────────────────────────────────────────
  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    if (!mountRef.current || !cameraRef.current || !sceneRef.current) return;
    const rect   = mountRef.current.getBoundingClientRect();
    const mouse  = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width)  * 2 - 1,
      -((e.clientY - rect.top)  / rect.height) * 2 + 1
    );
    const raycaster = new THREE.Raycaster();
    raycaster.setFromCamera(mouse, cameraRef.current);
    const targets = Array.from(lmMeshes.current.values());
    const hits    = raycaster.intersectObjects(targets);
    setHoveredLM(hits.length ? hits[0].object.userData.landmarkName : null);
  }, []);

  // ── Drag-and-drop ─────────────────────────────────────────────────────────
  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (!file) return;
    setStatus("loading");
    const reader = new FileReader();
    reader.onload = ev => { if (ev.target?.result) loadFromBuffer(ev.target.result as ArrayBuffer); };
    reader.readAsArrayBuffer(file);
  }, [loadFromBuffer]);

  // ─── Render ───────────────────────────────────────────────────────────────
  return (
    <div style={{ position: "relative", width, height, borderRadius: 8, overflow: "hidden", background: "#111418" }}>

      {/* Three.js canvas mount */}
      <div
        ref={mountRef}
        style={{ width: "100%", height: "100%" }}
        onMouseMove={handleMouseMove}
        onDrop={handleDrop}
        onDragOver={e => { e.preventDefault(); setIsDragOver(true); }}
        onDragLeave={() => setIsDragOver(false)}
      />

      {/* Drag-over overlay */}
      {isDragOver && (
        <div style={overlayStyle}>
          <span style={{ fontSize: 32 }}>🦴</span>
          <p style={{ color: "#fff", margin: "8px 0 0" }}>Drop STL file here</p>
        </div>
      )}

      {/* Loading spinner */}
      {status === "loading" && (
        <div style={{ ...overlayStyle, background: "rgba(17,20,24,0.85)" }}>
          <div style={spinnerStyle} />
          <p style={{ color: "#aaa", marginTop: 12, fontSize: 13 }}>Loading skull mesh…</p>
        </div>
      )}

      {/* Error banner */}
      {status === "error" && (
        <div style={{ position: "absolute", top: 8, left: "50%", transform: "translateX(-50%)",
          background: "#7f1d1d", color: "#fca5a5", padding: "4px 12px", borderRadius: 4, fontSize: 12 }}>
          Failed to load STL — showing demo skull
        </div>
      )}

      {/* Live badge */}
      {status === "ready" && (
        <div style={{ position: "absolute", top: 10, right: 10, display: "flex", alignItems: "center", gap: 5 }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#22c55e",
            boxShadow: "0 0 6px #22c55e", animation: "pulse 2s infinite" }} />
          <span style={{ fontSize: 11, color: "#9ca3af" }}>Live</span>
        </div>
      )}

      {/* Landmark tooltip */}
      {hoveredLM && (
        <div style={{ position: "absolute", bottom: 10, left: "50%", transform: "translateX(-50%)",
          background: "rgba(0,0,0,0.75)", color: "#fff", padding: "3px 10px",
          borderRadius: 4, fontSize: 12, pointerEvents: "none" }}>
          {hoveredLM}
        </div>
      )}

      {/* Legend */}
      {landmarks.length > 0 && (
        <div style={{ position: "absolute", bottom: 10, right: 10, display: "flex", flexDirection: "column",
          gap: 4, background: "rgba(0,0,0,0.55)", padding: "6px 10px", borderRadius: 6 }}>
          <LegendDot color="#3b82f6" label="Landmark OK" />
          <LegendDot color="#ff3b3b" label="Region missing" />
        </div>
      )}

      {/* Controls hint */}
      <div style={{ position: "absolute", bottom: 10, left: 10, fontSize: 10, color: "#4b5563" }}>
        Drag: rotate  •  Scroll: zoom  •  Right-drag: pan  •  Drop STL to load
      </div>

      {/* Pulse animation (injected once) */}
      <style>{`
        @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
        @keyframes spin   { to{transform:rotate(360deg)} }
      `}</style>
    </div>
  );
};

const overlayStyle: React.CSSProperties = {
  position: "absolute", inset: 0,
  display:  "flex", flexDirection: "column",
  alignItems: "center", justifyContent: "center",
  background: "rgba(17,20,24,0.7)", pointerEvents: "none",
};

const spinnerStyle: React.CSSProperties = {
  width: 36, height: 36, borderRadius: "50%",
  border: "3px solid #374151",
  borderTopColor: "#e07b39",
  animation: "spin 0.8s linear infinite",
};

const LegendDot: React.FC<{ color: string; label: string }> = ({ color, label }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
    <span style={{ width: 8, height: 8, borderRadius: "50%", background: color, flexShrink: 0 }} />
    <span style={{ fontSize: 10, color: "#9ca3af" }}>{label}</span>
  </div>
);

export default SkullViewer3D;
