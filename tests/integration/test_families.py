"""Other families, replaying the NZ500 recordings with their model code and values from their documents."""

from __future__ import annotations

import pytest
from fake_projector import FakeProjector
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

NAMES = {f"PMU{n}": f"User {n}".ljust(10) for n in "56"} | {
    f"INM{n}": f"Mode {i}".ljust(10) for i, n in enumerate("6789A", 6)
}
NZ900 = {
    "PMPM": "0C",
    "PMLL": "0",
    "PMNM": "1",
    "PMNL": "0",
    "PMNP": "0",
    "PMST": "0001",
    "PMGM": "1",
    "PMCM": "4",
    "FUTR": "1",
    "ISAL": "0",
    **NAMES,
}


def state(hass: HomeAssistant, entity_id: str) -> str | None:
    current = hass.states.get(entity_id)
    return None if current is None else current.state


def options(hass: HomeAssistant, entity_id: str) -> list[str]:
    current = hass.states.get(entity_id)
    assert current is not None, entity_id
    return list(current.attributes["options"])


@pytest.mark.parametrize(("model_code", "extra_state"), [("B8A1", NZ900)])
async def test_nz900(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    prefix = "jvc_dla_nz900"
    # User modes instead of the NZ500's SDR/HDR user modes [CMD25 Table 4-19].
    assert state(hass, f"select.{prefix}_picture_mode") == "user1"
    modes = options(hass, f"select.{prefix}_picture_mode")
    assert {"user1", "user6", "film", "frame_adapt_hdr3"} <= set(modes)
    assert "sdr1" not in modes
    assert state(hass, f"select.{prefix}_graphic_mode") == "high_res"
    assert state(hass, f"select.{prefix}_clear_motion_drive") == "high"  # 4 [CMD25]
    assert state(hass, f"switch.{prefix}_low_latency") == "off"
    assert state(hass, f"switch.{prefix}_theater_optimizer") == "on"
    assert state(hass, f"switch.{prefix}_smoother") == "off"
    # PMST is Smoother here, not the NZ500's Smoothing slider.
    assert er.async_get(hass).async_get(f"number.{prefix}_smoothing") is None
    assert state(hass, f"text.{prefix}_user_5_name") == "User 5"
    assert hass.states.get(f"button.{prefix}_installation_memory_10") is not None
    assert hass.states.get(f"button.{prefix}_hide_picture") is not None
    await hass.services.async_call(
        "button", "press", {"entity_id": f"button.{prefix}_theater_optimizer_analysis"}, blocking=True
    )
    assert fake.state["PMNP"] == "1"
    await hass.services.async_call(
        "select", "select_option", {"entity_id": f"select.{prefix}_picture_mode", "option": "user3"}, blocking=True
    )
    assert fake.state["PMPM"] == "0E"
    assert hass.states.get(f"button.{prefix}_lens_focus_near") is None


@pytest.mark.parametrize(("model_code", "extra_state"), [("B8A1", NZ900)])
async def test_nz900_trigger_and_allm(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    prefix = "jvc_dla_nz900"
    registry = er.async_get(hass)
    for entity_id in (f"select.{prefix}_trigger_output", f"switch.{prefix}_auto_low_latency_allm"):
        entry = registry.async_get(entity_id)
        assert entry is not None, entity_id
        if entry.disabled_by is not None:
            registry.async_update_entity(entity_id, disabled_by=None)
    await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    for _ in range(40):
        await loaded.runtime_data.coordinator.async_refresh()
        if state(hass, f"select.{prefix}_trigger_output") == "power":
            break
    assert state(hass, f"select.{prefix}_trigger_output") == "power"
    # Ten installation memories on the NZ900/NZ800 [CMD25 Table 4-72 pp.41-42].
    assert options(hass, f"select.{prefix}_trigger_output")[-1] == "memory_10"
    trigger = {"entity_id": f"select.{prefix}_trigger_output", "option": "anamorphic"}
    await hass.services.async_call("select", "select_option", trigger, blocking=True)
    assert fake.state["FUTR"] == "2"
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": f"switch.{prefix}_auto_low_latency_allm"}, blocking=True
    )
    assert fake.state["ISAL"] == "1"
    assert state(hass, f"switch.{prefix}_auto_low_latency_allm") == "on"


@pytest.mark.parametrize(("model_code", "extra_state"), [("B8A1", {**NZ900, "PMPM": "19", "PMAT": "3", "PMHL": "3"})])
async def test_nz900_hdr_vivid_levels(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    # Mode 19 is HDR Vivid on the NZ900/NZ800, with HDR levels Low, Mid and High [CMD25 Table 4-34; MAN-NZ900].
    prefix = "jvc_dla_nz900"
    entity_id = f"select.{prefix}_hdr_level"
    assert state(hass, entity_id) == "hdr10_plus_mid"
    assert options(hass, entity_id) == ["hdr10_plus_low", "hdr10_plus_mid", "hdr10_plus_high"]
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id, "option": "hdr10_plus_low"}, blocking=True
    )
    assert fake.state["PMHL"] == "2"


@pytest.mark.parametrize(("model_code", "extra_state"), [("B5A1", {"PMPM": "17", "PMGM": "F"})])
async def test_nz9_ver_1_5(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    # What the Ver. 1.5 document adds for the NZ9 family [SPEC]: FILMMAKER MODE (17), Graphic mode Off
    # (reference only), the FILMMAKER MODE setting, and LD Current Value on the NZ9/NZ8/NZ7.
    prefix = "jvc_dla_nz9"
    assert state(hass, f"select.{prefix}_picture_mode") == "filmmaker"
    assert {"frame_adapt_hdr2", "frame_adapt_hdr3"} <= set(options(hass, f"select.{prefix}_picture_mode"))
    graphic = f"select.{prefix}_graphic_mode"
    assert state(hass, graphic) == "off"  # shown while reported, offered only then
    await hass.services.async_call(
        "select", "select_option", {"entity_id": graphic, "option": "high_res2"}, blocking=True
    )
    assert fake.state["PMGM"] == "2"
    assert options(hass, graphic) == ["standard", "high_res", "high_res2"]
    assert state(hass, f"select.{prefix}_filmmaker_mode_auto") == "auto"
    assert state(hass, f"number.{prefix}_ld_power") == "100"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": f"number.{prefix}_ld_power", "value": 0}, blocking=True
    )
    assert fake.state["PMCV"] == "006D"  # 109, the Low preset [SPEC Table 4-31]


@pytest.mark.parametrize(("model_code", "extra_state"), [("B5B1", {})])
async def test_np5_has_no_ld_current(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    # PMCV is marked "-" for the NP5 [SPEC Table 4-18].
    assert er.async_get(hass).async_get("number.jvc_dla_np5_ld_power") is None


@pytest.mark.parametrize(("model_code", "extra_state"), [("A2B1", {"PMLP": "0", "PMUS": "1", "PMPM": "06"})])
async def test_nx9(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    prefix = "jvc_dla_nx9"
    assert state(hass, f"select.{prefix}_picture_mode") == "thx"
    assert options(hass, f"select.{prefix}_light_power") == ["low", "high"]  # lamp: Normal / High [CMD18]
    assert state(hass, f"switch.{prefix}_8k_e_shift") == "on"
    # Mask On hides the edge ranges [MAN-NX p.66], despite the document's footnote about Custom masks.
    assert er.async_get(hass).async_get(f"number.{prefix}_mask_top") is not None
    # JVC's screen table has an NX column, modes 0 to 172 [SCR].
    assert er.async_get(hass).async_get(f"select.{prefix}_screen") is not None
    # The NX has no content type reference [CMD18]; SDR picture tone is read when the HDR status says SDR.
    assert state(hass, f"number.{prefix}_picture_tone_white") not in (None, "unknown", "unavailable")
    # Lens moves are verified on the NZ700/NZ500 only.
    assert hass.states.get(f"button.{prefix}_lens_focus_near") is None


@pytest.mark.parametrize(("model_code", "extra_state"), [("B2A1", {"PMUS": "1", "PMPM": "00", "PMPR": "12"})])
async def test_nx9_reporting_its_other_model_code(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    # NX9s also answer B2A1 [LIB]; the NX9-only values must still apply.
    prefix = "jvc_dla_nx9"
    assert state(hass, f"select.{prefix}_picture_mode") == "film"
    assert state(hass, f"switch.{prefix}_8k_e_shift") == "on"
    # 12 is Pana_PQ_HL on firmware 3.50 [MAN-NX; LIB], not the 2018 document's Custom5.
    assert state(hass, f"select.{prefix}_color_profile") == "pana_pq_hl"


@pytest.mark.parametrize(("model_code", "power"), [("A2B1", "0")])
async def test_nx_warming_is_warming(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    # [CMD18] calls power status 3 Reserved; projectors report it while warming [CMD24; CAP; LIB].
    fake.state["PW"] = "3"
    await loaded.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, "sensor.jvc_dla_nx9_status") == "warming"
    assert state(hass, "remote.jvc_dla_nx9") == "on"


@pytest.mark.parametrize(("model_code", "extra_state"), [("A2B3", {"PMPM": "01"})])
async def test_nx5(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    prefix = "jvc_dla_nx5"
    modes = options(hass, f"select.{prefix}_picture_mode")
    assert "film" not in modes  # NX9 and NX7 only [CMD18]
    assert "thx" not in modes
    # 8K e-shift is NX9 only [CMD18].
    assert er.async_get(hass).async_get(f"switch.{prefix}_8k_e_shift") is None
