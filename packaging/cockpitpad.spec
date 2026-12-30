# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the standalone CockpitPad Web Windows executable.

Build from the repository root:
    .venv\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\cockpitpad.spec

Output: dist\CockpitPadWeb.exe (one file, system tray, no console window).
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent

hidden = []
for package in ("uvicorn", "websockets", "starlette", "fastapi", "anyio", "pydantic", "backend"):
    hidden += collect_submodules(package)
hidden += [
    "pystray",
    "pystray._win32",
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageTk",
    "tkinter",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "httptools",
    "watchfiles",
]
hidden = sorted(set(hidden))

datas = [
    (str(ROOT / "frontend"), "frontend"),
    (str(ROOT / "profiles"), "profiles"),
    (str(ROOT / "scripts" / "CockpitPadExport.lua"), "scripts"),
]

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "PyInstaller"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="CockpitPadWeb",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon=str(ROOT / "packaging" / "cockpitpad.ico"),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
