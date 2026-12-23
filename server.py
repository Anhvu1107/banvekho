import io
import math
import sys
import threading
import time
import webbrowser
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.calculator import ColdRoomDimensions, calculate_cold_room
from core.dxf_builder import ColdRoomDXFBuilder
from core.estimate import export_excel
from core.roof_pdf import export_roof_pdf
from core.roof_section import build_plan_details, build_roof_section
from core.sheet_pdf import export_sheet_pdf

app = FastAPI(title="Bản vẽ kho lạnh", version="2.3.1")
STATIC = Path(__file__).resolve().parent / "static"


class ColdRoomRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_max_length=140)
    mode: Literal["rect", "poly"] = "rect"
    width: float = 2500
    length: float = 3000
    height: float = 2200
    panel_thickness: float = 75
    panel_std_width: float = 1220
    min_panel_width: float = 100
    corner_offset: float = 30
    corner_direction: Literal["auto", "length", "width"] = "auto"
    use_bottom_u: bool = False
    align_long_walls: bool = False
    drawing_note: str = Field(default="", max_length=94)
    density: str = "14 / 16 kg/m³"
    panel_type: str = ""
    company_name: str = ColdRoomDimensions.company_name
    client_name: str = ""
    project_title: str = "KHO LẠNH"
    date_str: str = Field(default_factory=lambda: date.today().strftime("%d/%m/%Y"))
    vertices: list[tuple[float, float]] = Field(default_factory=list, max_length=100)

    @field_validator(
        "width",
        "length",
        "height",
        "panel_thickness",
        "panel_std_width",
        "min_panel_width",
        "corner_offset",
    )
    @classmethod
    def precision(cls, v):
        if not math.isfinite(v) or v != round(v, 1):
            raise ValueError("Kích thước chỉ nhận tối đa một chữ số thập phân.")
        return v

    @field_validator(
        "drawing_note",
        "company_name",
        "client_name",
        "project_title",
        "date_str",
        "panel_type",
        "density",
    )
    @classmethod
    def single_line(cls, v):
        return "".join(c for c in v if c.isprintable()).strip()


def compute(req):
    dims = ColdRoomDimensions(**req.model_dump())
    if not dims.panel_type or dims.panel_type.startswith("Panel EPS Dày "):
        dims.panel_type = f"Panel EPS Dày {dims.panel_thickness:g} mm"
    try:
        return calculate_cold_room(dims)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/calculate")
def api_calculate(req: ColdRoomRequest):
    result = compute(req)
    return {
        **asdict(result),
        "roof_section": build_roof_section(result),
        "plan_details": build_plan_details(result),
    }


def download(result, content, ext, mime, prefix=""):
    d = result.dims
    label = (
        f"DaGiac_{len(d.vertices)}Canh_H{d.height:g}"
        if result.is_polygon
        else f"{d.width:g}x{d.length:g}x{d.height:g}"
    )
    return Response(
        content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="KhoLanh_{prefix}{label}.{ext}"',
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/export-dxf")
def api_export_dxf(req: ColdRoomRequest):
    result = compute(req)
    doc = ColdRoomDXFBuilder(result).compose()
    stream = io.StringIO()
    doc.write(stream)
    data = stream.getvalue().replace("\n", "\r\n").encode("utf-8")
    return download(result, data, "dxf", "application/dxf")


def pdf_download(req, render, prefix):
    result = compute(req)
    try:
        return download(result, render(result), "pdf", "application/pdf", prefix)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/export-pdf")
def api_export_pdf(req: ColdRoomRequest):
    return pdf_download(req, export_roof_pdf, "NocDay_")


@app.post("/api/export-pdf-all")
def api_export_sheet_pdf(req: ColdRoomRequest):
    return pdf_download(req, export_sheet_pdf, "BanVe_A4_")


@app.post("/api/export-excel")
def api_export_excel(req: ColdRoomRequest):
    result = compute(req)
    return download(
        result,
        export_excel(result),
        "xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/")
def read_root():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/health")
def health():
    return {"app": "kholanh-cad", "version": app.version}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


if __name__ == "__main__":
    import json
    import socket
    import urllib.request

    import uvicorn

    host = "127.0.0.1"
    port = 8000
    auto_open = "--open" in sys.argv
    while True:
        url = f"http://{host}:{port}/"
        with socket.socket() as probe:
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                probe.bind((host, port))
                break
            except OSError:
                pass
        try:
            with urllib.request.urlopen(url + "api/health", timeout=0.6) as response:
                if json.load(response) == health():
                    if auto_open:
                        webbrowser.open(url)
                    print(url)
                    sys.exit(0)
        except (OSError, ValueError):
            pass
        port += 1
        if port > 8099:
            sys.exit("Không có cổng trống trong khoảng 8000–8099.")

    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port))
    if auto_open:

        def open_ready():
            while not server.started:
                time.sleep(0.1)
            webbrowser.open(url)

        threading.Thread(target=open_ready, daemon=True).start()
    server.run()
