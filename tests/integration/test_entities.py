"""Setup, entity and diagnostics tests."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest
from conftest import MAC, PASSWORD
from fake_projector import FakeProjector
from homeassistant.components.remote import ATTR_HOLD_SECS, ATTR_NUM_REPEATS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry

from custom_components.jvc_connect.const import DOMAIN
from custom_components.jvc_connect.helpers import run_command
from custom_components.jvc_connect.pyjvclink import JvcNoAckError, JvcUnsupportedError

STATUS = "sensor.jvc_dla_nz500_status"
LIGHT = "sensor.jvc_dla_nz500_light_source_time"
POWER = "binary_sensor.jvc_dla_nz500_power"
SIGNAL = "binary_sensor.jvc_dla_nz500_signal"
INPUT = "select.jvc_dla_nz500_input"
REMOTE = "remote.jvc_dla_nz500"
COMPONENT = Path(__file__).resolve().parents[2] / "custom_components" / "jvc_connect"


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


async def test_states_when_on(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert hass.states.get(STATUS).state == "on"
    assert hass.states.get(POWER).state == STATE_ON
    assert hass.states.get(SIGNAL).state == STATE_ON
    assert hass.states.get(INPUT).state == "hdmi2"
    assert hass.states.get(LIGHT).state == "487"
    assert hass.states.get(REMOTE).state == STATE_ON
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, MAC), loaded.entry_id)
    assert device is not None
    assert (device.manufacturer, device.model, device.model_id, device.sw_version) == (
        "JVC",
        "DLA-NZ500",
        "D8A2",
        "1.02",
    )


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_states_in_standby(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert hass.states.get(STATUS).state == "standby"
    assert hass.states.get(POWER).state == STATE_OFF
    assert hass.states.get(SIGNAL).state == STATE_UNKNOWN
    assert hass.states.get(INPUT).state == STATE_UNKNOWN
    assert hass.states.get(LIGHT).state == STATE_UNKNOWN
    assert hass.states.get(REMOTE).state == STATE_OFF


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "3")])
async def test_warming_counts_as_on(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert hass.states.get(STATUS).state == "warming"
    assert hass.states.get(POWER).state == STATE_ON
    assert loaded.runtime_data.coordinator.update_interval == timedelta(seconds=5)


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_standby_polls_slower(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert loaded.runtime_data.coordinator.update_interval == timedelta(seconds=10)


async def test_light_time_survives_standby(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.state["PW"] = "0"
    await poll(hass, loaded)
    assert hass.states.get(STATUS).state == "standby"
    assert hass.states.get(LIGHT).state == "487"
    assert hass.states.get(INPUT).state == STATE_UNKNOWN


async def test_unreachable_projector_makes_entities_unavailable(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.busy = True
    await loaded.runtime_data.client.connection.close()  # the next poll has to reconnect
    await poll(hass, loaded)
    assert hass.states.get(STATUS).state == STATE_UNAVAILABLE
    fake.busy = False
    await poll(hass, loaded)
    assert hass.states.get(STATUS).state == "on"


async def test_select_input(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call("select", "select_option", {"entity_id": INPUT, "option": "hdmi1"}, blocking=True)
    assert fake.state["IP"] == "6"
    assert hass.states.get(INPUT).state == "hdmi1"


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_select_input_in_standby_is_refused(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    with pytest.raises(ServiceValidationError) as info:
        await hass.services.async_call(
            "select", "select_option", {"entity_id": INPUT, "option": "hdmi1"}, blocking=True
        )
    assert info.value.translation_key == "not_on"


async def test_turn_off_shows_cooling(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.cool_time = 10
    await hass.services.async_call("remote", "turn_off", {"entity_id": REMOTE}, blocking=True)
    assert hass.states.get(STATUS).state == "cooling"
    assert hass.states.get(POWER).state == STATE_OFF


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_turn_on_shows_warming(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.warm_time = 10
    await hass.services.async_call("remote", "turn_on", {"entity_id": REMOTE}, blocking=True)
    assert hass.states.get(STATUS).state == "warming"
    assert hass.states.get(REMOTE).state == STATE_ON


async def test_send_keys_with_repeats(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call(
        "remote",
        "send_command",
        {"entity_id": REMOTE, "command": ["menu", "mode-1"], ATTR_NUM_REPEATS: 2, "delay_secs": 0},
        blocking=True,
    )
    assert fake.keys == ["732E", "73D8", "732E", "73D8"]


async def test_hide_button_presses_the_hide_key(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    await hass.services.async_call("button", "press", {"entity_id": "button.jvc_dla_nz500_hide_picture"}, blocking=True)
    assert fake.keys == ["731D"]


async def test_hold_is_refused(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "remote", "send_command", {"entity_id": REMOTE, "command": "menu", ATTR_HOLD_SECS: 1}, blocking=True
        )
    assert fake.keys == []


async def test_unknown_key_is_refused_before_sending(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "remote", "send_command", {"entity_id": REMOTE, "command": ["menu", "launch"]}, blocking=True
        )
    assert fake.keys == []


async def test_setup_retries_when_unreachable(hass: HomeAssistant, entry: MockConfigEntry, fake: FakeProjector) -> None:
    fake.busy = True
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_wrong_password_starts_reauth(hass: HomeAssistant, entry: MockConfigEntry, fake: FakeProjector) -> None:
    fake.password = "changed-password"
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_unload_closes_the_connection(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    client = loaded.runtime_data.client
    assert await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done()
    assert loaded.state is ConfigEntryState.NOT_LOADED
    assert not client.connection.is_open
    for _ in range(50):
        if fake.disconnections == fake.connections:
            break
        await asyncio.sleep(0.01)
    assert fake.disconnections == fake.connections


async def test_diagnostics_are_redacted(hass: HomeAssistant, loaded: MockConfigEntry, hass_client) -> None:  # type: ignore[no-untyped-def]
    await loaded.runtime_data.client.mac_address()
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    text = json.dumps(result).lower()
    assert PASSWORD not in text
    assert "127.0.0.1" not in text
    assert MAC.replace(":", "") not in text
    assert MAC.replace(":", "").encode().hex() not in text
    assert result["model"]["code"] == "D8A2"
    assert result["state"]["power"] == "on"
    assert result["recent_packets"]


def test_translations_match_strings() -> None:
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    english = json.loads((COMPONENT / "translations" / "en.json").read_text(encoding="utf-8"))
    assert strings == english


async def test_write_the_projector_ignored(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.ignore_writes.add("IP")
    with pytest.raises(HomeAssistantError) as info:
        await hass.services.async_call(
            "select", "select_option", {"entity_id": INPUT, "option": "hdmi1"}, blocking=True
        )
    assert info.value.translation_key == "write_not_applied"


async def test_rejected_password_while_running_starts_reauth(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.password = "changed-password"
    await loaded.runtime_data.client.connection.close()
    await poll(hass, loaded)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_a_value_the_projector_skips_is_unknown(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    del fake.state["IP"]  # the projector ignores the input query, as it can after a signal change
    await poll(hass, loaded)
    assert hass.states.get(STATUS).state == "on"
    assert hass.states.get(INPUT).state == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("error", "expected", "key"),
    [
        (JvcUnsupportedError("no"), ServiceValidationError, "unsupported"),
        (JvcNoAckError("silent"), HomeAssistantError, "command_failed"),
    ],
)
async def test_library_errors_become_translated_errors(error: Exception, expected: type, key: str) -> None:
    async def fail() -> None:
        raise error

    with pytest.raises(expected) as info:
        await run_command(fail)
    assert info.value.translation_key == key


async def test_diagnostics_after_renaming_a_mode(hass: HomeAssistant, loaded: MockConfigEntry, hass_client) -> None:  # type: ignore[no-untyped-def]
    # The name's bytes follow the operation; diagnostics used to fail on how they were logged.
    await hass.services.async_call(
        "text", "set_value", {"entity_id": "text.jvc_dla_nz500_sdr2_name", "value": "Daytime"}, blocking=True
    )
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert result["recent_packets"]


async def test_removing_the_entry_removes_its_repair_issue(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    loaded = entry
    issue_id = f"eco_mode_{loaded.entry_id}"
    ir.async_create_issue(
        hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key="eco_mode_on"
    )
    assert await hass.config_entries.async_remove(loaded.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
