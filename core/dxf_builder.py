"""Xuất DXF hệ mm từ đúng các tọa độ của bộ tính."""

import itertools
import math

import ezdxf
from ezdxf import units, zoom
from ezdxf.enums import TextEntityAlignment

from core.calculator import CalculationResult
from core.roof_section import build_plan_details, build_roof_section


class ColdRoomDXFBuilder:
    def __init__(self, result: CalculationResult):
        self.res = result
        self.dims = result.dims
        self.doc = ezdxf.new("R2018", setup=True, units=units.MM)
        self.msp = self.doc.modelspace()

        if self.res.is_polygon and self.res.polygon_vertices:
            xs = [p[0] for p in self.res.polygon_vertices]
            ys = [p[1] for p in self.res.polygon_vertices]
            max_dim = max(max(xs) - min(xs), max(ys) - min(ys), self.dims.height)
        else:
            max_dim = max(self.dims.width, self.dims.length, self.dims.height)

        self.scale_factor = max(1.0, max_dim / 3000.0)
        self.text_h_title = 95 * self.scale_factor
        self.text_h_dim = 28 * self.scale_factor
        self.text_h_body = 35 * self.scale_factor
        self.tick_sz = 15 * self.scale_factor

        self._setup_layers_and_styles()
        for name, color in (("ROOF", 4), ("FLOOR", 5), ("SECTION", 7)):
            self.doc.layers.add(name, color=color)

    def _setup_layers_and_styles(self):
        layers = self.doc.layers
        if "FRAME" not in layers:
            layers.add("FRAME", color=7, lineweight=50)
        if "WALL" not in layers:
            layers.add("WALL", color=7, lineweight=35)
        if "PANEL_SEAM" not in layers:
            layers.add("PANEL_SEAM", color=4, lineweight=20)  # Mí ghép tấm cyan
        if "PLUS_MINUS" not in layers:
            layers.add("PLUS_MINUS", color=2, lineweight=25)  # Ký hiệu (+) (-) vàng
        if "DIM" not in layers:
            layers.add("DIM", color=1, lineweight=15)  # Kích thước đỏ
        if "TEXT" not in layers:
            layers.add("TEXT", color=3, lineweight=25)
        if "TABLE" not in layers:
            layers.add("TABLE", color=7, lineweight=25)

        if "CAD_FONT" not in self.doc.styles:
            self.doc.styles.add("CAD_FONT", font="arial.ttf")

    def _draw_line(self, p1, p2, layer="WALL", linetype="CONTINUOUS"):
        self.msp.add_line(p1, p2, dxfattribs={"layer": layer, "linetype": linetype})

    def _draw_rect(self, x, y, w, h, layer="WALL"):
        points = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        self.msp.add_lwpolyline(points, dxfattribs={"layer": layer})

    def _draw_text(
        self,
        text,
        insert,
        height=None,
        rotation=0,
        layer="TEXT",
        align=TextEntityAlignment.MIDDLE_CENTER,
    ):
        if height is None:
            height = self.text_h_body
        self.msp.add_text(
            text,
            dxfattribs={"layer": layer, "height": height, "rotation": rotation, "style": "CAD_FONT"},
        ).set_placement(insert, align=align)

    def _polygon(self, points, layer="WALL"):
        self.msp.add_lwpolyline(points, close=True, dxfattribs={"layer": layer})

    def _mark(self, a, b, ux, uy, flip=False):
        sc = self.scale_factor
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        for direction, symbol in ((-1, "+"), (1, "-")):
            dist = direction * (-1 if flip else 1) * min(26 * sc, self.dims.panel_thickness * 0.35)
            self._draw_text(
                symbol,
                (mx + dist * ux, my + dist * uy),
                height=min(18 * sc, self.dims.panel_thickness * 0.35),
                layer="PLUS_MINUS",
            )

    def draw_mat_bang_kho(self, origin_x, origin_y):
        d, r, sc = self.dims, self.res, self.scale_factor
        w, length, t = r.roof_width, r.roof_length, d.panel_thickness

        def shift(pt):
            return origin_x + pt[0], origin_y + pt[1]

        if r.is_polygon:
            for path in (r.polygon_vertices, r.polygon_inner_vertices):
                self._polygon([shift(p) for p in path])
        else:
            self._polygon([shift(p) for p in [(0, 0), (length, 0), (length, w), (0, w)]])
            self._polygon(
                [shift(p) for p in [(t, t), (length - t, t), (length - t, w - t), (t, w - t)]]
            )
        for i, path in enumerate(r.corners):
            for a, b in itertools.pairwise(path):
                self._draw_line(shift(a), shift(b))
            if r.is_polygon:
                a, b = path
                norm = math.dist(a, b)
                # Dấu (+) phía vách đi vào góc.
                prev = r.wall_edges[i - 1]["start"]
                u = ((a[1] - b[1]) / norm, (b[0] - a[0]) / norm)
                flip = (prev[0] - a[0]) * u[0] + (prev[1] - a[1]) * u[1] > 0
                self._mark(shift(a), shift(b), *u, flip)
        if not r.is_polygon:
            for edge in r.wall_edges:
                for start, end in edge["seams"]:
                    self._draw_line(shift(start), shift(end), "PANEL_SEAM")
            self._draw_details(build_plan_details(r, unit=47 * sc), origin_x, origin_y)
            return
        for e in r.wall_edges:
            p, q = shift(e["start"]), shift(e["end"])
            dist = math.dist(p, q)
            ux, uy = (q[0] - p[0]) / dist, (q[1] - p[1]) / dist
            nx, ny = e["normal"]

            def at(pos, out, p=p, ux=ux, uy=uy, nx=nx, ny=ny):
                return p[0] + ux * pos - nx * out, p[1] + uy * pos - ny * out

            for a, b in e["seams"]:
                self._draw_line(shift(a), shift(b), "PANEL_SEAM")
                self._mark(shift(a), shift(b), ux, uy)
            angle = (math.degrees(math.atan2(uy, ux)) + 90) % 180 - 90
            # Ghi kích thước từng tấm dọc cạnh vách.
            pos = e["offset"]
            for width in e["panels"]:
                self._draw_line(at(pos, 0), at(pos, 105 * sc), "DIM")
                self._draw_line(at(pos, 65 * sc), at(pos + width, 65 * sc), "DIM")
                self._draw_text(
                    f"{width:g}",
                    at(pos + width / 2, 95 * sc),
                    height=min(24 * sc, width * 0.27),
                    rotation=angle,
                    layer="DIM",
                )
                pos += width
            self._draw_line(at(pos, 0), at(pos, 105 * sc), "DIM")
            self._draw_text(
                f"{e['name']}  {e['length']:g}",
                at(dist / 2, 180 * sc),
                height=30 * sc,
                rotation=angle,
                layer="DIM",
            )

    def draw_mat_bang_kho_polygon(self, origin_x, origin_y):
        self.draw_mat_bang_kho(origin_x, origin_y)

    def _surface(self, pieces, x, y, layer):
        if not self.res.is_polygon and self.dims.corner_offset:
            self._draw_rect(x, y, self.dims.length, self.dims.width, layer="FRAME")
        for part in pieces:
            pts = [(a + x, b + y) for a, b in part["points"]]
            self._polygon(pts, layer)
            cx, cy = part["label"][0] + x, part["label"][1] + y
            size = min(30 * self.scale_factor, part["width"] / 15, part["length"] / 5)
            self._draw_text(part["id"], (cx, cy + size), height=size)
            self._draw_text(
                f"{part['width']:g} x {part['length']:g}", (cx, cy - size), height=size * 0.8
            )

    def draw_bo_tri_noc_day(self, origin_x, origin_y):
        section = build_roof_section(self.res, unit=47 * self.scale_factor)
        if section is not None:
            self._draw_details(section, origin_x, origin_y)

    def _draw_details(self, section, origin_x, origin_y):

        def shift(p):
            return p[0] + origin_x, p[1] + origin_y

        for kind, start, end in section["lines"]:
            layer = "SECTION" if kind in {"outline", "lip", "seam"} else "DIM"
            self._draw_line(shift(start), shift(end), layer)
        for kind, value, position, size, rotation in section["texts"]:
            layer = {"joint": "PLUS_MINUS", "name": "TEXT"}.get(kind, "DIM")
            if kind == "joint" and value == "-":
                value = "−"
            self._draw_text(value, shift(position), height=size * 0.72, rotation=rotation, layer=layer)

    def draw_khung_ten(self, x, y, width=3600, height=520):
        d, r, sc = self.dims, self.res, self.scale_factor
        w, h = width * sc, height * sc
        self._draw_rect(x, y, w, h, "TABLE")
        lines = [
            d.company_name,
            f"{d.project_title}   |   {d.client_name}   |   {d.date_str}",
            f"{d.panel_type}   |   {d.density}   |   Khổ {d.panel_std_width:g} mm   |   Cao {d.height:g} mm",
            f"{r.total_panels_count} tấm   |   Phôi {r.cut_area:g} m²   |   V tính theo kích thước {r.v_inside_length:g} m mỗi loại   |   U {r.u_length:g} m",
            "   ".join(r.warnings) or "Đơn vị mm   |   Đối chiếu quy cách gia công trước khi cắt",
        ]
        if d.drawing_note:
            lines.insert(-1, "Ghi chú hồ sơ  |  " + d.drawing_note)
        row_h = h / len(lines)
        for i, line in enumerate(lines):
            if i:
                self._draw_line((x, y + row_h * i), (x + w, y + row_h * i), "TABLE")
            self._draw_text(
                line,
                (x + w / 2, y + h - row_h * (i + 0.5)),
                height=min(36 * sc, w / max(1, len(line))),
                layer="TABLE",
            )

    def compose(self):
        r, sc = self.res, self.scale_factor
        length, w = r.roof_length, r.roof_width
        xs, ys = zip(*(r.polygon_vertices or [(0, 0)]))
        x0, y0 = min(xs), min(ys)
        self.draw_mat_bang_kho(-x0, -y0)
        self._draw_text("MẶT BẰNG KHO", (length / 2, w + 400 * sc), height=75 * sc)
        # Kho chữ nhật có mặt cắt ngay dưới mặt bằng, hai sơ đồ tấm ở cột bên phải.
        lower_y = 0 if r.is_polygon else -max(w, self.dims.height) - 930 * sc
        for i, (parts, layer, title) in enumerate(
            ((r.roof_pieces, "ROOF", "NÓC"), (r.floor_pieces, "FLOOR", "ĐÁY")), 1
        ):
            x = (i if r.is_polygon else 1) * (length + 900 * sc)
            y = 0 if i == 1 else lower_y
            self._surface(parts, x - x0, y - y0, layer)
            self._draw_text(title, (x + length / 2, y + w + 400 * sc), height=75 * sc)
        if not r.is_polygon:
            self.draw_bo_tri_noc_day(0, lower_y)
            self._draw_text(
                "BỐ TRÍ NÓC ĐÁY", (length / 2, lower_y + self.dims.height + 400 * sc), height=75 * sc
            )
        self.draw_khung_ten(0, lower_y - 1050 * sc)
        zoom.extents(self.msp, factor=1.12)
        return self.doc

    def build(self, filepath: str):
        self.compose().saveas(filepath)
        return filepath
