"""Đóng gói Windows x64, kiểm tra bản chạy độc lập rồi tạo ZIP để chuyển máy."""

import os
import platform
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw
from PyInstaller.__main__ import run

from server import app

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output" / "windows"
NAME = "CADKhoLanh"


def icon(target):
    """Biểu tượng khối panel theo logo trên thanh công cụ."""
    canvas = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((0, 0, 255, 255), 48, "#102338")
    for line in (
        [(2, 10), (18, 1), (34, 10), (34, 28), (18, 37), (2, 28), (2, 10)],
        [(2, 10), (18, 19), (34, 10)],
        [(18, 19), (18, 37)],
        [(10, 6), (26, 15), (26, 32)],
        [(10, 15), (10, 32)],
    ):
        draw.line([(20 + x * 6, 14 + y * 6) for x, y in line], fill="#54ebcf", width=13, joint="curve")
    canvas.save(target, sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


def notices():
    base = Path(sys.base_prefix)
    texts = ["Python " + platform.python_version(), (base / "LICENSE.txt").read_text(encoding="utf-8")]
    for path in (base / "tcl").glob("*/license.terms"):
        texts.extend([path.parent.name, path.read_text(encoding="utf-8", errors="replace")])
    for package in sorted(metadata.distributions(), key=lambda p: p.name.lower()):
        for item in package.files or []:
            if ".dist-info/" in str(item) and item.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                texts.append(f"{package.name} {package.version} - {item.name}")
                texts.append(item.locate().read_text(encoding="utf-8", errors="replace"))
    return "\n\n".join(texts).encode("utf-8-sig")


def build(work):
    artwork = work / "cad.ico"
    icon(artwork)
    run([
        "--onefile", "--windowed", "--noupx", "--noconfirm", "--log-level=WARN",
        "--name", NAME, "--icon", str(artwork),
        "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
        "--add-data", f"{ROOT / 'static'}:static",
        "--add-data", f"{ROOT / 'core/template.xlsx'}:core",
        str(ROOT / "desktop.py"),
    ])
    exe = work / "dist" / f"{NAME}.exe"
    print("Kiểm tra bản đóng gói...", flush=True)
    subprocess.run([exe, "--check"], cwd=exe.parent, check=True, timeout=120,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release = OUTPUT / f"{NAME}-{app.version}-Win64.zip"
    with ZipFile(release, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        archive.write(exe, exe.name)
        archive.write(ROOT / "HUONG_DAN.txt", "HUONG_DAN.txt")
        archive.writestr("THIRD_PARTY_NOTICES.txt", notices())
    (OUTPUT / exe.name).write_bytes(exe.read_bytes())
    print(release, flush=True)


if __name__ == "__main__":
    if os.name != "nt" or platform.machine().upper() not in {"AMD64", "X86_64"} or sys.maxsize <= 2**32:
        sys.exit("Hãy đóng gói bằng Python 64-bit trên Windows x64.")
    with tempfile.TemporaryDirectory(prefix="cad-build-") as directory:
        build(Path(directory))
