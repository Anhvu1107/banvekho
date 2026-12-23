"""Đối chiếu mặt cắt dọc với bản vẽ PS 75 mm."""

import io
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import ezdxf
from fastapi import HTTPException

from core.estimate import NS
from server import (
    ColdRoomRequest,
    api_calculate,
    api_export_dxf,
    api_export_excel,
    api_export_pdf,
)


class TestRoofSection(unittest.TestCase):
    def test_joints_stay_in_panel(self):
        for length, width, thickness in [(3000, 2500, 75), (12000, 7000, 50)]:
            req = ColdRoomRequest(length=length, width=width, panel_thickness=thickness)
            result = api_calculate(req)
            for key, span in (("roof_section", req.height), ("plan_details", width)):
                marks = [row for row in result[key]["texts"] if row[0] == "joint"]
                self.assertTrue(marks)
                for _, _, (x, y), size, rotation in marks:
                    inset = min(x, length - x) if rotation == 90 else min(y, span - y)
                    self.assertAlmostEqual(inset, thickness / 2)
                    self.assertLess(size, thickness)
            doc = ezdxf.read(io.StringIO(api_export_dxf(req).body.decode(), newline=None))
            msp = doc.modelspace()
            bottom = min(e.dxf.start.y for e in msp.query('LINE[layer=="SECTION"]'))
            for mark in msp.query('TEXT[layer=="PLUS_MINUS"]'):
                x, y, _ = mark.dxf.insert
                if y < 0:
                    inset = min(y - bottom, bottom + req.height - y)
                elif mark.dxf.rotation == 90:
                    inset = min(x, length - x)
                else:
                    inset = min(y, width - y)
                self.assertAlmostEqual(inset, thickness / 2)

    def test_reference(self):
        data = api_calculate(ColdRoomRequest())
        s = data["roof_section"]
        self.assertEqual(s["chain"], [30, 500, 1220, 1220, 30])
        self.assertEqual(data["total_panels_count"], 16)
        for side in ["roof_pieces", "floor_pieces"]:
            pieces = data[side]
            self.assertEqual(
                [(p["width"], p["length"]) for p in pieces], [(500, 2500), (1220, 2500), (1220, 2500)]
            )
            self.assertEqual([min(x for x, y in p["points"]) for p in pieces], [30, 530, 1750])
        seams = [(a, b) for kind, a, b in s["lines"] if kind == "seam"]
        self.assertEqual(
            seams,
            [
                ((530, 2200), (530, 2125)),
                ((1750, 2200), (1750, 2125)),
                ((530, 0), (530, 75)),
                ((1750, 0), (1750, 75)),
            ],
        )
        self.assertEqual([v for k, v, *_ in s["texts"] if k == "inner"], ["2850", "2050"])
        self.assertEqual([v for k, v, *_ in s["texts"] if k == "joint"], list("+-+--+-+"))

    def test_corners_and_annotation_orientation(self):
        data = api_calculate(ColdRoomRequest(align_long_walls=True))
        cut = data["roof_section"]
        self.assertEqual(
            [(p, q) for k, p, q in cut["lines"] if k == "lip"],
            [
                ((30, 2200), (30, 2125)),
                ((2970, 2200), (2970, 2125)),
                ((30, 0), (30, 75)),
                ((2970, 0), (2970, 75)),
            ],
        )
        self.assertCountEqual(
            data["corners"],
            [
                [(0, 30), (75, 30), (75, 75)],
                [(3000, 30), (2925, 30), (2925, 75)],
                [(0, 2470), (75, 2470), (75, 2425)],
                [(3000, 2470), (2925, 2470), (2925, 2425)],
            ],
        )
        for details, count in [(cut, 4), (data["plan_details"], 14)]:
            ticks = [(p, q) for k, p, q in details["lines"] if k == "tick"]
            self.assertEqual(sum((q[0] - p[0]) * (q[1] - p[1]) < 0 for p, q in ticks), count)
            self.assertEqual([v for k, v, *_ in details["texts"] if k == "margin"], ["30"] * 4)
        self.assertEqual([p["panels"] for p in data["wall_edges"][:2]], [[1220, 1220, 560]] * 2)

    def test_dxf_reference_signs(self):
        note = "Ghi chú kiểm tra · V trong và V ngoài"
        req = ColdRoomRequest(align_long_walls=True, drawing_note=note)
        doc = ezdxf.read(io.StringIO(api_export_dxf(req).body.decode(), newline=None))
        model = doc.modelspace()
        self.assertTrue(any(note in e.dxf.text for e in model.query('TEXT[layer=="TABLE"]')))
        self.assertEqual(api_calculate(req)["v_inside_length"], 31)
        signs = list(model.query('TEXT[layer=="PLUS_MINUS"]'))
        self.assertEqual(len(signs), 20)
        # Đối chiếu vị trí thực của từng dấu trên bốn vách, nóc và đáy.
        for x, y, angle, order in [
            (1220, 2462.5, 0, "−+"),
            (2440, 2462.5, 0, "−+"),
            (1220, 37.5, 0, "+−"),
            (2440, 37.5, 0, "+−"),
            (37.5, 1250, 90, "+−"),
            (2962.5, 1250, 90, "−+"),
        ]:
            nearby = [e for e in signs if e.dxf.insert.distance((x, y, 0)) < 65]
            self.assertEqual(
                "".join(
                    e.dxf.text
                    for e in sorted(nearby, key=lambda e: -e.dxf.insert.y if angle else e.dxf.insert.x)
                ),
                order,
            )
            self.assertTrue(all(e.dxf.rotation == angle for e in nearby))
        for i, order in enumerate(["+−+−", "−+−+"]):
            section = sorted([e for e in signs if e.dxf.insert.y < 0], key=lambda e: -e.dxf.insert.y)
            self.assertEqual(
                "".join(
                    e.dxf.text for e in sorted(section[i * 4 : i * 4 + 4], key=lambda e: e.dxf.insert.x)
                ),
                order,
            )

    def test_dimensions(self):
        for kwargs in (
            {"length": 3000.5, "corner_offset": 15.2},
            {"length": 3150, "min_panel_width": 800},
            {"length": 3600, "panel_std_width": 1150},
            {"corner_offset": 0},
            {"length": 1000},
            {"length": 6000, "width": 4000, "panel_thickness": 100, "corner_offset": 50},
        ):
            req = ColdRoomRequest(**kwargs)
            data = api_calculate(req)
            s = data["roof_section"]
            self.assertAlmostEqual(sum(s["chain"]), req.length)
            self.assertEqual(data["roof_length_panels"], data["floor_length_panels"])
            self.assertEqual(
                len([l for l in s["lines"] if l[0] == "lip"]), 4 if req.corner_offset else 0
            )
            self.assertEqual(
                len([l for l in s["texts"] if l[0] == "joint"]), 4 * (len(data["roof_pieces"]) - 1)
            )

    def test_dxf_and_sheet(self):
        req = ColdRoomRequest()
        doc = ezdxf.read(io.StringIO(api_export_dxf(req).body.decode(), newline=None))
        msp = doc.modelspace()
        self.assertTrue(any(o.dxf.text == "BỐ TRÍ NÓC ĐÁY" for o in msp.query("TEXT")))
        self.assertEqual(
            sorted(
                e.dxf.start.x
                for e in msp.query('LINE[layer=="SECTION"]')
                if abs(e.dxf.end.y - e.dxf.start.y) == 75
            ),
            [30, 30, 530, 530, 1750, 1750, 2970, 2970],
        )
        self.assertEqual(
            len([e for e in msp.query('TEXT[layer=="PLUS_MINUS"]') if e.dxf.insert.y < 0]), 8
        )
        with ZipFile(io.BytesIO(api_export_excel(req).body)) as z:
            cells = {
                c.get("r"): c for c in ET.fromstring(z.read("xl/worksheets/sheet2.xml")).iter(NS + "c")
            }

            def cell(key):
                return "".join(cells[key].itertext())

            self.assertEqual(
                [float(cell("D" + str(row))) for row in range(18, 24)], [500, 1220, 1220] * 2
            )
            self.assertIn("Phải +", cell("G18"))
            self.assertIn("Phải −", cell("G21"))

    def test_pdf(self):
        pdf = api_export_pdf(ColdRoomRequest())
        self.assertTrue(pdf.body.startswith(b"%PDF-"))
        self.assertEqual(pdf.media_type, "application/pdf")
        self.assertIn("NocDay_2500x3000x2200.pdf", pdf.headers["content-disposition"])
        poly = ColdRoomRequest(mode="poly", vertices=[(0, 0), (3000, 0), (0, 2000)])
        self.assertIsNone(api_calculate(poly)["roof_section"])
        with self.assertRaises(HTTPException) as err:
            api_export_pdf(poly)
        self.assertEqual(err.exception.status_code, 422)
