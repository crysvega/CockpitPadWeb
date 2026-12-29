"""Tests for the DCS-BIOS binary export stream parser and doc/json loader."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from backend.dcs_bios.parser import ControlDef, DCSBiosParser
from backend.dcs_bios.profiles import load_dcs_bios_doc_json


def _make_frame(chunks: list[tuple[int, bytes]], include_eof: bool = True) -> bytes:
    buf = bytearray(b"\x55\x55\x55\x55")
    for addr, payload in chunks:
        buf.extend(struct.pack("<HH", addr, len(payload)))
        buf.extend(payload)
    if include_eof:
        buf.extend(struct.pack("<HHH", 0xFFFE, 2, 1))
    return bytes(buf)


def test_parser_sync_string_and_integer_controls() -> None:
    controls = [
        ControlDef(identifier="UFC_SCRATCHPAD_NUMBER_DISPLAY", control_type="string", address=0x7446, max_length=8),
        ControlDef(identifier="MASTER_ARM_SW", control_type="integer", address=0x740C, mask=0x2000, shift_by=13, max_value=1),
        ControlDef(identifier="GEAR_LEVER", control_type="integer", address=0x7404, mask=0x0001, shift_by=0, max_value=1),
    ]
    parser = DCSBiosParser(controls=controls)

    # Prefix with noise bytes before sync
    noise = b"\x00\x12\x55\x55\x99"
    frame = _make_frame([
        (0x0000, b"FA-18C_hornet\x00\x00\x00"),
        (0x7446, b"74X     "),
        (0x740C, struct.pack("<H", 0x2000)),
        (0x7404, struct.pack("<H", 0x0001)),
    ])

    changes = parser.feed(noise + frame)
    assert parser.frames_parsed == 1
    assert changes["_ACFT_NAME"] == "FA-18C_hornet"
    assert changes["UFC_SCRATCHPAD_NUMBER_DISPLAY"] == "74X     "
    assert changes["MASTER_ARM_SW"] == 1
    assert changes["GEAR_LEVER"] == 1


def test_parser_handles_split_packets() -> None:
    ctrl = ControlDef(identifier="DED_LINE_1", control_type="string", address=0x4500, max_length=25)
    parser = DCSBiosParser(controls=[ctrl])

    text = b"UHF 13 305.00  STPT  1^  "
    frame = _make_frame([(0x4500, text)])

    # Split arbitrarily across 3 feed calls
    c1 = parser.feed(frame[:7])
    c2 = parser.feed(frame[7:20])
    c3 = parser.feed(frame[20:])

    merged = {**c1, **c2, **c3}
    assert merged["DED_LINE_1"] == text.decode("ascii")
    assert parser.frames_parsed == 1


def test_load_dcs_bios_doc_json(tmp_path: Path) -> None:
    sample = {
        "UFC": {
            "UFC_COMM1_DISPLAY": {
                "outputs": [{"type": "string", "address": 29732, "max_length": 2}]
            },
            "MASTER_ARM_SW": {
                "outputs": [{"type": "integer", "address": 29708, "mask": 8192, "shift_by": 13, "max_value": 1}]
            },
        }
    }
    p = tmp_path / "FA-18C_hornet.json"
    p.write_text(json.dumps(sample), encoding="utf-8")

    defs = load_dcs_bios_doc_json(p)
    by_id = {d.identifier: d for d in defs}
    assert by_id["UFC_COMM1_DISPLAY"].control_type == "string"
    assert by_id["UFC_COMM1_DISPLAY"].max_length == 2
    assert by_id["MASTER_ARM_SW"].mask == 8192
    assert by_id["MASTER_ARM_SW"].shift_by == 13
