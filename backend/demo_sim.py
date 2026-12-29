"""Built-in interactive cockpit simulator (Demo Mode) for all 4 MVP panels.

Allows immediate testing on iPad, iPhone, HONOR Magic V3, and desktop browsers
without DCS World or DCS-BIOS running. Every button, keypad, selector, and
switch produces realistic cockpit state transitions.
"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any

from .demo_aircraft import ExtraAircraftDemoSim


UHF_PRESETS: list[dict[str, str]] = [
    {"ch": "1", "freq": "251.000", "label": "TOWER"},
    {"ch": "2", "freq": "265.000", "label": "APPROACH"},
    {"ch": "3", "freq": "270.100", "label": "AWACS"},
    {"ch": "4", "freq": "276.500", "label": "TANKER"},
    {"ch": "5", "freq": "305.000", "label": "FLIGHT 1"},
    {"ch": "6", "freq": "305.500", "label": "FLIGHT 2"},
    {"ch": "7", "freq": "282.800", "label": "JTAC"},
    {"ch": "8", "freq": "295.000", "label": "CARRIER"},
    {"ch": "9", "freq": "243.000", "label": "GUARD"},
    {"ch": "10", "freq": "311.000", "label": "STRIKE"},
    {"ch": "11", "freq": "317.500", "label": "CAP"},
    {"ch": "12", "freq": "321.000", "label": "SEAD"},
    {"ch": "13", "freq": "305.000", "label": "VIPER 1"},
    {"ch": "14", "freq": "334.250", "label": "RANGE"},
    {"ch": "15", "freq": "340.000", "label": "MARSHAL"},
    {"ch": "16", "freq": "348.750", "label": "DEPART"},
    {"ch": "17", "freq": "355.000", "label": "RED AIR"},
    {"ch": "18", "freq": "362.500", "label": "RESCUE"},
    {"ch": "19", "freq": "371.200", "label": "GCI"},
    {"ch": "20", "freq": "388.000", "label": "OPS"},
]

VHF_PRESETS: list[dict[str, str]] = [
    {"ch": "1", "freq": "127.500", "label": "TOWER"},
    {"ch": "2", "freq": "121.900", "label": "GROUND"},
    {"ch": "3", "freq": "124.200", "label": "ATIS"},
    {"ch": "4", "freq": "132.450", "label": "AWACS"},
    {"ch": "5", "freq": "134.000", "label": "TANKER"},
    {"ch": "6", "freq": "126.200", "label": "FLIGHT"},
    {"ch": "7", "freq": "133.000", "label": "JTAC"},
    {"ch": "8", "freq": "121.500", "label": "GUARD"},
    {"ch": "9", "freq": "118.100", "label": "APPROACH"},
    {"ch": "10", "freq": "119.700", "label": "DEPART"},
    {"ch": "11", "freq": "122.800", "label": "UNICOM"},
    {"ch": "12", "freq": "123.450", "label": "AIR-AIR"},
    {"ch": "13", "freq": "128.900", "label": "CENTER"},
    {"ch": "14", "freq": "130.650", "label": "OPS"},
    {"ch": "15", "freq": "135.200", "label": "RANGE"},
    {"ch": "16", "freq": "136.000", "label": "RESCUE"},
    {"ch": "17", "freq": "138.150", "label": "FAC"},
    {"ch": "18", "freq": "140.500", "label": "ESCORT"},
    {"ch": "19", "freq": "142.750", "label": "PACKAGE"},
    {"ch": "20", "freq": "148.000", "label": "AUX"},
]

FA18C_PAGES: dict[str, dict[str, Any]] = {
    "A/P": {
        "opts": ["ATTH", "HSEL", "BALT", "RALT", "CPL"],
        "cues": [":", "", ":", "", ""],
        "str1": "A",
        "str2": "P",
        "num": "12000",
    },
    "TCN": {
        "opts": ["T/R", "RCV", "A/A", "X", "Y"],
        "cues": [":", "", "", ":", ""],
        "str1": "T",
        "str2": "C",
        "num": "74X",
    },
    "ILS": {
        "opts": ["CHAN", "", "", "", ""],
        "cues": [":", "", "", "", ""],
        "str1": "I",
        "str2": "L",
        "num": "11",
    },
    "IFF": {
        "opts": ["M1", "M2", "M3", "M4", ""],
        "cues": ["", "", ":", ":", ""],
        "str1": "I",
        "str2": "F",
        "num": "1200",
    },
    "D/L": {
        "opts": ["VOCA", "VOCB", "F/F1", "F/F2", "AIC"],
        "cues": [":", "", ":", "", ""],
        "str1": "D",
        "str2": "L",
        "num": "127",
    },
    "BCN": {
        "opts": ["CODE", "PWR", "", "", ""],
        "cues": [":", "", "", "", ""],
        "str1": "B",
        "str2": "C",
        "num": "104",
    },
}


def _pad25(text: str) -> str:
    return text[:25].ljust(25)


def _freq_key(freq: Any) -> str | None:
    """Normalize a frequency string for comparison (3 decimal places when numeric)."""
    if freq is None:
        return None
    text = str(freq).replace("\x00", "").strip()
    if not text:
        return None
    try:
        return f"{float(text):.3f}"
    except ValueError:
        return text.upper()


def sync_radio_preset_to_active(radio: dict[str, Any], presets: list[dict[str, str]]) -> None:
    """Point the preset selector at the preset matching the active frequency, else MAN."""
    key = _freq_key(radio.get("active_freq"))
    for p in presets:
        if key is not None and _freq_key(p["freq"]) == key:
            radio["preset"] = int(p["ch"])
            radio["preset_label"] = p["label"]
            return
    radio["preset"] = "MAN"
    radio["preset_label"] = "MANUAL"


class CockpitDemoSimulator:
    """Interactive cockpit state machine for F/A-18C UFC, F-16C ICP/DED, Radios, and Switches."""

    def __init__(self) -> None:
        from .radio_presets import default_presets

        self.comm1_presets = default_presets(UHF_PRESETS)
        self.comm2_presets = default_presets(VHF_PRESETS)
        self._fa18c_channels = [str(i) for i in range(1, 21)] + ["G", "M", "C", "S"]
        self.reset()

    def reset(self) -> None:
        # F/A-18C UFC state
        self._fa18c_mode = "TCN"
        # Per-subsystem ON/OFF state (real Hornet: each UFC function has its own power state).
        # ILS and BCN start OFF so selecting their page shows OFF without turning them on.
        self._fa18c_subsystems: dict[str, bool] = {
            "TCN": True,
            "ILS": False,
            "IFF": True,
            "D/L": True,
            "BCN": False,
        }
        self._fa18c_comm1_idx = 0
        self._fa18c_comm2_idx = 4
        self._fa18c_adf = "OFF"
        self._fa18c_emcon = False
        self._fa18c_ip = False
        self._fa18c_master_arm = "SAFE"
        self._fa18c_master_mode = "NAV"
        self._fa18c_gear = "DOWN"
        self._fa18c_hook = "UP"
        self._fa18c_flaps = "AUTO"
        self._fa18c_e_brake = "REL"      # REL / PARK / EMERG
        self._fa18c_ldg_taxi = "OFF"     # OFF / ON
        self._fa18c_ecm_mode = "OFF"     # OFF / STBY / BIT / REC / XMIT
        self._fa18c_fcs_reset_count = 0
        self._fa18c_alerts = {
            "master_caution": False,
            "fire_l": False,
            "fire_r": False,
            "bingo": False,
            "fcs": False,
        }
        self._fa18c_pages = copy.deepcopy(FA18C_PAGES)
        self._fa18c_scratchpad_buf = ""
        self._fa18c_editing = False

        # F-16C ICP / DED state
        self._f16_page = "CNI"
        self._f16_master_mode = "NAV"
        self._f16_uhf_preset = 13
        self._f16_uhf_freq = "305.00"
        self._f16_vhf_preset = 1
        self._f16_vhf_freq = "127.50"
        self._f16_stpt = 1
        self._f16_bingo = 2500
        self._f16_iff_code = "1200"
        self._f16_tcn = "074X"
        self._f16_alow = 500
        self._f16_scratch = ""
        self._f16_cursor = 0
        self._f16_drift_co = False
        self._f16_wx = False
        self._f16_master_arm = "OFF"
        self._f16_cat = "CAT I"
        self._f16_cmds = {"chaff": 60, "flare": 60, "mode": "SEMI"}
        self._f16_gear = "DOWN"
        self._f16_ext_lights = "NORM"
        self._f16_ded_color = "green"

        # Dual Radio Panel state
        self._radio1 = {
            "name": "COMM 1",
            "band": "UHF",
            "active_freq": UHF_PRESETS[0]["freq"],
            "standby_freq": UHF_PRESETS[2]["freq"],
            "preset": 1,
            "preset_label": UHF_PRESETS[0]["label"],
            "mode": "TR+G",
            "squelch": True,
            "volume": 78,
            "guard_freq": "243.000",
            "guard_active": True,
            "tx": False,
            "rx": True,
        }
        self._radio2 = {
            "name": "COMM 2",
            "band": "VHF",
            "active_freq": VHF_PRESETS[0]["freq"],
            "standby_freq": VHF_PRESETS[3]["freq"],
            "preset": 1,
            "preset_label": VHF_PRESETS[0]["label"],
            "mode": "TR",
            "squelch": True,
            "volume": 72,
            "guard_freq": "121.500",
            "guard_active": False,
            "tx": False,
            "rx": False,
        }

        # Generic Switches & Annunciators state
        self._switches: dict[str, Any] = {
            "master_arm": "SAFE",       # SAFE / ARM
            "landing_gear": "DOWN",     # UP / TRANSIT / DOWN
            "hook": "UP",               # UP / DOWN
            "flaps": "AUTO",            # AUTO / HALF / FULL
            "canopy": "CLOSED",         # CLOSED / OPEN
            "fuel_dump": "OFF",         # OFF / ON
            "ext_lights": "DIM",        # OFF / DIM / BRIGHT
            "apu": "OFF",               # OFF / ON
            "nvg_mode": "OFF",          # OFF / ON
            "lamp_test": False,
        }
        self._extra = ExtraAircraftDemoSim()
        self._lights: dict[str, bool] = {
            "master_warning": False,
            "master_caution": True,
            "fire_l": False,
            "fire_r": False,
            "apu_fire": False,
            "bleed_air": False,
            "hyd": False,
            "bingo": False,
            "fcs": False,
            "l_gen": False,
            "r_gen": False,
        }

    # ---------------- Snapshot Builder ----------------

    def _fa18c_selected_on(self) -> bool:
        """True when the currently selected UFC subsystem is ON (A/P is always shown)."""
        return self._fa18c_subsystems.get(self._fa18c_mode, True)

    def _build_fa18c_state(self) -> dict[str, Any]:
        page = self._fa18c_pages[self._fa18c_mode]
        selected_on = self._fa18c_selected_on()
        if self._fa18c_editing and (selected_on or self._fa18c_scratchpad_buf):
            # While OFF, an empty edit buffer (e.g. after CLR) still reads OFF.
            num_display = self._fa18c_scratchpad_buf
        elif selected_on:
            num_display = page["num"]
        else:
            num_display = "OFF"
        return {
            "mode": self._fa18c_mode,
            "powered": selected_on,
            "subsystems": dict(self._fa18c_subsystems),
            "scratchpad_str1": page["str1"],
            "scratchpad_str2": page["str2"],
            "scratchpad_num": num_display,
            "options": list(page["opts"]),
            "cues": list(page["cues"]) if selected_on else ["", "", "", "", ""],
            "comm1": self._fa18c_channels[self._fa18c_comm1_idx],
            "comm2": self._fa18c_channels[self._fa18c_comm2_idx],
            "adf": self._fa18c_adf,
            "emcon": self._fa18c_emcon,
            "ip": self._fa18c_ip,
            "master_arm": self._fa18c_master_arm,
            "master_mode": self._fa18c_master_mode,
            "gear": self._fa18c_gear,
            "hook": self._fa18c_hook,
            "flaps": self._fa18c_flaps,
            "e_brake": self._fa18c_e_brake,
            "ldg_taxi": self._fa18c_ldg_taxi,
            "ecm_mode": self._fa18c_ecm_mode,
            "alerts": dict(self._fa18c_alerts),
        }

    def _build_f16c_ded_lines(self) -> list[str]:
        now_str = datetime.now().strftime("%H:%M:%S")
        if self._f16_page == "CNI":
            return [
                _pad25(f"UHF {self._f16_uhf_preset:>2} {self._f16_uhf_freq:>6}  STPT {self._f16_stpt:>2}^"),
                _pad25(f"VHF {self._f16_vhf_preset:>2} {self._f16_vhf_freq:>6} {now_str}"),
                _pad25(f"M3 {self._f16_iff_code:>4}  BINGO {self._f16_bingo:>4}"),
                _pad25(f"MODE {self._f16_master_mode:<3} TCN {self._f16_tcn:<5} {'DRFT' if self._f16_drift_co else '    '}"),
                _pad25(f"ALOW {self._f16_alow:>4} {'WX ON ' if self._f16_wx else 'WIND 270/12'}"),
            ]
        if self._f16_page == "COM1":
            entry = self._f16_scratch if self._f16_scratch else self._f16_uhf_freq
            return [
                _pad25("UHF BOTH           MAIN  "),
                _pad25(f"FREQ   *{entry:<7}*         "),
                _pad25(f"PRE {self._f16_uhf_preset:>2}^  {self._f16_uhf_freq:>6}         "),
                _pad25("GUARD  243.00   SQL ON   "),
                _pad25("ENTR=SET  RTN=CNI        "),
            ]
        if self._f16_page == "COM2":
            entry = self._f16_scratch if self._f16_scratch else self._f16_vhf_freq
            return [
                _pad25("VHF ON             MAIN  "),
                _pad25(f"FREQ   *{entry:<7}*         "),
                _pad25(f"PRE {self._f16_vhf_preset:>2}^  {self._f16_vhf_freq:>6}         "),
                _pad25("GUARD  121.50   SQL ON   "),
                _pad25("ENTR=SET  RTN=CNI        "),
            ]
        if self._f16_page == "IFF":
            entry = self._f16_scratch if self._f16_scratch else self._f16_iff_code
            return [
                _pad25("IFF  ON    NORM    CONT  "),
                _pad25("M1  21   M2  1234        "),
                _pad25(f"M3 *{entry:<4}*  M4  A ON      "),
                _pad25("POS  TIM   STAT  OK      "),
                _pad25("ENTR=SET  RTN=CNI        "),
            ]
        if self._f16_page == "BINGO":
            entry = self._f16_scratch if self._f16_scratch else str(self._f16_bingo)
            return [
                _pad25("BINGO                    "),
                _pad25(f"FUEL  *{entry:<5}* LBS        "),
                _pad25("TOTAL  7420   LBS        "),
                _pad25("HOME   STPT 1            "),
                _pad25("ENTR=SET  RTN=CNI        "),
            ]
        # LIST menu
        return [
            _pad25("LIST                     "),
            _pad25("1DEST 2BNGO 3VIP  RINTG  "),
            _pad25("4NAV  5MAN  6INS  EDLNK  "),
            _pad25("7EWS  8MODE 9VRP  0MISC  "),
            _pad25("PRESS 2=BINGO  RTN=CNI   "),
        ]

    def _build_f16c_state(self) -> dict[str, Any]:
        return {
            "page": self._f16_page,
            "master_mode": self._f16_master_mode,
            "ded_lines": self._build_f16c_ded_lines(),
            "ded_color": self._f16_ded_color,
            "drift_co": self._f16_drift_co,
            "wx": self._f16_wx,
            "stpt": self._f16_stpt,
            "master_arm": self._f16_master_arm,
            "cat_limiter": self._f16_cat,
            "cmds": dict(self._f16_cmds),
            "gear": self._f16_gear,
            "ext_lights": self._f16_ext_lights,
        }

    def _build_generic_state(self) -> dict[str, Any]:
        lights = dict(self._lights)
        if self._switches["lamp_test"]:
            lights = {k: True for k in lights}
        return {
            "switches": dict(self._switches),
            "lights": lights,
        }

    def snapshot(self) -> dict[str, Any]:
        snap = {
            "fa18c": self._build_fa18c_state(),
            "f16c": self._build_f16c_state(),
            "radios": {
                "comm1": dict(self._radio1),
                "comm2": dict(self._radio2),
                "uhf_presets": self.comm1_presets,
                "vhf_presets": self.comm2_presets,
            },
            "generic": self._build_generic_state(),
        }
        snap.update(self._extra.snapshot())
        return snap

    # ---------------- Command Handlers ----------------

    def handle_command(self, panel: str, control: str, value: Any = None) -> dict[str, Any]:
        """Apply a UI command and return the updated panel state dictionary."""
        if panel == "fa18c":
            self._handle_fa18c(control, value)
            return {"fa18c": self._build_fa18c_state()}
        if panel == "f16c":
            self._handle_f16c(control, value)
            return {"f16c": self._build_f16c_state()}
        if panel == "radios":
            self._handle_radios(control, value)
            return {
                "radios": {
                    "comm1": dict(self._radio1),
                    "comm2": dict(self._radio2),
                    "uhf_presets": self.comm1_presets,
                    "vhf_presets": self.comm2_presets,
                }
            }
        if panel == "generic":
            self._handle_generic(control, value)
            return {"generic": self._build_generic_state()}
        if self._extra.handle_command(panel, control, value):
            return {panel: self._extra.snapshot()[panel]}
        return {}

    def _handle_fa18c(self, control: str, value: Any) -> None:
        if control == "UFC_ONOFF":
            # ON/OFF toggles only the subsystem whose page is currently selected.
            # On the A/P page it does nothing (autopilot modes use OS1-OS5).
            if self._fa18c_mode in self._fa18c_subsystems:
                self._fa18c_subsystems[self._fa18c_mode] = not self._fa18c_subsystems[self._fa18c_mode]
                self._fa18c_editing = False
                self._fa18c_scratchpad_buf = ""
            return

        if control == "UFC_COMM1_INC":
            self._fa18c_comm1_idx = (self._fa18c_comm1_idx + 1) % len(self._fa18c_channels)
            return
        if control == "UFC_COMM1_DEC":
            self._fa18c_comm1_idx = (self._fa18c_comm1_idx - 1) % len(self._fa18c_channels)
            return
        if control == "UFC_COMM2_INC":
            self._fa18c_comm2_idx = (self._fa18c_comm2_idx + 1) % len(self._fa18c_channels)
            return
        if control == "UFC_COMM2_DEC":
            self._fa18c_comm2_idx = (self._fa18c_comm2_idx - 1) % len(self._fa18c_channels)
            return
        if control == "UFC_COMM1_PULL":
            idx = self._fa18c_comm1_idx % len(UHF_PRESETS)
            self._fa18c_scratchpad_buf = UHF_PRESETS[idx]["freq"]
            self._fa18c_editing = True
            return
        if control == "UFC_COMM2_PULL":
            idx = self._fa18c_comm2_idx % len(VHF_PRESETS)
            self._fa18c_scratchpad_buf = VHF_PRESETS[idx]["freq"]
            self._fa18c_editing = True
            return
        if control == "UFC_ADF":
            cycle = ["OFF", "1", "2"]
            self._fa18c_adf = value if value in cycle else cycle[(cycle.index(self._fa18c_adf) + 1) % len(cycle)]
            return
        if control == "UFC_EMCON":
            self._fa18c_emcon = not self._fa18c_emcon
            return
        if control == "UFC_IP":
            self._fa18c_ip = not self._fa18c_ip
            return
        if control == "MASTER_ARM":
            if value in ("ARM", "SAFE"):
                self._fa18c_master_arm = value
            else:
                self._fa18c_master_arm = "ARM" if self._fa18c_master_arm == "SAFE" else "SAFE"
            return
        if control == "MASTER_MODE_AA":
            self._fa18c_master_mode = "NAV" if self._fa18c_master_mode == "A/A" else "A/A"
            return
        if control == "MASTER_MODE_AG":
            self._fa18c_master_mode = "NAV" if self._fa18c_master_mode == "A/G" else "A/G"
            return
        if control == "GEAR":
            if value in ("UP", "DOWN"):
                self._fa18c_gear = value
            else:
                self._fa18c_gear = "UP" if self._fa18c_gear == "DOWN" else "DOWN"
            return
        if control == "HOOK":
            if value in ("UP", "DOWN"):
                self._fa18c_hook = value
            else:
                self._fa18c_hook = "DOWN" if self._fa18c_hook == "UP" else "UP"
        if control == "E_BRAKE":
            if value in ("PARK", "REL", "EMERG"):
                self._fa18c_e_brake = value
            else:
                self._fa18c_e_brake = "REL" if self._fa18c_e_brake == "PARK" else "PARK"
            return
        if control == "LDG_TAXI":
            if value in ("ON", "OFF"):
                self._fa18c_ldg_taxi = value
            else:
                self._fa18c_ldg_taxi = "OFF" if self._fa18c_ldg_taxi == "ON" else "ON"
            return
        if control == "ECM_MODE":
            seq = ["OFF", "STBY", "BIT", "REC", "XMIT"]
            if value in seq:
                self._fa18c_ecm_mode = value
            else:
                self._fa18c_ecm_mode = seq[(seq.index(self._fa18c_ecm_mode) + 1) % len(seq)]
            return
        if control == "FCS_RESET":
            self._fa18c_fcs_reset_count += 1
            self._fa18c_alerts["fcs"] = False
            return
            return
        if control == "FLAPS":
            seq = ["AUTO", "HALF", "FULL"]
            self._fa18c_flaps = value if value in seq else seq[(seq.index(self._fa18c_flaps) + 1) % 3]
            return
        if control == "MASTER_CAUTION_RESET":
            for k in self._fa18c_alerts:
                self._fa18c_alerts[k] = False
            return

        func_map = {
            "UFC_AP": "A/P",
            "UFC_IFF": "IFF",
            "UFC_TCN": "TCN",
            "UFC_ILS": "ILS",
            "UFC_DL": "D/L",
            "UFC_BCN": "BCN",
        }
        if control in func_map:
            # Function buttons only open the subsystem page; they never power it on.
            self._fa18c_mode = func_map[control]
            self._fa18c_editing = False
            self._fa18c_scratchpad_buf = ""
            return

        if control.startswith("UFC_") and len(control) == 5 and control[4].isdigit():
            digit = control[4]
            if not self._fa18c_editing:
                self._fa18c_scratchpad_buf = digit
                self._fa18c_editing = True
            elif len(self._fa18c_scratchpad_buf) < 7:
                self._fa18c_scratchpad_buf += digit
            return

        if control == "UFC_CLR":
            self._fa18c_scratchpad_buf = ""
            self._fa18c_editing = True
            return

        if control == "UFC_ENT":
            if self._fa18c_editing and self._fa18c_scratchpad_buf:
                page = self._fa18c_pages[self._fa18c_mode]
                if self._fa18c_mode == "TCN":
                    band = "Y" if page["cues"][4] == ":" else "X"
                    page["num"] = f"{self._fa18c_scratchpad_buf[:3]}{band}"
                else:
                    page["num"] = self._fa18c_scratchpad_buf[:7]
            self._fa18c_editing = False
            self._fa18c_scratchpad_buf = ""
            return

        if control.startswith("UFC_OS") and len(control) == 7 and control[6] in "12345":
            idx = int(control[6]) - 1
            page = self._fa18c_pages[self._fa18c_mode]
            if not page["opts"][idx]:
                return
            if self._fa18c_mode == "TCN" and idx in (3, 4):
                page["cues"][3] = ":" if idx == 3 else ""
                page["cues"][4] = ":" if idx == 4 else ""
                base = page["num"].rstrip("XY") or "74"
                page["num"] = f"{base}{'X' if idx == 3 else 'Y'}"
            else:
                page["cues"][idx] = "" if page["cues"][idx] == ":" else ":"

    def _handle_f16c(self, control: str, value: Any) -> None:
        if control == "DED_COLOR":
            self._f16_ded_color = "amber" if self._f16_ded_color == "green" else "green"
            return
        if control == "MASTER_ARM":
            seq = ["OFF", "SIM", "ARM"]
            self._f16_master_arm = value if value in seq else seq[(seq.index(self._f16_master_arm) + 1) % 3]
            return
        if control == "CAT_LIMITER":
            self._f16_cat = "CAT III" if self._f16_cat == "CAT I" else "CAT I"
            return
        if control == "CMDS_MODE":
            seq = ["OFF", "STBY", "MAN", "SEMI", "AUTO"]
            self._f16_cmds["mode"] = value if value in seq else seq[(seq.index(self._f16_cmds["mode"]) + 1) % len(seq)]
            return
        if control == "CMDS_DISPENSE":
            if self._f16_cmds["mode"] != "OFF":
                self._f16_cmds["chaff"] = max(0, self._f16_cmds["chaff"] - 2)
                self._f16_cmds["flare"] = max(0, self._f16_cmds["flare"] - 2)
            return
        if control == "GEAR":
            self._f16_gear = "UP" if self._f16_gear == "DOWN" else "DOWN"
            return
        if control == "EXT_LIGHTS":
            seq = ["OFF", "NORM", "COVER"]
            self._f16_ext_lights = value if value in seq else seq[(seq.index(self._f16_ext_lights) + 1) % 3]
            return
        if control == "ICP_COM1_BTN":
            self._f16_page = "COM1"
            self._f16_scratch = ""
            return
        if control == "ICP_COM2_BTN":
            self._f16_page = "COM2"
            self._f16_scratch = ""
            return
        if control == "ICP_IFF_BTN":
            self._f16_page = "IFF"
            self._f16_scratch = ""
            return
        if control == "ICP_LIST_BTN":
            self._f16_page = "LIST"
            self._f16_scratch = ""
            return
        if control == "ICP_AA_MODE_BTN":
            self._f16_master_mode = "NAV" if self._f16_master_mode == "A-A" else "A-A"
            return
        if control == "ICP_AG_MODE_BTN":
            self._f16_master_mode = "NAV" if self._f16_master_mode == "A-G" else "A-G"
            return
        if control == "ICP_DCS_RTN":
            self._f16_page = "CNI"
            self._f16_scratch = ""
            return
        if control == "ICP_DCS_SEQ":
            cycle = ["CNI", "COM1", "COM2", "IFF", "LIST"]
            self._f16_page = cycle[(cycle.index(self._f16_page) + 1) % len(cycle)] if self._f16_page in cycle else "CNI"
            self._f16_scratch = ""
            return
        if control == "ICP_DED_INC":
            if self._f16_page == "COM1":
                self._f16_uhf_preset = (self._f16_uhf_preset % 20) + 1
                self._f16_uhf_freq = UHF_PRESETS[self._f16_uhf_preset - 1]["freq"][:6]
            elif self._f16_page == "COM2":
                self._f16_vhf_preset = (self._f16_vhf_preset % 20) + 1
                self._f16_vhf_freq = VHF_PRESETS[self._f16_vhf_preset - 1]["freq"][:6]
            else:
                self._f16_stpt = (self._f16_stpt % 25) + 1
            return
        if control == "ICP_DED_DEC":
            if self._f16_page == "COM1":
                self._f16_uhf_preset = 20 if self._f16_uhf_preset <= 1 else self._f16_uhf_preset - 1
                self._f16_uhf_freq = UHF_PRESETS[self._f16_uhf_preset - 1]["freq"][:6]
            elif self._f16_page == "COM2":
                self._f16_vhf_preset = 20 if self._f16_vhf_preset <= 1 else self._f16_vhf_preset - 1
                self._f16_vhf_freq = VHF_PRESETS[self._f16_vhf_preset - 1]["freq"][:6]
            else:
                self._f16_stpt = 25 if self._f16_stpt <= 1 else self._f16_stpt - 1
            return
        if control == "ICP_DRIFT_CO":
            self._f16_drift_co = not self._f16_drift_co
            return
        if control == "ICP_WX_BTN":
            self._f16_wx = not self._f16_wx
            return
        if control == "ICP_WARN_RESET":
            self._lights["master_caution"] = False
            self._lights["master_warning"] = False
            return
        if control == "ICP_RCL_BTN":
            self._f16_scratch = ""
            return
        if control.startswith("ICP_BTN_") and len(control) == 9 and control[8].isdigit():
            digit = control[8]
            if self._f16_page == "LIST":
                if digit == "2":
                    self._f16_page = "BINGO"
                    self._f16_scratch = ""
                elif digit == "0":
                    self._f16_page = "CNI"
                return
            if len(self._f16_scratch) < 6:
                self._f16_scratch += digit
            return
        if control == "ICP_ENTR_BTN":
            if self._f16_scratch:
                if self._f16_page == "COM1":
                    self._f16_uhf_freq = self._format_freq(self._f16_scratch)
                elif self._f16_page == "COM2":
                    self._f16_vhf_freq = self._format_freq(self._f16_scratch)
                elif self._f16_page == "IFF":
                    self._f16_iff_code = self._f16_scratch[:4].ljust(4, "0")
                elif self._f16_page == "BINGO":
                    self._f16_bingo = max(500, min(9900, int(self._f16_scratch)))
            self._f16_scratch = ""

    @staticmethod
    def _format_freq(raw: str) -> str:
        digits = "".join(c for c in raw if c.isdigit())
        if len(digits) <= 3:
            return f"{digits.ljust(3, '0')}.00"
        return f"{digits[:3]}.{digits[3:5].ljust(2, '0')}"

    def _handle_radios(self, control: str, value: Any) -> None:
        is_comm1 = control.startswith("COMM1_")
        radio = self._radio1 if is_comm1 else self._radio2
        presets = self.comm1_presets if is_comm1 else self.comm2_presets
        action = control.split("_", 1)[1] if "_" in control else control

        if action == "SWAP":
            radio["active_freq"], radio["standby_freq"] = (
                radio["standby_freq"],
                radio["active_freq"],
            )
            sync_radio_preset_to_active(radio, presets)
        elif action == "PRESET_INC":
            cur = radio["preset"] if isinstance(radio["preset"], int) else 0
            nxt = (cur % len(presets)) + 1
            radio["preset"] = nxt
            radio["active_freq"] = presets[nxt - 1]["freq"]
            radio["preset_label"] = presets[nxt - 1]["label"]
        elif action == "PRESET_DEC":
            cur = radio["preset"] if isinstance(radio["preset"], int) else 1
            prv = len(presets) if cur <= 1 else cur - 1
            radio["preset"] = prv
            radio["active_freq"] = presets[prv - 1]["freq"]
            radio["preset_label"] = presets[prv - 1]["label"]
        elif action == "PRESET_SELECT" and value is not None:
            idx = max(1, min(len(presets), int(value)))
            radio["preset"] = idx
            radio["active_freq"] = presets[idx - 1]["freq"]
            radio["preset_label"] = presets[idx - 1]["label"]
        elif action == "SET_STANDBY" and value:
            radio["standby_freq"] = str(value)[:7]
        elif action == "MODE":
            modes = ["OFF", "TR", "TR+G"]
            if value in modes:
                radio["mode"] = value
            else:
                radio["mode"] = modes[(modes.index(radio["mode"]) + 1) % len(modes)]
            radio["guard_active"] = radio["mode"] == "TR+G"
        elif action == "SQL":
            radio["squelch"] = not radio["squelch"]
        elif action == "VOL" and value is not None:
            radio["volume"] = max(0, min(100, int(value)))
        elif action == "PTT":
            radio["tx"] = bool(value) if value is not None else not radio["tx"]

    def _handle_generic(self, control: str, value: Any) -> None:
        if control == "MASTER_ARM":
            self._switches["master_arm"] = "ARM" if self._switches["master_arm"] == "SAFE" else "SAFE"
        elif control == "LANDING_GEAR":
            if value in ("UP", "TRANSIT", "DOWN"):
                self._switches["landing_gear"] = value
            else:
                self._switches["landing_gear"] = "UP" if self._switches["landing_gear"] == "DOWN" else "DOWN"
        elif control == "HOOK":
            self._switches["hook"] = "DOWN" if self._switches["hook"] == "UP" else "UP"
        elif control == "FLAPS":
            cycle = ["AUTO", "HALF", "FULL"]
            if value in cycle:
                self._switches["flaps"] = value
            else:
                self._switches["flaps"] = cycle[(cycle.index(self._switches["flaps"]) + 1) % len(cycle)]
        elif control == "CANOPY":
            self._switches["canopy"] = "OPEN" if self._switches["canopy"] == "CLOSED" else "CLOSED"
            if self._switches["canopy"] == "OPEN":
                self._lights["master_caution"] = True
        elif control == "FUEL_DUMP":
            self._switches["fuel_dump"] = "ON" if self._switches["fuel_dump"] == "OFF" else "OFF"
            self._lights["bingo"] = self._switches["fuel_dump"] == "ON"
        elif control == "EXT_LIGHTS":
            cycle = ["OFF", "DIM", "BRIGHT"]
            if value in cycle:
                self._switches["ext_lights"] = value
            else:
                self._switches["ext_lights"] = cycle[(cycle.index(self._switches["ext_lights"]) + 1) % len(cycle)]
        elif control == "APU":
            self._switches["apu"] = "ON" if self._switches["apu"] == "OFF" else "OFF"
        elif control == "NVG_MODE":
            self._switches["nvg_mode"] = "ON" if self._switches["nvg_mode"] == "OFF" else "OFF"
        elif control == "LAMP_TEST":
            self._switches["lamp_test"] = not self._switches["lamp_test"] if value is None else bool(value)
        elif control == "MASTER_CAUTION_RESET":
            self._lights["master_caution"] = False
            self._lights["master_warning"] = False
            self._switches["lamp_test"] = False
        elif control == "TOGGLE_FAULT" and value in self._lights:
            self._lights[value] = not self._lights[value]
            if self._lights[value]:
                if "fire" in value:
                    self._lights["master_warning"] = True
                else:
                    self._lights["master_caution"] = True
