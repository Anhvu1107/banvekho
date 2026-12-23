"use strict";

let isoMode = "side";

// Hình chiếu xiên. Giữ nguyên mặt XZ, trục Y lùi lên 30°.
const depthX = Math.sqrt(3) / 2;
function sideProject(x, y, z) {
  return [x + depthX * y, z + 0.5 * y];
}

function sideUnit(w, h) {
  return Math.max(10, Math.min(15, w / 39, h / 28));
}

function sideLayout(d, w, h, measured) {
  const [width, height] = sideProject(d.length, d.width, d.height);
  const u = sideUnit(w, h);
  const pad = (measured ? 9.6 : 3) * u;
  const fit = Math.max(0.00001, Math.min((w - pad) / width, (h - pad) / height));
  // Dành thêm chỗ phía dưới cho đường kích thước tổng.
  return { center: [width / 2, height / 2 - (measured ? (0.5 * u) / fit : 0)], fit };
}

function rightWallProfile(r) {
  const edge = r.wall_edges.find((e) => e.normal[0] === -1);
  // Mặt bằng đọc vách phải từ sau ra trước. Trên hình chiếu đọc theo chiều ngược lại.
  const panels = edge.start[1] > edge.end[1] ? [...edge.panels].reverse() : edge.panels;
  return { panels, margin: edge.offset, seams: edge.seams.map(([p]) => p[1]) };
}

function drawSideView(r, measured) {
  const { length: l, width: w, height: h, panel_thickness: t } = r.dims;
  const wall = rightWallProfile(r);
  const at = (x, y, z) => mapPoint(sideProject(x, y, z));
  const stroke = Math.min(1.4, t * scale * 0.2);

  // Kéo đúng các đường mí trên mặt cắt lên nóc để hai hình luôn trùng nhau.
  const roof = [at(0, 0, h), at(l, 0, h), at(l, w, h), at(0, w, h)];
  const right = [at(l, 0, 0), at(l, w, 0), at(l, w, h), at(l, 0, h)];
  path(roof, white, "#305771", stroke);
  for (const [kind, [x, z]] of r.roof_section.lines) {
    if (z !== h || (kind !== "seam" && kind !== "lip")) continue;
    line(at(x, 0, h), at(x, w, h), kind === "lip" ? white : sky, stroke);
  }
  path(right, white, "#1b3956", stroke);
  for (const y of wall.seams) line(at(l, y, 0), at(l, y, h), sky, stroke);
  if (wall.margin) {
    for (const y of [wall.margin, w - wall.margin]) line(at(l, y, 0), at(l, y, h), white, stroke * 0.85);
  }
  roofSection(r, true);
  if (!measured) return;

  const u = sideUnit(cw, ch);
  const lip = r.dims.corner_offset;
  const depth = -Math.PI / 6;
  sideRuler(at(0, 0, 0), h, -Math.PI / 2, 1, u);
  sideRuler(at(0, 0, h), w, depth, 1, u);
  sideRuler(at(0, w, h), l, 0, 1, u, { panels: r.roof_length_panels, margin: lip, total: false });
  sideRuler(at(0, 0, 0), l, 0, -1, u, { panels: r.floor_length_panels, margin: lip });
  sideRuler(at(l, 0, 0), w, depth, -1, u, wall);

  // Hai kích thước lọt lòng lấy theo cùng mặt cắt với hình Nóc / đáy.
  const innerLength = l - 2 * t;
  const innerHeight = h - 2 * t;
  const em = Math.min(u, (innerLength * scale) / 7, (innerHeight * scale) / 5.6);
  if (em >= 7) {
    const x = 0.37,
      z = 0.42;
    sideRuler(at(t, 0, t + innerHeight * z), innerLength, 0, 0, em, { cross: x });
    sideRuler(at(t + innerLength * x, 0, t), innerHeight, -Math.PI / 2, 0, em, { cross: z });
  }
}

// Mỗi thước có trục riêng, gồm đường dóng, gạch chéo và nhãn đặt song song với cạnh.
// Các khoảng chia lấy theo mm. Khoảng cách đến chữ và gạch chéo tính theo màn hình.
function sideRuler(start, span, angle, side, u, options = {}) {
  const { panels = [], margin = 0, total = true, cross = 0 } = options;
  const ax = Math.cos(angle),
    ay = Math.sin(angle);
  const at = (s, d) => [start[0] + ax * s + ay * d, start[1] + ay * s - ax * d];
  const end = span * scale;
  const inner = side === 0;
  const gap = side * 2.35 * u;
  const outer = side * (panels.length ? 4.35 : 2.85) * u;
  const stroke = inner ? "#91a8bb" : "#c88285";
  const number = (v) => String(+v.toFixed(1)).replace(".", ",");
  function tick(s, d, radius = u * 0.23) {
    line(at(s - radius, d - radius), at(s + radius, d + radius), inner ? white : red, 1.35);
  }
  function guide(s, d) {
    line(at(s, side * 0.3 * u), at(s, d + side * u * 0.28), "#926b77", 0.85);
  }
  if (total) {
    line(at(-0.35 * u, outer), at(end + 0.35 * u, outer), stroke, 0.95);
    for (const s of [0, end]) {
      if (!inner) guide(s, outer);
      tick(s, outer);
    }
    const label = number(span);
    const space = label.length * 0.62 + 0.8;
    const size = Math.min(u, (end * (1 - cross)) / space);
    // Giữ cả nhãn lọt lòng cách đường đo vuông góc, kể cả lúc thu nhỏ.
    const pos = Math.max(end / 2, end * cross + (size * space) / 2);
    if (size >= 7) text(label, at(pos, outer + 0.78 * u), inner ? gold : red, size, angle);
  }
  if (!panels.length) return;

  line(at(-0.35 * u, gap), at(end + 0.35 * u, gap), stroke, 0.95);
  for (const s of [0, end]) {
    if (!total) guide(s, gap);
    tick(s, gap, margin ? Math.min(u * 0.2, margin * scale * 0.35) : u * 0.23);
  }
  const inset = margin * scale;
  if (margin) {
    for (const s of [inset, end - inset]) {
      guide(s, gap);
      tick(s, gap, Math.min(u * 0.2, inset * 0.35));
      // Dời số đo mí ra khỏi khoảng hẹp, tách hai số ở góc chung của đáy và vách.
      const x = side > 0 ? (s === inset ? -u : end + u) : s;
      text(number(margin), at(x, gap + side * u * 0.76), mint, u * 0.88, angle, true);
    }
  }
  let pos = inset;
  for (const [i, width] of panels.entries()) {
    const len = width * scale;
    const label = number(width);
    const size = Math.min(0.95 * u, len / (label.length * 0.62 + 0.15));
    if (size >= 7) text(label, at(pos + len / 2, gap + u * 0.74), "#f9c0b7", size, angle);
    pos += len;
    if (i + 1 < panels.length) {
      guide(pos, gap);
      tick(pos, gap);
    }
  }
}
