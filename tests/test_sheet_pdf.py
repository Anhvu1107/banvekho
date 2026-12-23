"""Bản vẽ A4 một trang và hình chiếu cạnh."""

import math
import re
import unittest

from core.roof_section import build_roof_section
from server import ColdRoomRequest, api_export_sheet_pdf, compute


class SheetTests(unittest.TestCase):
    def test_single_a4_landscape(self):
        for req in (
            ColdRoomRequest(align_long_walls=True, client_name="Khách hàng mẫu"),
            ColdRoomRequest(length=6000, width=4000, corner_offset=0, use_bottom_u=True),
            ColdRoomRequest(mode="poly", vertices=[(0, 0), (3000, 0), (0, 2000)]),
        ):
            with self.subTest(mode=req.mode, length=req.length):
                response = api_export_sheet_pdf(req)
                self.assertEqual(response.media_type, "application/pdf")
                self.assertIn("KhoLanh_BanVe_A4_", response.headers["content-disposition"])
                self.assertTrue(response.body.startswith(b"%PDF-"))
                self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", response.body)), 1)
                page = re.search(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)", response.body)
                self.assertIsNotNone(page)
                self.assertAlmostEqual(float(page[1]), 841.89, places=2)
                self.assertAlmostEqual(float(page[2]), 595.28, places=2)
                self.assertNotIn(b"/Subtype /Image", response.body)

    def test_projected_roof_keeps_joint_marks_in_front(self):
        room = compute(ColdRoomRequest(align_long_walls=True))
        face = build_roof_section(room)
        side = build_roof_section(room, side_view=True)
        joints = [row for row in side["texts"] if row[0] == "joint"]
        self.assertEqual(joints, [row for row in face["texts"] if row[0] == "joint"])
        self.assertEqual([row[1] for row in joints], list("+-+--+-+"))
        for x in (530, 1750):
            end = (x + 2500 * math.sqrt(3) / 2, 3450)
            self.assertIn(("seam", (x, 2200), end), side["lines"])
        self.assertEqual([v for k, v, _, _, a in side["texts"] if k == "total" and a == 30], ["2500"] * 2)

    def test_right_wall_read_from_front_to_back(self):
        for direction, sizes in (("length", ["500", "1220", "1220"]), ("width", ["560", "1220", "1220"])):
            room = compute(ColdRoomRequest(length=4000, width=3000, corner_direction=direction))
            side = build_roof_section(room, side_view=True)
            labels = [v for k, v, _, _, a in side["texts"] if k == "panel" and a == 30]
            self.assertEqual(labels, sizes)
            for (x, y), _ in room.wall_edges[-1]["seams"]:
                px = x + y * math.sqrt(3) / 2
                self.assertTrue(
                    any(
                        k == "seam" and math.dist(a, (px, y / 2)) < 1e-6 and b[1] - a[1] == 2200
                        for k, a, b in side["lines"]
                    )
                )
