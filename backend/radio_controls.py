"""Aircraft-aware DCS-BIOS mapping for the shared Dual Radio Stack panel.

The radio panel is shared by every aircraft, but each DCS module exposes its
radio volume knobs, channel selectors and frequency readouts under different
DCS-BIOS identifiers. All definitions below were taken from the official
DCS-BIOS v0.11.9 doc/json files.

Volume knobs are potentiometers: DCS-BIOS ``set_state`` accepts 0..65535.
The web UI works in percent (0..100).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .dcs_bios.parser import ControlDef

POT_MAX = 65535


def pct_to_pot(pct: Any, max_value: int = POT_MAX) -> int:
    """Scale a 0..100 UI percentage to a DCS-BIOS potentiometer value."""
    try:
        value = float(pct)
    except (TypeError, ValueError):
        value = 0.0
    value = max(0.0, min(100.0, value))
    return int(round(value * max_value / 100.0))


def pot_to_pct(raw: Any, max_value: int = POT_MAX) -> int:
    """Scale a DCS-BIOS potentiometer value (0..max_value) to 0..100 percent."""
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0
    if max_value <= 0:
        return 0
    return int(round(max(0.0, min(float(max_value), value)) * 100.0 / max_value))


def parse_channel(value: Any) -> int | None:
    """Parse a channel/preset readout (int or display string) into 1..20, else None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        n = int(value)
        return n if 1 <= n <= 20 else None
    text = str(value).strip()
    if not text or not text.isdigit():
        return None
    n = int(text)
    return n if 1 <= n <= 20 else None


def clean_frequency(value: Any) -> str | None:
    """Normalize a DCS-BIOS radio frequency string (e.g. '251.000')."""
    if value is None:
        return None
    text = str(value).replace("\x00", "").strip()
    if not text or not any(ch.isdigit() for ch in text):
        return None
    return text


def _int(identifier: str, address: int, mask: int = 0xFFFF, shift: int = 0, max_value: int = 65535) -> ControlDef:
    return ControlDef(
        identifier=identifier,
        control_type="integer",
        address=address,
        mask=mask,
        shift_by=shift,
        max_value=max_value,
        panel="radios",
        field=identifier.lower(),
    )


def _str(identifier: str, address: int, max_length: int) -> ControlDef:
    return ControlDef(
        identifier=identifier,
        control_type="string",
        address=address,
        max_length=max_length,
        panel="radios",
        field=identifier.lower(),
    )


@dataclass
class RadioUnitMap:
    vol_id: str | None = None
    vol_out: ControlDef | None = None
    freq_out: ControlDef | None = None
    channel_out: ControlDef | None = None
    # Channel selection
    step_id: str | None = None          # INC/DEC rotary (relative)
    set_id: str | None = None           # set_state selector (absolute)
    set_offset: int = 0                 # set_state arg = channel + set_offset
    inc_id: str | None = None
    dec_id: str | None = None
    freq_set_id: str | None = None      # set_string radio frequency input
    freq_num_out: ControlDef | None = None  # integer frequency readout (F/A-18C COMM1_FREQ)
    pull_out: ControlDef | None = None      # channel knob pull state (F/A-18C)


@dataclass
class AircraftRadioMap:
    comm1: RadioUnitMap = field(default_factory=RadioUnitMap)
    comm2: RadioUnitMap = field(default_factory=RadioUnitMap)
    extra_outputs: list[ControlDef] = field(default_factory=list)

    def unit(self, name: str) -> RadioUnitMap:
        return self.comm1 if name == "comm1" else self.comm2

    def outputs(self) -> list[ControlDef]:
        outs: list[ControlDef] = []
        seen: set[str] = set()
        for u in (self.comm1, self.comm2):
            for o in (u.vol_out, u.freq_out, u.freq_num_out, u.channel_out, u.pull_out):
                if o is not None and o.identifier not in seen:
                    seen.add(o.identifier)
                    outs.append(o)
        for o in self.extra_outputs:
            if o.identifier not in seen:
                seen.add(o.identifier)
                outs.append(o)
        return outs


RADIO_MAPS: dict[str, AircraftRadioMap] = {
    "fa18c": AircraftRadioMap(
        extra_outputs=[_str("UFC_SCRATCHPAD_NUMBER_DISPLAY", 0x7446, 8)],
        comm1=RadioUnitMap(
            vol_id="UFC_COMM1_VOL",
            vol_out=_int("UFC_COMM1_VOL", 0x741A),
            freq_out=_str("COMM1", 0x7592, 7),
            freq_set_id="COMM1",
            channel_out=_int("COMM1_CHANNEL_NUMERIC", 0x7404, 0x1F, 0, 24),
            freq_num_out=_int("COMM1_FREQ", 0x7400),
            pull_out=_int("UFC_COMM1_PULL", 0x7414, 0x4000, 14, 1),
            step_id="UFC_COMM1_CHANNEL_SELECT",
        ),
        comm2=RadioUnitMap(
            vol_id="UFC_COMM2_VOL",
            vol_out=_int("UFC_COMM2_VOL", 0x741C),
            freq_out=_str("COMM2", 0x759A, 7),
            freq_set_id="COMM2",
            channel_out=_int("COMM2_CHANNEL_NUMERIC", 0x7406, 0x1F, 0, 24),
            freq_num_out=_int("COMM2_FREQ", 0x7402),
            pull_out=_int("UFC_COMM2_PULL", 0x7414, 0x8000, 15, 1),
            step_id="UFC_COMM2_CHANNEL_SELECT",
        ),
    ),
    "f16c": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="UHF_VOL_KNB",
            vol_out=_int("UHF_VOL_KNB", 0x444E),
            freq_out=_str("UHF_RADIO", 0x45C8, 7),
            freq_set_id="UHF_RADIO",
            channel_out=_str("UHF_CHAN_DISP", 0x45B0, 2),
            set_id="UHF_CHAN_KNB",
            set_offset=-1,
            step_id="UHF_CHAN_KNB",
        ),
        comm2=RadioUnitMap(
            # ARC-222 has no dedicated volume knob export; the audio panel COMM 2 knob is used.
            vol_id="COMM2_PWR_KNB",
            vol_out=_int("COMM2_PWR_KNB", 0x443A),
            freq_out=_str("VHF_RADIO", 0x45D0, 7),
            freq_set_id="VHF_RADIO",
        ),
    ),
    "a10c": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="UHF_VOL",
            vol_out=_int("UHF_VOL", 0x117E),
            freq_out=_str("UHF_FREQUENCY", 0x1180, 7),
            channel_out=_str("UHF_PRESET", 0x1188, 2),
            set_id="UHF_PRESET_SEL",
            set_offset=-1,
            step_id="UHF_PRESET_SEL",
        ),
        comm2=RadioUnitMap(
            vol_id="VHFAM_VOL",
            vol_out=_int("VHFAM_VOL", 0x118C),
            freq_out=_str("VHF_AM_FREQUENCY_S", 0x1360, 7),
            channel_out=_str("VHFAM_PRESET", 0x118A, 2),
            step_id="VHFAM_PRESET",
        ),
    ),
    "f14b": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="PLT_UHF1_VOL",
            vol_out=_int("PLT_UHF1_VOL", 0x1242),
            freq_out=_str("UHF_FREQ", 0x14DC, 7),
            freq_set_id="UHF_FREQ",
            step_id="PLT_UHF1_PRESETS",
        ),
        comm2=RadioUnitMap(
            vol_id="PLT_VUHF_VOL",
            vol_out=_int("PLT_VUHF_VOL", 0x1250),
            freq_out=_str("VUHF_FREQ", 0x14E4, 7),
            freq_set_id="VUHF_FREQ",
        ),
    ),
    "ah64d": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="PLT_COM_UHF_VOL",
            vol_out=_int("PLT_COM_UHF_VOL", 0x8050),
            freq_out=_str("UHF_RADIO", 0x8760, 7),
            freq_set_id="UHF_RADIO",
        ),
        comm2=RadioUnitMap(
            vol_id="PLT_COM_VHF_VOL",
            vol_out=_int("PLT_COM_VHF_VOL", 0x804E),
            freq_out=_str("VHF_AM_RADIO", 0x8768, 7),
            freq_set_id="VHF_AM_RADIO",
        ),
    ),
    "f15e": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="F_UFC_COM1_VOL",
            vol_out=_int("F_UFC_COM1_VOL", 0x9206),
            freq_out=_str("UHF_RADIO", 0x95C0, 7),
            freq_set_id="UHF_RADIO",
        ),
        comm2=RadioUnitMap(
            vol_id="F_UFC_COM2_VOL",
            vol_out=_int("F_UFC_COM2_VOL", 0x9208),
            freq_out=_str("ARC_210_RADIO", 0x95C8, 7),
            freq_set_id="ARC_210_RADIO",
        ),
    ),
    "av8b": AircraftRadioMap(
        comm1=RadioUnitMap(
            vol_id="UFC_COM1_VOL",
            vol_out=_int("UFC_COM1_VOL", 0x7810),
            freq_out=_str("COMM1", 0x7982, 7),
            freq_set_id="COMM1",
        ),
        comm2=RadioUnitMap(
            vol_id="UFC_COM2_VOL",
            vol_out=_int("UFC_COM2_VOL", 0x7812),
            freq_out=_str("COMM2", 0x798A, 7),
            freq_set_id="COMM2",
            channel_out=_str("UHF_CHANNEL", 0x7992, 2),
        ),
    ),
    "m2000c": AircraftRadioMap(
        # Radio panel COMM 1 = V/UHF "RED" main radio, COMM 2 = UHF "GREEN" aux radio.
        comm1=RadioUnitMap(
            vol_id="VUHF_RADIO_VOL_KNOB",
            vol_out=_int("VUHF_RADIO_VOL_KNOB", 0x7232),
            freq_out=_str("VUHF_RADIO", 0x738A, 7),
            freq_set_id="VUHF_RADIO",
            channel_out=_str("VHF_CH_SEL", 0x731E, 3),
            set_id="VHF_CH_SEL",
            set_offset=-1,
            step_id="VHF_CH_SEL",
        ),
        comm2=RadioUnitMap(
            vol_id="UHF_RADIO_VOL_KNOB",
            vol_out=_int("UHF_RADIO_VOL_KNOB", 0x7230),
            freq_out=_str("UHF_RADIO", 0x7392, 7),
            freq_set_id="UHF_RADIO",
            channel_out=_str("UHF_PRESET_KNOB", 0x7328, 2),
            set_id="UHF_PRESET_KNOB",
            set_offset=-1,
            step_id="UHF_PRESET_KNOB",
        ),
    ),
    "ka50": AircraftRadioMap(
        comm1=RadioUnitMap(
            # R-800L1 has no volume knob exported by DCS-BIOS.
            freq_out=_str("R800L1_RADIO", 0x19A0, 7),
            freq_set_id="R800L1_RADIO",
        ),
        comm2=RadioUnitMap(
            vol_id="R828_VOLUME",
            vol_out=_int("R828_VOLUME", 0x194E),
            freq_out=_str("R828_RADIO", 0x19A8, 7),
            freq_set_id="R828_RADIO",
            channel_out=_int("R828_CHANNEL", 0x194A, 0x3C, 2, 9),
            set_id="R828_CHANNEL",
            set_offset=-1,
            step_id="R828_CHANNEL",
        ),
    ),
}


def radio_map_for(aircraft_id: str | None) -> AircraftRadioMap | None:
    if not aircraft_id:
        return None
    return RADIO_MAPS.get(aircraft_id)


def frequency_to_ufc_digits(value: Any) -> str | None:
    """Return the 6 keypad digits for an F/A-18C UFC frequency entry (305.000 -> '305000')."""
    if value is None:
        return None
    text = str(value).replace("\x00", "").strip()
    if not text:
        return None
    if "." in text:
        whole, frac = text.split(".", 1)
        whole = "".join(ch for ch in whole if ch.isdigit())
        frac = "".join(ch for ch in frac if ch.isdigit())
        if not whole:
            return None
        frac = (frac + "000")[:3]
        digits = whole + frac
    else:
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) == 3:
            digits += "000"
    if len(digits) == 5:
        digits = "0" + digits
    if len(digits) != 6 or not digits.isdigit():
        return None
    return digits


def normalize_set_frequency(value: Any) -> str | None:
    digits = frequency_to_ufc_digits(value)
    if digits is None:
        return clean_frequency(value)
    return f"{int(digits[:3])}.{digits[3:]}"
