"""Trình mở bản Windows. Giao diện và các lệnh xuất dùng chung với server.py."""

import io
import json
import multiprocessing
import os
import socket
import sys
import threading
import time
import tkinter as tk
import traceback
from http.client import HTTPConnection, HTTPException
from tempfile import NamedTemporaryFile
from tkinter import messagebox
from zipfile import ZipFile

import uvicorn

from server import app, health

HOST = "127.0.0.1"
TITLE = "CAD Kho Lạnh"


def request(port, path, payload=None):
    connection = HTTPConnection(HOST, port, timeout=0.6 if payload is None else 20)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError(f"{path} - HTTP {response.status}")
        return response.read()
    finally:
        connection.close()


def find_port(sock, check):
    # Giữ socket từ lúc chọn cổng đến lúc phục vụ để tránh mở hai bản cùng cổng.
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    for port in ([0] if check else range(8765, 8785)):
        try:
            sock.bind((HOST, port))
        except OSError:
            try:
                if json.loads(request(port, "/api/health")) == health():
                    return port, True
            except (OSError, ValueError, HTTPException):
                pass
        else:
            return sock.getsockname()[1], False
    raise OSError("Không tìm được cổng trống trên máy để mở bản vẽ.")


def check_exports(port):
    """Kiểm tra các tệp tĩnh và thư viện từ chính bản đã đóng gói."""
    page = request(port, "/")
    if b"pdfAll" not in page or json.loads(request(port, "/api/health")) != health():
        raise RuntimeError("Thiếu giao diện hoặc sai phiên bản.")
    for asset in ("style.css", "js/view.js", "js/side-view.js", "js/app.js"):
        if not request(port, "/static/" + asset):
            raise RuntimeError(asset)
    params = {"client_name": "Kiểm tra bản vẽ", "align_long_walls": True}
    result = json.loads(request(port, "/api/calculate", params))
    if result["roof_length_panels"] != [500, 1220, 1220]:
        raise RuntimeError("Sai kết quả chia tấm.")
    for kind in ("pdf", "pdf-all"):
        pdf = request(port, "/api/export-" + kind, params)
        if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
            raise RuntimeError(kind)
    if b"ENTITIES" not in request(port, "/api/export-dxf", params):
        raise RuntimeError("DXF")
    with ZipFile(io.BytesIO(request(port, "/api/export-excel", params))) as workbook:
        if workbook.testzip() or "xl/worksheets/sheet2.xml" not in workbook.namelist():
            raise RuntimeError("Excel")


def control_window(root, url):
    root.title(TITLE)
    root.resizable(False, False)
    root.configure(bg="#102338")
    if getattr(sys, "frozen", False):
        root.iconbitmap(sys.executable)
    frame = tk.Frame(root, bg="#102338", padx=24, pady=20)
    frame.pack()

    def label(value, size=10, color="#c8d8eb", bold=False, space=3):
        tk.Label(
            frame, text=value, bg="#102338", fg=color,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        ).pack(anchor="w", pady=(space, 0))

    label(TITLE, 17, "white", True, 0)
    label(f"Đang chạy trên máy này   •   {app.version}", 10, "#65ebcd", True)
    label("Bạn có thể thu nhỏ cửa sổ này trong lúc vẽ.", space=14)
    label(url)
    actions = tk.Frame(frame, bg="#102338")
    actions.pack(fill="x", pady=(20, 0))

    def open_page():
        try:
            os.startfile(url)
        except OSError:
            messagebox.showinfo(TITLE, f"Vui lòng nhập địa chỉ này vào trình duyệt\n{url}", parent=root)

    for title, action, bg, fg in (
        ("Mở bản vẽ", open_page, "#53e2c1", "#092538"),
        ("Thoát ứng dụng", root.quit, "#243e59", "white"),
    ):
        tk.Button(
            actions, text=title, command=action, fg=fg, bg=bg, font=("Segoe UI", 10, "bold"),
            activebackground="#d7fff5", activeforeground="#092538", bd=0, padx=16, pady=8,
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))
    root.protocol("WM_DELETE_WINDOW", root.quit)
    root.update_idletasks()
    return open_page


def run(check):
    with socket.socket() as sock:
        port, existing = find_port(sock, check)
        url = f"http://{HOST}:{port}/"
        if existing:
            os.startfile(url)
            return
        root = tk.Tk()
        root.withdraw()
        open_page = control_window(root, url)
        config = uvicorn.Config(
            app, host=HOST, port=port, http="h11", loop="asyncio", ws="none",
            log_config=None, access_log=False,
        )
        server = uvicorn.Server(config)
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Không khởi động được dịch vụ bản vẽ.")
                time.sleep(0.04)
            if check:
                check_exports(port)
            else:
                root.deiconify()
                root.after(100, open_page)
                root.mainloop()
        finally:
            server.should_exit = True
            worker.join(timeout=8)
            root.destroy()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    checking = "--check" in sys.argv
    try:
        run(checking)
    except Exception as error:  # noqa: BLE001 - Báo lỗi khởi động khi chạy không có cửa sổ dòng lệnh.
        if checking:
            with NamedTemporaryFile("w", prefix="CADKhoLanh-check-", suffix=".txt", encoding="utf-8", delete=False) as log:
                traceback.print_exc(file=log)
            if sys.stderr:
                traceback.print_exc()
        else:
            messagebox.showerror(TITLE, f"Không mở được ứng dụng.\n{error}")
        sys.exit(1)
