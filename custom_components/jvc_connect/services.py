"""Actions for JVC Connect. Most run on the projector's remote entity; Refresh settings on its setting entities."""

from __future__ import annotations

import probatio
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform, service

from .const import DOMAIN
from .coordinator import JvcCoordinator
from .entity import JvcCommandEntity
from .pyjvclink import LENS_MOTORS
from .remote import LENS_MOVE_MAX

# How long Refresh settings keeps its settings read every poll, by default and at most, in seconds.
REFRESH_DURATION = 60
REFRESH_DURATION_MAX = 600


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions. They act on the remote entity of the projector they target."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        "lens_move",
        entity_domain=Platform.REMOTE,
        schema={
            probatio.Required("motor"): probatio.In(list(LENS_MOTORS)),
            probatio.Optional("duration", default=LENS_MOVE_MAX): probatio.All(
                probatio.Coerce(float), probatio.Range(min=0.1, max=LENS_MOVE_MAX)
            ),
        },
        func="async_lens_move",
    )
    service.async_register_platform_entity_service(
        hass, DOMAIN, "lens_stop", entity_domain=Platform.REMOTE, schema=None, func="async_lens_stop"
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        "save_installation_memory",
        entity_domain=Platform.REMOTE,
        schema={probatio.Required("memory"): probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=5))},
        func="async_save_installation_memory",
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        "get_gamma_curve",
        entity_domain=Platform.REMOTE,
        schema=None,
        func="async_get_gamma_curve",
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "refresh",
        _async_refresh,
        schema=cv.make_entity_service_schema(
            {
                probatio.Optional("duration", default=REFRESH_DURATION): probatio.All(
                    probatio.Coerce(float), probatio.Range(min=0, max=REFRESH_DURATION_MAX)
                ),
            }
        ),
    )


async def _async_refresh(call: ServiceCall) -> None:
    """Read the settings of the targeted entities now, then every poll for the duration."""
    targets = await service.async_extract_entity_ids(call)
    keys: dict[JvcCoordinator, set[str]] = {}
    for platform in entity_platform.async_get_platforms(call.hass, DOMAIN):
        for entity_id in targets & platform.entities.keys():
            entity = platform.entities[entity_id]
            if isinstance(entity, JvcCommandEntity):
                keys.setdefault(entity.coordinator, set()).update(entity.read_keys)
    if not keys:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_settings")
    for coordinator, read_keys in keys.items():
        await coordinator.async_show(read_keys, call.data["duration"])
