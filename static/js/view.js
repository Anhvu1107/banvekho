"use strict";
const canvas = document.getElementById("cadCanvas"),
  ctx = canvas.getContext("2d");
const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const sky = "#56dbfa",
  white = "#e5f3ff",
  gold = "#ffd281",
  red = "#f7a8a1",
  mint = "#5febce";
let cw = 0,
  ch = 0,
  zoom = 1,
  pan = [0, 0],
  scale = 1,
  center = [0, 0],
  drag = null;
function bounds(pts) {
  const x = pts.map((p) => p[0]),
    y = pts.map((p) => p[1]);
  const a = Math.min(...x),
    b = Math.min(...y),
    c = Math.max(...x),
    d = Math.max(...y);
  return { x: a, y: b, w: c - a, h: d - b, c: [(a + c) / 2, (b + d) / 2] };
}
function mapPoint([x, y]) {
  return [cw / 2 + pan[0] + (x - center[0]) * scale, ch / 2 + pan[1] - (y - center[1]) * scale];
}
function world([x, y]) {
  return [(x - cw / 2 - pan[0]) / scale + center[0], (ch / 2 + pan[1] - y) / scale + center[1]];
}
function line(a, b, color = white, width = 1) {
  ctx.beginPath();
  ctx.moveTo(...a);
  ctx.lineTo(...b);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.stroke();
}
function path(pts, color, fill, width = 1.3) {
  ctx.beginPath();
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.stroke();
}
function text(s, [x, y], color = white, size = 12, angle = 0, bg = false) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.font = "600 " + size + 'px "Segoe UI",Arial,sans-serif';
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  if (bg) {
    ctx.fillStyle = "#0d1a2c";
    const w = ctx.measureText(s).width;
    ctx.fillRect(-w / 2 - 3, -size * 0.62, w + 6, size * 1.24);
  }
  ctx.fillStyle = color;
  ctx.fillText(s, 0, 0);
  ctx.restore();
}
function circle(pt, r = 5, fill = mint) {
  ctx.beginPath();
  ctx.arc(...pt, r, 0, Math.PI * 2);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = "#102335";
  ctx.lineWidth = 1.5;
  ctx.stroke();
}
function signs(a, b, unit, flip, spacing = 8) {
  const mid = a.map((v, i) => (v + b[i]) / 2);
  for (const side of [-1, 1]) {
    const pt = mid.map((v, i) => v + unit[i] * side * spacing);
    text(side < 0 !== flip ? "+" : "−", pt, gold, 11);
  }
}
const dimLabels = [];
function dimensions(start, end, normal, offset, parts, outer) {
  const a = mapPoint(start),
    b = mapPoint(end),
    dist = distance(a, b);
  if (!dist) return;
  const u = [(b[0] - a[0]) / dist, (b[1] - a[1]) / dist],
    n = [-normal[0], normal[1]];
  const at = (s, h) => [a[0] + s * u[0] + h * n[0], a[1] + s * u[1] + h * n[1]];
  let angle = Math.atan2(u[1], u[0]);
  if (angle > Math.PI / 2) angle -= Math.PI;
  if (angle < -Math.PI / 2) angle += Math.PI;
  const gap = mode === "poly" ? 23 : 26;
  function dim(s, t, h, label, strong) {
    const p = at(s, h),
      q = at(t, h);
    line(p, q, "#bc797d", 0.9);
    for (const k of [s, t]) {
      line(at(k, 3), at(k, h + 4), "#96585f", 0.8);
      line(at(k - 3, h - 3), at(k + 3, h + 3), red, 1);
    }
    const width = String(label).length * 6.7 + 5;
    if (t - s < width) return;
    const dx = (Math.abs(u[0]) * width + Math.abs(u[1]) * 16) / 2;
    const dy = (Math.abs(u[1]) * width + Math.abs(u[0]) * 16) / 2;
    for (const f of [0.5, 0.67, 0.33, 0.75, 0.25]) {
      const [x, y] = at(s + (t - s) * f, h);
      if (f * (t - s) < width / 2 || (1 - f) * (t - s) < width / 2) continue;
      if (dimLabels.some((b) => Math.abs(x - b.x) < dx + b.dx && Math.abs(y - b.y) < dy + b.dy)) continue;
      dimLabels.push({ x, y, dx, dy, label, strong, angle });
      break;
    }
  }
  let s = offset * scale;
  for (const w of parts) {
    dim(s, s + w * scale, gap, fmt(w), false);
    s += w * scale;
  }
  if (outer) dim(0, dist, gap + 25, fmt(+distance(start, end).toFixed(1)), true);
}
function plan(outline, r) {
  const poly = mode === "poly";
  const b = bounds(outline),
    t = r?.dims.panel_thickness;
  const inside = poly
    ? r?.polygon_inner_vertices
    : [
        [t, t],
        [b.w - t, t],
        [b.w - t, b.h - t],
        [t, b.h - t],
      ];
  const maxStroke = poly || !r ? Infinity : t * scale * 0.2;
  path(outline.map(mapPoint), white, "rgba(114,189,236,.24)", Math.min(1.9, maxStroke));
  if (r && drag?.type !== "vertex") {
    path(inside.map(mapPoint), white, "#0b192bef", Math.min(1.4, maxStroke));
    for (const [i, corner] of r.corners.entries()) {
      for (let j = 1; j < corner.length; j++) line(mapPoint(corner[j - 1]), mapPoint(corner[j]), sky, 1.5);
      if (poly && t * scale >= 13) {
        const [p, q] = corner.map(mapPoint);
        const len = distance(p, q),
          u = [(q[1] - p[1]) / len, (p[0] - q[0]) / len];
        const prev = mapPoint(outline[(i + outline.length - 1) % outline.length]);
        signs(p, q, u, (prev[0] - p[0]) * u[0] + (prev[1] - p[1]) * u[1] > 0, 11);
      }
    }
    if (!poly) {
      for (const edge of r.wall_edges)
        for (const [a, z] of edge.seams) line(mapPoint(a), mapPoint(z), sky, Math.min(1.85, maxStroke));
      drawAnnotations(r.plan_details);
      return;
    }
    dimLabels.length = 0;
    for (const e of r.wall_edges) {
      const a = mapPoint(e.start),
        z = mapPoint(e.end),
        len = distance(a, z);
      const u = [(z[0] - a[0]) / len, (z[1] - a[1]) / len];
      for (const [s, t] of e.seams) {
        const c = mapPoint(s),
          d = mapPoint(t);
        line(c, d, sky, 2);
        signs(c, d, u, false);
      }
      dimensions(e.start, e.end, e.normal, e.offset, e.panels, !poly || e.panels.length > 1);
    }
    for (const { x, y, label, strong, angle } of dimLabels)
      text(label, [x, y], strong ? red : "#f6b7b1", strong ? 13 : 11, angle, true);
  }
  if (poly) {
    outline.forEach((p, i) => {
      const a = mapPoint(p);
      circle(a, drag?.i === i ? 7 : 5);
      text("P" + (i + 1), [a[0] + 13, a[1] - 12], mint, 11, 0, true);
    });
  }
}
let roofMode = "section";
function roofSection(r, frameOnly = false) {
  const section = r.roof_section;
  const { length, height, panel_thickness: t } = r.dims;
  const frame = (x, y, w, h, fill) => {
    const [sx, sy] = mapPoint([x, y + h]);
    ctx.fillStyle = fill;
    ctx.fillRect(sx, sy, w * scale, h * scale);
  };
  frame(0, 0, length, height, "#223c56");
  frame(t, t, length - 2 * t, height - 2 * t, "#0b192b");
  for (const piece of r.roof_pieces) {
    const b = bounds(piece.points);
    frame(b.x, 0, b.w, t, "#1c5265");
    frame(b.x, height - t, b.w, t, "#1c5265");
  }
  const visible = frameOnly
    ? {
        lines: section.lines.filter(([kind]) => ["outline", "lip", "seam"].includes(kind)),
        texts: section.texts.filter(([kind]) => kind === "joint"),
      }
    : section;
  drawAnnotations(visible, t * scale * 0.2);
}
// Dùng đúng tọa độ trong bản vẽ. Khi thu nhỏ, chỉ thu nét dấu theo tấm.
function drawJoint(symbol, point, em, angle) {
  const [x, y] = mapPoint(point);
  const radius = Math.min(7, em * scale * 0.43);
  const stroke = Math.min(1.65, radius * 0.64);
  if (symbol === "+" || angle === 0) line([x - radius, y], [x + radius, y], gold, stroke);
  if (symbol === "+" || angle === 90) line([x, y - radius], [x, y + radius], gold, stroke);
}
function drawAnnotations(section, maxStroke = Infinity) {
  const strokes = {
    outline: [white, Math.min(1.45, maxStroke)],
    lip: [white, Math.min(1.25, maxStroke)],
    seam: [sky, Math.min(1.85, maxStroke)],
    guide: ["#91666f", 0.82],
    dim: ["#c88285", 0.95],
    tick: [red, 1.35],
    inner: ["#899db0", 1],
  };
  for (const [kind, a, b] of section.lines) line(mapPoint(a), mapPoint(b), ...strokes[kind]);
  const colors = { inner: gold, name: mint, margin: mint, total: red, panel: "#f9c0b7" };
  for (const [kind, value, point, em, angle] of section.texts) {
    if (kind === "joint") {
      drawJoint(value, point, em, angle);
      continue;
    }
    const size = Math.min(26, em * scale);
    if (size >= 5.8)
      text(value.replace(".", ","), mapPoint(point), colors[kind], size, (-angle * Math.PI) / 180);
  }
}
function roof(r, b) {
  const gap = 80 / scale;
  const vertical = cw < 550 || b.w > 1.8 * b.h;
  const delta = vertical ? [0, -(b.h + gap)] : [b.w + gap, 0];
  for (const [i, parts] of [r.roof_pieces, r.floor_pieces].entries()) {
    const shift = ([x, y]) => [x + delta[0] * (i - 0.5), y + delta[1] * (i - 0.5)];
    for (const [j, p] of parts.entries()) {
      const vertices = p.points.map(shift).map(mapPoint);
      path(vertices, sky, j % 2 ? "#194167" : "#173451", 1.4);
      const at = mapPoint(shift(p.label || bounds(p.points).c));
      const size = bounds(vertices);
      if (size.w > 15 && size.h > 16) text(p.id, at, mint, 13);
      const widthText = fmt(p.width);
      if (size.w >= widthText.length * 6.5 + 5 && size.h > 60) {
        text(widthText, [at[0], at[1] + 18], white, 11);
      } else if (!r.is_polygon && size.w >= 17 && size.h > 95) {
        text(widthText, [at[0], at[1] + 29], white, 11, -Math.PI / 2);
      }
    }
    const mid = mapPoint(shift([b.c[0], b.y + b.h]));
    text((i ? "ĐÁY" : "NÓC") + "   " + parts.length + " tấm", [mid[0], mid[1] - 20], white, 13);
  }
}
function isoProject(p, h) {
  return [(p[0] - p[1]) * 0.8660254, (p[0] + p[1]) * 0.5 + h];
}
function iso(r, outline) {
  const h = r.dims.height;
  const project = (pt, z = 0) => mapPoint(isoProject(pt, z));
  const edges = [...r.wall_edges].sort(
    (a, b) => b.start[0] + b.start[1] + b.end[0] + b.end[1] - a.start[0] - a.start[1] - a.end[0] - a.end[1],
  );
  for (const e of edges) {
    if (e.normal[0] + e.normal[1] <= 0) continue;
    const { start: a, end: b } = e;
    path(
      [project(a), project(b), project(b, h), project(a, h)],
      white,
      e.normal[0] > 0.5 ? "#1e4666" : "#315e83",
    );
    for (const [p] of e.seams) line(project(p), project(p, h), sky, 1.2);
  }
  path(
    outline.map((p) => project(p, h)),
    white,
    "#28415c",
  );
  r.roof_pieces.forEach((p, i) =>
    path(
      p.points.map((v) => project(v, h)),
      sky,
      i % 2 ? "#3d708b" : "#35647d",
      1.15,
    ),
  );
  path(
    outline.map((p) => project(p, h)),
    white,
    null,
  );
}
function drawViewport() {
  if (!cw || !ch) return;
  ctx.clearRect(0, 0, cw, ch);
  const poly = mode === "poly",
    r = result?.is_polygon === poly ? result : null;
  $("penBar").hidden = sketch === null;
  $("edge_inputs_container").inert = sketch !== null;
  for (const id of ["addEdge", "straight", "tool_btn_pen"]) $(id).disabled = sketch !== null;
  $("undo").disabled = sketch !== null || !undo.length;
  $("lbl_zoom_level").textContent = Math.round(zoom * 100) + "%";
  const section = tab === "roof" && !poly && roofMode === "section" ? r?.roof_section : null;
  const side = tab === "iso" && !poly && isoMode === "side" && r;
  const details = tab === "plan" && !poly ? r?.plan_details : section;
  const chain = section?.chain.map((v) => String(v).replace(".", ",")).join(" + ");
  $("tip").textContent = section
    ? chain.length < 57
      ? "Nóc và đáy từ trái sang phải · " + chain + " mm"
      : "Đọc cả hai hàng từ trái sang phải. Phóng to để xem kích thước."
    : sketch
      ? "Chấm các góc, bấm lại điểm đầu để khép hình. Esc để hủy."
      : tab === "roof"
        ? "Mã tấm khớp bảng Excel. Số dưới mã là khổ phôi."
        : side
          ? "Mặt trước cắt qua nóc và đáy. Vách phải đọc từ trước ra sau."
          : tab === "iso"
            ? "Phối cảnh theo đường chia thực của từng vách và nóc."
            : poly
              ? "Kéo đỉnh để chỉnh hình. Lăn chuột để phóng to."
              : "Lăn chuột để thu phóng, kéo để di chuyển.";
  const overlay = $("overlay");
  overlay.hidden = true;
  const outline = poly
    ? points
    : r
      ? [
          [0, 0],
          [r.dims.length, 0],
          [r.dims.length, r.dims.width],
          [0, r.dims.width],
        ]
      : [];
  if (!outline.length || (!r && !sketch && tab !== "plan")) {
    text("Nhập kích thước hợp lệ để xem bản vẽ", [cw / 2, ch / 2], "#aac1db", 13);
    return;
  }
  const b = bounds(outline);
  if (!drag || drag.type !== "vertex") {
    center = b.c;
    const pad = poly ? 135 : 148;
    let fit = Math.min((cw - pad) / Math.max(100, b.w), (ch - pad) / Math.max(100, b.h));
    if (side) {
      const layout = sideLayout(r.dims, cw, ch, $("sideDims").checked);
      center = layout.center;
      fit = layout.fit;
    } else if (tab === "iso" && r) {
      const bounds3d = bounds(outline.flatMap((p) => [isoProject(p, 0), isoProject(p, r.dims.height)]));
      center = bounds3d.c;
      fit = Math.min((cw - 90) / bounds3d.w, (ch - 72) / bounds3d.h);
    } else if (details) {
      const [left, bottom, right, top] = details.bounds;
      center = [(left + right) / 2, (bottom + top) / 2];
      fit = Math.min((cw - 18) / (right - left), (ch - 16) / (top - bottom));
    } else if (tab === "roof") {
      fit =
        cw < 550 || b.w > 1.8 * b.h
          ? Math.min((cw - 74) / b.w, (ch - 170) / (2 * b.h))
          : Math.min((cw - 162) / (2 * b.w), (ch - 110) / b.h);
    }
    scale = Math.max(0.00001, fit * zoom);
  }
  const step = Math.max(19, scale * 500);
  const origin = mapPoint([0, 0]);
  for (let x = origin[0] % step; x < cw; x += step) line([x, 0], [x, ch], "#1b3048", 0.75);
  for (let y = origin[1] % step; y < ch; y += step) line([0, y], [cw, y], "#1b3048", 0.75);
  if (sketch) {
    $("closeShape").disabled = sketch.length < 3;
    $("backPoint").disabled = !sketch.length;
    if (!sketch.length) text("Bấm vào bản vẽ để đặt điểm đầu tiên", [cw / 2, ch / 2], mint, 14);
    sketch.forEach((p, i) => {
      const a = mapPoint(p);
      if (i) line(mapPoint(sketch[i - 1]), a, mint, 2);
      circle(a, i ? 4 : 7);
    });
    if (sketch.length && hover) {
      const a = mapPoint(sketch.at(-1)),
        b = mapPoint(hover);
      line(a, b, sky, 1.5);
      text(
        fmt(Math.round(distance(sketch.at(-1), hover))) + " mm",
        [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 12],
        white,
        12,
        0,
        true,
      );
    }
  } else if (tab === "plan") plan(outline, r);
  else if (section) roofSection(r);
  else if (tab === "roof") roof(r, b);
  else if (side) drawSideView(r, $("sideDims").checked);
  else iso(r, outline);
}
function resetView() {
  zoom = 1;
  pan = [0, 0];
  drawViewport();
}
function zoomBy(k, pt = [cw / 2, ch / 2]) {
  const old = zoom;
  zoom = Math.min(15, Math.max(0.3, zoom * k));
  pan = pan.map((v, i) => {
    const delta = pt[i] - (i ? ch : cw) / 2;
    return delta - ((delta - v) * zoom) / old;
  });
  drawViewport();
}
function initCanvasInteractions() {
  const pointer = (e) => {
    const rect = canvas.getBoundingClientRect();
    return [e.clientX - rect.left, e.clientY - rect.top];
  };
  const snap = (pt) => world(pt).map((x) => Math.round(x / 50) * 50);
  canvas.onwheel = (e) => {
    e.preventDefault();
    zoomBy(e.deltaY < 0 ? 1.15 : 1 / 1.15, pointer(e));
  };
  canvas.onpointerdown = (e) => {
    if (e.button !== 0 || !e.isPrimary) return;
    const pt = pointer(e);
    if (sketch !== null) {
      if (sketch.length >= 3 && distance(pt, mapPoint(sketch[0])) < 18) {
        endSketch(true);
        return;
      }
      if (sketch.length >= 100) {
        message("Đã đủ 100 đỉnh. Bấm Khép hình để hoàn tất.");
        return;
      }
      const next = snap(pt);
      if (
        !sketch.some((p) => distance(p, next) < 1) &&
        (!sketch.length || distance(pt, mapPoint(sketch.at(-1))) > 5)
      )
        sketch.push(next);
      hover = next;
      drawViewport();
      return;
    }
    canvas.setPointerCapture(e.pointerId);
    const i =
      mode === "poly" && tab === "plan" ? points.findIndex((p) => distance(pt, mapPoint(p)) < 14) : -1;
    drag = { type: i < 0 ? "pan" : "vertex", pt, i, old: pan.slice(), moved: false };
    canvas.style.cursor = "grabbing";
  };
  canvas.onpointermove = (e) => {
    const pt = pointer(e);
    if (sketch) {
      hover = snap(pt);
      drawViewport();
      return;
    }
    if (!drag) return;
    if (drag.type === "pan") pan = pt.map((v, i) => v - drag.pt[i] + drag.old[i]);
    else {
      if (!drag.moved) {
        if (distance(drag.pt, pt) < 3) return;
        remember();
        stopRequest();
        status("Đang chỉnh");
        drag.moved = true;
      }
      points[drag.i] = snap(pt);
      refreshEdges();
    }
    drawViewport();
  };
  canvas.onpointerup =
    canvas.onpointercancel =
    canvas.onlostpointercapture =
      () => {
        if (!drag) return;
        const changed = drag.moved;
        drag = null;
        canvas.style.cursor = "grab";
        if (changed) {
          renderEdgeInputs();
          updateAll(false, true);
        }
      };
  canvas.ondblclick = () => {
    if (sketch) endSketch(true);
    else resetView();
  };
  new ResizeObserver(() => {
    const ratio = window.devicePixelRatio || 1;
    cw = canvas.clientWidth;
    ch = canvas.clientHeight;
    canvas.width = Math.round(cw * ratio);
    canvas.height = Math.round(ch * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    drawViewport();
  }).observe(canvas);
}
