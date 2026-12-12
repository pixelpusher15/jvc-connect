"""Refresh settings: a dashboard asks for the settings it shows to be read now and every poll."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest
from fake_projector import FakeProjector
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect import coordinator as coordinator_module
from custom_components.jvc_connect.const import DOMAIN, INTERVAL_ACTIVE, INTERVAL_SHORTEST
from custom_components.jvc_connect.coordinator import RARE_PER_POLL, SHOWN_PER_POLL, SLOW_PER_POLL

PREFIX = "jvc_dla_nz500"


def entity(domain: str, key: str) -> str:
    return f"{domain}.{PREFIX}_{key}"


def state(hass: HomeAssistant, domain: str, key: str) -> str:
    current = hass.states.get(entity(domain, key))
    assert current is not None, entity(domain, key)
    return current.state


def references(fake: FakeProjector, code: str) -> int:
    return sum(1 for line in fake.received if line[0] == 0x3F and line[3:-1] == code.encode())


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


async def refresh(hass: HomeAssistant, *entity_ids: str, duration: float = 60) -> None:
    await hass.services.async_call(
        DOMAIN, "refresh", {"entity_id": list(entity_ids), "duration": duration}, blocking=True
    )
    await hass.async_block_till_done()


async def test_reads_the_settings_now(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.state["PMCM"] = "6"  # changed on the projector, as with its own remote
    before = references(fake, "PMCM")
    await refresh(hass, entity("select", "clear_motion_drive"))
    assert references(fake, "PMCM") == before + 1
    assert state(hass, "select", "clear_motion_drive") == "high"


async def test_reads_them_every_poll_while_shown(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    await refresh(hass, entity("number", "contrast"))
    # The usual turns read a setting once a lap at most, so two polls in a row show it's read every poll.
    for value in (3, -2):
        fake.state["PMCN"] = f"{value & 0xFFFF:04X}"
        await poll(hass, loaded)
        assert state(hass, "number", "contrast") == str(value)


async def test_a_shown_setting_is_read_once_a_poll(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    coordinator = loaded.runtime_data.coordinator
    await refresh(hass, entity("number", "contrast"))
    # Its usual turn comes up in this poll too: it's skipped, and the next setting still gets its turn.
    coordinator._queue.clear()
    coordinator._queue.extend(["contrast", "brightness"])
    contrast, brightness = references(fake, "PMCN"), references(fake, "PMBR")
    await poll(hass, loaded)
    assert references(fake, "PMCN") == contrast + 1
    assert references(fake, "PMBR") == brightness + 1


async def test_duration_zero_reads_once(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    coordinator = loaded.runtime_data.coordinator
    fake.state["PMCM"] = "6"
    await refresh(hass, entity("select", "clear_motion_drive"), duration=0)
    assert state(hass, "select", "clear_motion_drive") == "high"
    await poll(hass, loaded)
    assert coordinator._shown == {}
    assert coordinator.update_interval == INTERVAL_ACTIVE


async def test_more_than_a_poll_takes_turns(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    coordinator = loaded.runtime_data.coordinator
    registry = er.async_get(hass)
    settings = [
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, loaded.entry_id)
        if item.domain in ("number", "select") and not item.disabled
    ]
    await refresh(hass, *settings)
    shown = [key for key in coordinator._shown if coordinator.applies(coordinator_module.lookup(key))]
    assert len(shown) > SHOWN_PER_POLL
    before = len(fake.received)
    await poll(hass, loaded)
    # Power, input, signal, light hours, the four fast keys, a turn of shown settings, the usual batch and a rare key.
    assert len(fake.received) - before <= 8 + SHOWN_PER_POLL + SLOW_PER_POLL + RARE_PER_POLL
    fake.state["PMCM"] = "6"
    for _ in range(len(coordinator._shown) // SHOWN_PER_POLL + 2):
        await poll(hass, loaded)
    assert state(hass, "select", "clear_motion_drive") == "high"


async def test_the_wait_shrinks_by_the_time_spent(
    hass: HomeAssistant, loaded: MockConfigEntry, monkeypatch: pytest.MonkeyPatch
) -> None:
    coordinator = loaded.runtime_data.coordinator
    client = coordinator.client
    read = client.get

    async def slow_contrast(command: str) -> object:
        if command == "contrast":
            await asyncio.sleep(0.3)
        return await read(command)

    await refresh(hass, entity("number", "contrast"))
    with patch.object(client, "get", slow_contrast):
        await poll(hass, loaded)
        assert INTERVAL_SHORTEST <= coordinator.update_interval <= INTERVAL_ACTIVE - timedelta(seconds=0.3)
        # Never below the shortest wait, however long the shown settings take.
        monkeypatch.setattr(coordinator_module, "INTERVAL_ACTIVE", timedelta(seconds=0.5))
        await poll(hass, loaded)
        assert coordinator.update_interval == INTERVAL_SHORTEST


async def test_a_read_during_a_poll_is_kept(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    coordinator = loaded.runtime_data.coordinator
    client = coordinator.client
    read = client.get
    refreshed = False

    async def get_and_refresh(command: str) -> object:
        # The dashboard opens while the poll is under way, after it has copied the last values.
        nonlocal refreshed
        if command == "picture_mode" and not refreshed:
            refreshed = True
            fake.state["PMCN"] = "0005"
            await refresh(hass, entity("number", "contrast"), duration=0)
        return await read(command)

    coordinator._queue.clear()
    coordinator._queue.append("brightness")
    with patch.object(client, "get", get_and_refresh):
        await poll(hass, loaded)
    assert refreshed
    assert state(hass, "number", "contrast") == "5"


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_nothing_is_read_in_standby(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    before = references(fake, "PMCN")
    await refresh(hass, entity("number", "contrast"))
    assert references(fake, "PMCN") == before


async def test_needs_a_setting(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as raised:
        await refresh(hass, entity("button", "hide_picture"), "light.not_a_projector")
    assert raised.value.translation_key == "no_settings"
