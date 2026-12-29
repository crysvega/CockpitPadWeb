"""Tests for the interactive Demo Simulator across all 4 MVP panels."""

from __future__ import annotations

from backend.demo_sim import CockpitDemoSimulator


def test_fa18c_ufc_keypad_osb_and_power() -> None:
    sim = CockpitDemoSimulator()
    # Enter TACAN channel 42 and press ENT
    sim.handle_command("fa18c", "UFC_4")
    sim.handle_command("fa18c", "UFC_2")
    res = sim.handle_command("fa18c", "UFC_ENT")["fa18c"]
    assert res["scratchpad_num"] == "42X"

    # Toggle Y band via OS5
    res = sim.handle_command("fa18c", "UFC_OS5")["fa18c"]
    assert res["scratchpad_num"] == "42Y"
    assert res["cues"][4] == ":"

    # Switch to A/P mode
    res = sim.handle_command("fa18c", "UFC_AP")["fa18c"]
    assert res["mode"] == "A/P"
    assert res["options"][0] == "ATTH"

    # ON/OFF on the A/P page is a no-op: autopilot modes are engaged via OS1-OS5
    res = sim.handle_command("fa18c", "UFC_ONOFF")["fa18c"]
    assert res["mode"] == "A/P"
    assert res["powered"] is True
    assert res["scratchpad_num"] != "OFF"
    assert res["options"][0] == "ATTH"


def test_f16c_icp_ded_pages_and_entry() -> None:
    sim = CockpitDemoSimulator()
    # Open COM1 page and enter 27550 -> 275.50
    sim.handle_command("f16c", "ICP_COM1_BTN")
    for d in "27550":
        sim.handle_command("f16c", f"ICP_BTN_{d}")
    res = sim.handle_command("f16c", "ICP_ENTR_BTN")["f16c"]
    assert any("275.50" in line for line in res["ded_lines"])

    # Return to CNI and verify LIST -> 2 (BINGO)
    sim.handle_command("f16c", "ICP_DCS_RTN")
    sim.handle_command("f16c", "ICP_LIST_BTN")
    res = sim.handle_command("f16c", "ICP_BTN_2")["f16c"]
    assert res["page"] == "BINGO"
    assert len(res["ded_lines"]) == 5
    assert all(len(line) == 25 for line in res["ded_lines"])

    # Toggle DED color
    res = sim.handle_command("f16c", "DED_COLOR")["f16c"]
    assert res["ded_color"] == "amber"


def test_radios_swap_presets_and_controls() -> None:
    sim = CockpitDemoSimulator()
    initial = sim.snapshot()["radios"]["comm1"]
    active0, standby0 = initial["active_freq"], initial["standby_freq"]

    res = sim.handle_command("radios", "COMM1_SWAP")["radios"]["comm1"]
    assert res["active_freq"] == standby0
    assert res["standby_freq"] == active0
    # Swap brings in the standby preset (CH 3 AWACS), so the selector follows it.
    assert res["preset"] == 3

    res = sim.handle_command("radios", "COMM1_PRESET_INC")["radios"]["comm1"]
    assert res["preset"] == 4
    assert res["preset_label"] == "TANKER"

    res = sim.handle_command("radios", "COMM1_VOL", 45)["radios"]["comm1"]
    assert res["volume"] == 45


def test_generic_switches_and_annunciators() -> None:
    sim = CockpitDemoSimulator()
    res = sim.handle_command("generic", "MASTER_ARM")["generic"]
    assert res["switches"]["master_arm"] == "ARM"

    # Lamp test illuminates all annunciators
    res = sim.handle_command("generic", "LAMP_TEST")["generic"]
    assert all(res["lights"].values())

    # Master caution reset clears caution/warning and lamp test
    res = sim.handle_command("generic", "MASTER_CAUTION_RESET")["generic"]
    assert res["lights"]["master_caution"] is False
    assert res["lights"]["master_warning"] is False
    assert res["switches"]["lamp_test"] is False


def _sp(res: dict) -> tuple[str, str]:
    return res["scratchpad_str1"], res["scratchpad_str2"]


def test_fa18c_ils_page_opens_off_without_turning_on() -> None:
    sim = CockpitDemoSimulator()
    res = sim.handle_command("fa18c", "UFC_ILS")["fa18c"]
    assert res["mode"] == "ILS"
    assert _sp(res) == ("I", "L")
    assert res["scratchpad_num"] == "OFF"
    assert res["powered"] is False
    assert res["subsystems"]["ILS"] is False
    # Option labels remain visible, cues are cleared while OFF
    assert res["options"][0] == "CHAN"
    assert res["cues"] == ["", "", "", "", ""]
    # Pressing ILS again still does not turn it on
    res = sim.handle_command("fa18c", "UFC_ILS")["fa18c"]
    assert res["subsystems"]["ILS"] is False
    assert res["scratchpad_num"] == "OFF"


def test_fa18c_onoff_toggles_only_selected_subsystem() -> None:
    sim = CockpitDemoSimulator()
    sim.handle_command("fa18c", "UFC_ILS")
    res = sim.handle_command("fa18c", "UFC_ONOFF")["fa18c"]
    assert res["mode"] == "ILS"
    assert res["subsystems"]["ILS"] is True
    assert res["powered"] is True
    assert res["scratchpad_num"] == "11"
    assert res["cues"][0] == ":"
    assert res["subsystems"]["TCN"] is True
    assert res["subsystems"]["BCN"] is False

    # Toggle ILS back OFF
    res = sim.handle_command("fa18c", "UFC_ONOFF")["fa18c"]
    assert res["subsystems"]["ILS"] is False
    assert res["scratchpad_num"] == "OFF"

    # TCN is independent and still ON
    res = sim.handle_command("fa18c", "UFC_TCN")["fa18c"]
    assert res["mode"] == "TCN"
    assert _sp(res) == ("T", "C")
    assert res["powered"] is True
    assert res["scratchpad_num"] == "74X"

    # Back to ILS: still OFF, selecting the page never auto-turns it ON
    res = sim.handle_command("fa18c", "UFC_ILS")["fa18c"]
    assert res["subsystems"]["ILS"] is False
    assert res["scratchpad_num"] == "OFF"


def test_fa18c_ap_onoff_does_not_turn_off_ufc() -> None:
    sim = CockpitDemoSimulator()
    before = sim.snapshot()["fa18c"]["subsystems"]
    sim.handle_command("fa18c", "UFC_AP")
    res = sim.handle_command("fa18c", "UFC_ONOFF")["fa18c"]
    assert res["mode"] == "A/P"
    assert res["powered"] is True
    assert _sp(res) == ("A", "P")
    assert res["scratchpad_num"] == "12000"
    assert res["subsystems"] == before
    res = sim.handle_command("fa18c", "UFC_TCN")["fa18c"]
    assert res["powered"] is True
    assert res["scratchpad_num"] == "74X"


def test_fa18c_bcn_defaults_off_and_entry_while_off_keeps_it_off() -> None:
    sim = CockpitDemoSimulator()
    res = sim.handle_command("fa18c", "UFC_BCN")["fa18c"]
    assert _sp(res) == ("B", "C")
    assert res["scratchpad_num"] == "OFF"
    assert res["subsystems"]["BCN"] is False

    # Typing a code while OFF shows the buffer; ENT stores it without powering BCN on
    sim.handle_command("fa18c", "UFC_2")
    sim.handle_command("fa18c", "UFC_0")
    res = sim.handle_command("fa18c", "UFC_5")["fa18c"]
    assert res["scratchpad_num"] == "205"
    res = sim.handle_command("fa18c", "UFC_ENT")["fa18c"]
    assert res["subsystems"]["BCN"] is False
    assert res["scratchpad_num"] == "OFF"

    res = sim.handle_command("fa18c", "UFC_ONOFF")["fa18c"]
    assert res["subsystems"]["BCN"] is True
    assert res["scratchpad_num"] == "205"
    assert res["subsystems"]["ILS"] is False
