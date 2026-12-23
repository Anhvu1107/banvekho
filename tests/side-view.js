"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const rooms = JSON.parse(fs.readFileSync(0, "utf8"));
const labels = [],
  strokes = [];
const scene = {
  document: { getElementById: () => ({ getContext: () => ({ fillRect() {} }) }) },
  recordText: (value, point, color, size, angle) => labels.push({ value, point, color, size, angle }),
  recordLine: (a, b, color) => strokes.push({ a, b, color }),
};
const source = ["view", "side-view"].map((name) => fs.readFileSync("static/js/" + name + ".js", "utf8"));
vm.runInNewContext(
  source.join("\n") +
    `
  line = recordLine;
  text = recordText;
  path = () => {};
  function render(room, width, height, measured, factor) {
    cw = width;
    ch = height;
    const layout = sideLayout(room.dims, cw, ch, measured);
    center = layout.center;
    scale = layout.fit * factor;
    drawSideView(room, measured);
  }
`,
  scene,
);

const [x, z] = scene.sideProject(3000, 2500, 2200);
assert.equal(z, 3450);
assert.ok(Math.abs(x - 5165.06351) < 0.001);
for (const room of rooms) {
  const wall = scene.rightWallProfile(room);
  const positions = [];
  let y = wall.margin;
  for (const width of wall.panels.slice(0, -1)) positions.push((y += width));
  assert.deepEqual(
    positions,
    [...wall.seams].sort((a, b) => a - b),
  );
  for (const [w, h, measured, factor] of [
    [866, 456, true, 1],
    [332, 310, true, 1],
    [866, 456, true, 0.8],
    [866, 456, false, 1],
  ]) {
    labels.length = strokes.length = 0;
    scene.render(room, w, h, measured, factor);
    for (const [a, b] of [...labels.map((item) => item.point), ...strokes.flatMap((s) => [s.a, s.b])]) {
      assert.ok(a >= 0 && a <= w && b >= 0 && b <= h, "Tọa độ ngoài khung " + [a, b]);
    }
    const joints = room.roof_section.texts.filter(([kind]) => kind === "joint");
    const bars = strokes.filter((s) => s.color === "#ffd281");
    assert.equal(bars.length, joints.length * 1.5);
    for (const [, symbol, point] of joints) {
      const [x, y] = scene.mapPoint(point);
      const centered = bars.filter(
        ({ a, b }) => Math.hypot((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y) < 1e-6,
      );
      assert.equal(centered.length, symbol === "+" ? 2 : 1);
    }
    const seams = strokes.filter((s) => s.color === "#56dbfa");
    for (const [kind, [x, z]] of room.roof_section.lines) {
      const { height, width } = room.dims;
      if (kind !== "seam" || z !== height) continue;
      const front = scene.mapPoint([x, height]);
      const back = scene.mapPoint(scene.sideProject(x, width, height));
      assert.ok(
        seams.some(
          ({ a, b }) => a[0] === front[0] && a[1] === front[1] && b[0] === back[0] && b[1] === back[1],
        ),
      );
    }
    if (!measured) assert.equal(labels.length, 0);
    else if (room === rooms[0]) {
      const values = labels.map((label) => label.value);
      for (const [value, count] of Object.entries({
        30: 6,
        500: 2,
        1220: 6,
        2050: 1,
        2200: 1,
        2500: 2,
        2850: 1,
        3000: 1,
      }))
        assert.equal(values.filter((v) => v === value).length, count, value);
    }
  }
}
