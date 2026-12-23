import io
import math
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import ezdxf
from fastapi import HTTPException
from shapely.geometry import Polygon
from shapely.ops import unary_union

from core.calculator import (
    ColdRoomDimensions,
    calculate_cold_room,
    split_dimension_smart,
)
from core.dxf_builder import ColdRoomDXFBuilder
from core.estimate import NS
from server import ColdRoomRequest, api_calculate, api_export_dxf, api_export_excel

L = [(0, 0), (4000, 0), (4000, 2000), (2000, 2000), (2000, 4000), (0, 4000)]
SKEW = [(0, 0), (3000, -300), (4800, 1500), (3500, 3200), (1200, 2800), (0, 1200)]


def calc(**kw):
    return calculate_cold_room(ColdRoomDimensions(**kw))


class TestPanel(unittest.TestCase):
    def test_full_width_auto(self):
        self.assertEqual(calc(width=2440, length=3660).wall_length_panels, [1220] * 3)
        self.assertEqual(calc(width=2500, length=2440).wall_length_panels, [1220] * 2)
        self.assertEqual(calc(width=2440, length=2500).wall_width_panels, [1220] * 2)
        self.assertEqual(calc(corner_direction="width").wall_width_panels, [620, 1220, 660])

    def test_split_width(self):
        self.assertEqual(split_dimension_smart(3150, 1220, 800), [965, 1220, 965])
        self.assertEqual(split_dimension_smart(2440.2, 1220, 0), [0.2, 1220, 1220])
        for std in (1000, 1150, 1220):
            for low in (0, 100, 620, 800, 1000):
                for length in range(100, 8201, 25):
                    if math.ceil(length / std) * low > length:
                        with self.assertRaises(ValueError):
                            split_dimension_smart(length, std, low)
                    else:
                        pieces = split_dimension_smart(length, std, low)
                        self.assertAlmostEqual(sum(pieces), length)
                        self.assertTrue(all(low <= p <= std and p > 0 for p in pieces))

    def test_bom(self):
        r = calc()
        self.assertEqual((r.total_panels_count, r.total_panel_area, r.cut_area), (16, 39.2, 38.64))
        self.assertEqual(r.wall_width_panels, [1220, 1220])
        self.assertEqual(r.roof_length_panels, [500, 1220, 1220])
        self.assertEqual(r.floor_length_panels, r.roof_length_panels)
        self.assertEqual(r.v_inside_length, 31)
        self.assertEqual(calc(height=2287.5).v_outside_length, 32)
        u = calc(use_bottom_u=True)
        self.assertEqual((u.u_length, u.v_inside_length, u.v_outside_length), (11, 20, 20))

    def test_butt_joint(self):
        r = calc(corner_offset=0)
        self.assertEqual(r.wall_width_panels, [1130, 1220])
        self.assertEqual(r.cut_area, 38.54)
        self.assertEqual(r.wall_edges[2]["seams"][0][0], (0, 2500 - 75 - 1130))
        self.assertTrue(all(len(c) == 2 for c in r.corners))

    def test_polygon_clipping(self):
        # Dải đi qua chỗ lõm của hình chữ C phải tách thành hai phôi.
        c = [
            (0, 0),
            (4000, 0),
            (4000, 1000),
            (1500, 1000),
            (1500, 3000),
            (4000, 3000),
            (4000, 4000),
            (0, 4000),
        ]
        for pts in [L, L[::-1], SKEW, c, [(0, 0), (3000, 0), (0, 2000)]]:
            r = calc(mode="poly", vertices=pts)
            self.assertAlmostEqual(
                Polygon(pts).exterior.distance(Polygon(r.polygon_inner_vertices)), 75
            )
            for parts in (r.roof_pieces, r.floor_pieces):
                shells = [Polygon(p["points"]) for p in parts]
                self.assertAlmostEqual(
                    unary_union(shells).symmetric_difference(Polygon(pts)).area, 0, places=4
                )
                self.assertAlmostEqual(sum(s.area for s in shells), Polygon(pts).area, places=4)
            for edge in r.wall_edges:
                for start, end in edge["seams"]:
                    self.assertAlmostEqual(math.dist(start, end), 75)
                    self.assertAlmostEqual(
                        sum(
                            (b - a) * (y - x)
                            for a, b, x, y in zip(edge["start"], edge["end"], start, end)
                        ),
                        0,
                        places=4,
                    )
            if pts == c:
                self.assertGreater(len(r.roof_pieces), len(r.roof_length_panels))
        r = calc(mode="poly", vertices=SKEW)
        self.assertEqual((r.total_panel_area, r.v_inside_length), (52.57, 40))
        r = calc(mode="poly", vertices=L)
        self.assertEqual((r.total_panel_area, r.v_outside_length), (59.2, 46))

    def test_straight_edge_does_not_add_trim(self):
        with_point = [L[0], (2000, 0), *L[1:]]
        for u in (True, False):
            base = calc(mode="poly", vertices=L, use_bottom_u=u)
            extra = calc(mode="poly", vertices=with_point, use_bottom_u=u)
            self.assertEqual(extra.v_inside_length, base.v_inside_length)
            self.assertEqual(extra.v_outside_length, base.v_outside_length)
            self.assertEqual(extra.u_length, base.u_length)

    def test_invalid_requests(self):
        for data in [
            {"panel_std_width": 0},
            {"width": 100},
            {"height": 150},
            {"corner_offset": 75},
            {"min_panel_width": 1300},
            {"mode": "poly", "vertices": L[:2]},
            {"mode": "poly", "vertices": L + [L[-1]]},
            {"mode": "poly", "vertices": [(0, 0), (2000, 2000), (0, 2000), (2000, 0)]},
        ]:
            for call in (api_calculate, api_export_dxf, api_export_excel):
                with self.assertRaises(HTTPException) as caught:
                    call(ColdRoomRequest(**data))
                self.assertEqual(caught.exception.status_code, 422)

    def test_warnings(self):
        obj = api_calculate(ColdRoomRequest(width=7000, height=7000))
        self.assertTrue(
            obj["needs_roof_suspension"] and obj["needs_splice_roof"] and obj["needs_splice_wall"]
        )
        self.assertTrue(obj["warnings"])

    def test_dxf_round_trip(self):
        for args in [
            {},
            {
                "width": 4000,
                "length": 6000,
                "height": 3000,
                "panel_thickness": 100,
                "corner_offset": 50,
            },
            {"mode": "poly", "vertices": L},
            {"mode": "poly", "vertices": SKEW},
        ]:
            req = ColdRoomRequest(**args)
            out = api_export_dxf(req)
            doc = ezdxf.read(io.StringIO(out.body.decode(), newline=None))
            self.assertEqual(doc.units, ezdxf.units.MM)
            self.assertFalse(doc.audit().errors)
            r = calc(**args)
            for layer, parts in [("ROOF", r.roof_pieces), ("FLOOR", r.floor_pieces)]:
                self.assertEqual(
                    len(doc.modelspace().query(f'LWPOLYLINE[layer=="{layer}"]')), len(parts)
                )

    def test_blank_project(self):
        req = ColdRoomRequest()
        self.assertEqual((req.company_name, req.client_name, req.drawing_note), ("", "", ""))

    def test_excel(self):
        for data in [{}, {"mode": "poly", "vertices": L}, {"mode": "poly", "vertices": SKEW}]:
            req = ColdRoomRequest(client_name="=2+2", **data)
            r = calc(**data)
            with ZipFile(io.BytesIO(api_export_excel(req).body)) as z:
                for i in [1, 2]:
                    root = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
                    cells = {c.get("r"): c for c in root.iter(NS + "c")}
                    self.assertIsNone(cells["B4"].find(NS + "f"))

                    def val(key, cells=cells):
                        return float(cells[key].find(NS + "v").text)

                    if i == 1:
                        for k in range(8, 15):
                            self.assertEqual(len(cells[f"E{k}"]), 0)
                            self.assertEqual(cells[f"F{k}"].findtext(NS + "f"), f"ROUND(D{k}*E{k},0)")
                            self.assertEqual(val(f"F{k}"), 0)
                        self.assertEqual(cells["F15"].findtext(NS + "f"), "SUM(F8:F14)")
                        self.assertEqual(val("F15"), 0)
                        self.assertAlmostEqual(val("D14"), r.total_panel_area, places=2)
                    else:
                        self.assertEqual(
                            [
                                int(row.get("r"))
                                for row in root.iter(NS + "row")
                                if int(row.get("r")) >= 8
                            ],
                            list(range(8, 8 + r.total_panels_count)),
                        )
                        self.assertEqual(
                            round(sum(val(f"F{k + 8}") for k in range(r.total_panels_count)), 2),
                            r.cut_area,
                        )

    def test_546_plans(self):
        n = 0
        for width in range(2000, 5001, 250):
            for length in range(2000, 7001, 250):
                for offset in (0, 30):
                    r = calc(width=width, length=length, corner_offset=offset)
                    builder = ColdRoomDXFBuilder(r)
                    builder.draw_mat_bang_kho(0, 0)
                    outer = builder.msp.query('LWPOLYLINE[layer=="WALL"]')[0]
                    self.assertEqual(tuple(outer[2][:2]), (length, width))
                    seams = builder.msp.query('LINE[layer=="PANEL_SEAM"]')
                    expected = []
                    for i, edge in enumerate(r.wall_edges):
                        parts = edge["panels"]
                        self.assertAlmostEqual(
                            sum(parts) + 2 * edge["offset"], length if i < 2 else width
                        )
                        for j in range(1, len(parts)):
                            distance = edge["offset"] + sum(parts[:j])
                            expected.append(
                                [
                                    (distance, width),
                                    (distance, 0),
                                    (0, width - distance),
                                    (length, width - distance),
                                ][i]
                            )
                    self.assertEqual([tuple(e.dxf.start)[:2] for e in seams], expected)
                    for e in seams:
                        for p in (e.dxf.start, e.dxf.end):
                            self.assertTrue(0 <= p.x <= length and 0 <= p.y <= width)
                    n += 1
        self.assertEqual(n, 546)
