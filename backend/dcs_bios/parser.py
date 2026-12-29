"""DCS-BIOS binary export stream parser.

Implements the official DCS-BIOS export protocol:
- Frame sync sequence: 4 consecutive 0x55 bytes (0x55 0x55 0x55 0x55)
- Data chunks: uint16 LE address, uint16 LE count, followed by <count> data bytes
- End-of-frame marker: address 0xFFFE (update counter)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Any, Callable


SYNC_BYTE = 0x55
SYNC_WORD = 0x5555
END_OF_FRAME_ADDR = 0xFFFE
ADDRESS_SPACE_SIZE = 65536


@dataclass(frozen=True)
class ControlDef:
    """Definition of a single DCS-BIOS output control mapped to memory."""

    identifier: str
    control_type: str  # "string" or "integer"
    address: int
    max_length: int = 0
    mask: int = 0xFFFF
    shift_by: int = 0
    max_value: int = 65535
    panel: str = ""
    field: str = ""


class DCSBiosParser:
    """Stateful streaming parser for DCS-BIOS UDP multicast export packets."""

    _STATE_WAIT_SYNC = 0
    _STATE_ADDR_LOW = 1
    _STATE_ADDR_HIGH = 2
    _STATE_COUNT_LOW = 3
    _STATE_COUNT_HIGH = 4
    _STATE_DATA_LOW = 5
    _STATE_DATA_HIGH = 6

    def __init__(
        self,
        controls: list[ControlDef] | None = None,
        on_frame: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.memory = bytearray(ADDRESS_SPACE_SIZE)
        self._controls: dict[str, ControlDef] = {}
        self._addr_to_controls: dict[int, list[ControlDef]] = {}
        self._on_frame = on_frame

        self._state = self._STATE_WAIT_SYNC
        self._sync_count = 0
        self._address = 0
        self._count = 0
        self._data_low = 0
        self._dirty_addresses: set[int] = set()
        self._values: dict[str, Any] = {}
        self.frames_parsed = 0

        # Always register MetadataStart _ACFT_NAME at 0x0000 (24 bytes)
        self.register_control(
            ControlDef(
                identifier="_ACFT_NAME",
                control_type="string",
                address=0x0000,
                max_length=24,
                panel="meta",
                field="aircraft",
            )
        )

        if controls:
            for ctrl in controls:
                self.register_control(ctrl)

    def register_control(self, ctrl: ControlDef) -> None:
        """Register an output control definition for automatic decoding."""
        self._controls[ctrl.identifier] = ctrl
        byte_len = ctrl.max_length if ctrl.control_type == "string" else 2
        for offset in range(max(2, byte_len)):
            addr = (ctrl.address + offset) & 0xFFFF
            bucket = self._addr_to_controls.setdefault(addr, [])
            if ctrl not in bucket:
                bucket.append(ctrl)

    def set_controls(self, controls: list[ControlDef]) -> None:
        """Replace non-metadata controls with a new set and drop stale values."""
        meta = self._controls.get("_ACFT_NAME")
        meta_val = self._values.get("_ACFT_NAME")
        self._controls.clear()
        self._addr_to_controls.clear()
        self._values.clear()
        if meta:
            self.register_control(meta)
        if meta_val is not None:
            self._values["_ACFT_NAME"] = meta_val
        for ctrl in controls:
            self.register_control(ctrl)

    def decode_all(self) -> dict[str, Any]:
        """Decode all currently registered controls from the 64 KB memory buffer."""
        decoded: dict[str, Any] = {}
        for ident, ctrl in self._controls.items():
            val = self.decode_control(ctrl)
            self._values[ident] = val
            decoded[ident] = val
        return decoded

    def get_value(self, identifier: str) -> Any:
        """Return the last decoded value for a registered control."""
        return self._values.get(identifier)

    def decode_control(self, ctrl: ControlDef) -> Any:
        """Decode a control's current value directly from the 64 KB buffer."""
        if ctrl.control_type == "string":
            raw = bytes(self.memory[ctrl.address : ctrl.address + ctrl.max_length])
            nul_idx = raw.find(b"\x00")
            if nul_idx != -1:
                raw = raw[:nul_idx]
            return raw.decode("ascii", errors="replace")

        raw_word = struct.unpack_from("<H", self.memory, ctrl.address)[0]
        return (raw_word & ctrl.mask) >> ctrl.shift_by

    def _flush_dirty(self) -> dict[str, Any]:
        """Decode all controls whose memory bytes changed since last flush."""
        if not self._dirty_addresses:
            return {}

        affected: dict[str, ControlDef] = {}
        for addr in self._dirty_addresses:
            for ctrl in self._addr_to_controls.get(addr, ()):
                affected[ctrl.identifier] = ctrl
        self._dirty_addresses.clear()

        changes: dict[str, Any] = {}
        for ident, ctrl in affected.items():
            val = self.decode_control(ctrl)
            if self._values.get(ident) != val:
                self._values[ident] = val
                changes[ident] = val
        return changes

    def feed(self, data: bytes) -> dict[str, Any]:
        """Feed raw bytes from a UDP packet and return decoded control changes."""
        all_changes: dict[str, Any] = {}

        for byte in data:
            if self._state == self._STATE_WAIT_SYNC:
                if byte == SYNC_BYTE:
                    self._sync_count += 1
                    if self._sync_count == 4:
                        self._sync_count = 0
                        self._state = self._STATE_ADDR_LOW
                else:
                    self._sync_count = 0
                continue

            if byte == SYNC_BYTE:
                self._sync_count += 1
            else:
                self._sync_count = 0

            if self._state == self._STATE_ADDR_LOW:
                self._address = byte
                self._state = self._STATE_ADDR_HIGH
            elif self._state == self._STATE_ADDR_HIGH:
                self._address |= byte << 8
                self._state = self._STATE_COUNT_LOW
            elif self._state == self._STATE_COUNT_LOW:
                self._count = byte
                self._state = self._STATE_COUNT_HIGH
            elif self._state == self._STATE_COUNT_HIGH:
                self._count |= byte << 8
                if self._address == SYNC_WORD and self._count == SYNC_WORD:
                    self._sync_count = 0
                    self._state = self._STATE_ADDR_LOW
                elif self._count == 0:
                    self._state = self._STATE_ADDR_LOW
                else:
                    self._state = self._STATE_DATA_LOW
            elif self._state == self._STATE_DATA_LOW:
                self._data_low = byte
                self._count -= 1
                if self._count == 0:
                    self.memory[self._address] = self._data_low
                    self._dirty_addresses.add(self._address)
                    self._address = (self._address + 1) & 0xFFFF
                    self._state = self._STATE_ADDR_LOW
                else:
                    self._state = self._STATE_DATA_HIGH
            elif self._state == self._STATE_DATA_HIGH:
                word_addr = self._address
                self.memory[word_addr] = self._data_low
                self.memory[(word_addr + 1) & 0xFFFF] = byte
                self._dirty_addresses.add(word_addr)
                self._dirty_addresses.add((word_addr + 1) & 0xFFFF)
                self._address = (word_addr + 2) & 0xFFFF
                self._count -= 1

                if word_addr == END_OF_FRAME_ADDR:
                    self.frames_parsed += 1
                    frame_changes = self._flush_dirty()
                    all_changes.update(frame_changes)
                    if self._on_frame and frame_changes:
                        self._on_frame(frame_changes)

                if self._count <= 0:
                    self._state = self._STATE_ADDR_LOW
                else:
                    self._state = self._STATE_DATA_LOW

            if self._sync_count == 4:
                self._sync_count = 0
                self._state = self._STATE_ADDR_LOW

        remaining = self._flush_dirty()
        if remaining:
            all_changes.update(remaining)
            if self._on_frame:
                self._on_frame(remaining)

        return all_changes
