"""Các hình trên tờ A4 khi kho có biên đa giác."""

import math

from reportlab.pdfbase.pdfmetrics import stringWidth
from shapely.geometry import Point, Polygon, box

from core.roof_pdf import BOLD
from core.roof_section import number


def _place(points, x, y, width, height):
    xs, ys = zip(*points, strict=True)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    scale = min(width / (max(xs) - min(xs)), height / (max(ys) - min(ys)))

    def at(p):
        return x + (p[0] - cx) * scale, y + (p[1] - cy) * scale

    return at, scale


def _outline(pdf, pts, fill=False):
    path = pdf.beginPath()
    path.moveTo(*pts[0])
    for point in pts[1:]:
        path.lineTo(*point)
    path.close()
    if fill:
        pdf.setFillGray(1)
    pdf.drawPath(path, fill=int(fill), stroke=1)
    pdf.setFillGray(0)


def _plan(pdf, result):
    points = result.polygon_vertices
    at, scale = _place(points, 212, 412, 314, 182)
    pdf.setLineWidth(min(0.7, result.dims.panel_thickness * scale * 0.18))
    shape = Polygon([at(p) for p in points])
    for contour in (points, result.polygon_inner_vertices):
        _outline(pdf, [at(p) for p in contour])
    for a, b in result.corners:
        pdf.line(*at(a), *at(b))
    labels = []
    for edge in result.wall_edges:
        nx, ny = edge["normal"]
        a, b = at(edge["start"]), at(edge["end"])
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        ux, uy = math.cos(angle), math.sin(angle)
        for p, q in edge["seams"]:
            pdf.line(*at(p), *at(q))
            x, y = at(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
            size = min(6, math.dist(p, q) * scale * 0.9)
            pdf.setFont(BOLD, size)
            for direction, mark in ((-1, "+"), (1, "−")):
                pdf.drawCentredString(
                    x + ux * size * direction * 0.58, y + uy * size * direction * 0.58 - size * 0.34, mark
                )
        # Ghi chiều dài từng vách phía ngoài, bỏ qua chỗ lõm quá hẹp để đặt chữ.
        value = number(edge["length"])
        size = min(9, math.dist(a, b) / (0.6 * len(value) + 0.4))
        if size < 5:
            continue
        x, y = (a[0] + b[0]) / 2 - 9 * nx, (a[1] + b[1]) / 2 - 9 * ny
        half = stringWidth(value, BOLD, size) / 2
        dx = abs(ux) * half + abs(uy) * size / 2
        dy = abs(uy) * half + abs(ux) * size / 2
        extent = box(x - dx, y - dy, x + dx, y + dy)
        if any(extent.intersects(other) for other in labels) or shape.contains(Point(x, y)):
            continue
        labels.append(extent)
        pdf.saveState()
        pdf.translate(x, y)
        degrees = math.degrees(angle)
        if degrees > 90:
            degrees -= 180
        elif degrees <= -90:
            degrees += 180
        pdf.rotate(degrees)
        pdf.setFont(BOLD, size)
        pdf.drawCentredString(0, -size * 0.34, value)
        pdf.restoreState()


def _parts(pdf, result):
    pdf.setLineWidth(0.65)
    for x, title, parts in ((118, "NÓC", result.roof_pieces), (306, "ĐÁY", result.floor_pieces)):
        at, _ = _place(result.polygon_vertices, x, 129, 166, 172)
        pdf.setFont(BOLD, 11)
        pdf.drawCentredString(x, 232, title)
        for piece in parts:
            pts = [at(p) for p in piece["points"]]
            _outline(pdf, pts)
            px, py = at(piece["label"])
            radius = Polygon(pts).boundary.distance(Point(px, py))
            size = min(9, 1.7 * radius / (0.6 * len(piece["id"]) + 0.3))
            pdf.setFont(BOLD, size)
            pdf.drawCentredString(px, py - size * 0.34, piece["id"])


def _outside(pdf, result):
    # Dùng cùng phép chiếu trục đo với góc 3D của kho đa giác trên màn hình.
    height = result.dims.height

    def project(p, z):
        return (p[0] - p[1]) * math.sqrt(3) / 2, (p[0] + p[1]) / 2 + z

    frame = [project(p, z) for p in result.polygon_vertices for z in (0, height)]
    place, _ = _place(frame, 630, 391, 320, 245)

    def at(p, z=0):
        return place(project(p, z))

    pdf.setLineWidth(0.75)
    edges = sorted(result.wall_edges, key=lambda e: sum(e["start"]) + sum(e["end"]), reverse=True)
    for edge in edges:
        if sum(edge["normal"]) <= 0:
            continue
        a, b = edge["start"], edge["end"]
        _outline(pdf, [at(a), at(b), at(b, height), at(a, height)], fill=True)
        for p, _ in edge["seams"]:
            pdf.line(*at(p), *at(p, height))
    for piece in result.roof_pieces:
        _outline(pdf, [at(p, height) for p in piece["points"]], fill=True)
    left = min(result.polygon_vertices, key=lambda p: p[0] - p[1])
    x, bottom = at(left)
    _, top = at(left, height)
    pdf.setLineWidth(0.4)
    pdf.line(x - 19, bottom, x - 19, top)
    for y in (bottom, top):
        pdf.line(x - 22, y, x - 2, y)
        pdf.line(x - 21, y + 2, x - 17, y - 2)
    pdf.saveState()
    pdf.translate(x - 23, (top + bottom) / 2)
    pdf.rotate(90)
    pdf.setFont(BOLD, 9)
    pdf.drawCentredString(0, 0, number(height))
    pdf.restoreState()


def draw_polygon_views(pdf, result):
    _plan(pdf, result)
    _parts(pdf, result)
    _outside(pdf, result)
