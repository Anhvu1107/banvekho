"""
calculator.py - Cold Room Modular Partitioning & BOM Calculator
Hỗ trợ 2 Chế độ:
1. Chế độ Chữ Nhật Chuẩn (Rectangular Cold Room)
2. Chế độ Đa Giác / Méo Tự Do (Arbitrary Polygonal / Multi-edge Cold Room)

Quy tắc xưởng áp dụng đồng bộ:
- Khổ tấm chuẩn: 1220mm (hoặc tùy chọn)
- Ưu tiên tấm nguyên 1220mm ở giữa
- Tấm chẻ ưu tiên 620mm ở đầu, phần dồn ở đầu kia khi có phần dư nhỏ
- Ngàm âm dương (+) (-) liên hoàn khép kín toàn bộ chu vi
"""

import math
from dataclasses import dataclass, field
from typing import Any

from shapely import maximum_inscribed_circle
from shapely.geometry import Polygon, box


@dataclass
class ColdRoomDimensions:
    width: float = 2500.0  # Rộng R (mm)
    length: float = 3000.0  # Dài D (mm)
    height: float = 2200.0  # Cao H (mm)
    panel_thickness: float = 75.0  # Chiều dày panel (mm)
    panel_std_width: float = 1220.0  # Khổ rộng tấm chuẩn (mm)
    min_panel_width: float = 100.0  # Chiều rộng tấm tối thiểu (mm)
    max_panel_length: float = 6000.0  # Chiều dài tấm tối đa (mm) - 6m
    corner_offset: float = 30.0  # Mí góc khớp ghép (mm) (0 = Không cắt ngàm / Ghép phẳng)
    corner_direction: str = (
        "auto"  # "auto" (Tự động thông minh), "length" (Chiều Dài), "width" (Chiều Rộng)
    )
    density: str = "14/16 kg/m3"
    panel_type: str = "Panel EPS Dày 75 mm"
    company_name: str = ""
    client_name: str = ""
    project_title: str = "KHO LẠNH"
    date_str: str = ""

    # Chế độ Đa Giác / Méo
    mode: str = "rect"  # "rect" hoặc "poly"
    vertices: list[tuple[float, float]] = field(default_factory=list)
    use_bottom_u: bool = False  # Dùng U thay cho V tại chân kho
    align_long_walls: bool = False
    drawing_note: str = ""


@dataclass
class CalculationResult:
    dims: ColdRoomDimensions
    inner_width: float
    inner_length: float
    inner_height: float
    effective_corner_direction: str  # "length" hoặc "width"

    # Chia modul tấm vách (Dọc & Ngang) cho kho chữ nhật
    wall_length_panels: list[float]  # Chi tiết từng tấm vách dọc (Vách sau)
    wall_length_panels_front: list[float] = field(
        default_factory=list
    )  # Chi tiết từng tấm vách dọc (Vách trước - SO LE)
    wall_width_panels: list[float] = field(
        default_factory=list
    )  # Chi tiết từng tấm vách ngang (Vách trái)
    wall_width_panels_right: list[float] = field(
        default_factory=list
    )  # Chi tiết từng tấm vách ngang (Vách phải - SO LE)

    # Chia modul Nóc / Đáy
    roof_width: float = 0.0  # Chiều rộng nóc (mm)
    roof_length: float = 0.0  # Chiều dài nóc (mm)
    roof_inner_w: float = 0.0  # Lọt lòng rộng nóc
    roof_inner_l: float = 0.0  # Lọt lòng dài nóc
    roof_length_panels: list[float] = field(default_factory=list)  # Chi tiết chia tấm trần (Nóc)
    floor_length_panels: list[float] = field(default_factory=list)  # Đọc từ trái sang phải trên mặt cắt

    # Dữ liệu cho Kho Đa Giác / Méo
    is_polygon: bool = False
    polygon_vertices: list[tuple[float, float]] = field(default_factory=list)
    polygon_inner_vertices: list[tuple[float, float]] = field(default_factory=list)
    polygon_edges: list[dict[str, Any]] = field(default_factory=list)

    # Cảnh báo kỹ thuật
    needs_roof_suspension: bool = False
    needs_splice_wall: bool = False
    needs_splice_roof: bool = False

    # Bóc tách khối lượng (BOM)
    total_panel_area: float = 0.0
    v_inside_length: float = 0.0
    v_outside_length: float = 0.0
    total_panels_count: int = 0

    # Tọa độ mặt bằng thống nhất cho web và DXF (X = dài, Y = rộng).
    wall_edges: list = field(default_factory=list)
    corners: list = field(default_factory=list)
    roof_pieces: list = field(default_factory=list)
    floor_pieces: list = field(default_factory=list)
    wall_area: float = 0
    face_area: float = 0
    cut_area: float = 0
    u_length: float = 0
    warnings: list = field(default_factory=list)


def split_dimension_smart(total_len: float, std_w: float = 1220, min_w: float = 100) -> list[float]:
    """Chia theo đơn vị 0,1 mm. Giữ nhiều tấm nguyên nhất có thể."""
    total, width, low = (round(v * 10) for v in (total_len, std_w, min_w))
    if width <= 0 or not 0 <= low <= width:
        raise ValueError("Khổ tối thiểu phải nằm trong khoảng từ 0 đến khổ chuẩn.")
    count = (total + width - 1) // width
    if total <= 0 or total < count * low:
        raise ValueError(
            f"Không chia được đoạn {total_len:g} mm với khổ {min_w:g}–{std_w:g} mm. Hãy giảm khổ tối thiểu."
        )
    rem = total % width
    if not rem:
        return [width / 10] * count
    if rem >= low:
        return [rem / 10] + [width / 10] * (count - 1)
    # Bớt dần số tấm nguyên cho tới khi phần còn lại chia được.
    n = max(2, (width - rem + width - low - 1) // (width - low))
    combined = (n - 1) * width + rem
    a = 6200 if width == 12200 else width // 2
    if n == 2 and low <= a <= width and low <= combined - a <= width:
        ends = [a, combined - a]
    else:
        each, extra = divmod(combined, n)
        ends = [each + int(i < extra) for i in range(n)]
    return [v / 10 for v in [ends[0], *([width] * (count - n)), *ends[1:]]]


def calc_polygon_signed_area(points):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(points, points[1:] + points[:1])) / 2


def calc_polygon_area(points):
    return abs(calc_polygon_signed_area(points))


def polygon_inner_offset_robust(points, t):
    """Giao hai đường song song cách đều t. Từ chối góc làm mất vách."""
    sign = 1 if calc_polygon_signed_area(points) > 0 else -1
    normals = []
    for a, b in zip(points, points[1:] + points[:1]):
        length = math.dist(a, b)
        if length < 0.1:
            raise ValueError("Có hai đỉnh trùng nhau. Hãy bỏ đỉnh thừa.")
        normals.append((sign * (a[1] - b[1]) / length, sign * (b[0] - a[0]) / length))
    inner = []
    for i, (x, y) in enumerate(points):
        a, b = normals[i - 1], normals[i]
        div = 1 + a[0] * b[0] + a[1] * b[1]
        if div < 1e-8:
            raise ValueError(f"Góc P{i + 1} quá nhọn. Hãy chỉnh lại hai cạnh kề.")
        inner.append((x + t * (a[0] + b[0]) / div, y + t * (a[1] + b[1]) / div))
    shape, inset = Polygon(points), Polygon(inner)
    expected = shape.buffer(-t, join_style="mitre", mitre_limit=1e5)
    if (
        expected.is_empty
        or not inset.is_valid
        or not shape.contains(inset)
        or expected.symmetric_difference(inset).area > 0.01
    ):
        raise ValueError("Vách trong bị chồng hoặc mất góc. Hãy mở rộng đoạn hẹp hoặc giảm độ dày.")
    return inner


def _split(d, span, label):
    try:
        return split_dimension_smart(span, d.panel_std_width, d.min_panel_width)
    except ValueError as e:
        raise ValueError(f"{label} – {e}") from e


def _edge(index, name, a, b, panels, inward, t, offset=0):
    length = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    seams = []
    pos = offset
    for width in panels[:-1]:
        pos += width
        x, y = a[0] + ux * pos, a[1] + uy * pos
        seams.append(((x, y), (x + t * inward[0], y + t * inward[1])))
    return {
        "index": index,
        "name": name,
        "start": a,
        "end": b,
        "length": round(length, 1),
        "angle_deg": round(math.degrees(math.atan2(uy, ux)), 1),
        "panels": panels,
        "panel_count": len(panels),
        "offset": offset,
        "normal": inward,
        "seams": seams,
    }


def _layout_rect(d):
    """Đầu vách ngắn lùi theo mí hoặc lùi cả chiều dày khi ghép phẳng."""
    options = []
    errors = []
    lip = d.corner_offset or d.panel_thickness
    for direction in ("length", "width"):
        if d.corner_direction not in ("auto", direction):
            continue
        dx, dy = (0, lip) if direction == "length" else (lip, 0)
        try:
            long = _split(d, d.length - 2 * dx, "Vách dài")
            short = _split(d, d.width - 2 * dy, "Vách rộng")
        except ValueError as exc:
            errors.append(exc)
            continue
        # Ưu tiên giữ một vách tròn tấm, rồi ít tấm chẻ và nhiều tấm chuẩn.
        standard = d.panel_std_width
        intact = sum(all(p == standard for p in row) for row in (long, short))
        full = (long + short).count(standard)
        score = (intact, full - len(long) - len(short), full)
        options.append((score, direction, long, short, dx, dy))
    if not options:
        raise errors[0]
    return max(options, key=lambda o: o[0])[1:]


def _pieces(shape, widths, margin, label, d):
    """Cắt dải theo trục X. Một dải qua kho lõm có thể thành nhiều phôi."""
    x, y, right, top = shape.bounds
    x += margin
    pieces = []

    def polygons(g):
        if g.geom_type == "Polygon":
            if g.area > 1e-6:
                yield g
        elif hasattr(g, "geoms"):
            for part in g.geoms:
                yield from polygons(part)

    for i, width in enumerate(widths):
        end = right - margin if i == len(widths) - 1 else x + width
        clipped = shape.intersection(box(x, y, end, top))
        for piece in sorted(polygons(clipped), key=lambda p: p.bounds[1]):
            left, bottom, r, high = piece.bounds
            w = round(r - left, 1)
            if w < d.min_panel_width or w <= 0 or round(high - bottom, 1) <= 0:
                raise ValueError(
                    f"{label} có mảnh rộng {w:g} mm. Hãy giảm khổ tối thiểu hoặc chỉnh biên."
                )
            label_pos = (
                ((left + r) / 2, (bottom + high) / 2)
                if piece.equals(box(*piece.bounds))
                else maximum_inscribed_circle(piece, tolerance=1).coords[0]
            )
            pieces.append(
                {
                    "label": label_pos,
                    "id": f"{label}{len(pieces) + 1}",
                    "width": w,
                    "length": round(high - bottom, 1),
                    "points": list(piece.exterior.coords)[:-1],
                    "area": piece.area / 1e6,
                }
            )
        x = end
    return pieces


def _finish(r, perimeter, area, margin=0):
    d = r.dims
    edges = r.wall_edges
    shape = Polygon(r.polygon_vertices) if r.is_polygon else box(0, 0, d.length, d.width)
    r.floor_length_panels = _split(d, r.roof_length - 2 * margin, "Nóc và đáy")
    # Kho chữ nhật có nóc và đáy trùng mí, ngàm ngược dấu.
    # Kho đa giác giữ phương án cắt theo biên hiện có.
    r.roof_length_panels = r.floor_length_panels[::-1] if r.is_polygon else r.floor_length_panels.copy()
    r.roof_pieces = _pieces(shape, r.roof_length_panels, margin, "N", d)
    r.floor_pieces = _pieces(shape, r.floor_length_panels, margin, "Đ", d)
    faces = r.roof_pieces + r.floor_pieces
    r.total_panels_count = sum(e["panel_count"] for e in edges) + len(faces)
    r.wall_area = round(perimeter * d.height / 1e6, 8)
    r.face_area = round(area / 1e6, 8)
    r.total_panel_area = round((perimeter * d.height + 2 * area) / 1e6, 2)
    r.cut_area = round(
        sum(sum(e["panels"]) * d.height for e in edges) / 1e6
        + sum(p["width"] * p["length"] for p in faces) / 1e6,
        2,
    )
    r.u_length = round(perimeter / 1000, 3) if d.use_bottom_u else 0
    # Thêm một điểm giữa vách thẳng chỉ tạo đường chia, không tạo góc lắp V.
    corners = (
        sum(math.dist(edge["normal"], edges[i - 1]["normal"]) > 1e-8 for i, edge in enumerate(edges))
        if r.is_polygon
        else 4
    )
    trim = (1 if d.use_bottom_u else 2) * perimeter + corners * d.height
    r.v_inside_length = r.v_outside_length = math.ceil(trim / 1000 - 1e-9)
    span = max(p["length"] for p in faces)
    r.needs_roof_suspension = span > 4000
    r.needs_splice_roof = span > d.max_panel_length
    r.needs_splice_wall = d.height > d.max_panel_length
    if r.needs_roof_suspension:
        r.warnings.append("Nhịp nóc trên 4 m. Kiểm tra phương án treo trần.")
    if r.needs_splice_wall or r.needs_splice_roof:
        parts = " và ".join(
            name
            for name, flag in (("Vách", r.needs_splice_wall), ("Nóc/đáy", r.needs_splice_roof))
            if flag
        )
        r.warnings.append(f"{parts} vượt {d.max_panel_length:g} mm. Bảng cắt chưa chia mối nối.")
    return r


def calculate_polygon_cold_room(d):
    pts = [tuple(p) for p in d.vertices]
    if not 3 <= len(pts) <= 100:
        raise ValueError("Kho đa giác cần từ 3 đến 100 đỉnh.")
    if len(set(pts)) != len(pts):
        raise ValueError("Các đỉnh bị trùng. Bỏ điểm thừa, không lặp lại điểm đầu.")
    if any(not math.isfinite(v) or abs(v) > 1e6 for xy in pts for v in xy):
        raise ValueError("Tọa độ đỉnh nằm ngoài phạm vi cho phép.")
    shape = Polygon(pts)
    if not shape.is_valid or shape.area <= 0:
        raise ValueError("Đa giác bị tự cắt hoặc không có diện tích. Hãy chỉnh các góc.")
    if shape.length > 500000:
        raise ValueError("Chu vi đa giác vượt phạm vi hỗ trợ 500 m.")
    t = d.panel_thickness
    inner = polygon_inner_offset_robust(pts, t)
    x, y, right, top = shape.bounds
    ix, iy, ir, it = Polygon(inner).bounds
    r = CalculationResult(
        d,
        round(it - iy, 1),
        round(ir - ix, 1),
        round(d.height - 2 * t, 1),
        "auto",
        [],
        is_polygon=True,
        polygon_vertices=pts,
        polygon_inner_vertices=inner,
        roof_width=top - y,
        roof_length=right - x,
        roof_inner_w=it - iy,
        roof_inner_l=ir - ix,
    )
    sign = 1 if shape.exterior.is_ccw else -1
    for i, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1])):
        length = math.dist(a, b)
        name = f"Vách {i + 1}"
        normal = (sign * (a[1] - b[1]) / length, sign * (b[0] - a[0]) / length)
        panels = _split(d, length, name)
        # Mí giữa vách vuông góc với cạnh, không nội suy xiên về góc trong.
        start, end = inner[i], inner[(i + 1) % len(pts)]

        def along(pt, a=a, b=b, length=length):
            return ((pt[0] - a[0]) * (b[0] - a[0]) + (pt[1] - a[1]) * (b[1] - a[1])) / length

        first, last = along(start), length - along(end)
        if len(panels) > 1 and (panels[0] < first or panels[-1] < last):
            if panels[-1] >= first and panels[0] >= last:
                panels.reverse()
            else:
                panels = split_dimension_smart(
                    length, d.panel_std_width, max(d.min_panel_width, math.ceil(max(first, last)))
                )
        r.polygon_edges.append(_edge(i + 1, name, a, b, panels, normal, t))
        r.corners.append([a, inner[i]])
    r.wall_edges = r.polygon_edges
    r.wall_length_panels = [e["length"] for e in r.wall_edges]
    return _finish(r, shape.length, shape.area)


def calculate_cold_room(d: ColdRoomDimensions) -> CalculationResult:
    t = d.panel_thickness
    if d.mode not in ("poly", "rect") or d.corner_direction not in ("auto", "width", "length"):
        raise ValueError("Chế độ kho hoặc hướng ghép không hợp lệ.")
    if not 1 <= t <= 500:
        raise ValueError("Độ dày panel phải từ 1 đến 500 mm.")
    if not 2 * t < d.height <= 100000:
        raise ValueError("Chiều cao phải lớn hơn hai lần độ dày panel và không quá 100 m.")
    if not 100 <= d.panel_std_width <= 3000 or not 0 <= d.min_panel_width <= d.panel_std_width:
        raise ValueError("Khổ chuẩn từ 100 đến 3.000 mm. Khổ tối thiểu từ 0 đến khổ chuẩn.")
    if d.mode == "poly":
        return calculate_polygon_cold_room(d)
    w, length = d.width, d.length
    if not (2 * t < w <= 100000 and 2 * t < length <= 100000):
        raise ValueError(f"Rộng và dài phải lớn hơn {2 * t:g} mm (hai lớp panel) và không quá 100 m.")
    c = d.corner_offset
    if not 0 <= c < t:
        raise ValueError(f"Mí góc phải từ 0 đến dưới {t:g} mm. Nhập 0 để ghép phẳng.")
    direction, long, short, dx, dy = _layout_rect(d)
    back = long[::-1] if d.align_long_walls else long
    r = CalculationResult(
        d,
        round(w - 2 * t, 1),
        round(length - 2 * t, 1),
        round(d.height - 2 * t, 1),
        direction,
        back,
        long[::-1],
        short,
        short[::-1],
        roof_width=w,
        roof_length=length,
        roof_inner_w=w - 2 * t,
        roof_inner_l=length - 2 * t,
    )
    r.wall_edges = [
        _edge(1, "Vách sau", (0, w), (length, w), back, (0, -1), t, dx),
        _edge(2, "Vách trước", (0, 0), (length, 0), long[::-1], (0, 1), t, dx),
        _edge(3, "Vách trái", (0, w), (0, 0), short, (1, 0), t, dy),
        _edge(4, "Vách phải", (length, w), (length, 0), short[::-1], (-1, 0), t, dy),
    ]
    # Thứ tự theo chiều đọc trên bản vẽ. Hai vách bên đọc từ trên xuống.
    for edge, symbols in zip(r.wall_edges, ("-+", "+-", "+-", "-+"), strict=True):
        edge["joint_signs"] = symbols
    for x, sx in ((0, 1), (length, -1)):
        for y, sy in ((0, 1), (w, -1)):
            a = (x, y + sy * dy) if dy else (x + sx * dx, y)
            b = (x + sx * t, y + sy * dy) if dy else (x + sx * dx, y + sy * t)
            tip = (x + sx * t, y + sy * t)
            r.corners.append([a, b, tip] if c else [a, b])
    return _finish(r, 2 * (w + length), w * length, c)
