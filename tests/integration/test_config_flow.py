"""Config flow tests."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from unittest.mock import patch

import pytest
from conftest import MAC, PASSWORD
from fake_projector import FakeProjector
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect.const import DOMAIN


@pytest.fixture(autouse=True)
def no_setup() -> Generator[None]:
    """Test the flow alone, without setting up the entry it creates."""
    with patch("custom_components.jvc_connect.async_setup_entry", return_value=True):
        yield


def user_input(fake: FakeProjector, password: str | None = PASSWORD) -> dict[str, object]:
    data: dict[str, object] = {CONF_HOST: "127.0.0.1", CONF_PORT: fake.port}  # type: ignore[attr-defined]
    if password is not None:
        data[CONF_PASSWORD] = password
    return data


async def start(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return str(result["flow_id"])


async def test_user_flow_creates_an_entry(hass: HomeAssistant, fake: FakeProjector) -> None:
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "JVC DLA-NZ500"
    assert result["result"].unique_id == MAC
    assert result["data"][CONF_PASSWORD] == PASSWORD


async def test_wrong_password_then_right(hass: HomeAssistant, fake: FakeProjector) -> None:
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake, "wrong-pass"))
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake))
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_busy_projector(hass: HomeAssistant, fake: FakeProjector) -> None:
    fake.busy = True
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake))
    assert result["errors"] == {"base": "busy"}


async def test_unreachable_projector(hass: HomeAssistant) -> None:
    server = await asyncio.start_server(lambda reader, writer: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    server.close()
    await server.wait_closed()
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_HOST: "127.0.0.1", CONF_PORT: port, CONF_PASSWORD: PASSWORD}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_unexpected_error(hass: HomeAssistant, fake: FakeProjector) -> None:
    flow_id = await start(hass)
    with patch("custom_components.jvc_connect.config_flow._probe", side_effect=RuntimeError):
        result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake))
    assert result["errors"] == {"base": "unknown"}


async def test_already_configured_updates_the_address(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={CONF_HOST: "192.0.2.1", CONF_PORT: 1, CONF_PASSWORD: PASSWORD}
    )
    existing.add_to_hass(hass)
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, user_input(fake))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert existing.data[CONF_HOST] == "127.0.0.1"


async def test_reconfigure(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={CONF_HOST: "192.0.2.1", CONF_PORT: 1, CONF_PASSWORD: PASSWORD}
    )
    existing.add_to_hass(hass)
    result = await existing.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input(fake))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert existing.data[CONF_PORT] == fake.port  # type: ignore[attr-defined]


async def test_reconfigure_to_another_projector_is_refused(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id="11:22:33:44:55:66", data={CONF_HOST: "192.0.2.1", CONF_PORT: 1}
    )
    existing.add_to_hass(hass)
    result = await existing.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input(fake))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"


async def test_reconfigure_error_shows_the_form(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={CONF_HOST: "192.0.2.1", CONF_PORT: 1})
    existing.add_to_hass(hass)
    result = await existing.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input(fake, "wrong-pass"))
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_reauth(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MAC,
        data={CONF_HOST: "127.0.0.1", CONF_PORT: fake.port, CONF_PASSWORD: "old-password"},  # type: ignore[attr-defined]
    )
    existing.add_to_hass(hass)
    result = await existing.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PASSWORD: "still-wrong"})
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PASSWORD: PASSWORD})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert existing.data[CONF_PASSWORD] == PASSWORD


async def test_reauth_against_another_projector_is_refused(hass: HomeAssistant, fake: FakeProjector) -> None:
    # The address now belongs to a different projector: its password mustn't be stored for this one.
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id="11:22:33:44:55:66",
        data={CONF_HOST: "127.0.0.1", CONF_PORT: fake.port, CONF_PASSWORD: "old-password"},  # type: ignore[attr-defined]
    )
    existing.add_to_hass(hass)
    result = await existing.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_PASSWORD: PASSWORD})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert existing.data[CONF_PASSWORD] == "old-password"


async def test_reconfigure_keeps_the_stored_password(hass: HomeAssistant, fake: FakeProjector) -> None:
    # Changing only the address used to fail with invalid_auth: the blank password was checked.
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={CONF_HOST: "192.0.2.1", CONF_PORT: 1, CONF_PASSWORD: PASSWORD}
    )
    existing.add_to_hass(hass)
    result = await existing.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input(fake, None))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert existing.data[CONF_HOST] == "127.0.0.1"
    assert existing.data[CONF_PASSWORD] == PASSWORD


def dhcp(mac: str = MAC) -> DhcpServiceInfo:
    return DhcpServiceInfo(ip="127.0.0.1", hostname="", macaddress=mac.replace(":", ""))


async def discover(hass: HomeAssistant, fake: FakeProjector | None, mac: str = MAC) -> ConfigFlowResult:
    """Start a DHCP flow; the probe goes to the fake's port instead of 20554."""
    port = fake.port if fake is not None else await free_port()  # type: ignore[attr-defined]
    with patch("custom_components.jvc_connect.config_flow.DEFAULT_PORT", port):
        return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=dhcp(mac))


async def free_port() -> int:
    server = await asyncio.start_server(lambda reader, writer: None, "127.0.0.1", 0)
    port = int(server.sockets[0].getsockname()[1])
    server.close()
    await server.wait_closed()
    return port


async def test_discovery_of_a_projector_with_a_password(hass: HomeAssistant, fake: FakeProjector) -> None:
    result = await discover(hass, fake)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "discovery_confirm"
    assert result["description_placeholders"] == {"name": "JVC projector", "host": "127.0.0.1"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PORT: fake.port, CONF_PASSWORD: "wrong-pass"},  # type: ignore[attr-defined]
    )
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PORT: fake.port, CONF_PASSWORD: PASSWORD},  # type: ignore[attr-defined]
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "JVC DLA-NZ500"
    assert result["result"].unique_id == MAC
    assert result["data"] == {CONF_HOST: "127.0.0.1", CONF_PORT: fake.port, CONF_PASSWORD: PASSWORD}  # type: ignore[attr-defined]


async def test_discovery_without_a_password_names_the_model(hass: HomeAssistant, fake: FakeProjector) -> None:
    fake.password = None
    result = await discover(hass, fake)
    assert result["description_placeholders"] == {"name": "JVC DLA-NZ500", "host": "127.0.0.1"}
    flows = hass.config_entries.flow.async_progress()
    assert flows[0]["context"]["title_placeholders"] == {"name": "JVC DLA-NZ500"}


async def test_discovery_of_a_busy_projector(hass: HomeAssistant, fake: FakeProjector) -> None:
    fake.busy = True
    result = await discover(hass, fake)
    assert result["step_id"] == "discovery_confirm"


async def test_discovery_of_something_else_aborts(hass: HomeAssistant) -> None:
    result = await discover(hass, None)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_jvc_projector"


async def test_discovery_of_a_known_projector_updates_its_address(hass: HomeAssistant, fake: FakeProjector) -> None:
    existing = MockConfigEntry(
        domain=DOMAIN, unique_id=MAC, data={CONF_HOST: "192.0.2.1", CONF_PORT: 20554, CONF_PASSWORD: PASSWORD}
    )
    existing.add_to_hass(hass)
    result = await discover(hass, fake)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert existing.data[CONF_HOST] == "127.0.0.1"
    assert existing.data[CONF_PORT] == 20554


async def test_discovery_answered_by_another_projector_aborts(hass: HomeAssistant, fake: FakeProjector) -> None:
    result = await discover(hass, fake, mac="e0:da:dc:00:00:01")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_PORT: fake.port, CONF_PASSWORD: PASSWORD},  # type: ignore[attr-defined]
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
