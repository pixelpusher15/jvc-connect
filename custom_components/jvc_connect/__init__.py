"""JVC Connect: control JVC D-ILA projectors over LAN."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import JvcConfigEntry, JvcCoordinator, JvcRuntimeData
from .helpers import create_client
from .pyjvclink import JvcAuthError, JvcError
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.REMOTE,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: JvcConfigEntry) -> bool:
    """Connect to the projector and set up its entities."""
    client = create_client(entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data.get(CONF_PASSWORD))
    try:
        model = await client.connect()
        mac = entry.unique_id or await client.mac_address()
    except JvcAuthError as err:
        await client.close()
        raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
    except JvcError as err:
        await client.close()
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err

    coordinator = JvcCoordinator(hass, entry, client, mac)
    entry.runtime_data = JvcRuntimeData(client=client, coordinator=coordinator, model=model, mac=mac)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.close()
        raise
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # The entities have now said which settings they show; read them straight away, in the
    # background, since reading every setting takes several seconds.
    entry.async_create_background_task(hass, coordinator.async_refresh(), f"{DOMAIN} first full read")
    return True


async def async_remove_entry(hass: HomeAssistant, entry: JvcConfigEntry) -> None:
    """Remove the entry's repair issue along with it."""
    ir.async_delete_issue(hass, DOMAIN, f"eco_mode_{entry.entry_id}")


async def async_unload_entry(hass: HomeAssistant, entry: JvcConfigEntry) -> bool:
    """Unload the entities and close the connection."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.close()
    return unloaded
