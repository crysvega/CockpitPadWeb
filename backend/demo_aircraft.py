"""Interactive Demo Simulator state & command handlers for 8 additional DCS aircraft.

Covers: A-10C II, F-14B, AH-64D, F-15E, AV-8B, Mirage 2000C, Ka-50 III, and FC3/Su-25T/Su-33.
"""

from __future__ import annotations

import copy
from typing import Any


class ExtraAircraftDemoSim:
    """Holds interactive demo cockpit state for the 8 additional DCS aircraft panels."""

    def __init__(self) -> None:
        # ---- A-10C II Tank Killer ----
        self.a10c: dict[str, Any] = {
            "ufc_scratchpad": "WPT 01",
            "ufc_mode": "STEER",
            "steerpoint": 1,
            "data_val": 1200,
            "master_caution": True,
            "ahcp": {
                "master_arm": "SAFE",   # SAFE / TRAIN / ARM
                "gun_pac": "SAFE",      # SAFE / GUNARM / ARM
                "laser": "SAFE",        # SAFE / TRAIN / ARM
                "tgp": "ON",            # OFF / ON
                "cicu": "ON",           # OFF / ON
                "jtrs": "ON",           # OFF / ON
                "iffcc": "ON",          # OFF / TEST / ON
            },
            "cmsp": {
                "chaff": 240,
                "flare": 120,
                "program": "A",
                "mode": "SEMI",         # OFF / STBY / MAN / SEMI / AUTO
            },
            "gear": "DOWN",
            "flaps": "UP",              # UP / MVR / DN
            "alerts": {
                "master_warn": False,
                "gun_unsafe": False,
                "hyd": False,
                "eng_fire": False,
            },
        }

        # ---- F-14B Tomcat ----
        self.f14b_uhf_presets = ["251.000", "265.000", "270.100", "276.500", "295.000", "305.000"]
        self.f14b_vhf_presets = ["127.500", "132.450", "134.000", "126.200", "121.500", "140.500"]
        self.f14b: dict[str, Any] = {
            "master_arm": "SAFE",
            "acm_guard": "CLOSED",
            "sw_cool": "OFF",
            "msl_prep": "OFF",
            "gun_rate": "HIGH",         # LOW / HIGH
            "weapon": "PH",             # OFF / GUN / SW / SP / PH
            "lights": {
                "master_caution": False,
                "launch": False,
                "lock": True,
                "shoot": False,
            },
            "wing_sweep_mode": "AUTO",  # AUTO / MAN / BOMB / EMERG
            "wing_sweep_angle": 20,     # 20..68 deg
            "tacan_ch": 74,             # 1..126
            "tacan_band": "X",          # X / Y
            "tacan_mode": "T/R",        # OFF / REC / T/R / A/A
            "uhf_preset": 1,
            "uhf_freq": "251.000",
            "vhf_preset": 1,
            "vhf_freq": "127.500",
            "gear": "DOWN",
            "hook": "UP",
        }

        # ---- AH-64D Apache ----
        self.ah64d: dict[str, Any] = {
            "ku_scratchpad": "W01 N36 14.20",
            "ku_last_entry": "W01 N36 14.20",
            "eufd": {
                "radios": [
                    {"id": "VHF", "freq": "127.500", "net": "TOWER"},
                    {"id": "UHF", "freq": "251.000", "net": "JTAC 1"},
                    {"id": "FM1", "freq": "30.000", "net": "FLIGHT"},
                    {"id": "FM2", "freq": "42.500", "net": "GROUND"},
                    {"id": "HF",  "freq": "7.250",  "net": "HQ NET"},
                ],
                "fuel_int": 2480,
                "fuel_total": 2480,
                "transponder": "NORM 1200",
                "warnings": ["ROTOR RPM LOW"] if False else [],
                "cautions": ["IHADSS BORESIGHT"],
                "advisories": ["TADS STBY", "FCR OFF"],
            },
            "master_arm": "SAFE",
            "was": "NONE",              # NONE / GUN / RKT / MSL
            "chaff": 30,
            "flare": 60,
            "master_warn": False,
            "master_caut": True,
        }

        # ---- F-15E Strike Eagle ----
        self.f15e_menu = "MAIN"
        self.f15e: dict[str, Any] = {
            "menu": "MAIN",
            "scratchpad": "",
            "shift": False,
            "ap": False,
            "grec": False,
            "emis": False,
            "lines": [
                "1*STR  1A      CNI*6",
                "2*TCN  74X     ILS*7",
                "3*IFF  1200    D/L*8",
                "4*A/P  OFF    MARK*9",
                "5*DATA        MENU*0",
                "SP: READY           ",
            ],
            "master_arm": "SAFE",
            "master_mode": "NAV",       # NAV / A/A / A/G
            "comm1": 1,
            "comm2": 3,
            "gear": "DOWN",
            "flaps": "UP",
            "airbrake": "IN",
            "alerts": {
                "master_caution": False,
                "bingo": False,
                "hyd": False,
                "fire": False,
            },
        }

        # ---- AV-8B Harrier ----
        self._av8b_pages: dict[str, dict[str, Any]] = {
            "TCN": {"opts": ["T/R", "RCV", "A/A", "X", "Y"], "cues": [":", "", "", ":", ""], "sp": "74X"},
            "IFF": {"opts": ["M1", "M2", "M3", "M4", "CODE"], "cues": ["", "", ":", "", ""], "sp": "1200"},
            "AWL": {"opts": ["CHN", "CRS", "AZ", "EL", "CLR"], "cues": [":", "", "", "", ""], "sp": "11"},
            "WPN": {"opts": ["QTY", "MULT", "INT", "FUZ", "MODE"], "cues": [":", "", "", "", ""], "sp": "04"},
            "TMR": {"opts": ["TOT", "ET", "CD", "RST", "HOLD"], "cues": ["", ":", "", "", ""], "sp": "00:12"},
            "TOO": {"opts": ["LAT", "LON", "ELEV", "TGT", "STO"], "cues": [":", "", "", "", ""], "sp": "T01"},
            "WOF": {"opts": ["BRG", "RNG", "ALT", "MRK", "CLR"], "cues": [":", "", "", "", ""], "sp": "180"},
            "BCN": {"opts": ["MODE", "CODE", "FREQ", "GAIN", "OFF"], "cues": [":", "", "", "", ""], "sp": "01"},
            "ALT": {"opts": ["RALT", "BALT", "LOW", "SET", "CLR"], "cues": [":", "", "", "", ""], "sp": "500"},
        }
        self._av8b_mode = "TCN"
        self._av8b_buf = ""
        self._av8b_editing = False
        self.av8b: dict[str, Any] = {
            "mode": "TCN",
            "powered": True,
            "emcon": False,
            "scratchpad": "74X",
            "odu_options": ["T/R", "RCV", "A/A", "X", "Y"],
            "odu_cues": [":", "", "", ":", ""],
            "comm1": 1,
            "comm2": 4,
            "master_arm": "SAFE",
            "master_mode": "VSTOL",     # NAV / VSTOL / A/G
            "h2o_mode": "OFF",          # OFF / TO / LDG
            "h2o_lbs": 500,
            "flaps": "AUTO",            # CRUISE / AUTO / STOL
            "nozzle": 0,                # 0 / 45 / 60 / 82 / 98
            "gear": "DOWN",
        }

        # ---- Mirage 2000C ----
        self._m2k_modes = ["TR/VS", "D/RLT", "CP/PD", "ALT", "L/G", "RD/TD"]
        self._m2k_vuhf_freqs = ["251.00", "265.00", "270.10", "305.00", "243.00"]
        self._m2k_uhf_freqs = ["127.50", "132.45", "134.00", "126.20", "121.50"]
        self._m2k_buf = ""
        self.m2000c: dict[str, Any] = {
            "pcn": {
                "mode": "L/G",
                "left_dir": "N",
                "left_disp": "431245",
                "right_dir": "E",
                "right_disp": "0052310",
                "prep": 1,
                "dest": 1,
                "ins_lit": False,
                "val_lit": False,
                "mrq_lit": False,
                "bad_lit": False,
            },
            "pca": {
                "master_arm": "SAFE",
                "top_mode": "TAS",      # TAS / RS / POL / APP / OBL
                "weapon": "MAG",        # CAN / MAG / 530 / BL1 / RP
                "sel_jett": False,
            },
            "vuhf_ch": 1,
            "vuhf_freq": "251.00",
            "uhf_ch": 1,
            "uhf_freq": "127.50",
            "ap": {
                "master": False,
                "alt": False,
                "aff": False,
                "app": False,
            },
        }

        # ---- Ka-50 Black Shark III ----
        self._ka50_buf = ""
        self.ka50: dict[str, Any] = {
            "pvi": {
                "mode": "WPT",
                "top_disp": "43125",
                "bot_disp": "04132",
                "top_idx": "1",
                "bot_idx": "2",
                "entry": "",
            },
            "weapons": {
                "master_arm": "SAFE",
                "laser": "STBY",        # STBY / ON
                "cannon_ammo": "HE",    # HE / AP
                "cannon_rate": "HIGH",  # LOW / HIGH
                "station": "OUT",       # OUT / IN / ALL
                "auto_turn": False,
                "hms": False,
                "shkval_reset_pulse": False,
                "flare": 128,
            },
            "ap": {
                "bank": True,
                "pitch": True,
                "hdg": True,
                "alt": False,
                "fd": False,
                "hover": False,
                "route": False,
            },
        }

        # ---- FC3 / Su-25T / Su-33 ----
        self.fc3_weapons = ["R-73", "R-27ER", "R-77", "Kh-29T", "FAB-500"]
        self._fc3_wpn_idx = 0
        self.fc3: dict[str, Any] = {
            "master_mode": "NAV",       # NAV / BVR / VS / BORE / HELMET / FI0 / A-G
            "hud_text": "NAV  WP01  420 KT  12000 FT",
            "cannon": False,
            "weapon": "R-73",
            "salvo": False,
            "ripple": "SINGLE",         # SINGLE / PAIR / 4X / ALL
            "laser": False,
            "chaff": 96,
            "flare": 96,
            "ecm": False,
            "radar": False,
            "eos": False,
            "ap_mode": "OFF",           # OFF / ATT / ALT / BARO / ROUTE
            "gear": "DOWN",
            "hook": "UP",
            "flaps": "UP",              # UP / T/O / LDG
            "airbrake": "IN",
            "chute": False,
            "nav_lights": "ON",
            "ldg_lights": "OFF",
            "eng_start": "RUN",
        }

    def snapshot(self) -> dict[str, Any]:
        return {
            "a10c": copy.deepcopy(self.a10c),
            "f14b": copy.deepcopy(self.f14b),
            "ah64d": copy.deepcopy(self.ah64d),
            "f15e": copy.deepcopy(self.f15e),
            "av8b": copy.deepcopy(self.av8b),
            "m2000c": copy.deepcopy(self.m2000c),
            "ka50": copy.deepcopy(self.ka50),
            "fc3": copy.deepcopy(self.fc3),
        }

    def handle_command(self, panel: str, control: str, value: Any = None) -> bool:
        handler = getattr(self, f"_handle_{panel}", None)
        if handler is None:
            return False
        handler(control, value)
        return True

    # ---------------- A-10C II ----------------
    def _handle_a10c(self, control: str, value: Any) -> None:
        s = self.a10c
        if control.startswith("UFC_") and control[4:].isdigit():
            cur = s["ufc_scratchpad"] if s["ufc_scratchpad"].isdigit() else ""
            if len(cur) < 8:
                s["ufc_scratchpad"] = cur + control[4:]
        elif control == "UFC_CLR":
            s["ufc_scratchpad"] = ""
        elif control == "UFC_ENT":
            if s["ufc_scratchpad"]:
                s["ufc_scratchpad"] = f"SET {s['ufc_scratchpad']}"
        elif control in ("UFC_FUNC", "UFC_LTR", "UFC_MK", "UFC_ALT"):
            s["ufc_mode"] = control[4:]
            s["ufc_scratchpad"] = f"{control[4:]} MODE"
        elif control == "UFC_STEER_UP":
            s["steerpoint"] = (s["steerpoint"] % 20) + 1
            s["ufc_scratchpad"] = f"WPT {s['steerpoint']:02d}"
        elif control == "UFC_STEER_DN":
            s["steerpoint"] = 20 if s["steerpoint"] <= 1 else s["steerpoint"] - 1
            s["ufc_scratchpad"] = f"WPT {s['steerpoint']:02d}"
        elif control == "UFC_DATA_UP":
            s["data_val"] += 100
            s["ufc_scratchpad"] = f"DATA {s['data_val']}"
        elif control == "UFC_DATA_DN":
            s["data_val"] = max(0, s["data_val"] - 100)
            s["ufc_scratchpad"] = f"DATA {s['data_val']}"
        elif control == "UFC_SEL_UP":
            s["ufc_scratchpad"] = "HUD NORM"
        elif control == "UFC_SEL_DN":
            s["ufc_scratchpad"] = "HUD TEST"
        elif control == "UFC_MASTER_CAUTION":
            s["master_caution"] = False
            s["alerts"]["master_warn"] = False
        elif control == "AHCP_MASTER_ARM":
            seq = ["SAFE", "TRAIN", "ARM"]
            s["ahcp"]["master_arm"] = value if value in seq else seq[(seq.index(s["ahcp"]["master_arm"]) + 1) % 3]
        elif control == "AHCP_GUNPAC":
            seq = ["SAFE", "GUNARM", "ARM"]
            s["ahcp"]["gun_pac"] = value if value in seq else seq[(seq.index(s["ahcp"]["gun_pac"]) + 1) % 3]
            s["alerts"]["gun_unsafe"] = s["ahcp"]["gun_pac"] != "SAFE" and s["gear"] == "DOWN"
        elif control == "AHCP_LASER_ARM":
            seq = ["SAFE", "TRAIN", "ARM"]
            s["ahcp"]["laser"] = value if value in seq else seq[(seq.index(s["ahcp"]["laser"]) + 1) % 3]
        elif control == "AHCP_TGP":
            s["ahcp"]["tgp"] = "OFF" if s["ahcp"]["tgp"] == "ON" else "ON"
        elif control == "AHCP_CICU":
            s["ahcp"]["cicu"] = "OFF" if s["ahcp"]["cicu"] == "ON" else "ON"
        elif control == "AHCP_JTRS":
            s["ahcp"]["jtrs"] = "OFF" if s["ahcp"]["jtrs"] == "ON" else "ON"
        elif control == "AHCP_IFFCC":
            seq = ["OFF", "TEST", "ON"]
            s["ahcp"]["iffcc"] = value if value in seq else seq[(seq.index(s["ahcp"]["iffcc"]) + 1) % 3]
        elif control == "CMSP_MODE":
            seq = ["OFF", "STBY", "MAN", "SEMI", "AUTO"]
            s["cmsp"]["mode"] = value if value in seq else seq[(seq.index(s["cmsp"]["mode"]) + 1) % len(seq)]
        elif control == "CMSP_PROG_INC":
            progs = list("ABCDEFGHIJKLM")
            s["cmsp"]["program"] = progs[(progs.index(s["cmsp"]["program"]) + 1) % len(progs)]
        elif control == "CMSP_PROG_DEC":
            progs = list("ABCDEFGHIJKLM")
            s["cmsp"]["program"] = progs[(progs.index(s["cmsp"]["program"]) - 1) % len(progs)]
        elif control == "CMSP_DISPENSE":
            if s["cmsp"]["mode"] != "OFF":
                s["cmsp"]["chaff"] = max(0, s["cmsp"]["chaff"] - 2)
                s["cmsp"]["flare"] = max(0, s["cmsp"]["flare"] - 2)
        elif control == "GEAR":
            s["gear"] = "UP" if s["gear"] == "DOWN" else "DOWN"
        elif control == "FLAPS":
            seq = ["UP", "MVR", "DN"]
            s["flaps"] = value if value in seq else seq[(seq.index(s["flaps"]) + 1) % 3]

    # ---------------- F-14B Tomcat ----------------
    def _handle_f14b(self, control: str, value: Any) -> None:
        s = self.f14b
        if control == "MASTER_ARM":
            s["master_arm"] = "ARM" if s["master_arm"] == "SAFE" else "SAFE"
            s["lights"]["shoot"] = s["master_arm"] == "ARM" and s["lights"]["lock"]
        elif control == "ACM_GUARD":
            s["acm_guard"] = "OPEN" if s["acm_guard"] == "CLOSED" else "CLOSED"
        elif control == "SW_COOL":
            s["sw_cool"] = "ON" if s["sw_cool"] == "OFF" else "OFF"
        elif control == "MSL_PREP":
            s["msl_prep"] = "ON" if s["msl_prep"] == "OFF" else "OFF"
        elif control == "GUN_RATE":
            s["gun_rate"] = "LOW" if s["gun_rate"] == "HIGH" else "HIGH"
        elif control == "WPN_SELECT":
            seq = ["OFF", "GUN", "SW", "SP", "PH"]
            s["weapon"] = value if value in seq else seq[(seq.index(s["weapon"]) + 1) % len(seq)]
            s["lights"]["shoot"] = s["master_arm"] == "ARM" and s["weapon"] != "OFF"
        elif control == "MASTER_CAUTION_RESET":
            s["lights"]["master_caution"] = False
            s["lights"]["launch"] = False
        elif control == "WING_SWEEP_MODE":
            seq = ["AUTO", "MAN", "BOMB", "EMERG"]
            s["wing_sweep_mode"] = value if value in seq else seq[(seq.index(s["wing_sweep_mode"]) + 1) % len(seq)]
            if s["wing_sweep_mode"] == "BOMB":
                s["wing_sweep_angle"] = 55
            elif s["wing_sweep_mode"] == "AUTO":
                s["wing_sweep_angle"] = 20
        elif control == "WING_SWEEP_INC":
            s["wing_sweep_mode"] = "MAN"
            s["wing_sweep_angle"] = min(68, s["wing_sweep_angle"] + 8)
        elif control == "WING_SWEEP_DEC":
            s["wing_sweep_mode"] = "MAN"
            s["wing_sweep_angle"] = max(20, s["wing_sweep_angle"] - 8)
        elif control == "TACAN_CH_INC":
            s["tacan_ch"] = 1 if s["tacan_ch"] >= 126 else s["tacan_ch"] + 1
        elif control == "TACAN_CH_DEC":
            s["tacan_ch"] = 126 if s["tacan_ch"] <= 1 else s["tacan_ch"] - 1
        elif control == "TACAN_BAND":
            s["tacan_band"] = "Y" if s["tacan_band"] == "X" else "X"
        elif control == "TACAN_MODE":
            seq = ["OFF", "REC", "T/R", "A/A"]
            s["tacan_mode"] = value if value in seq else seq[(seq.index(s["tacan_mode"]) + 1) % len(seq)]
        elif control == "UHF_PRESET_INC":
            s["uhf_preset"] = (s["uhf_preset"] % len(self.f14b_uhf_presets)) + 1
            s["uhf_freq"] = self.f14b_uhf_presets[s["uhf_preset"] - 1]
        elif control == "UHF_PRESET_DEC":
            s["uhf_preset"] = len(self.f14b_uhf_presets) if s["uhf_preset"] <= 1 else s["uhf_preset"] - 1
            s["uhf_freq"] = self.f14b_uhf_presets[s["uhf_preset"] - 1]
        elif control == "VHF_PRESET_INC":
            s["vhf_preset"] = (s["vhf_preset"] % len(self.f14b_vhf_presets)) + 1
            s["vhf_freq"] = self.f14b_vhf_presets[s["vhf_preset"] - 1]
        elif control == "VHF_PRESET_DEC":
            s["vhf_preset"] = len(self.f14b_vhf_presets) if s["vhf_preset"] <= 1 else s["vhf_preset"] - 1
            s["vhf_freq"] = self.f14b_vhf_presets[s["vhf_preset"] - 1]
        elif control == "GEAR":
            s["gear"] = "UP" if s["gear"] == "DOWN" else "DOWN"
        elif control == "HOOK":
            s["hook"] = "DOWN" if s["hook"] == "UP" else "UP"

    # ---------------- AH-64D Apache ----------------
    def _handle_ah64d(self, control: str, value: Any) -> None:
        s = self.ah64d
        if control.startswith("KU_") and len(control) == 4 and control[3].isalnum():
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += control[3]
        elif control == "KU_SPC":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += " "
        elif control == "KU_DOT":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "."
        elif control == "KU_SLASH":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "/"
        elif control == "KU_PLUS":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "+"
        elif control == "KU_MINUS":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "-"
        elif control == "KU_MUL":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "*"
        elif control == "KU_DIV":
            if len(s["ku_scratchpad"]) < 22:
                s["ku_scratchpad"] += "/"
        elif control == "KU_BKS":
            s["ku_scratchpad"] = s["ku_scratchpad"][:-1]
        elif control == "KU_CLR":
            s["ku_scratchpad"] = ""
        elif control == "KU_ENTER":
            s["ku_last_entry"] = s["ku_scratchpad"] or "OK"
            s["eufd"]["advisories"] = [f"KU: {s['ku_last_entry'][:16]}", "TADS STBY"]
        elif control == "MASTER_ARM":
            s["master_arm"] = "ARM" if s["master_arm"] == "SAFE" else "SAFE"
        elif control in ("WAS_NONE", "WAS_GUN", "WAS_RKT", "WAS_MSL"):
            s["was"] = control[4:]
        elif control == "CHAFF_DISP":
            s["chaff"] = max(0, s["chaff"] - 1)
        elif control == "FLARE_DISP":
            s["flare"] = max(0, s["flare"] - 1)
        elif control == "MASTER_WARN_RESET":
            s["master_warn"] = False
            s["eufd"]["warnings"] = []
        elif control == "MASTER_CAUT_RESET":
            s["master_caut"] = False
            s["eufd"]["cautions"] = []

    # ---------------- F-15E Strike Eagle ----------------
    def _rebuild_f15e_lines(self) -> None:
        s = self.f15e
        sp = s["scratchpad"] if s["scratchpad"] else "READY"
        if s["menu"] == "TCN":
            s["lines"] = [
                "1*CH   74X     T/R*6",
                "2*BAND  X      A/A*7",
                "3*CMD  ON      RCV*8",
                "4*CRS  090    MENU*9",
                "5*DATA        BACK*0",
                f"SP: {sp:<16}",
            ]
        elif s["menu"] == "IFF":
            s["lines"] = [
                "1*M1   21     NORM*6",
                "2*M2   1234   STBY*7",
                "3*M3   1200   IDENT*8",
                "4*M4   ON     MENU*9",
                "5*TEST        BACK*0",
                f"SP: {sp:<16}",
            ]
        else:
            s["lines"] = [
                f"1*STR  1A     C1:{s['comm1']:02d}*6",
                f"2*TCN  74X    C2:{s['comm2']:02d}*7",
                f"3*IFF  1200   {s['master_mode']:<3}*8",
                f"4*A/P  {'ON ' if s['ap'] else 'OFF'}   MARK*9",
                "5*DATA        MENU*0",
                f"SP: {sp:<16}",
            ]

    def _handle_f15e(self, control: str, value: Any) -> None:
        s = self.f15e
        if control.startswith("UFC_") and control[4:].isdigit():
            if len(s["scratchpad"]) < 10:
                s["scratchpad"] += control[4:]
        elif control == "UFC_CLR":
            s["scratchpad"] = ""
        elif control == "UFC_MENU":
            s["menu"] = "MAIN"
            s["scratchpad"] = ""
        elif control == "UFC_SHF":
            s["shift"] = not s["shift"]
        elif control == "UFC_AP":
            s["ap"] = not s["ap"]
        elif control == "UFC_GREC":
            s["grec"] = not s["grec"]
        elif control == "UFC_EMIS":
            s["emis"] = not s["emis"]
        elif control == "UFC_MARK":
            s["scratchpad"] = "MK1 SAVED"
        elif control == "UFC_IP":
            s["scratchpad"] = "IP ACTIVE"
        elif control == "UFC_PB2":
            s["menu"] = "TCN"
        elif control == "UFC_PB3":
            s["menu"] = "IFF"
        elif control in ("UFC_PB10", "UFC_PB5"):
            s["menu"] = "MAIN"
        elif control.startswith("UFC_PB"):
            s["scratchpad"] = f"{control[4:]} SEL"
        elif control == "MASTER_ARM":
            s["master_arm"] = "ARM" if s["master_arm"] == "SAFE" else "SAFE"
        elif control == "MODE_AA":
            s["master_mode"] = "A/A"
        elif control == "MODE_AG":
            s["master_mode"] = "A/G"
        elif control == "MODE_NAV":
            s["master_mode"] = "NAV"
        elif control == "COMM1_INC":
            s["comm1"] = (s["comm1"] % 20) + 1
        elif control == "COMM1_DEC":
            s["comm1"] = 20 if s["comm1"] <= 1 else s["comm1"] - 1
        elif control == "COMM2_INC":
            s["comm2"] = (s["comm2"] % 20) + 1
        elif control == "COMM2_DEC":
            s["comm2"] = 20 if s["comm2"] <= 1 else s["comm2"] - 1
        elif control == "GEAR":
            s["gear"] = "UP" if s["gear"] == "DOWN" else "DOWN"
        elif control == "FLAPS":
            s["flaps"] = "DOWN" if s["flaps"] == "UP" else "UP"
        elif control == "AIRBRAKE":
            s["airbrake"] = "OUT" if s["airbrake"] == "IN" else "IN"
        elif control == "MASTER_CAUTION_RESET":
            s["alerts"]["master_caution"] = False
        self._rebuild_f15e_lines()

    # ---------------- AV-8B Harrier ----------------
    def _sync_av8b(self) -> None:
        p = self._av8b_pages[self._av8b_mode]
        self.av8b["mode"] = self._av8b_mode
        if not self.av8b["powered"]:
            self.av8b["scratchpad"] = "OFF"
            self.av8b["odu_options"] = ["", "", "", "", ""]
            self.av8b["odu_cues"] = ["", "", "", "", ""]
        else:
            self.av8b["scratchpad"] = self._av8b_buf if self._av8b_editing else p["sp"]
            self.av8b["odu_options"] = list(p["opts"])
            self.av8b["odu_cues"] = list(p["cues"])

    def _handle_av8b(self, control: str, value: Any) -> None:
        s = self.av8b
        if control == "UFC_ONOFF":
            s["powered"] = not s["powered"]
            self._sync_av8b()
            return
        if control == "UFC_EMCON":
            s["emcon"] = not s["emcon"]
        elif control.startswith("UFC_") and control[4:] in self._av8b_pages:
            self._av8b_mode = control[4:]
            self._av8b_editing = False
            self._av8b_buf = ""
        elif control.startswith("UFC_") and control[4:].isdigit():
            if not self._av8b_editing:
                self._av8b_editing = True
                self._av8b_buf = ""
            if len(self._av8b_buf) < 7:
                self._av8b_buf += control[4:]
        elif control == "UFC_CLR":
            self._av8b_editing = False
            self._av8b_buf = ""
        elif control == "UFC_ENT":
            if self._av8b_editing and self._av8b_buf:
                self._av8b_pages[self._av8b_mode]["sp"] = self._av8b_buf
            self._av8b_editing = False
            self._av8b_buf = ""
        elif control.startswith("ODU_") and control[4:].isdigit():
            idx = int(control[4:]) - 1
            if 0 <= idx < 5:
                cues = self._av8b_pages[self._av8b_mode]["cues"]
                cues[idx] = "" if cues[idx] == ":" else ":"
        elif control == "COMM1_INC":
            s["comm1"] = (s["comm1"] % 20) + 1
        elif control == "COMM1_DEC":
            s["comm1"] = 20 if s["comm1"] <= 1 else s["comm1"] - 1
        elif control == "COMM2_INC":
            s["comm2"] = (s["comm2"] % 20) + 1
        elif control == "COMM2_DEC":
            s["comm2"] = 20 if s["comm2"] <= 1 else s["comm2"] - 1
        elif control == "MASTER_ARM":
            s["master_arm"] = "ARM" if s["master_arm"] == "SAFE" else "SAFE"
        elif control == "MODE_AG":
            s["master_mode"] = "A/G"
        elif control == "MODE_VSTOL":
            s["master_mode"] = "VSTOL"
        elif control == "MODE_NAV":
            s["master_mode"] = "NAV"
        elif control == "H2O_MODE":
            seq = ["OFF", "TO", "LDG"]
            s["h2o_mode"] = value if value in seq else seq[(seq.index(s["h2o_mode"]) + 1) % 3]
            if s["h2o_mode"] != "OFF" and s["h2o_lbs"] > 0:
                s["h2o_lbs"] = max(0, s["h2o_lbs"] - 10)
        elif control == "FLAPS":
            seq = ["CRUISE", "AUTO", "STOL"]
            s["flaps"] = value if value in seq else seq[(seq.index(s["flaps"]) + 1) % 3]
        elif control == "NOZZLE_SET" and value is not None:
            s["nozzle"] = max(0, min(98, int(value)))
        elif control == "GEAR":
            s["gear"] = "UP" if s["gear"] == "DOWN" else "DOWN"
        self._sync_av8b()

    # ---------------- Mirage 2000C ----------------
    def _handle_m2000c(self, control: str, value: Any) -> None:
        s = self.m2000c
        pcn = s["pcn"]
        if control.startswith("PCN_") and control[4:].isdigit():
            if len(self._m2k_buf) < 6:
                self._m2k_buf += control[4:]
                pcn["left_disp"] = self._m2k_buf.ljust(6, "_")
                pcn["ins_lit"] = True
        elif control == "PCN_EFF":
            self._m2k_buf = ""
            pcn["left_disp"] = "431245"
            pcn["ins_lit"] = False
            pcn["val_lit"] = False
        elif control == "PCN_INS":
            if self._m2k_buf:
                pcn["left_disp"] = self._m2k_buf.zfill(6)
                self._m2k_buf = ""
            pcn["ins_lit"] = False
            pcn["val_lit"] = True
        elif control == "PCN_VAL":
            pcn["val_lit"] = False
        elif control == "PCN_MRQ":
            pcn["mrq_lit"] = not pcn["mrq_lit"]
        elif control == "PCN_REC":
            pcn["right_disp"] = "0052310"
        elif control == "PCN_BAD":
            pcn["bad_lit"] = not pcn["bad_lit"]
        elif control == "PCN_PREP":
            pcn["prep"] = (pcn["prep"] % 20) + 1
        elif control == "PCN_DEST":
            pcn["dest"] = (pcn["dest"] % 20) + 1
        elif control == "PCN_MODE":
            if value in self._m2k_modes:
                pcn["mode"] = value
            else:
                pcn["mode"] = self._m2k_modes[(self._m2k_modes.index(pcn["mode"]) + 1) % len(self._m2k_modes)]
            if pcn["mode"] == "ALT":
                pcn["left_dir"], pcn["left_disp"] = "+", "012000"
                pcn["right_dir"], pcn["right_disp"] = "+", "003658"
            elif pcn["mode"] == "TR/VS":
                pcn["left_dir"], pcn["left_disp"] = "+", "000270"
                pcn["right_dir"], pcn["right_disp"] = "+", "000460"
            else:
                pcn["left_dir"], pcn["left_disp"] = "N", "431245"
                pcn["right_dir"], pcn["right_disp"] = "E", "0052310"
        elif control == "MASTER_ARM":
            s["pca"]["master_arm"] = "ARM" if s["pca"]["master_arm"] == "SAFE" else "SAFE"
        elif control == "PCA_TOP" and value in ("TAS", "RS", "POL", "APP", "OBL"):
            s["pca"]["top_mode"] = value
        elif control == "PCA_WPN" and value in ("CAN", "MAG", "530", "BL1", "RP"):
            s["pca"]["weapon"] = value
        elif control == "PCA_SEL_JETT":
            s["pca"]["sel_jett"] = not s["pca"]["sel_jett"]
        elif control == "VUHF_CH_INC":
            s["vuhf_ch"] = (s["vuhf_ch"] % len(self._m2k_vuhf_freqs)) + 1
            s["vuhf_freq"] = self._m2k_vuhf_freqs[s["vuhf_ch"] - 1]
        elif control == "VUHF_CH_DEC":
            s["vuhf_ch"] = len(self._m2k_vuhf_freqs) if s["vuhf_ch"] <= 1 else s["vuhf_ch"] - 1
            s["vuhf_freq"] = self._m2k_vuhf_freqs[s["vuhf_ch"] - 1]
        elif control == "UHF_CH_INC":
            s["uhf_ch"] = (s["uhf_ch"] % len(self._m2k_uhf_freqs)) + 1
            s["uhf_freq"] = self._m2k_uhf_freqs[s["uhf_ch"] - 1]
        elif control == "UHF_CH_DEC":
            s["uhf_ch"] = len(self._m2k_uhf_freqs) if s["uhf_ch"] <= 1 else s["uhf_ch"] - 1
            s["uhf_freq"] = self._m2k_uhf_freqs[s["uhf_ch"] - 1]
        elif control == "AP_MASTER":
            s["ap"]["master"] = not s["ap"]["master"]
        elif control == "AP_ALT":
            s["ap"]["alt"] = not s["ap"]["alt"]
        elif control == "AP_AFF":
            s["ap"]["aff"] = not s["ap"]["aff"]
        elif control == "AP_APP":
            s["ap"]["app"] = not s["ap"]["app"]

    # ---------------- Ka-50 Black Shark III ----------------
    def _handle_ka50(self, control: str, value: Any) -> None:
        s = self.ka50
        pvi = s["pvi"]
        w = s["weapons"]
        if control.startswith("PVI_") and control[4:].isdigit():
            if len(self._ka50_buf) < 6:
                self._ka50_buf += control[4:]
                pvi["entry"] = self._ka50_buf
                pvi["top_disp"] = self._ka50_buf.ljust(6, "-")
        elif control in ("PVI_WPT", "PVI_FIXPNT", "PVI_AIRFLD", "PVI_TGT", "PVI_SELF", "PVI_DTA", "PVI_WIND", "PVI_THEAD"):
            pvi["mode"] = control[4:]
            self._ka50_buf = ""
            pvi["entry"] = ""
            if pvi["mode"] == "WIND":
                pvi["top_disp"], pvi["bot_disp"] = "270012", "000014"
            elif pvi["mode"] == "TGT":
                pvi["top_disp"], pvi["bot_disp"] = "432100", "041550"
            else:
                pvi["top_disp"], pvi["bot_disp"] = "43125", "04132"
        elif control == "PVI_ENTER":
            if self._ka50_buf:
                pvi["top_disp"] = self._ka50_buf.zfill(6)
                self._ka50_buf = ""
                pvi["entry"] = ""
        elif control == "PVI_RESET":
            self._ka50_buf = ""
            pvi["entry"] = ""
            pvi["top_disp"] = "43125"
        elif control == "MASTER_ARM":
            w["master_arm"] = "ARM" if w["master_arm"] == "SAFE" else "SAFE"
        elif control == "LASER":
            w["laser"] = "ON" if w["laser"] == "STBY" else "STBY"
        elif control == "CANNON_AMMO":
            w["cannon_ammo"] = "AP" if w["cannon_ammo"] == "HE" else "HE"
        elif control == "CANNON_RATE":
            w["cannon_rate"] = "LOW" if w["cannon_rate"] == "HIGH" else "HIGH"
        elif control == "WPN_STATION":
            seq = ["OUT", "IN", "ALL"]
            w["station"] = value if value in seq else seq[(seq.index(w["station"]) + 1) % 3]
        elif control == "AUTO_TURN":
            w["auto_turn"] = not w["auto_turn"]
        elif control == "HMS":
            w["hms"] = not w["hms"]
        elif control == "SHKVAL_RESET":
            w["shkval_reset_pulse"] = not w["shkval_reset_pulse"]
        elif control == "FLARE_DISP":
            w["flare"] = max(0, w["flare"] - 2)
        elif control.startswith("AP_"):
            key = control[3:].lower()
            if key in s["ap"]:
                s["ap"][key] = not s["ap"][key]

    # ---------------- FC3 / Su-25T / Su-33 ----------------
    def _update_fc3_hud(self) -> None:
        s = self.fc3
        mode = s["master_mode"]
        wpn = "GUN" if s["cannon"] else s["weapon"]
        s["hud_text"] = f"{mode:<6} WPN:{wpn:<7} AP:{s['ap_mode']:<5}"

    def _handle_fc3(self, control: str, value: Any) -> None:
        s = self.fc3
        mode_map = {
            "MODE_NAV": "NAV",
            "MODE_BVR": "BVR",
            "MODE_VS": "VS",
            "MODE_BORE": "BORE",
            "MODE_HELMET": "HELMET",
            "MODE_FI0": "FI0",
            "MODE_AG": "A-G",
        }
        if control in mode_map:
            s["master_mode"] = mode_map[control]
        elif control == "CANNON":
            s["cannon"] = not s["cannon"]
        elif control == "NEXT_WPN":
            self._fc3_wpn_idx = (self._fc3_wpn_idx + 1) % len(self.fc3_weapons)
            s["weapon"] = self.fc3_weapons[self._fc3_wpn_idx]
            s["cannon"] = False
        elif control == "SALVO":
            s["salvo"] = not s["salvo"]
        elif control == "RIPPLE":
            seq = ["SINGLE", "PAIR", "4X", "ALL"]
            s["ripple"] = value if value in seq else seq[(seq.index(s["ripple"]) + 1) % len(seq)]
        elif control == "JETTISON":
            s["weapon"] = "CLEAN"
        elif control == "LASER":
            s["laser"] = not s["laser"]
        elif control == "CHAFF":
            s["chaff"] = max(0, s["chaff"] - 2)
        elif control == "FLARE":
            s["flare"] = max(0, s["flare"] - 2)
        elif control == "ECM":
            s["ecm"] = not s["ecm"]
        elif control == "RADAR":
            s["radar"] = not s["radar"]
        elif control == "EOS":
            s["eos"] = not s["eos"]
        elif control in ("AP_ATT", "AP_ALT", "AP_BARO", "AP_ROUTE", "AP_OFF"):
            s["ap_mode"] = control[3:]
        elif control == "GEAR":
            s["gear"] = "UP" if s["gear"] == "DOWN" else "DOWN"
        elif control == "HOOK":
            s["hook"] = "DOWN" if s["hook"] == "UP" else "UP"
        elif control == "FLAPS":
            seq = ["UP", "T/O", "LDG"]
            s["flaps"] = value if value in seq else seq[(seq.index(s["flaps"]) + 1) % 3]
        elif control == "AIRBRAKE":
            s["airbrake"] = "OUT" if s["airbrake"] == "IN" else "IN"
        elif control == "CHUTE":
            s["chute"] = not s["chute"]
        elif control == "NAV_LIGHTS":
            s["nav_lights"] = "OFF" if s["nav_lights"] == "ON" else "ON"
        elif control == "LDG_LIGHTS":
            s["ldg_lights"] = "ON" if s["ldg_lights"] == "OFF" else "OFF"
        elif control == "ENG_START":
            s["eng_start"] = "OFF" if s["eng_start"] == "RUN" else "RUN"
        self._update_fc3_hud()
