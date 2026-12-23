"""Xuất mặt cắt nóc và đáy thành một trang A4 ngang có thể in trực tiếp."""

import io
import os
from collections import Counter
from pathlib import Path
from threading import Lock

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from core.roof_section import build_roof_section, number

FONT, BOLD = "KhoLanh", "KhoLanhBold"
INK, MUTED, ACCENT = "#132d47", "#496078", "#006b6c"
_font_lock = Lock()


def register_fonts():
    with _font_lock:
        if FONT in pdfmetrics.getRegisteredFontNames() and BOLD in pdfmetrics.getRegisteredFontNames():
            return
        for folder, name, bold in (
            (Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts", "arial.ttf", "arialbd.ttf"),
            (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
            (Path("/System/Library/Fonts/Supplemental"), "Arial.ttf", "Arial Bold.ttf"),
        ):
            if (folder / name).exists() and (folder / bold).exists():
                pdfmetrics.registerFont(TTFont(FONT, str(folder / name)))
                pdfmetrics.registerFont(TTFont(BOLD, str(folder / bold)))
                return
        raise FileNotFoundError("Cần phông chữ Arial hoặc DejaVu Sans để xuất PDF tiếng Việt.")


def export_roof_pdf(r):
    if r.is_polygon:
        raise ValueError("Mặt cắt nóc đáy áp dụng cho kho chữ nhật.")
    register_fonts()
    d = r.dims
    data = io.BytesIO()
    width, height = landscape(A4)
    pdf = Canvas(data, pagesize=(width, height))
    pdf.setTitle("Bố trí nóc đáy · " + (d.client_name or d.project_title))
    pdf.setAuthor(d.company_name)
    pdf.setLineCap(1)

    def rule(x, y, x2, y2, color="#c7d3df", stroke=0.62):
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(stroke)
        pdf.line(x, y, x2, y2)

    def put(x, y, value, size=10, color=INK, bold=False, align="left", limit=None):
        font = BOLD if bold else FONT
        if limit:
            size *= min(1, limit / max(1, pdfmetrics.stringWidth(value, font, size)))
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        {"left": pdf.drawString, "center": pdf.drawCentredString, "right": pdf.drawRightString}[align](
            x, y, value
        )

    pad, split = 25, width - 248
    put(pad, height - 33, d.company_name or "CAD KHO LẠNH", 9, ACCENT, True, limit=480)
    put(pad, height - 67, "BỐ TRÍ NÓC ĐÁY", 24, INK, True)
    put(
        width - pad,
        height - 39,
        "  ·  ".join(filter(None, (d.project_title, d.client_name))),
        13,
        INK,
        True,
        "right",
        310,
    )
    put(
        width - pad,
        height - 62,
        "  /  ".join(filter(None, ("Mặt cắt dọc", "Đơn vị mm", d.date_str))),
        10,
        MUTED,
        False,
        "right",
        300,
    )
    rule(pad, height - 84, width - pad, height - 84, INK, 1.3)
    rule(split, 60, split, height - 84)
    rule(pad, 60, width - pad, 60, INK, 0.95)

    section = build_roof_section(r)
    xmin, ymin, xmax, ymax = section["bounds"]
    factor = min((split - pad - 18) / (xmax - xmin), (height - 164) / (ymax - ymin))
    center_x = (pad + split) / 2
    center_y = (height - 24) / 2

    def point(p):
        return center_x + (p[0] - (xmin + xmax) / 2) * factor, center_y + (
            p[1] - (ymin + ymax) / 2
        ) * factor

    # Giữ phần giữa tấm đủ thoáng cho dấu ngàm khi thu bản vẽ vào trang A4.
    max_stroke = d.panel_thickness * factor * 0.2
    for kind, a, b in section["lines"]:
        color, stroke = {
            "outline": (INK, min(1.34, max_stroke)),
            "lip": (INK, min(1.1, max_stroke)),
            "seam": (ACCENT, min(1.15, max_stroke)),
            "tick": (INK, 0.98),
            "guide": ("#8192a2", 0.48),
        }.get(kind, (MUTED, 0.67))
        rule(*point(a), *point(b), color, stroke)
    for kind, value, p, size, rotation in section["texts"]:
        pdf.saveState()
        pdf.translate(*point(p))
        pdf.rotate(rotation)
        font_size = size * factor
        if kind == "joint":
            value = "−" if value == "-" else value
            font_size = min(12, font_size)
        put(
            0,
            -font_size * 0.34,
            value,
            font_size,
            ACCENT if kind in ("joint", "name", "margin") else INK,
            True,
            "center",
        )
        pdf.restoreState()

    x, right = split + 19, width - pad
    put(x, 482, "KÍCH THƯỚC KHO", 10, ACCENT, True)
    for i, (key, value) in enumerate(
        (
            ("Rộng × dài × cao", " × ".join(map(number, (d.width, d.length, d.height)))),
            ("Lọt lòng D × H", " × ".join(map(number, (r.inner_length, r.inner_height)))),
            ("Dày panel", number(d.panel_thickness)),
            ("Khổ chuẩn", number(d.panel_std_width)),
            ("Mí mỗi đầu", number(d.corner_offset)),
        )
    ):
        y = 456 - 22 * i
        put(x, y, key, 9.2, MUTED)
        put(right, y, value, 10, INK, True, "right", 122)
    rule(x, 352, right, 352)
    put(x, 330, "BẢNG CẮT NÓC VÀ ĐÁY", 10, ACCENT, True)
    put(x, 309, "Khổ × dài (mm)", 9.2, MUTED)
    put(right - 51, 309, "Nóc", 9.2, MUTED, False, "right")
    put(right, 309, "Đáy", 9.2, MUTED, False, "right")
    for i, (w, count) in enumerate(Counter(r.roof_length_panels).items()):
        y = 287 - i * 20
        put(x, y, number(w) + " × " + number(d.width), 10, INK, True)
        for pos in (right - 51, right):
            put(pos, y, str(count), 10, INK, True, "right")
    rule(x, 221, right, 221)
    n = len(r.roof_pieces)
    put(x, 201, f"{n} tấm nóc  +  {n} tấm đáy", 11, INK, True, limit=195)
    put(x, 181, f"{d.panel_type}   ·   {d.density}", 9.5, MUTED, limit=201)
    put(x, 153, "GHI CHÚ", 10, ACCENT, True)
    put(x, 131, "Mí biên không tính thành tấm." if d.corner_offset else "Hai đầu ghép phẳng.", 9.7)
    if n > 1:
        put(x, 110, "Nóc   + | −               Đáy   − | +", 10.8, INK, True)
    if d.drawing_note:
        put(x, 88, d.drawing_note, 9.5, INK, True, limit=202)
    else:
        put(x, 88, "Đọc cả hai hàng từ trái sang phải.", 9.7)
    note = (
        " ".join(r.warnings)
        or "Kích thước ghi bằng mm. Kiểm tra chiều ngàm và kích thước thực tế trước khi cắt."
    )
    put(pad, 32, note, 9.6, "#934417" if r.warnings else MUTED, bool(r.warnings), limit=690)
    put(width - pad, 32, "01  /  01", 9, INK, True, "right")
    pdf.showPage()
    pdf.save()
    return data.getvalue()
