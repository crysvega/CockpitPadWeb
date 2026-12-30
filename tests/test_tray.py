"""System tray, icon generation, and restartable server tests."""

from __future__ import annotations

import json
import logging
import socket
import sys
import time
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

from backend import tray
from backend.config import Settings

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def request(port: int, path: str = "/"):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
        return response.status, response.read()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        host="127.0.0.1",
        port=free_port(),
        mode="demo",
        multicast_port=0,
        flight_export_port=0,
        data_dir=tmp_path / "data",
    )


@pytest.fixture
def controller(settings):
    c = tray.ServerController(settings)
    try:
        yield c
    finally:
        c.stop_server()


def assert_port_free(port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if sys.platform != "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.listen(1)


def test_server_start_stop_restart(controller, settings):
    port = settings.port
    assert not controller.running
    for _ in range(2):
        assert controller.start(), controller.last_error
        assert controller.running
        assert request(port, "/")[0] == 200
        status, body = request(port, "/api/status")
        assert status == 200
        assert json.loads(body)["version"] == "0.4.5"
        thread = controller._thread
        assert controller.stop()
        assert not controller.running
        assert thread is not None and not thread.is_alive()
        assert_port_free(port)
    assert controller.stop()  # Stopping twice is harmless.


def test_server_shutdown_with_connected_websocket(controller, settings):
    from websockets.sync.client import connect

    assert controller.start_server(), controller.last_error
    with connect(f"ws://127.0.0.1:{settings.port}/ws", open_timeout=5, close_timeout=2) as ws:
        assert json.loads(ws.recv(timeout=5))["type"] == "snapshot"
        started = time.monotonic()
        assert controller.stop_server()
        assert time.monotonic() - started < 8
    assert_port_free(settings.port)
    assert controller.start_server(), controller.last_error
    assert request(settings.port)[0] == 200


def test_port_conflict_can_be_retried(controller, settings):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as blocker:
        if sys.platform == "win32":
            blocker.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        blocker.bind(("127.0.0.1", settings.port))
        blocker.listen(1)
        assert not controller.start_server()
        assert not controller.running
        assert controller.last_error
    assert controller.start_server(), controller.last_error


def test_icon_generation(tmp_path):
    from PIL import Image

    running = tray.create_icon_image(True)
    stopped = tray.create_icon_image(False)
    for image in (running, stopped):
        assert image.size == (64, 64)
        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0
    assert running.tobytes() != stopped.tobytes()
    assert running.getpixel((52, 52))[:3] == (0x22, 0xC5, 0x5E)
    assert stopped.getpixel((52, 52))[:3] == (0xF5, 0x9E, 0x0B)

    path = tmp_path / "cockpitpad.ico"
    tray.save_ico(path)
    for candidate in (path, ROOT / "packaging" / "cockpitpad.ico"):
        with Image.open(candidate) as icon:
            assert icon.format == "ICO"
            assert (16, 16) in icon.info["sizes"]
            assert (64, 64) in icon.info["sizes"]
            assert (256, 256) in icon.info["sizes"]


def test_url_formatting(monkeypatch):
    monkeypatch.setattr(tray, "get_lan_ipv4_addresses", lambda: ["192.168.1.20", "10.0.0.2"])
    assert tray.get_tablet_url(8080) == "http://192.168.1.20:8080"
    monkeypatch.setattr(tray, "get_lan_ipv4_addresses", lambda: [])
    assert tray.get_tablet_url(8080) == "http://localhost:8080"
    assert tray.local_url("0.0.0.0", 8080) == "http://127.0.0.1:8080"
    assert tray.local_url("::", 8080) == "http://[::1]:8080"


@pytest.fixture
def tray_module():
    # Load the platform-independent menu classes without opening a display.
    import importlib.util

    spec = importlib.util.find_spec("pystray")
    assert spec is not None and spec.submodule_search_locations is not None
    base_path = Path(list(spec.submodule_search_locations)[0]) / "_base.py"
    base_spec = importlib.util.spec_from_file_location("cockpitpad_test_pystray_base", base_path)
    _base = importlib.util.module_from_spec(base_spec)
    base_spec.loader.exec_module(_base)

    class FakeIcon(_base.Icon):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.notifications = []
            self.menu_updates = 0
            self.stopped = False

        def _notify(self, message, title=None):
            self.notifications.append(message)

        def _remove_notification(self):
            pass

        def _update_menu(self):
            self.menu_updates += 1

        def _update_icon(self):
            pass

        def _show(self):
            pass

        def _hide(self):
            pass

        def stop(self):
            self.stopped = True

    class Module:
        Icon = FakeIcon
        Menu = _base.Menu
        MenuItem = _base.MenuItem

    return Module


@pytest.fixture
def app(controller, tmp_path, tray_module, monkeypatch):
    monkeypatch.setattr(tray, "get_lan_ipv4_addresses", lambda: ["192.168.1.20"])
    a = tray.TrayApp(controller, tmp_path / "cockpitpad.log", tray_module=tray_module)
    try:
        yield a
    finally:
        if a._notify_timer:
            a._notify_timer.cancel()


def test_menu_structure_and_actions(app, controller, settings, monkeypatch):
    copied, opened = [], []
    monkeypatch.setattr(tray, "copy_to_clipboard", copied.append)
    monkeypatch.setattr(tray.webbrowser, "open", opened.append)

    def labels():
        return ["---" if item is app._pystray.Menu.SEPARATOR else item.text for item in app.icon.menu]

    def click(label):
        item = next(item for item in app.icon.menu if item.text == label)
        assert item.enabled
        item(app.icon)

    url = f"http://192.168.1.20:{settings.port}"
    assert labels() == [
        "Stopped", "Open in Browser", "Show Tablet URL...", "Copy Tablet URL", "---",
        "Start Server", "View Log", "---", "Quit",
    ]
    assert app.icon.title == "CockpitPad Web — Stopped"
    assert not list(app.icon.menu)[0].enabled

    click("Start Server")
    assert controller.running
    assert app.icon.title == f"CockpitPad Web — Running ({url})"
    assert labels()[0] == f"Running · {url}"
    assert "Stop Server" in labels()
    assert app.icon.icon.tobytes() == tray.create_icon_image(True).tobytes()

    click(f"Running · {url}")
    click("Copy Tablet URL")
    assert copied == [url, url]
    assert app.icon.notifications[-1] == f"Copied: {url}"

    click("Stop Server")
    assert not controller.running
    assert not app.icon.stopped
    assert app.icon.title == "CockpitPad Web — Stopped"
    assert app.icon.icon.tobytes() == tray.create_icon_image(False).tobytes()
    assert_port_free(settings.port)

    click("Open in Browser")
    assert controller.running
    assert opened == [f"http://127.0.0.1:{settings.port}"]

    entries = dict((label, value) for label, value in app.url_entries())
    assert entries["VR Kneeboard"] == url + "/?vr=1"
    assert entries["CAM mode"] == url + "/?cam=1"
    page = app.fallback_html()
    assert url in page and url + "/?vr=1" in page and url + "/?cam=1" in page

    click("Quit")
    assert not controller.running
    assert app.icon.stopped
    assert_port_free(settings.port)


def test_dialog_falls_back_to_browser_card(app, monkeypatch, tmp_path):
    def unavailable():
        raise ImportError("tkinter unavailable")

    opened = []
    monkeypatch.setattr(app, "_show_tk_dialog", unavailable)
    monkeypatch.setattr(tray.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(tray.webbrowser, "open", opened.append)
    app._dialog_worker()
    path = tmp_path / "cockpitpad-tablet-url.html"
    assert opened == [path.resolve().as_uri()]
    assert "Copy URL" in path.read_text(encoding="utf-8")


def test_log_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(tray, "is_frozen", lambda: False)
    assert tray.get_log_path() == ROOT / "logs" / "cockpitpad.log"
    monkeypatch.setattr(tray, "is_frozen", lambda: True)
    monkeypatch.setattr(tray, "get_user_data_dir", lambda: tmp_path)
    assert tray.get_log_path() == tmp_path / "cockpitpad.log"


def test_rotating_log(tmp_path):
    root = logging.getLogger()
    before = list(root.handlers)
    old_level = root.level
    access = logging.getLogger("uvicorn.access")
    old_access = (list(access.handlers), access.disabled)
    path = tmp_path / "logs" / "cockpitpad.log"
    try:
        assert tray.configure_logging(path) == path
        handler = next(h for h in root.handlers if h not in before)
        assert isinstance(handler, RotatingFileHandler)
        assert handler.maxBytes > 0 and handler.backupCount > 0
        handler.maxBytes = 500
        stream = tray.LogStream()
        for i in range(100):
            stream.write(f"Test log message {i}\n")
        stream.flush()
        assert path.is_file()
        assert len(list(path.parent.iterdir())) <= 3
        assert "Test log message 99" in path.read_text(encoding="utf-8")
    finally:
        for handler in list(root.handlers):
            if handler not in before:
                root.removeHandler(handler)
                handler.close()
        root.setLevel(old_level)
        access.handlers[:] = old_access[0]
        access.disabled = old_access[1]


@pytest.mark.parametrize(
    "platform,extra,expected",
    [
        ("win32", [], "tray"),
        ("win32", ["--no-tray"], "console"),
        ("linux", [], "console"),
    ],
)
def test_cli_selects_launch_mode(monkeypatch, tmp_path, settings, platform, extra, expected):
    import run

    calls = []
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(sys, "argv", ["run.py", "--mode", "demo", *extra])
    monkeypatch.setattr(tray, "load_pystray", lambda: object())
    monkeypatch.setattr(tray, "configure_logging", lambda: tmp_path / "cockpitpad.log")
    monkeypatch.setattr(tray, "run_tray", lambda s, p: calls.append("tray"))
    monkeypatch.setattr("backend.app.create_app", lambda s: object())
    monkeypatch.setattr(run.uvicorn, "run", lambda *a, **kw: calls.append("console"))
    original_out, original_err = sys.stdout, sys.stderr
    try:
        run.main()
    finally:
        sys.stdout, sys.stderr = original_out, original_err
    assert calls == [expected]


def test_windows_packaging_uses_tray():
    spec = (ROOT / "packaging" / "cockpitpad.spec").read_text(encoding="utf-8")
    assert "console=False" in spec
    assert "cockpitpad.ico" in spec
    for dependency in ("pystray", "PIL", "pystray._win32"):
        assert f'"{dependency}"' in spec
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "pystray" in requirements and "Pillow" in requirements
    launcher = (ROOT / "start_cockpitpad.bat").read_text(encoding="utf-8")
    assert r'start "" ".venv\Scripts\pythonw.exe" run.py %*' in launcher
    assert "--no-tray" in launcher
