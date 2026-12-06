"""Actions for JVC Connect, run on the projector's remote entity."""

from __future__ import annotations

import probatio
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, SupportsResponse, callback
from homeassistant.helpers import service

from .const import DOMAIN
from .pyjvclink import LENS_MOTORS
from .remote import LENS_MOVE_MAX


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
