"""CLI entrypoint for CockpitPad Web."""

from __future__ import annotations

import argparse
import multiprocessing
import sys

import uvicorn

from backend.app import create_app
from backend.config import Settings, get_lan_ipv4_addresses, get_user_data_dir, is_frozen

VERSION = "0.4.4"


def _ensure_console_streams() -> None:
    """Frozen builds may run without attached stdout/stderr; keep print() and logging safe."""
    import io

    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()


def main() -> None:
    multiprocessing.freeze_support()
    _ensure_console_streams()

    parser = argparse.ArgumentParser(description="CockpitPad Web - Touch Cockpit Server for DCS-BIOS")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    parser.add_argument("--mode", choices=["demo", "live"], default="live", help="Initial mode (default: live; use --mode demo for the offline demo simulator)")
    parser.add_argument("--multicast-group", default="239.255.50.10", help="DCS-BIOS multicast group")
    parser.add_argument("--multicast-port", type=int, default=5010, help="DCS-BIOS multicast port")
    parser.add_argument("--dcs-host", default="127.0.0.1", help="DCS-BIOS UDP command target host")
    parser.add_argument("--dcs-port", type=int, default=7778, help="DCS-BIOS UDP command target port")
    parser.add_argument("--version", action="version", version=f"CockpitPad Web {VERSION}")
    args = parser.parse_args()

    settings = Settings(
        host=args.host,
        port=args.port,
        mode=args.mode,
        multicast_group=args.multicast_group,
        multicast_port=args.multicast_port,
        dcs_cmd_host=args.dcs_host,
        dcs_cmd_port=args.dcs_port,
    )

    lan_ips = get_lan_ipv4_addresses()
    print("=" * 60)
    print(f"  CockpitPad Web v{VERSION} - Touch Cockpit Server for DCS-BIOS")
    print("=" * 60)
    if is_frozen():
        print("  Build      : Standalone Windows executable (no Python required)")
        print(f"  User data  : {get_user_data_dir()}")
    print(f"  Mode       : {settings.mode.upper()} (switchable in web UI)")
    print(f"  Local URL  : http://localhost:{settings.port}")
    if lan_ips:
        for ip in lan_ips:
            print(f"  LAN URL    : http://{ip}:{settings.port}  <-- Open on iPad / iPhone / HONOR")
    else:
        print("  LAN URL    : (no LAN IPv4 detected)")
    print(f"  DCS-BIOS   : UDP multicast {settings.multicast_group}:{settings.multicast_port} -> cmd {settings.dcs_cmd_host}:{settings.dcs_cmd_port}")
    print("=" * 60)
    sys.stdout.flush()

    # Pass the imported application object (never the "backend.app:app" import string)
    # and never enable reload: both are required for reliable frozen execution.
    application = create_app(settings)
    uvicorn.run(application, host=settings.host, port=settings.port, log_level="info", reload=False)


if __name__ == "__main__":
    main()
