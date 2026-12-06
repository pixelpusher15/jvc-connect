"""Fixtures for the Home Assistant integration tests."""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator, Generator
from unittest.mock import patch

import pytest
import pytest_socket
from fake_projector import FakeProjector
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import Entity
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect import const
from custom_components.jvc_connect.const import DOMAIN
from custom_components.jvc_connect.pyjvclink import Timeouts, Timing

PASSWORD = "test-password"
MAC = "aa:bb:cc:11:22:33"

FAST_TIMING = Timing(
    connect_timeout=1.0,
    handshake_timeout=1.0,
    idle_close=None,  # no idle timer left behind between tests
    connect_gap=0.0,
    reference_gap=0.0,
    operation_gap=0.0,
    busy_retries=1,
    busy_backoff=0.01,
)
FAST_TIMEOUTS = Timeouts(
    ack=0.2,
    reply=0.2,
    power_ack=0.2,
    power_confirm=1.0,
    power_poll_interval=0.02,
    remote_gap=0.0,
    readback_delay=0.0,
    readback_retry=0.02,
    readback_window=0.2,
)


if sys.platform == "win32":
    # On Windows the event loop needs an AF_INET socket pair, which HA's socket guard blocks.
    # HA only supports Linux, where CI keeps the guard; this lets the tests run locally.
    pytest_socket.disable_socket = lambda *args, **kwargs: None


@pytest.fixture(autouse=True)
def fast_library(enable_custom_integrations: None, socket_enabled: None) -> Generator[None]:
    """Enable the integration, allow local sockets for the fake projector, and make the library fast."""
    with patch.object(const, "TIMING", FAST_TIMING), patch.object(const, "TIMEOUTS", FAST_TIMEOUTS):
        yield


@pytest.fixture
def fixture_name() -> str:
    return "sdr"


@pytest.fixture
def power() -> str:
    return "1"


@pytest.fixture
def model_code() -> str:
    """The model the fake reports. Other families replay the NZ500 recordings with their own codes."""
    return "D8A2"


@pytest.fixture
def extra_state() -> dict[str, str | None]:
    """Values for commands the NZ500 recordings don't have."""
    return {}


@pytest.fixture
async def fake(
    fixture_name: str, power: str, model_code: str, extra_state: dict[str, str | None]
) -> AsyncIterator[FakeProjector]:
    projector = FakeProjector(fixture=fixture_name, password=PASSWORD, power=power)
    projector.state["LSMA"] = MAC.replace(":", "").upper()
    projector.state["MD"] = f"ILAFPJ -- {model_code}"
    projector.state.update(extra_state)
    projector.port = await projector.start()  # type: ignore[attr-defined]
    yield projector
    await projector.stop()


@pytest.fixture
def entry(fake: FakeProjector) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="JVC DLA-NZ500",
        unique_id=MAC,
        data={CONF_HOST: "127.0.0.1", CONF_PORT: fake.port, CONF_PASSWORD: PASSWORD},  # type: ignore[attr-defined]
    )


@pytest.fixture
def enable() -> tuple[str, ...]:
    """Keys of entities that start disabled but a test needs, such as ("cms_hue_red",)."""
    return ()


@pytest.fixture
async def loaded(
    hass: HomeAssistant, entry: MockConfigEntry, enable: tuple[str, ...]
) -> AsyncIterator[MockConfigEntry]:
    entry.add_to_hass(hass)

    def enabled_default(entity: Entity) -> bool:
        unique_id = entity.unique_id or ""
        wanted = any(unique_id.endswith(f"_{key}") for key in enable)
        return wanted or bool(getattr(entity, "_attr_entity_registry_enabled_default", True))

    with patch.object(Entity, "entity_registry_enabled_default", property(enabled_default)):
        assert await hass.config_entries.async_setup(entry.entry_id)
    # Setup reads every setting in the background once the entities exist.
    await hass.async_block_till_done(wait_background_tasks=True)
    yield entry
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
