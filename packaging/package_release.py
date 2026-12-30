"""Create the standalone Windows release ZIP and SHA-256 checksums."""

from __future__ import annotations

import ast
import hashlib
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    version = None
    tree = ast.parse((ROOT / "run.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "VERSION" for target in node.targets
        ):
            version = ast.literal_eval(node.value)
    if not version:
        raise SystemExit("Could not determine the CockpitPad Web version.")

    exe = ROOT / "dist" / "CockpitPadWeb.exe"
    release = ROOT / "release"
    release.mkdir(parents=True, exist_ok=True)
    archive = release / f"CockpitPadWeb-v{version}-Windows.zip"
    files = [
        (exe, "CockpitPadWeb.exe"),
        (ROOT / "packaging" / "setup_dcs_and_firewall.bat", "setup_dcs_and_firewall.bat"),
        (ROOT / "start_vr_kneeboard.bat", "start_vr_kneeboard.bat"),
        (ROOT / "packaging" / "README-standalone.txt", "README.txt"),
        (ROOT / "scripts" / "CockpitPadExport.lua", "scripts/CockpitPadExport.lua"),
        (ROOT / "scripts" / "setup_windows.ps1", "scripts/setup_windows.ps1"),
    ]
    for source, _ in files:
        if not source.is_file():
            raise SystemExit(f"Missing release file: {source}")

    temporary = archive.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for source, name in files:
            z.write(source, name)
    with zipfile.ZipFile(temporary) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"Corrupt release archive entry: {bad}")
    temporary.replace(archive)
    released_exe = release / "CockpitPadWeb.exe"
    shutil.copy2(exe, released_exe)

    lines = []
    for path in (archive, released_exe):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        lines.append(f"{digest.hexdigest()}  {path.name}\n")
    (release / "SHA256SUMS.txt").write_text("".join(lines), encoding="ascii")
    print(f"[build] Release package: {archive} ({archive.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
