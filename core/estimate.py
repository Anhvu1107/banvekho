"""Điền mẫu Office Open XML có sẵn. Không cần cài Excel trên máy chạy."""

import io
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def put(cell, value, formula=None):
    # Không biến nội dung tên dự án thành công thức Excel.
    if isinstance(value, str):
        cell.set("t", "inlineStr")
        for child in list(cell):
            cell.remove(child)
        ET.SubElement(ET.SubElement(cell, NS + "is"), NS + "t").text = value
    else:
        cell.set("t", "n")
        if formula:
            cell.find(NS + "f").text = formula
        v = cell.find(NS + "v")
        if v is None:
            v = ET.SubElement(cell, NS + "v")
        v.text = str(value)


def _rows(r):
    d = r.dims
    for edge in r.wall_edges:
        off = edge["offset"]
        note = (
            "Cắt theo góc trên DXF"
            if r.is_polygon
            else (f"Lùi {off:g} mm mỗi đầu vách" if off else "Vách suốt")
        )
        for j, w in enumerate(edge["panels"], 1):
            yield edge["name"], f"V{edge['index']}.{j}", w, d.height, note
    for name, parts in (("Nóc", r.roof_pieces), ("Đáy", r.floor_pieces)):
        for index, p in enumerate(parts):
            notes = []
            if r.is_polygon:
                notes.append("Cắt theo DXF")
            else:
                if d.corner_offset and index in (0, len(parts) - 1):
                    edge = "hai đầu" if len(parts) == 1 else ("trái" if index == 0 else "phải")
                    notes.append(f"Mí {edge} {d.corner_offset:g} mm")
                if index:
                    notes.append("Trái " + ("−" if name == "Nóc" else "+"))
                if index < len(parts) - 1:
                    notes.append("Phải " + ("+" if name == "Nóc" else "−"))
            yield (
                name,
                p["id"],
                p["width"],
                p["length"],
                " · ".join(notes) or "Nguyên tấm",
            )


def _fill(xml, r, price):
    root = ET.fromstring(xml)
    table = root.find(NS + "sheetData")
    cells = {c.get("r"): c for c in table.iter(NS + "c")}
    d = r.dims
    put(cells["B4"], "  /  ".join(s for s in [d.project_title, d.client_name, d.date_str] if s))
    label = (
        f"Đa giác {len(r.wall_edges)} cạnh"
        if r.is_polygon
        else f"Rộng {d.width:g} × dài {d.length:g} mm"
    )
    put(
        cells["B5"],
        f"{label}   |   Cao {d.height:g} mm   |   {d.panel_type}   |   Khổ {d.panel_std_width:g} mm   |   {r.total_panels_count} tấm",
    )
    put(
        cells["B6"],
        " ".join(r.warnings)
        or f"Phủ bì {r.total_panel_area:g} m²   |   Tổng phôi {r.cut_area:g} m²   |   V trong và ngoài tính riêng. "
        + ("Dùng U dưới chân kho." if d.use_bottom_u else "Tính V cả chân kho."),
    )
    if price:
        walls, face = r.wall_area, r.face_area
        quantities = [
            walls,
            face,
            face,
            r.v_inside_length,
            r.v_outside_length,
            r.u_length,
            round(walls + 2 * face, 8),
        ]
        for i, q in enumerate(quantities, 8):
            put(cells[f"D{i}"], q)
        # Đơn giá để trống. Excel tính thành tiền khi người dùng nhập giá.
    else:
        template = table.find(f"{NS}row[@r='8']")
        for row in list(table):
            if int(row.get("r")) >= 8:
                table.remove(row)
        for i, (name, code, width, length, note) in enumerate(_rows(r), 8):
            row = deepcopy(template)
            row.set("r", str(i))
            for c, value in zip(row, (name, code, width, length, width * length / 1e6, note)):
                col = c.get("r")[0]
                c.set("r", f"{col}{i}")
                put(c, value, f"D{i}*E{i}/1000000" if col == "F" else None)
            table.append(row)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def export_excel(result):
    buffer = io.BytesIO()
    with (
        ZipFile(Path(__file__).with_name("template.xlsx")) as src,
        ZipFile(buffer, "w", ZIP_DEFLATED) as dst,
    ):
        for path in src.namelist():
            data = src.read(path)
            if path in ("xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"):
                data = _fill(data, result, path.endswith("sheet1.xml"))
            dst.writestr(path, data)
    return buffer.getvalue()
