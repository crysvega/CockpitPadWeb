"""Windows system tray controller and restartable server lifecycle."""

from __future__ import annotations

import ctypes
import html
import logging
import os
import subprocess
import tempfile
import threading
import time
import webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

import uvicorn

from .config import Settings, get_lan_ipv4_addresses, get_user_data_dir, is_frozen

logger = logging.getLogger("cockpitpad.tray")

RUNNING_COLOR = "#22c55e"
STOPPED_COLOR = "#94a3b8"
STOPPED_ACCENT = "#f59e0b"
SOURCE_ROOT = Path(__file__).resolve().parent.parent


def get_log_path() -> Path:
    if is_frozen():
        return get_user_data_dir() / "cockpitpad.log"
    return SOURCE_ROOT / "logs" / "cockpitpad.log"


def configure_logging(path: Path | None = None) -> Path:
    """Configure a bounded, rotating UTF-8 log file."""
    path = Path(path) if path is not None else get_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=1024 * 1024, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    for name in ("cockpitpad", "uvicorn", "uvicorn.error"):
        target = logging.getLogger(name)
        target.setLevel(logging.INFO)
        target.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.disabled = True
    return path


class LogStream:
    """Text stream that sends print output and errors to a bounded log file."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, level: int = logging.INFO) -> None:
        self.level = level
        self._buffer = ""
        self._lock = threading.RLock()

    def write(self, text: str) -> int:
        if not text:
            return 0
        with self._lock:
            self._buffer += text
            lines = self._buffer.split("\n")
            self._buffer = lines.pop()
            if len(self._buffer) > 4096:
                lines.append(self._buffer)
                self._buffer = ""
            for line in lines:
                line = line.rstrip("\r")
                if line.strip():
                    logger.log(self.level, "%s", line)
        return len(text)

    def flush(self) -> None:
        with self._lock:
            if self._buffer.strip():
                logger.log(self.level, "%s", self._buffer)
            self._buffer = ""

    def isatty(self) -> bool:
        return False

    def writable(self) -> bool:
        return True


def get_tablet_url(port: int) -> str:
    try:
        ips = get_lan_ipv4_addresses()
    except OSError:
        ips = []
    return f"http://{ips[0] if ips else 'localhost'}:{port}"


def local_url(host: str, port: int) -> str:
    if host in ("", "0.0.0.0"):
        host = "127.0.0.1"
    elif host == "::":
        host = "::1"
    if ":" in host:
        return f"http://[{host}]:{port}"
    return f"http://{host}:{port}"


class ServerController:
    """Run Uvicorn in a background thread and allow repeated start/stop cycles."""

    def __init__(
        self,
        settings: Settings,
        app_factory: Callable[[Settings], object] | None = None,
        startup_timeout: float = 20.0,
        shutdown_timeout: float = 8.0,
    ) -> None:
        self.settings = settings
        self._app_factory = app_factory
        self.startup_timeout = startup_timeout
        self.shutdown_timeout = shutdown_timeout
        self._lock = threading.RLock()
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None

    @property
    def running(self) -> bool:
        server, thread = self._server, self._thread
        return bool(
            server is not None
            and thread is not None
            and thread.is_alive()
            and server.started
            and not server.should_exit
        )

    def start_server(self) -> bool:
        with self._lock:
            if self.running:
                return True
            if self._thread is not None and self._thread.is_alive():
                self.last_error = "The previous server instance is still stopping."
                logger.error(self.last_error)
                return False

            self.last_error = None
            self._server = None
            self._thread = None
            failure: list[str] = []
            try:
                factory = self._app_factory
                if factory is None:
                    from .app import create_app

                    factory = create_app
                # A fresh application avoids reusing tasks bound to a closed event loop.
                app = factory(self.settings)
                config = uvicorn.Config(
                    app,
                    host=self.settings.host,
                    port=self.settings.port,
                    log_config=None,
                    access_log=False,
                    timeout_graceful_shutdown=3,
                )
                server = uvicorn.Server(config)
            except Exception as exc:
                self.last_error = str(exc) or type(exc).__name__
                logger.exception("Could not initialize the server")
                return False

            def run() -> None:
                try:
                    server.run()
                except SystemExit as exc:
                    if exc.code not in (None, 0):
                        failure.append(
                            f"Server exited with code {exc.code}. Port {self.settings.port} may already be in use."
                        )
                except BaseException as exc:  # noqa: BLE001 - keep the tray alive
                    failure.append(str(exc) or type(exc).__name__)
                    logger.exception("Server stopped unexpectedly")

            thread = threading.Thread(target=run, name="cockpitpad-server", daemon=True)
            self._server = server
            self._thread = thread
            thread.start()

            deadline = time.monotonic() + self.startup_timeout
            while time.monotonic() < deadline:
                if self.running:
                    logger.info("Server started on %s:%s", self.settings.host, self.settings.port)
                    return True
                if not thread.is_alive():
                    break
                time.sleep(0.05)

            self.last_error = failure[0] if failure else (
                f"Could not start the server on port {self.settings.port}. See the log for details."
            )
            logger.error(self.last_error)
            if thread.is_alive():
                self.stop_server()
            else:
                thread.join(timeout=1)
            return False

    def stop_server(self) -> bool:
        with self._lock:
            server, thread = self._server, self._thread
            if server is None or thread is None:
                return True
            server.should_exit = True
            thread.join(timeout=self.shutdown_timeout)
            if thread.is_alive():
                logger.warning("Graceful shutdown timed out; forcing the server to stop")
                server.force_exit = True
                thread.join(timeout=3)
            if thread.is_alive():
                self.last_error = "The server did not stop in time."
                logger.error(self.last_error)
                return False
            self._server = None
            self._thread = None
            logger.info("Server stopped")
            return True

    start = start_server
    stop = stop_server


def create_icon_image(running: bool = True):
    """Generate an antialiased 64x64 aviation HUD icon."""
    from PIL import Image, ImageDraw

    scale = 4

    def box(coords):
        return tuple(int(c * scale) for c in coords)

    def points(coords):
        return [(int(x * scale), int(y * scale)) for x, y in coords]

    image = Image.new("RGBA", (64 * scale, 64 * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    color = RUNNING_COLOR if running else STOPPED_COLOR
    draw.rounded_rectangle(box((1, 1, 63, 63)), radius=14 * scale, fill="#0b1220", outline="#475569", width=2 * scale)
    draw.ellipse(box((7, 7, 57, 57)), fill="#111c2e", outline="#334155", width=2 * scale)
    draw.ellipse(box((11, 11, 53, 53)), outline=color, width=2 * scale)

    # Horizon and pitch reference marks.
    draw.line(points([(17, 23), (25, 23)]), fill=color, width=2 * scale)
    draw.line(points([(39, 23), (47, 23)]), fill=color, width=2 * scale)
    draw.line(points([(28, 18), (36, 18)]), fill=color, width=2 * scale)
    draw.line(points([(24, 43), (40, 43)]), fill=color, width=2 * scale)

    # Aircraft symbol.
    draw.line(points([(15, 33), (25, 33), (32, 37), (39, 33), (49, 33)]), fill=color, width=4 * scale, joint="curve")
    draw.ellipse(box((29, 30, 35, 36)), fill=color)

    # Status indicator.
    status = RUNNING_COLOR if running else STOPPED_ACCENT
    draw.ellipse(box((43, 43, 62, 62)), fill="#0b1220")
    draw.ellipse(box((46, 46, 59, 59)), fill=status)
    return image.resize((64, 64), Image.Resampling.LANCZOS)


def save_ico(path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image

    image = create_icon_image(True).resize((256, 256), Image.Resampling.LANCZOS)
    image.save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def _copy_windows_clipboard(text: str) -> None:
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    hwnd = user32.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, wintypes.HWND(-3), None, None, None)
    opened = False
    memory = None
    try:
        for _ in range(20):
            if user32.OpenClipboard(hwnd):
                opened = True
                break
            time.sleep(0.05)
        if not opened:
            raise OSError("The Windows clipboard is busy.")
        data = (text + "\0").encode("utf-16-le")
        memory = kernel32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not memory:
            raise MemoryError("Could not allocate clipboard memory.")
        pointer = kernel32.GlobalLock(memory)
        if not pointer:
            raise OSError("Could not lock clipboard memory.")
        ctypes.memmove(pointer, data, len(data))
        kernel32.GlobalUnlock(memory)
        if not user32.EmptyClipboard():
            raise OSError("Could not clear the Windows clipboard.")
        if not user32.SetClipboardData(13, memory):  # CF_UNICODETEXT
            raise OSError("Could not write to the Windows clipboard.")
        memory = None  # Ownership transferred to Windows.
    finally:
        if memory:
            kernel32.GlobalFree(memory)
        if opened:
            user32.CloseClipboard()
        if hwnd:
            user32.DestroyWindow(hwnd)


def copy_to_clipboard(text: str) -> None:
    if os.name == "nt":
        try:
            _copy_windows_clipboard(text)
            return
        except Exception:
            logger.warning("Native clipboard access failed; trying clip.exe", exc_info=True)
        subprocess.run(
            ["clip.exe"],
            input=("\ufeff" + text).encode("utf-16-le"),
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return

    import tkinter as tk

    root = tk.Tk()
    try:
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
    finally:
        root.destroy()


def load_pystray():
    import pystray
    from PIL import Image  # noqa: F401

    return pystray


class TrayApp:
    def __init__(self, controller: ServerController, log_path: Path, tray_module=None) -> None:
        self.controller = controller
        self.log_path = Path(log_path)
        self._pystray = tray_module if tray_module is not None else load_pystray()
        self._closing = threading.Event()
        self._url_lock = threading.Lock()
        self._tablet_url = get_tablet_url(controller.settings.port)
        self._dialog_thread: threading.Thread | None = None
        self._dialog_lock = threading.Lock()
        self._dialog_close = threading.Event()
        self._dialog_focus = threading.Event()
        self._notify_lock = threading.Lock()
        self._notify_timer: threading.Timer | None = None
        self._refresh_lock = threading.RLock()
        self._last_visual: tuple | None = None
        self.icon = self._pystray.Icon(
            "CockpitPadWeb",
            icon=create_icon_image(controller.running),
            title=self.tooltip(),
            menu=self.build_menu(),
        )

    @property
    def tablet_url(self) -> str:
        with self._url_lock:
            return self._tablet_url

    @property
    def local_address(self) -> str:
        s = self.controller.settings
        return local_url(s.host, s.port)

    def refresh_url(self) -> str:
        url = get_tablet_url(self.controller.settings.port)
        with self._url_lock:
            self._tablet_url = url
        return url

    def tooltip(self) -> str:
        if self.controller.running:
            return f"CockpitPad Web — Running ({self.tablet_url})"[:127]
        return "CockpitPad Web — Stopped"

    def status_text(self) -> str:
        return f"Running · {self.tablet_url}" if self.controller.running else "Stopped"

    def build_menu(self):
        p = self._pystray
        item = p.MenuItem

        def safe(action):
            def wrapped() -> None:
                if self._closing.is_set() and action != self.quit:
                    return
                try:
                    action()
                except Exception:
                    logger.exception("Tray action failed")
                    self.notify("The action failed. Open View Log for details.")
                finally:
                    if not self._closing.is_set():
                        self.refresh()
            return wrapped

        return p.Menu(
            item(
                lambda _: self.status_text(),
                safe(self.copy_url),
                enabled=lambda _: self.controller.running,
            ),
            item("Open in Browser", safe(self.open_browser)),
            item("Show Tablet URL...", safe(self.show_url_dialog), default=True),
            item("Copy Tablet URL", safe(self.copy_url)),
            p.Menu.SEPARATOR,
            item(lambda _: "Stop Server" if self.controller.running else "Start Server", safe(self.toggle_server)),
            item("View Log", safe(self.view_log)),
            p.Menu.SEPARATOR,
            item("Quit", safe(self.quit)),
        )

    def refresh(self) -> None:
        with self._refresh_lock:
            running = self.controller.running
            title = self.tooltip()
            visual = (running, title)
            try:
                if self._last_visual is None or self._last_visual[0] != running:
                    self.icon.icon = create_icon_image(running)
                self.icon.title = title
                if visual != self._last_visual:
                    self.icon.update_menu()
                self._last_visual = visual
            except Exception:
                logger.debug("Could not refresh the tray icon", exc_info=True)

    def notify(self, message: str, seconds: float = 5.0) -> None:
        with self._notify_lock:
            if self._notify_timer is not None:
                self._notify_timer.cancel()
            try:
                self.icon.notify(message, "CockpitPad Web")
            except Exception:
                logger.debug("Tray notification is unavailable", exc_info=True)
                return

            def remove() -> None:
                try:
                    if not self._closing.is_set():
                        self.icon.remove_notification()
                except Exception:
                    logger.debug("Could not remove tray notification", exc_info=True)

            timer = threading.Timer(seconds, remove)
            timer.daemon = True
            self._notify_timer = timer
            timer.start()

    def _start(self) -> bool:
        if self.controller.start_server():
            self.refresh_url()
            return True
        self.notify(self.controller.last_error or "Could not start the server. Open View Log for details.", 8)
        return False

    def toggle_server(self) -> None:
        if self.controller.running:
            if not self.controller.stop_server():
                self.notify(self.controller.last_error or "Could not stop the server.", 8)
        else:
            self._start()
        self.refresh()

    def open_browser(self) -> None:
        if self.controller.running or self._start():
            self.refresh()
            webbrowser.open(self.local_address)

    def copy_url(self) -> None:
        url = self.refresh_url()
        copy_to_clipboard(url)
        self.notify(f"Copied: {url}", 3)

    def view_log(self) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.touch(exist_ok=True)
        if os.name == "nt":
            try:
                os.startfile(str(self.log_path))  # type: ignore[attr-defined]
            except OSError:
                subprocess.Popen(["notepad.exe", str(self.log_path)])
        else:
            webbrowser.open(self.log_path.resolve().as_uri())

    def url_entries(self) -> list[tuple[str, str]]:
        url = self.refresh_url()
        return [
            ("Open this URL on a tablet or phone on the same network", url),
            ("VR Kneeboard", f"{url}/?vr=1"),
            ("CAM mode", f"{url}/?cam=1"),
        ]

    def show_url_dialog(self) -> None:
        with self._dialog_lock:
            if self._dialog_thread is not None and self._dialog_thread.is_alive():
                self._dialog_focus.set()
                return
            self._dialog_close.clear()
            self._dialog_focus.clear()
            self._dialog_thread = threading.Thread(target=self._dialog_worker, name="cockpitpad-url-dialog", daemon=True)
            self._dialog_thread.start()

    def _dialog_worker(self) -> None:
        try:
            self._show_tk_dialog()
        except Exception:
            logger.warning("Could not open the URL dialog; using the browser fallback", exc_info=True)
            if not self._closing.is_set():
                self._show_browser_card()
        finally:
            # Release Tkinter objects on the thread that created them.
            import gc

            gc.collect()

    def _show_tk_dialog(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        try:
            bg, card, fg, muted, accent = "#0b1220", "#152033", "#f8fafc", "#94a3b8", "#22c55e"
            root.title("CockpitPad Web — Tablet URL")
            root.configure(bg=bg)
            root.resizable(False, False)

            from PIL import ImageTk

            icon = ImageTk.PhotoImage(create_icon_image(self.controller.running), master=root)
            root.iconphoto(True, icon)

            body = tk.Frame(root, bg=bg, padx=24, pady=20)
            body.pack(fill="both", expand=True)
            tk.Label(body, text="CockpitPad Web", bg=bg, fg=fg, font=("Segoe UI", 15, "bold")).pack(anchor="w")

            entries = self.url_entries()
            for index, (label, url) in enumerate(entries):
                frame = tk.Frame(body, bg=card, padx=16, pady=10)
                frame.pack(fill="x", pady=(12 if index == 0 else 8, 0))
                tk.Label(frame, text=label, bg=card, fg=muted, font=("Segoe UI", 9), anchor="w").pack(fill="x")
                link = tk.Label(
                    frame,
                    text=url,
                    bg=card,
                    fg=accent if index == 0 else fg,
                    font=("Segoe UI", 20 if index == 0 else 11, "bold" if index == 0 else "normal"),
                    anchor="w",
                    cursor="hand2",
                )
                link.pack(fill="x", pady=(3, 0))

                def open_link(_event=None, value=url) -> None:
                    threading.Thread(target=self._open_url, args=(value,), daemon=True).start()

                link.bind("<Button-1>", open_link)

            feedback = tk.Label(
                body,
                text="" if self.controller.running else "The server is stopped. Select Start Server from the tray menu to connect.",
                bg=bg, fg=muted, font=("Segoe UI", 9), anchor="w",
            )
            feedback.pack(fill="x", pady=(10, 0))

            def copy() -> None:
                url = entries[0][1]
                try:
                    copy_to_clipboard(url)
                    feedback.configure(text=f"Copied: {url}")
                except Exception:
                    logger.exception("Could not copy the tablet URL")
                    feedback.configure(text="Could not copy the URL. See the log for details.")

            buttons = tk.Frame(body, bg=bg)
            buttons.pack(fill="x", pady=(10, 0))
            tk.Button(
                buttons, text="Copy URL", command=copy, bg=accent, fg="#052e16",
                activebackground="#4ade80", activeforeground="#052e16",
                relief="flat", padx=18, pady=6, font=("Segoe UI", 10, "bold"), cursor="hand2",
            ).pack(side="left")
            tk.Button(
                buttons, text="Open in Browser",
                command=lambda: threading.Thread(target=self.open_browser, daemon=True).start(),
                bg="#1e293b", fg=fg, activebackground="#334155", activeforeground=fg,
                relief="flat", padx=14, pady=6, font=("Segoe UI", 10), cursor="hand2",
            ).pack(side="left", padx=(8, 0))
            tk.Button(
                buttons, text="Close", command=root.destroy,
                bg="#1e293b", fg=fg, activebackground="#334155", activeforeground=fg,
                relief="flat", padx=14, pady=6, font=("Segoe UI", 10), cursor="hand2",
            ).pack(side="right")
            root.bind("<Escape>", lambda _event: root.destroy())

            root.update_idletasks()
            width, height = max(root.winfo_reqwidth(), 480), root.winfo_reqheight()
            x = max(0, (root.winfo_screenwidth() - width) // 2)
            y = max(0, (root.winfo_screenheight() - height) // 2)
            root.geometry(f"{width}x{height}+{x}+{y}")

            def bring_to_front() -> None:
                root.deiconify()
                root.lift()
                root.attributes("-topmost", True)
                root.after(200, lambda: root.attributes("-topmost", False))
                root.focus_force()

            def poll() -> None:
                if self._dialog_close.is_set() or self._closing.is_set():
                    root.destroy()
                    return
                if self._dialog_focus.is_set():
                    self._dialog_focus.clear()
                    bring_to_front()
                root.after(150, poll)

            bring_to_front()
            root.after(150, poll)
            root.mainloop()
        finally:
            try:
                root.destroy()
            except Exception:
                pass

    def _open_url(self, url: str) -> None:
        try:
            if self.controller.running or self._start():
                self.refresh()
                webbrowser.open(url)
        except Exception:
            logger.exception("Could not open the browser")

    def fallback_html(self) -> str:
        entries = self.url_entries()
        blocks = []
        for index, (label, url) in enumerate(entries):
            safe = html.escape(url, quote=True)
            blocks.append(
                f'<section><div class="label">{html.escape(label)}</div>'
                f'<a class="{"primary" if index == 0 else ""}" href="{safe}">{safe}</a></section>'
            )
        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CockpitPad Web — Tablet URL</title>
<style>
body {{ background:#0b1220; color:#f8fafc; font-family:Segoe UI,Arial,sans-serif; margin:0; padding:32px; }}
main {{ max-width:520px; margin:auto; }}
section {{ background:#152033; padding:16px; border-radius:8px; margin:12px 0; }}
.label {{ color:#94a3b8; font-size:13px; margin-bottom:6px; }}
a {{ color:#f8fafc; text-decoration:none; overflow-wrap:anywhere; }}
.primary {{ color:#22c55e; font-size:28px; font-weight:700; }}
button {{ background:#22c55e; color:#052e16; border:0; border-radius:6px; padding:10px 18px; font-weight:700; cursor:pointer; }}
</style></head><body><main><h1>CockpitPad Web</h1>{''.join(blocks)}
<button id="copy">Copy URL</button><p id="feedback"></p></main>
<script>
document.getElementById('copy').addEventListener('click', function () {{
  const url = document.querySelector('.primary').textContent;
  const area = document.createElement('textarea');
  area.value = url; document.body.appendChild(area); area.select();
  const ok = document.execCommand('copy'); area.remove();
  document.getElementById('feedback').textContent = ok ? 'Copied: ' + url : 'Select the URL to copy it.';
}});
</script></body></html>"""

    def _show_browser_card(self) -> None:
        path = Path(tempfile.gettempdir()) / "cockpitpad-tablet-url.html"
        path.write_text(self.fallback_html(), encoding="utf-8")
        webbrowser.open(path.resolve().as_uri())

    def quit(self) -> None:
        if self._closing.is_set():
            return
        self._closing.set()
        self._dialog_close.set()
        try:
            self.controller.stop_server()
        finally:
            with self._notify_lock:
                if self._notify_timer is not None:
                    self._notify_timer.cancel()
            try:
                self.icon.visible = False
            except Exception:
                logger.debug("Could not hide the tray icon", exc_info=True)
            self.icon.stop()
            logger.info("CockpitPad Web exited")

    def run(self) -> None:
        def setup(icon) -> None:
            icon.visible = True
            self.refresh()
            if self.controller.running:
                self.notify(
                    f"Running at {self.tablet_url} — Right-click the tray icon to control the server.",
                    6,
                )
            else:
                self.notify(
                    (self.controller.last_error or "The server could not start.")
                    + " Right-click the tray icon to try again or view the log.",
                    8,
                )

        def monitor() -> None:
            ticks = 0
            while not self._closing.wait(2):
                ticks += 1
                if ticks % 5 == 0:
                    self.refresh_url()
                    ticks = 0
                self.refresh()

        self.controller.start_server()
        self.refresh_url()
        watcher = threading.Thread(target=monitor, name="cockpitpad-tray-monitor", daemon=True)
        watcher.start()
        try:
            self.icon.run(setup=setup)
        finally:
            self._closing.set()
            self._dialog_close.set()
            self.controller.stop_server()
            if self._notify_timer is not None:
                self._notify_timer.cancel()


def run_tray(settings: Settings, log_path: Path) -> None:
    TrayApp(ServerController(settings), log_path).run()


if __name__ == "__main__":
    save_ico(SOURCE_ROOT / "packaging" / "cockpitpad.ico")
