import React, { useEffect, useRef, useState } from "react";

function shadeHex(hex, factor) {
  const clean = (hex || "#f5f0e6").replace("#", "");
  if (clean.length !== 6) return hex || "#f5f0e6";
  const r = Math.min(255, Math.max(0, Math.round(parseInt(clean.slice(0, 2), 16) * factor)));
  const g = Math.min(255, Math.max(0, Math.round(parseInt(clean.slice(2, 4), 16) * factor)));
  const b = Math.min(255, Math.max(0, Math.round(parseInt(clean.slice(4, 6), 16) * factor)));
  return `rgb(${r},${g},${b})`;
}

export function House3DViewer({ design, compact = false }) {
  const canvasRef = useRef(null);
  const [yaw, setYaw] = useState(-0.62);
  const [pitch, setPitch] = useState(0.42);
  const [zoom, setZoom] = useState(1.0);
  const [activeFloor, setActiveFloor] = useState(0);
  const dragRef = useRef(null);

  const lengthFt = Number(design?.layout?.built_up_length_ft || design?.built_up_length_ft || 32);
  const widthFt = Number(design?.layout?.built_up_width_ft || design?.built_up_width_ft || 24);
  const floors = Math.max(1, Number(design?.floors || 1));
  const wallColor = design?.exterior?.wall_color || "#f5f0e6";
  const accentColor = design?.exterior?.accent_color || "#1e3a5f";
  const roofType = design?.exterior?.roof_type || "Flat Parapet";
  const windowTint = design?.exterior?.window_tint || "#334155";
  const rooms = Array.isArray(design?.layout?.rooms) ? design.layout.rooms : [];

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Subtle ground grid
    const maxDim = Math.max(lengthFt, widthFt, floors * 10);
    const scale = (Math.min(w, h) * 0.42 * zoom) / maxDim;
    const cx = w / 2;
    const cy = h * 0.66;

    const project = (x, y, z) => {
      const cosY = Math.cos(yaw);
      const sinY = Math.sin(yaw);
      const cosP = Math.cos(pitch);
      const sinP = Math.sin(pitch);
      const rx = x * cosY - z * sinY;
      const rz = x * sinY + z * cosY;
      const ry = y * cosP - rz * sinP;
      const depth = y * sinP + rz * cosP;
      return { x: cx + rx * scale, y: cy - ry * scale, depth };
    };

    const drawPoly = (pts, fill, stroke = "rgba(15,23,42,0.28)", lineWidth = 1) => {
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].y);
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
      if (stroke) {
        ctx.strokeStyle = stroke;
        ctx.lineWidth = lineWidth;
        ctx.stroke();
      }
    };

    const hw = widthFt / 2;
    const hl = lengthFt / 2;
    const totalH = floors * 10;

    // Plot pad / ground
    const pad = 6;
    drawPoly(
      [
        project(-hw - pad, 0, -hl - pad),
        project(hw + pad, 0, -hl - pad),
        project(hw + pad, 0, hl + pad),
        project(-hw - pad, 0, hl + pad),
      ],
      "#cbd5e1",
      "#94a3b8",
      1
    );

    // Draw box faces helper (painter's sort)
    const addBoxFaces = (x0, y0, z0, x1, y1, z1, colors, faces) => {
      const v = [
        project(x0, y0, z0), project(x1, y0, z0), project(x1, y0, z1), project(x0, y0, z1),
        project(x0, y1, z0), project(x1, y1, z0), project(x1, y1, z1), project(x0, y1, z1),
      ];
      const defs = [
        { pts: [v[3], v[2], v[6], v[7]], fill: colors.front }, // +Z
        { pts: [v[1], v[0], v[4], v[5]], fill: colors.back },  // -Z
        { pts: [v[2], v[1], v[5], v[6]], fill: colors.right }, // +X
        { pts: [v[0], v[3], v[7], v[4]], fill: colors.left },  // -X
        { pts: [v[4], v[5], v[6], v[7]], fill: colors.top },   // +Y
      ];
      for (const d of defs) {
        const depth = d.pts.reduce((acc, p) => acc + p.depth, 0) / 4;
        faces.push({ pts: d.pts, fill: d.fill, depth });
      }
    };

    const faces = [];

    // Plinth foundation
    addBoxFaces(
      -hw - 0.6, 0, -hl - 0.6, hw + 0.6, 1.4, hl + 0.6,
      {
        front: shadeHex(accentColor, 0.9),
        back: shadeHex(accentColor, 0.72),
        right: shadeHex(accentColor, 0.8),
        left: shadeHex(accentColor, 0.85),
        top: shadeHex(accentColor, 1.0),
      },
      faces
    );

    // Floors
    for (let f = 0; f < floors; f++) {
      const y0 = 1.4 + f * 10;
      const y1 = y0 + 9.4;
      addBoxFaces(
        -hw, y0, -hl, hw, y1, hl,
        {
          front: shadeHex(wallColor, 1.0),
          back: shadeHex(wallColor, 0.8),
          right: shadeHex(wallColor, 0.88),
          left: shadeHex(wallColor, 0.92),
          top: shadeHex(wallColor, 0.95),
        },
        faces
      );
      // Slab band
      addBoxFaces(
        -hw - 0.5, y1, -hl - 0.5, hw + 0.5, y1 + 0.9, hl + 0.5,
        {
          front: shadeHex(accentColor, 1.0),
          back: shadeHex(accentColor, 0.8),
          right: shadeHex(accentColor, 0.86),
          left: shadeHex(accentColor, 0.92),
          top: shadeHex(accentColor, 1.08),
        },
        faces
      );
      // Front windows
      const winCount = Math.max(2, Math.floor(widthFt / 11));
      for (let i = 0; i < winCount; i++) {
        const wx = -hw + ((i + 0.5) * widthFt) / winCount;
        const winPts = [
          project(wx - 2, y0 + 3.2, hl + 0.08),
          project(wx + 2, y0 + 3.2, hl + 0.08),
          project(wx + 2, y0 + 6.8, hl + 0.08),
          project(wx - 2, y0 + 6.8, hl + 0.08),
        ];
        faces.push({
          pts: winPts,
          fill: windowTint,
          depth: winPts.reduce((a, p) => a + p.depth, 0) / 4 - 0.05,
        });
      }
      // Door on ground floor
      if (f === 0) {
        const dPts = [
          project(-2.2, y0, hl + 0.1),
          project(2.2, y0, hl + 0.1),
          project(2.2, y0 + 6.8, hl + 0.1),
          project(-2.2, y0 + 6.8, hl + 0.1),
        ];
        faces.push({
          pts: dPts,
          fill: shadeHex(accentColor, 0.72),
          depth: dPts.reduce((a, p) => a + p.depth, 0) / 4 - 0.08,
        });
      }
    }

    // Roof
    const roofBase = 1.4 + floors * 10 + 0.3;
    if (roofType.toLowerCase().includes("sloped")) {
      const peak = project(0, roofBase + 6.5, 0);
      const r0 = project(-hw - 1.2, roofBase, -hl - 1.2);
      const r1 = project(hw + 1.2, roofBase, -hl - 1.2);
      const r2 = project(hw + 1.2, roofBase, hl + 1.2);
      const r3 = project(-hw - 1.2, roofBase, hl + 1.2);
      const roofTris = [
        { pts: [r3, r2, peak], fill: "#9a3412" },
        { pts: [r1, r0, peak], fill: "#7c2d12" },
        { pts: [r2, r1, peak], fill: "#883214" },
        { pts: [r0, r3, peak], fill: "#a43d18" },
      ];
      for (const t of roofTris) {
        faces.push({ pts: t.pts, fill: t.fill, depth: t.pts.reduce((a, p) => a + p.depth, 0) / 3 });
      }
    } else {
      addBoxFaces(
        -hw - 0.4, roofBase, -hl - 0.4, hw + 0.4, roofBase + 2.2, hl + 0.4,
        {
          front: shadeHex(wallColor, 0.96),
          back: shadeHex(wallColor, 0.78),
          right: shadeHex(wallColor, 0.85),
          left: shadeHex(wallColor, 0.9),
          top: "#94a3b8",
        },
        faces
      );
    }

    faces.sort((a, b) => b.depth - a.depth);
    for (const f of faces) {
      drawPoly(f.pts, f.fill);
    }

    ctx.fillStyle = "#0f172a";
    ctx.font = "600 12px system-ui, sans-serif";
    ctx.fillText(
      `Conceptual 3D Model: ${widthFt}ft × ${lengthFt}ft · ${floors} Floor${floors > 1 ? "s" : ""} · ${roofType}`,
      12,
      20
    );
    ctx.fillStyle = "#475569";
    ctx.font = "11px system-ui, sans-serif";
    ctx.fillText("Drag to rotate · Use slider to zoom (not a licensed structural drawing)", 12, h - 12);
  }, [yaw, pitch, zoom, lengthFt, widthFt, floors, wallColor, accentColor, roofType, windowTint]);

  const handlePointerDown = (e) => {
    dragRef.current = { x: e.clientX, y: e.clientY, yaw, pitch };
  };
  const handlePointerMove = (e) => {
    if (!dragRef.current) return;
    const dx = e.clientX - dragRef.current.x;
    const dy = e.clientY - dragRef.current.y;
    setYaw(dragRef.current.yaw + dx * 0.01);
    setPitch(Math.min(1.15, Math.max(0.15, dragRef.current.pitch + dy * 0.008)));
  };
  const handlePointerUp = () => {
    dragRef.current = null;
  };

  const floorRooms = rooms.filter((r) => (r.floor || 0) === activeFloor);
  const planScale = compact ? 6 : 8;

  return (
    <div>
      <div className="illam-3d-canvas-wrap">
        <canvas
          ref={canvasRef}
          width={compact ? 520 : 680}
          height={compact ? 260 : 360}
          className="illam-3d-canvas"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerLeave={handlePointerUp}
        />
      </div>
      <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap", marginTop: "0.5rem" }}>
        <label style={{ fontSize: "0.82rem" }}>
          Zoom: <input type="range" min="0.65" max="1.6" step="0.05" value={zoom} onChange={(e) => setZoom(Number(e.target.value))} />
        </label>
        <button type="button" className="illam-btn illam-btn--secondary illam-btn--sm" onClick={() => { setYaw(-0.62); setPitch(0.42); setZoom(1.0); }}>
          Reset View
        </button>
      </div>

      {rooms.length > 0 && !compact && (
        <div style={{ marginTop: "1rem" }}>
          <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", marginBottom: "0.4rem" }}>
            <strong style={{ fontSize: "0.88rem" }}>Floor Plan (Conceptual):</strong>
            {Array.from({ length: floors }).map((_, idx) => (
              <button
                key={idx}
                type="button"
                className={`illam-btn illam-btn--sm ${activeFloor === idx ? "illam-btn--primary" : "illam-btn--secondary"}`}
                onClick={() => setActiveFloor(idx)}
              >
                {idx === 0 ? "Ground Floor" : `Floor ${idx}`}
              </button>
            ))}
          </div>
          <div
            className="illam-floorplan-box"
            style={{ width: `${Math.min(540, widthFt * planScale)}px`, height: `${Math.min(360, lengthFt * planScale)}px` }}
          >
            {floorRooms.map((r, i) => (
              <div
                key={`${r.name}-${i}`}
                className="illam-room-tile"
                style={{
                  left: `${(r.x / widthFt) * 100}%`,
                  top: `${(r.z / lengthFt) * 100}%`,
                  width: `${(r.w / widthFt) * 100}%`,
                  height: `${(r.d / lengthFt) * 100}%`,
                  background: r.color || "#f1f5f9",
                }}
                title={`${r.name}: ${r.w}×${r.d} ft`}
              >
                <strong>{r.name}</strong>
                <span>{r.w}×{r.d}ft</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
