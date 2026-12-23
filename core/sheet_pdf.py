"""Bản vẽ A4 ngang gồm mặt bằng, nóc đáy, hình chiếu cạnh và khung tên."""

import io
from itertools import pairwise

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from core.polygon_pdf import draw_polygon_views
from core.roof_pdf import BOLD, FONT, register_fonts
from core.roof_section import build_plan_details, build_roof_section, number

PAGE = landscape(A4)
MARGIN = 16


def _plan(result, unit):
    view = build_plan_details(result, unit)
    d = result.dims
    for inset in (0, d.panel_thickness):
        x, y = d.length - inset, d.width - inset
        frame = [(inset, inset), (x, inset), (x, y), (inset, y), (inset, inset)]
        view["lines"].extend(("outline", a, b) for a, b in pairwise(frame))
    for chain in result.corners:
        view["lines"].extend(("lip", a, b) for a, b in pairwise(chain))
    for wall in result.wall_edges:
        view["lines"].extend(("seam", a, b) for a, b in wall["seams"])
    return view


def _fit(view, width, height):
    left, bottom, right, top = view["bounds"]
    return min(width / (right - left), height / (top - bottom))


def _render(pdf, view, center, scale, thickness):
    xmin, ymin, xmax, ymax = view["bounds"]
    x0 = center[0] - (xmin + xmax) / 2 * scale
    y0 = center[1] - (ymin + ymax) / 2 * scale

    def project(p):
        return x0 + p[0] * scale, y0 + p[1] * scale

    # Nét khung, mí và ngàm cùng thu theo bề dày thực của tấm trên giấy.
    cap = thickness * scale * 0.18
    widths = {
        "outline": min(0.77, cap),
        "lip": min(0.6, cap),
        "seam": min(0.66, cap),
        "guide": 0.26,
        "tick": 0.86,
    }
    for kind, a, b in view["lines"]:
        pdf.setLineWidth(widths.get(kind, 0.38))
        pdf.line(*project(a), *project(b))
    for kind, value, p, size, rotation in view["texts"]:
        x, y = project(p)
        font_size = size * scale
        if kind == "joint":
            value = "−" if value == "-" else value
            font_size *= 1.25
        elif kind == "inner":
            # Chừa chỗ ở giao điểm hai đường đo lọt lòng.
            label_width = stringWidth(value, BOLD, font_size)
            space = label_width / 2 + font_size * 0.3
            if rotation == 90:
                y += max(0, space - 0.08 * float(value) * scale)
            else:
                x += max(0, space - 0.13 * float(value) * scale)
        pdf.saveState()
        pdf.translate(x, y)
        pdf.rotate(rotation)
        if kind in ("margin", "panel"):
            # Chừa khoảng trắng để đường dóng không đè lên số đo tấm hẹp.
            span = stringWidth(value, BOLD, font_size)
            pdf.setFillGray(1)
            pdf.rect(-span / 2 - 0.6, -0.46 * font_size, span + 1.2, font_size * 0.94, fill=1, stroke=0)
            pdf.setFillGray(0)
        pdf.setFont(BOLD, font_size)
        pdf.drawCentredString(0, -0.34 * font_size, value)
        pdf.restoreState()


def _title(pdf, text, x, y, size, *, centered=False):
    width = stringWidth(text, BOLD, size)
    start = x - width / 2 if centered else x
    pdf.setFont(BOLD, size)
    pdf.drawString(start, y, text)
    pdf.setLineWidth(0.52)
    pdf.line(start, y - 0.22 * size, start + width, y - 0.22 * size)


def _block(pdf, lines, x, y, width, height, size, *, font=BOLD, centered=True):
    """Căn chữ trong một ô, ưu tiên xuống dòng trước khi thu cỡ chữ."""
    lines = [line.strip() for line in lines if line.strip()]
    if not lines:
        return
    while True:
        rows = [row for line in lines for row in simpleSplit(line, font, size, width)]
        longest = max(stringWidth(row, font, size) for row in rows)
        if len(rows) * size * 1.18 <= height and longest <= width:
            break
        size *= 0.94
    if centered and len(lines) == 1 and len(rows) > 1:
        # Cân dòng khi tên công ty dài để không bỏ lại một từ ở dòng cuối.
        for ratio in (0.95, 0.9, 0.85, 0.8, 0.75):
            balanced = simpleSplit(lines[0], font, size, width * ratio)
            if len(balanced) > len(rows):
                break
            rows = balanced
    pdf.setFont(font, size)
    draw = pdf.drawCentredString if centered else pdf.drawString
    for i, row in enumerate(rows):
        draw(x, y + ((len(rows) - 1) / 2 - i) * size * 1.18 - size * 0.34, row)


def _title_block(pdf, result):
    d = result.dims
    right = PAGE[0] - MARGIN
    left, middle, top = 418, 70, 151
    grid = [left, 557, 699, right]
    pdf.setLineWidth(0.5)
    for x in grid[:-1]:
        pdf.line(x, MARGIN, x, top)
    for y in (middle, top):
        pdf.line(left, y, right, y)
    for i, name in enumerate(("TÊN BẢN VẼ", "ĐƠN VỊ SẢN XUẤT", "ĐƠN VỊ ĐẶT HÀNG")):
        _title(pdf, name, grid[i] + 8, top - 14, 8.1)
        _title(pdf, "HOÀN THÀNH" if i == 0 else "XÁC NHẬN", grid[i] + 8, middle - 14, 8.1)
    dims = " × ".join(map(number, (result.roof_width, result.roof_length, d.height)))
    specs = [d.project_title or "KHO LẠNH", ("Bao " if result.is_polygon else "") + dims + " mm"]
    if d.panel_type.startswith("Panel EPS Dày "):
        specs.extend(["Sử dụng Panel EPS", f"Dày {number(d.panel_thickness)} mm   {d.density}"])
    else:
        specs.extend([d.panel_type, d.density])
    _block(pdf, specs, (left + grid[1]) / 2, 101, grid[1] - left - 10, 53, 9)
    _block(pdf, [d.company_name], (grid[1] + grid[2]) / 2, 101, grid[2] - grid[1] - 12, 52, 11)
    _block(pdf, [d.client_name], (grid[2] + right) / 2, 101, right - grid[2] - 12, 52, 12)
    _block(pdf, [d.date_str], (left + grid[1]) / 2, 33, grid[1] - left - 12, 26, 9)


def _notes(pdf, result):
    d = result.dims
    _title(pdf, "Ghi chú", 459, 235, 12)
    rows = []
    if d.drawing_note:
        rows.extend(d.drawing_note.split(" · "))
        if len(rows) > 1 and rows[0].casefold() == d.client_name.casefold().removeprefix("kl "):
            rows.pop(0)
    if "v chụp trong" not in d.drawing_note.casefold():
        rows.append(f"V chụp trong     {number(result.v_inside_length)} m")
    if "v chụp ngoài" not in d.drawing_note.casefold():
        rows.append(f"V chụp ngoài    {number(result.v_outside_length)} m")
    if d.use_bottom_u:
        rows.append(f"U chân kho      {result.u_length:g} m")
    _block(
        pdf,
        rows,
        459,
        199 if not result.warnings else 205,
        343,
        62 if not result.warnings else 45,
        10.5,
        centered=False,
    )
    if result.warnings:
        _block(pdf, result.warnings, 459, 168, 343, 24, 8, font=FONT, centered=False)


def _rect_views(pdf, result):
    d = result.dims
    unit = max(d.length / 18, d.width / 14, d.height / 13)
    plan = _plan(result, unit)
    section = build_roof_section(result, unit, names=False)
    side = build_roof_section(result, unit, side_view=True)
    # Cùng tỉ lệ để chiếu thẳng các đường chia từ mặt bằng xuống mặt cắt.
    scale = min(_fit(plan, 370, 219), _fit(section, 370, 219), _fit(side, 385, 264))
    _render(pdf, plan, (212, 412), scale, d.panel_thickness)
    _render(pdf, section, (212, 137), scale, d.panel_thickness)
    _render(pdf, side, (620, 391), scale, d.panel_thickness)


def export_sheet_pdf(result):
    """Tạo hồ sơ một trang trực tiếp từ hình học theo mm, độc lập với zoom của trình duyệt."""
    register_fonts()
    data = io.BytesIO()
    pdf = Canvas(data, pagesize=PAGE)
    d = result.dims
    pdf.setTitle("Bản vẽ kho lạnh · " + (d.client_name or d.project_title))
    pdf.setAuthor(d.company_name)
    pdf.setLineWidth(0.65)
    pdf.rect(MARGIN, MARGIN, PAGE[0] - 2 * MARGIN, PAGE[1] - 2 * MARGIN)
    _title(pdf, "MẶT BẰNG KHO", 212, 544, 23, centered=True)
    _title(pdf, "BỐ TRÍ NÓC ĐÁY", 212, 269, 23, centered=True)
    _title(pdf, "HÌNH CHIẾU CẠNH", 620, 544, 23, centered=True)

    if result.is_polygon:
        draw_polygon_views(pdf, result)
    else:
        _rect_views(pdf, result)
    _notes(pdf, result)
    _title_block(pdf, result)
    pdf.showPage()
    pdf.save()
    return data.getvalue()
