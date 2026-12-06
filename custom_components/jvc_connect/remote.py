"""Remote for JVC Connect: power and remote keys."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Iterable
from functools import partial
from typing import Any

from homeassistant.components.remote import RemoteEntity
from homeassistant.components.remote.const import (
    ATTR_DELAY_SECS,
    ATTR_HOLD_SECS,
    ATTR_NUM_REPEATS,
    DEFAULT_DELAY_SECS,
)
from homeassistant.core import HomeAssistant, ServiceResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, ON_STATES
from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcEntity
from .helpers import run_command
from .pyjvclink import GAMMA_CHANNELS, JvcUnsupportedError, key_code

# Calls run side by side so a lens stop isn't queued behind the move it ends; the client still sends
# one request at a time.
PARALLEL_UPDATES = 0
# A lens move stops by itself after this long, in case the stop never comes.
LENS_MOVE_MAX = 10.0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([JvcRemote(entry.runtime_data)])


class JvcRemote(JvcEntity, RemoteEntity):
    """Turns the projector on and off and sends remote keys."""

    _attr_name = None

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "remote")
        self._lens_stop = asyncio.Event()

    @property
    def is_on(self) -> bool:
        return self.power in ON_STATES

    async def async_turn_on(self, **kwargs: Any) -> None:
        await run_command(self.data.client.power_on)
        await self.coordinator.async_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await run_command(self.data.client.power_off)
        await self.coordinator.async_refresh()

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        if kwargs.get(ATTR_HOLD_SECS):
            # The protocol sends one key press per command; there is no press-and-hold.
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="hold_not_supported")
        keys = list(command)
        for key in keys:
            try:
                key_code(key)
            except JvcUnsupportedError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unknown_key",
                    translation_placeholders={"key": key},
                ) from err
        repeats = int(kwargs.get(ATTR_NUM_REPEATS, 1))
        delay = float(kwargs.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS))
        for repeat in range(repeats):
            for index, key in enumerate(keys):
                if repeat or index:
                    await asyncio.sleep(delay)
                await run_command(partial(self.data.client.remote, key))

    async def async_lens_move(self, motor: str, duration: float = LENS_MOVE_MAX) -> None:
        """Run a lens motor until lens_stop, the duration or the motor's limit, whichever comes first."""
        self._lens_stop.clear()
        await run_command(partial(self.data.client.lens_start, motor))
        try:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._lens_stop.wait(), min(duration, LENS_MOVE_MAX))
        finally:
            # Even if this call is cancelled, the motor must be told to stop.
            await asyncio.shield(run_command(partial(self.data.client.lens_stop, motor)))

    async def async_lens_stop(self) -> None:
        self._lens_stop.set()

    async def async_save_installation_memory(self, memory: int) -> None:
        """Save the current lens, masking and installation settings to a memory, replacing what it held."""
        await run_command(partial(self.data.client.set, "installation_mode_save", f"memory_{memory}"))

    async def async_get_gamma_curve(self) -> ServiceResponse:
        """Read the curves of the selected Custom gamma table."""
        curves: dict[str, Any] = {"gamma_table": await run_command(partial(self.data.client.get, "gamma_table"))}
        for channel in GAMMA_CHANNELS:
            curves[channel] = await run_command(partial(self.data.client.get_gamma, channel))
        return curves
