"""Asyncio UDP multicast listener and command sender for DCS-BIOS."""

from __future__ import annotations

import asyncio
import logging
import socket
import struct
import time
from typing import Any, Callable

from .parser import DCSBiosParser

logger = logging.getLogger("cockpitpad.udp")


def format_dcs_bios_command(control_id: str, value: Any) -> bytes:
    """Format a DCS-BIOS UDP input command (CONTROL_ID VALUE + newline)."""
    clean_id = str(control_id).strip()
    clean_val = str(value).strip()
    if not clean_id:
        raise ValueError("control_id must not be empty")
    return f"{clean_id} {clean_val}\n".encode("utf-8")


class _MulticastProtocol(asyncio.DatagramProtocol):
    def __init__(self, on_datagram: Callable[[bytes], None]) -> None:
        self._on_datagram = on_datagram

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._on_datagram(data)

    def error_received(self, exc: Exception) -> None:
        logger.warning("DCS-BIOS UDP receive error: %s", exc)


class DCSBiosUDPBridge:
    """Manages UDP multicast telemetry reception and UDP command transmission."""

    def __init__(
        self,
        parser: DCSBiosParser,
        multicast_group: str = "239.255.50.10",
        multicast_port: int = 5010,
        cmd_host: str = "127.0.0.1",
        cmd_port: int = 7778,
        on_changes: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.parser = parser
        self.multicast_group = multicast_group
        self.multicast_port = multicast_port
        self.cmd_host = cmd_host
        self.cmd_port = cmd_port
        self._on_changes = on_changes

        self._rx_transport: asyncio.DatagramTransport | None = None
        self._tx_sock: socket.socket | None = None

        self.listening = False
        self.bind_error: str | None = None
        self.packet_count = 0
        self.commands_sent = 0
        self.last_packet_at: float | None = None
        self.active_aircraft: str = ""

    @property
    def is_receiving_live_data(self) -> bool:
        if self.last_packet_at is None:
            return False
        return (time.monotonic() - self.last_packet_at) < 5.0

    def _handle_datagram(self, data: bytes) -> None:
        self.packet_count += 1
        self.last_packet_at = time.monotonic()
        changes = self.parser.feed(data)
        if "_ACFT_NAME" in changes:
            self.active_aircraft = str(changes["_ACFT_NAME"]).strip()
        if changes and self._on_changes:
            self._on_changes(changes)

    async def start(self) -> None:
        """Bind the multicast UDP listener and initialize the command socket."""
        if self._tx_sock is None:
            self._tx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._tx_sock.setblocking(False)

        if self._rx_transport is not None:
            return

        loop = asyncio.get_running_loop()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                try:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
                except OSError:
                    pass
            sock.bind(("", self.multicast_port))
            mreq = struct.pack(
                "=4sl",
                socket.inet_aton(self.multicast_group),
                socket.INADDR_ANY,
            )
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            sock.setblocking(False)

            transport, _ = await loop.create_datagram_endpoint(
                lambda: _MulticastProtocol(self._handle_datagram),
                sock=sock,
            )
            self._rx_transport = transport
            self.listening = True
            self.bind_error = None
            logger.info(
                "Listening for DCS-BIOS multicast on %s:%s",
                self.multicast_group,
                self.multicast_port,
            )
        except OSError as exc:
            sock.close()
            self.listening = False
            self.bind_error = str(exc)
            logger.warning(
                "Could not bind DCS-BIOS multicast %s:%s (%s). Demo mode remains available.",
                self.multicast_group,
                self.multicast_port,
                exc,
            )

    async def stop(self) -> None:
        if self._rx_transport is not None:
            self._rx_transport.close()
            self._rx_transport = None
        if self._tx_sock is not None:
            self._tx_sock.close()
            self._tx_sock = None
        self.listening = False

    def send_command(self, control_id: str, value: Any) -> bytes:
        """Send a DCS-BIOS UDP command datagram to DCS."""
        payload = format_dcs_bios_command(control_id, value)
        if self._tx_sock is None:
            self._tx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._tx_sock.setblocking(False)
        try:
            self._tx_sock.sendto(payload, (self.cmd_host, self.cmd_port))
            self.commands_sent += 1
        except OSError as exc:
            logger.warning("Failed to send DCS-BIOS UDP command %r: %s", payload, exc)
        return payload

    def status_dict(self) -> dict[str, Any]:
        return {
            "listening": self.listening,
            "receiving": self.is_receiving_live_data,
            "multicast": f"{self.multicast_group}:{self.multicast_port}",
            "command_target": f"{self.cmd_host}:{self.cmd_port}",
            "packet_count": self.packet_count,
            "commands_sent": self.commands_sent,
            "active_aircraft": self.active_aircraft,
            "bind_error": self.bind_error,
        }
