"use strict";
const $ = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const fmt = (n) => numberFormat.format(n);
const copyPoints = (points) => points.map((p) => p.slice());
const icons = {
  sheet: "M5 3h14v18H5z M5 9h14 M5 15h14 M12 9v12",
  save: "M12 2v13m-5-5 5 5 5-5M4 15v6h16v-6",
  rect: "M3 5h18v14H3z M8 5v14",
  poly: "M4 9 9 3h8l4 8-5 10H5z",
  shape: "M3 3h8v10h10v8H3z",
  ruler: "M2 16 16 2l6 6L8 22z M6 12l3 3m0-6 2 2m1-5 3 3",
  layers: "m2 7 10-5 10 5-10 5z M2 12l10 5 10-5M2 17l10 5 10-5",
  file: "M5 2h9l5 5v15H5z M14 2v6h5 M9 13h6m-6 4h6",
  list: "M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
  pen: "m3 16 13-13 5 5-13 13H3zM13 6l5 5",
  cube: "M3 7 12 2l9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10",
  refresh: "M20 10a8.5 8.5 0 1 0-1 7M20 4v6h-6",
  fit: "M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
};
document.querySelectorAll("[data-icon]").forEach((el) => {
  el.innerHTML =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
    icons[el.dataset.icon] +
    '"/></svg>';
});
const presets = [
  [2500, 3000, 2200, 75],
  [3000, 4000, 2500, 100],
  [4000, 6000, 3000, 100],
  [
    [0, 0],
    [4000, 0],
    [4000, 2000],
    [2000, 2000],
    [2000, 4000],
    [0, 4000],
  ],
  [
    [0, 0],
    [3000, -300],
    [4800, 1500],
    [3500, 3200],
    [1200, 2800],
    [0, 1200],
  ],
];
let mode = "rect",
  tab = "plan",
  points = [
    [0, 0],
    [3000, 0],
    [3000, 2500],
    [0, 2500],
  ];
let sketch = null,
  hover = null,
  result = null,
  approved = "",
  seq = 0,
  pending,
  controller,
  exporting = false;
const undo = [],
  savedKey = "kholanh_public_params";
const ids = {
  width: "w",
  length: "l",
  height: "h",
  panel_thickness: "thick",
  panel_std_width: "std_w",
  min_panel_width: "min_w",
  corner_offset: "corner",
  corner_direction: "corner_dir",
  density: "density",
  project_title: "title",
  client_name: "client",
  company_name: "company",
  date_str: "date",
  drawing_note: "note",
};
const numeric = ["w", "l", "h", "thick", "std_w", "min_w", "corner", "h_poly"];
const defaultLip = () =>
  ({ 50: 25, 75: 30, 100: 50, 125: 60, 150: 75, 175: 80, 200: 100 })[$("inp_thick").value];
function message(text = "") {
  $("notice").hidden = !text;
  $("notice").textContent = text;
}
function status(text, ok = false) {
  $("state").textContent = text;
  $("state").classList.toggle("ready", ok);
  $("pdfAll").disabled = $("dxf").disabled = $("excel").disabled = !ok || exporting || sketch !== null;
  $("pdf").disabled = $("dxf").disabled || !result?.roof_section;
}
function getParams() {
  const params = {
    mode,
    vertices: mode === "poly" ? copyPoints(points) : [],
    use_bottom_u: $("bottomU").checked,
    align_long_walls: mode === "rect" && $("alignLong").checked,
  };
  for (const [key, field] of Object.entries(ids)) {
    const name = mode === "poly" && field === "h" ? "h_poly" : field;
    const input = $("inp_" + name);
    if (mode === "poly" && ["w", "l", "corner"].includes(name)) continue;
    if (numeric.includes(name)) {
      if (!input.value || !Number.isFinite(Number(input.value)))
        throw Error("Vui lòng nhập " + input.parentNode.firstChild.textContent.toLowerCase() + ".");
      if (Math.abs(Number(input.value) * 10 - Math.round(Number(input.value) * 10)) > 1e-7)
        throw Error("Kích thước chỉ nhận tối đa một chữ số thập phân.");
      params[key] = Number(input.value);
    } else params[key] = input.value.trim();
  }
  if (
    mode === "poly" &&
    [...$("edge_inputs_container").querySelectorAll("input")].some((e) => !e.value || +e.value <= 0)
  )
    throw Error("Nhập chiều dài lớn hơn 0 cho mỗi cạnh.");
  return params;
}
function save(p) {
  try {
    localStorage.setItem(
      savedKey,
      JSON.stringify({
        ...p,
        polyVertices: points,
        rectHeight: $("inp_h").value,
        polyHeight: $("inp_h_poly").value,
        width: +$("inp_w").value,
        length: +$("inp_l").value,
        corner_offset: +$("inp_corner").value,
      }),
    );
    return true;
  } catch {
    return false;
  }
}
function load() {
  $("inp_date").value = new Date().toLocaleDateString("vi-VN");
  try {
    const p = JSON.parse(localStorage.getItem(savedKey));
    if (!p) return;
    for (const [k, f] of Object.entries(ids)) if (p[k] !== undefined) $("inp_" + f).value = p[k];
    $("inp_h").value = p.rectHeight || p.height || 2200;
    $("inp_h_poly").value = p.polyHeight || p.height || 2200;
    $("bottomU").checked = !!p.use_bottom_u;
    $("alignLong").checked = !!p.align_long_walls;
    if (
      Array.isArray(p.polyVertices) &&
      p.polyVertices.length >= 3 &&
      p.polyVertices.every((pt) => Array.isArray(pt) && pt.length === 2 && pt.every(Number.isFinite))
    ) {
      points = p.polyVertices.filter((pt, i, pts) => i === 0 || distance(pt, pts[i - 1]) > 0.01);
    }
    if (points.length >= 4 && distance(points[0], points.at(-1)) < 0.01) points.pop();
    if (points.length < 3)
      points = [
        [0, 0],
        [3000, 0],
        [3000, 2500],
        [0, 2500],
      ];
    if (p.mode === "poly") mode = "poly";
  } catch {}
}
function clearOutput() {
  result = null;
  for (const id of ["lbl_total_area", "lbl_panels_count", "lbl_inner_dims", "lbl_v_trim", "area_cut"])
    $(id).textContent = "—";
  $("tbl_cutting_body").replaceChildren();
  $("direction").textContent = "Kiểm tra thông số trước khi xuất.";
  $("trimHint").textContent = $("bomHint").textContent = $("roofCount").textContent = "";
  $("warnings").hidden = true;
  $("drawingNotice").hidden = true;
}
function fail(msg) {
  status("Cần kiểm tra");
  clearOutput();
  message(msg);
  if (/khổ tối thiểu/i.test(msg)) $("extra").open = true;
  drawViewport();
}
function stopRequest() {
  approved = "";
  seq++;
  clearTimeout(pending);
  controller?.abort();
}
function updateAll(fit = false, now = false) {
  stopRequest();
  message();
  if (sketch) {
    status("Đang vẽ");
    drawViewport();
    return;
  }
  status("Đang tính…");
  let p;
  try {
    p = getParams();
  } catch (e) {
    fail(e.message);
    return;
  }
  const token = seq;
  pending = setTimeout(
    async () => {
      controller = new AbortController();
      try {
        const body = JSON.stringify(p);
        const response = await fetch("/api/calculate", {
          method: "POST",
          body,
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
        });
        const data = await response.json();
        if (token !== seq) return;
        if (!response.ok)
          throw Error(
            typeof data.detail === "string" ? data.detail : "Kiểm tra các kích thước và số đỉnh đã nhập.",
          );
        if (!data.wall_edges || (!data.is_polygon && (!data.roof_section || !data.plan_details)))
          throw Error("Máy chủ đang chạy bản cũ. Mở lại bằng run_app.bat.");
        result = data;
        approved = body;
        renderSummary();
        if (fit) resetView();
        else drawViewport();
        status(save(p) ? "Đã lưu trên máy" : "Đã cập nhật", true);
      } catch (err) {
        if (token === seq)
          fail(
            err instanceof TypeError ? "Không kết nối được. Mở run_app.bat và bấm Tính lại." : err.message,
          );
      }
    },
    now ? 0 : 115,
  );
}
function renderSummary() {
  const r = result,
    d = r.dims;
  $("lbl_total_area").textContent = fmt(r.total_panel_area) + " m²";
  $("lbl_panels_count").textContent = r.total_panels_count + " tấm";
  $("lbl_inner_dims").textContent =
    fmt(r.inner_length) + " × " + fmt(r.inner_width) + " × " + fmt(r.inner_height);
  $("lbl_inner_dims").previousElementSibling.innerHTML =
    (r.is_polygon ? "Bao trong" : "Lọt lòng") + " <small>D × R × H</small>";
  $("lbl_v_trim").textContent = fmt(r.v_inside_length) + " / " + fmt(r.v_outside_length) + " m";
  $("direction").textContent = r.is_polygon
    ? "Cắt theo biên " + r.wall_edges.length + " cạnh. Mí giữa vách vuông góc với cạnh."
    : "Vách " +
      (r.effective_corner_direction === "length" ? "dài" : "rộng") +
      " chạy suốt. " +
      (d.corner_offset
        ? "Mí " + fmt(d.corner_offset) + " mm mỗi đầu, không tính thành tấm."
        : "Ghép phẳng, lùi " + fmt(d.panel_thickness) + " mm mỗi đầu.");
  if (d.align_long_walls) $("direction").textContent += " Hai vách dài cùng chiều.";
  $("drawingNotice").hidden = !d.drawing_note;
  $("drawingNotice").textContent = "Ghi chú hồ sơ · " + d.drawing_note;
  $("trimHint").textContent = d.use_bottom_u
    ? "U chân kho " + fmt(r.u_length) + " m. V tính theo trần và góc đứng."
    : "V tính theo trần, đáy và các góc đứng.";
  $("warnings").hidden = !r.warnings.length;
  $("warnings").textContent = r.warnings.join("\n");
  $("roofCount").textContent = r.roof_pieces.length + " tấm nóc · " + r.floor_pieces.length + " tấm đáy";
  $("area_cut").textContent = "Phôi " + fmt(r.cut_area) + " m²";
  const tbody = $("tbl_cutting_body");
  tbody.replaceChildren();
  function row(values) {
    const tr = tbody.insertRow();
    for (const v of values) tr.insertCell().textContent = v;
  }
  for (const e of r.wall_edges)
    row([
      e.name,
      e.panels.map((w) => fmt(w) + " × " + fmt(d.height)).join(" · "),
      e.panels.length,
      r.is_polygon
        ? "Theo góc P" + e.index + " trên DXF"
        : e.offset
          ? "Lùi " + fmt(e.offset) + " mm mỗi đầu"
          : "Vách suốt",
    ]);
  for (const [name, parts] of [
    ["Nóc", r.roof_pieces],
    ["Đáy", r.floor_pieces],
  ])
    row([
      name,
      parts.map((p) => p.id + " · " + fmt(p.width) + " × " + fmt(p.length)).join("   /   "),
      parts.length,
      r.is_polygon
        ? "Cắt theo biên DXF"
        : d.corner_offset
          ? "Mí biên " + fmt(d.corner_offset) + " mm"
          : "Ghép phẳng",
    ]);
  $("bomHint").textContent =
    (r.is_polygon
      ? "Vách theo thứ tự đỉnh. Nóc và đáy ghi kích thước phôi trước khi cắt theo biên. "
      : "Đọc nóc, đáy, vách trước và vách sau từ trái sang phải. Hai vách bên đọc từ trên xuống. ") +
    "Dự toán tính theo phủ bì. " +
    $("trimHint").textContent;
}
async function download(kind) {
  if (!approved || exporting || sketch) return;
  let body;
  try {
    body = JSON.stringify(getParams());
  } catch (e) {
    fail(e.message);
    return;
  }
  if (body !== approved) {
    updateAll(false, true);
    return;
  }
  const token = seq;
  exporting = true;
  status("Đang tạo tệp…");
  message();
  try {
    const resp = await fetch("/api/export-" + kind, {
      method: "POST",
      body,
      headers: { "Content-Type": "application/json" },
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => null);
      throw Error(
        typeof err?.detail === "string" ? err.detail : "Không thể xuất tệp. Hãy kiểm tra dữ liệu và thử lại.",
      );
    }
    const blob = await resp.blob();
    if (token !== seq) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download =
      resp.headers.get("Content-Disposition")?.match(/filename="([^"]+)"/)?.[1] ||
      "KhoLanh." + (kind === "excel" ? "xlsx" : kind === "pdf-all" ? "pdf" : kind);
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  } catch (e) {
    if (token === seq) message(e.message);
  } finally {
    exporting = false;
    if (approved) status("Đã cập nhật", true);
  }
}
function switchTab(next) {
  if (sketch !== null) {
    sketch = null;
    updateAll(false, true);
  }
  tab = next;
  $("roofTools").hidden = next !== "roof" || mode !== "rect";
  $("isoTools").hidden = next !== "iso" || mode !== "rect";
  hover = null;
  document
    .querySelectorAll("[data-tab]")
    .forEach((b) => b.classList.toggle("active", b.dataset.tab === next));
  resetView();
}
function setAppMode(next) {
  mode = next;
  sketch = null;
  hover = null;
  const poly = mode === "poly";
  $("panel_rect_dims").hidden = $("row_corner_settings").hidden = poly;
  $("panel_poly_dims").hidden = !poly;
  $("alignmentRow").hidden = poly;
  $("btn_mode_rect").classList.toggle("active", !poly);
  $("btn_mode_poly").classList.toggle("active", poly);
  clearOutput();
  renderEdgeInputs();
  switchTab("plan");
  updateAll(true, true);
}
function remember() {
  undo.push(copyPoints(points));
  if (undo.length > 60) undo.shift();
  $("undo").disabled = false;
}
function changePoints(next) {
  remember();
  points = next;
  renderEdgeInputs();
  updateAll(true, true);
}
function renderEdgeInputs() {
  const box = $("edge_inputs_container"),
    scroll = box.scrollTop;
  box.replaceChildren();
  $("undo").disabled = !undo.length;
  points.forEach((p, i) => {
    const row = document.createElement("div");
    row.className = "edge";
    const input = document.createElement("input");
    input.type = "number";
    input.step = "any";
    input.id = "inp_edge_" + i;
    input.setAttribute("aria-label", "Cạnh " + (i + 1));
    const remove = document.createElement("button");
    remove.textContent = "×";
    remove.disabled = points.length <= 3;
    remove.title = "Bỏ đỉnh P" + (i + 1);
    remove.onclick = () => changePoints(points.filter((_, j) => j !== i));
    row.append("Cạnh " + (i + 1), input, "mm", remove);
    box.append(row);
    let initial, changed;
    input.onfocus = () => {
      initial = copyPoints(points);
      changed = false;
    };
    input.oninput = () => {
      if (!input.value || +input.value <= 0) {
        updateAll();
        return;
      }
      if (!changed) {
        remember();
        changed = true;
      }
      const n = initial.length,
        j = (i + 1) % n,
        a = initial[i],
        b = initial[j];
      const length = distance(a, b);
      if (length < 0.01) {
        fail("Kéo điểm trùng ra xa hoặc xóa đỉnh trùng.");
        return;
      }
      const delta = b.map((v, k) => (v - a[k]) * (+input.value / length - 1));
      points = initial.map((pt, m) =>
        pt.map((v, k) => +(v + (!j ? (m === i ? -delta[k] : 0) : m > i ? delta[k] : 0)).toFixed(4)),
      );
      refreshEdges(i);
      updateAll(true);
    };
    input.onblur = () => {
      if (+input.value > 0) refreshEdges();
    };
  });
  refreshEdges();
  box.scrollTop = scroll;
}
function refreshEdges(skip = -1) {
  points.forEach((p, i) => {
    if (i !== skip) $("inp_edge_" + i).value = +distance(p, points[(i + 1) % points.length]).toFixed(1);
  });
}
function straightenOrthogonal() {
  const n = points.length,
    next = copyPoints(points);
  const axes = points.map(([x, y], i) => {
    const q = points[(i + 1) % n];
    return Math.abs(q[0] - x) > Math.abs(q[1] - y) ? 1 : 0;
  });
  if (axes.some((a, i) => a === axes[(i + 1) % n])) {
    message("Chỉ nắn được hình có cạnh ngang và dọc xen kẽ. Kéo góc gần đúng vị trí trước.");
    return;
  }
  axes.forEach((k, i) => {
    const j = (i + 1) % n;
    next[i][k] = next[j][k] = Math.round((points[i][k] + points[j][k]) / 2);
  });
  changePoints(next);
}
function startSketch() {
  switchTab("plan");
  stopRequest();
  sketch = [];
  hover = null;
  clearOutput();
  message();
  status("Đang vẽ");
  resetView();
}
function endSketch(confirm) {
  if (sketch === null) return;
  if (confirm && sketch.length < 3) {
    message("Cần ít nhất ba đỉnh khác nhau để khép hình.");
    return;
  }
  if (confirm) {
    remember();
    points = sketch;
    renderEdgeInputs();
  }
  sketch = null;
  hover = null;
  updateAll(true, true);
  drawViewport();
}
function bind() {
  for (const b of document.querySelectorAll("[data-preset]"))
    b.onclick = () => {
      const i = +b.dataset.preset,
        p = presets[i];
      $("alignLong").checked = b.id === "alignedWalls";
      if ($("alignLong").checked) $("bottomU").checked = false;
      $("inp_std_w").value = 1220;
      $("inp_min_w").value = 100;
      if (i > 2) {
        remember();
        points = copyPoints(p);
        $("inp_h_poly").value = 2200;
        $("inp_thick").value = 75;
        $("inp_corner").value = defaultLip();
        setAppMode("poly");
        return;
      }
      ["w", "l", "h", "thick"].forEach((key, j) => ($("inp_" + key).value = p[j]));
      $("inp_corner").value = defaultLip();
      $("inp_corner_dir").value = "auto";
      setAppMode("rect");
    };
  for (const b of document.querySelectorAll("[data-tab]")) b.onclick = () => switchTab(b.dataset.tab);
  $("pdf").onclick = () => download("pdf");
  $("pdfAll").onclick = () => download("pdf-all");
  for (const group of document.querySelectorAll(".viewSwitch")) {
    const views = group.querySelectorAll("button");
    for (const button of views)
      button.onclick = () => {
        if (button.dataset.roof) roofMode = button.dataset.roof;
        else {
          isoMode = button.dataset.iso;
          $("sideDimOption").hidden = isoMode !== "side";
        }
        for (const option of views) {
          option.classList.toggle("active", option === button);
          option.setAttribute("aria-pressed", String(option === button));
        }
        resetView();
      };
  }
  $("sideDims").onchange = resetView;
  for (const id of ["poly", "rect"]) $("btn_mode_" + id).onclick = () => setAppMode(id);
  document.querySelectorAll("aside input,aside select").forEach((el) => {
    el.addEventListener("input", () => {
      if (el.id === "inp_thick" && $("inp_corner").value !== "0") $("inp_corner").value = defaultLip();
      updateAll(["inp_w", "inp_l", "inp_h", "inp_h_poly"].includes(el.id));
    });
  });
  $("btn_update").onclick = () => updateAll(true, true);
  $("dxf").onclick = () => download("dxf");
  $("excel").onclick = () => download("excel");
  $("tool_btn_pen").onclick = startSketch;
  $("cancel").onclick = () => endSketch(false);
  $("closeShape").onclick = () => endSketch(true);
  $("backPoint").onclick = () => {
    sketch.pop();
    drawViewport();
  };
  $("straight").onclick = straightenOrthogonal;
  $("undo").onclick = () => {
    if (!undo.length) return;
    sketch = null;
    points = undo.pop();
    renderEdgeInputs();
    updateAll(true, true);
  };
  $("addEdge").onclick = () => {
    if (points.length >= 100) {
      message("Đã đủ 100 đỉnh. Xóa một đỉnh trước khi thêm cạnh mới.");
      return;
    }
    let idx = 0,
      max = 0;
    points.forEach((p, i) => {
      const len = distance(p, points[(i + 1) % points.length]);
      if (len > max) {
        idx = i;
        max = len;
      }
    });
    const a = points[idx],
      b = points[(idx + 1) % points.length];
    const next = copyPoints(points);
    next.splice(
      idx + 1,
      0,
      a.map((v, k) => (v + b[k]) / 2),
    );
    changePoints(next);
  };
  $("minus").onclick = () => zoomBy(0.8);
  $("plus").onclick = () => zoomBy(1.25);
  $("fit").onclick = resetView;
  document.addEventListener("keydown", (e) => {
    if (sketch !== null) {
      if (e.key === "Escape") endSketch(false);
      if (e.key === "Enter") endSketch(true);
    } else if (e.key === "Enter" && e.target.tagName === "INPUT") updateAll(true, true);
  });
}
load();
bind();
initCanvasInteractions();
setAppMode(mode);
function openViewFromLink() {
  if (location.hash === "#noc-day") {
    switchTab("roof");
    if (mode === "rect" && roofMode !== "section") document.querySelector('[data-roof="section"]').click();
  } else if (location.hash === "#3d") {
    switchTab("iso");
    if (mode === "rect" && isoMode !== "side") document.querySelector('[data-iso="side"]').click();
  }
}
window.addEventListener("hashchange", openViewFromLink);
openViewFromLink();
