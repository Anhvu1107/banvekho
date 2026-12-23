"""Kiểm tra hình chiếu cạnh bằng chính kết quả chia tấm của máy chủ."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from server import ColdRoomRequest, api_calculate


@unittest.skipUnless(shutil.which("node"), "Cần Node.js để kiểm tra hình chiếu cạnh")
class SideViewTests(unittest.TestCase):
    def test_projection(self):
        rooms = [
            ColdRoomRequest(align_long_walls=True),
            ColdRoomRequest(length=4000, width=3000, corner_direction="length"),
            ColdRoomRequest(length=4700, width=2770, corner_direction="width", corner_offset=0),
            ColdRoomRequest(length=12000, width=7000, panel_thickness=50),
        ]
        result = subprocess.run(
            ["node", "tests/side-view.js"],
            cwd=Path(__file__).resolve().parents[1],
            input=json.dumps([api_calculate(room) for room in rooms]),
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
