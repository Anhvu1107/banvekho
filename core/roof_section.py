"""Chi tiết mặt bằng và mặt cắt kho chữ nhật dùng chung cho màn hình, DXF và PDF."""


def number(value):
    return f"{value:.1f}".removesuffix(".0")


class _Drawing:
    """Đường và chữ theo mm. Trục đứng hướng lên, gốc tại góc trái dưới."""

    def __init__(self, r, height, unit):
        d = r.dims
        self.length = d.length
        self.height = height
        self.thick = d.panel_thickness
        # Giữ nguyên kích thước hình học khi đổi tỷ lệ ghi chú.
        self.u = min(
            unit or max(d.length / 31, height / 19),
            d.panel_std_width / 2.9,
            (height - 2 * self.thick) / 6.5,
            r.inner_length / 8,
        )
        self.lines = []
        self.texts = []

    def line(self, kind, start, end):
        if start != end:
            self.lines.append((kind, start, end))

    def text(self, kind, value, point, size=1, rotation=0):
        self.texts.append((kind, str(value), point, size * self.u, rotation))

    def tick(self, point, vertical, half=None):
        # Vạch kích thước đứng nghiêng ngược chiều vạch đo ngang.
        x, y = point
        dx = 0.25 * self.u if half is None else half
        dy = -dx if vertical else dx
        self.line("tick", (x - dx, y - dy), (x + dx, y + dy))

    def dimension(self, start, end, vertical, inner=False):
        u = self.u
        x0, y0 = start
        x1, y1 = end
        self.line("inner" if inner else "dim", start, end)
        self.tick(start, vertical)
        self.tick(end, vertical)
        # Phóng đường kích thước vượt đầu mút một đoạn ngắn như trên bản mẫu.
        ax, ay = (0, 1) if vertical else (1, 0)
        for (x, y), direction in ((start, -1), (end, 1)):
            self.line("guide", (x, y), (x + ax * direction * 0.4 * u, y + ay * direction * 0.4 * u))
        position = (
            (x0 + x1) / 2 - (0.87 * u if vertical else 0),
            (y0 + y1) / 2 + (0 if vertical else 0.87 * u),
        )
        self.text(
            "inner" if inner else "total",
            number(y1 - y0 if vertical else x1 - x0),
            position,
            1.08,
            90 if vertical else 0,
        )

    def frame_dims(self):
        u, t = self.u, self.thick
        length, height = self.length, self.height
        left, bottom = -5.15 * u, -5.15 * u
        for x in (0, length):
            self.line("guide", (x, -2.65 * u), (x, bottom - 0.35 * u))
        for y in (0, height):
            self.line("guide", (-0.28 * u, y), (left - 0.35 * u, y))
        self.dimension((0, bottom), (length, bottom), False)
        self.dimension((left, 0), (left, height), True)
        # Dịch giao điểm để chừa chỗ ghi hai kích thước lọt lòng.
        cross_x = t + (length - 2 * t) * 0.37
        cross_y = t + (height - 2 * t) * 0.42
        self.dimension((t, cross_y), (length - t, cross_y), False, True)
        self.dimension((cross_x, t), (cross_x, height - t), True, True)

    def chain(self, origin, vertical, outward, margin, widths, signs, *, shift=(0, 0), compact=False):
        """Đọc từ trái qua phải hoặc từ trên xuống. Chỉ ghi dấu ở mí giữa tấm."""
        u, t = self.u, self.thick
        span = self.height if vertical else self.length
        angle = 90 if vertical else 0

        def at(pos, away):
            x, y = origin
            return (x + outward * away, y - pos) if vertical else (x + pos, y + outward * away)

        def above(pos, offset):
            x, y = at(pos, 2.65 * u)
            return (x - offset * u, y) if vertical else (x, y + offset * u)

        positions = [margin]
        for w in widths:
            positions.append(round(positions[-1] + w, 1))
        # Tâm dấu luôn ở giữa chiều dày panel, kể cả khi thu nhỏ bản vẽ.
        for i, seam in enumerate(positions[1:-1] if signs else ()):
            space = min(0.72 * u, 0.54 * t, widths[i] / 3, widths[i + 1] / 3)
            size = min(1.12, t * 0.86 / u, space * 1.42 / u)
            for side, symbol in zip((-1, 1), signs, strict=True):
                self.text("joint", symbol, at(seam + side * space, -t / 2), size, angle)

        # Hình chiếu cạnh chỉ dời thước lên mép sau. Dấu ngàm vẫn ở mặt cắt trước.
        origin = (origin[0] + shift[0], origin[1] + shift[1])
        offset = 2.65 * u
        self.line("dim", at(0, offset), at(span, offset))
        points = [0, *positions, span] if margin else positions
        for j, x in enumerate(points):
            edge = bool(margin and j in (0, 1, len(points) - 2, len(points) - 1))
            # Đường dóng ngoài bên trái đã nằm trong phần ghi kích thước tổng.
            if not (vertical and outward == -1 and x in (0, span)):
                self.line("guide", at(x, 0.28 * u), at(x, offset + 0.33 * u))
            half = min(0.24 * u, margin * 0.37) if edge else 0.24 * u
            self.tick(at(x, offset), vertical, half)

        for pos, side in ((0, -1), (span, 1)):
            if margin and compact:
                # Tách số đo của hai mí tại góc chung giữa đáy và vách phải.
                self.text("margin", number(margin), above(pos - side * margin, -0.72), 0.85, angle)
            elif margin:
                width = max(1.48, 0.32 * len(number(margin)) + 0.78)
                self.line("dim", at(pos, offset), at(pos + side * (width + 0.85) * u, offset))
                self.text("margin", number(margin), above(pos + side * width * u, 0.77), 0.94, angle)
            else:
                self.line("dim", at(pos, offset), at(pos + side * 0.38 * u, offset))
        for start, width in zip(positions[:-1], widths, strict=True):
            label = number(width)
            size = min(1, max(0.76, width / (u * (0.62 * len(label) + 0.25))))
            offset = 0.78
            # Khi tấm quá hẹp, chuyển số sang phía thoáng của đường kích thước.
            if (
                not compact
                and width < u * (len(label) * 0.63 + 0.24)
                and ((vertical and outward == 1) or (not vertical and outward == -1))
            ):
                offset = -0.78
            self.text("panel", label, above(start + width / 2, offset), size, angle)
        return positions

    def export(self):
        u = self.u
        return {
            "bounds": (-6.9 * u, -6.15 * u, self.length + 4.45 * u, self.height + 4.36 * u),
            "lines": self.lines,
            "texts": self.texts,
        }


def build_roof_section(result, unit=None, *, names=True, side_view=False):
    if result.is_polygon:
        return None
    d = result.dims
    length, height, t, lip = d.length, d.height, d.panel_thickness, d.corner_offset
    drawing = _Drawing(result, height, unit)
    depth = (d.width * (3**0.5 / 2), d.width / 2)
    for x in (0, length):
        drawing.line("outline", (x, 0), (x, height))
    for x in (t, length - t):
        drawing.line("outline", (x, t), (x, height - t))
    # Giữ bậc mí đủ chiều dày ở cả bốn góc.
    for base, side, widths, signs, name in (
        (height, 1, result.roof_length_panels, "+-", "NÓC"),
        (0, -1, result.floor_length_panels, "-+", "ĐÁY"),
    ):
        inside = base - side * t
        drawing.line("outline", (0, base), (length, base))
        drawing.line("outline", (lip, inside), (length - lip, inside))
        if lip:
            for x in (lip, length - lip):
                drawing.line("lip", (x, base), (x, inside))
        positions = drawing.chain(
            (0, base),
            False,
            side,
            lip,
            widths,
            signs,
            shift=depth if side_view and side == 1 else (0, 0),
            compact=side_view and side == -1,
        )
        for x in positions[1:-1]:
            drawing.line("seam", (x, base), (x, inside))
        if names and not side_view:
            u = drawing.u
            drawing.text("name", name, (length + 2.45 * u, (base + inside) / 2), 0.97)
            drawing.line(
                "guide", (length + 0.25 * u, (base + inside) / 2), (length + 1.08 * u, (base + inside) / 2)
            )
    drawing.frame_dims()
    if side_view:
        _add_side(result, drawing, depth)
    view = drawing.export()
    if side_view:
        x0, y0, x1, y1 = view["bounds"]
        view["bounds"] = (x0, y0, x1 + depth[0], y1 + depth[1])
    widths = result.roof_length_panels
    return {**view, "chain": [lip, *widths, lip] if lip else widths.copy()}


def _add_side(result, drawing, depth):
    """Chiếu trục sâu 30° lên bên phải, giữ nguyên mặt cắt dọc ở phía trước."""
    length, height, u = drawing.length, drawing.height, drawing.u
    width = result.dims.width
    dx, dy = depth
    cosine = dx / width
    for kind, (x, z), _ in drawing.lines.copy():
        if z == height and kind in ("seam", "lip"):
            drawing.line(kind, (x, z), (x + dx, z + dy))
    for x, z in ((0, height), (length, height), (length, 0)):
        drawing.line("outline", (x, z), (x + dx, z + dy))
    drawing.line("outline", (dx, height + dy), (length + dx, height + dy))
    drawing.line("outline", (length + dx, dy), (length + dx, dy + height))

    right = next(edge for edge in result.wall_edges if edge["normal"][0] == -1)
    margin = right["offset"]
    for (x, y), _ in right["seams"]:
        drawing.line("seam", (x + cosine * y, y / 2), (x + cosine * y, height + y / 2))
    if margin:
        for y in (margin, width - margin):
            x = length + cosine * y
            drawing.line("lip", (x, y / 2), (x, height + y / 2))

    # Dựng hai thước theo cạnh sâu trong hệ trục cục bộ, sau đó quay cả nét và chữ.
    for upper in (True, False):
        ruler = _Drawing(result, height, u)
        ruler.length = width
        gap = 2.15 * u if upper else -5.15 * u
        if not upper:
            panels = right["panels"][::-1] if right["start"][1] > right["end"][1] else right["panels"]
            ruler.chain((0, 0), False, -1, margin, panels, None, compact=True)
        for s in (0, width):
            ruler.line("guide", (s, 0.3 * u if upper else -2.65 * u), (s, gap * 1.06))
        ruler.dimension((0, gap), (width, gap), False)
        origin = (0, height) if upper else (length, 0)

        def project(point, origin=origin):
            s, d = point
            return origin[0] + s * cosine - d / 2, origin[1] + s / 2 + d * cosine

        for kind, a, b in ruler.lines:
            drawing.line(kind, project(a), project(b))
        for kind, text, point, size, angle in ruler.texts:
            drawing.texts.append((kind, text, project(point), size, angle + 30))


def build_plan_details(result, unit=None):
    if result.is_polygon:
        return None
    drawing = _Drawing(result, result.dims.width, unit)
    for edge in result.wall_edges:
        nx, ny = edge["normal"]
        drawing.chain(
            edge["start"], bool(nx), -(nx or ny), edge["offset"], edge["panels"], edge["joint_signs"]
        )
    drawing.frame_dims()
    return drawing.export()
