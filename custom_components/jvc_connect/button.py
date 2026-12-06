"""Buttons for JVC Connect: hide the picture, load an installation memory, step the lens."""

from __future__ import annotations

from collections.abc import Mapping
from functools import partial
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcEntity
from .helpers import run_command
from .pyjvclink import LENS_MOTORS, lookup

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    entities: list[ButtonEntity] = [JvcHideButton(data)]
    if data.client.supports("installation_mode"):
        # Five memories on the NZ700/NZ500, ten on other families [CMD24; CMD25; CMD21; CMD18].
        memories = len(lookup("installation_mode").option_keys(data.model.code))
        entities += [JvcInstallationMemoryButton(data, index) for index in range(1, memories + 1)]
    if data.client.supports_lens_and_gamma:
        entities += [JvcLensStepButton(data, motor) for motor in LENS_MOTORS]
    if data.client.supports("theater_optimizer_processing"):
        entities.append(JvcTheaterOptimizerButton(data))
    async_add_entities(entities)


class JvcHideButton(JvcEntity, ButtonEntity):
    """Presses the remote's HIDE key: blanks the picture, and a second press brings it back.

    Every family's remote has the key [MAN; MAN-NZ900 PDF p.26; MAN-NZ9 PDF p.34; MAN-NX PDF p.22]. The projector has no
    reference command for it, so this is a button rather than a switch.
    """

    _attr_translation_key = "hide"

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "hide")

    @property
    def available(self) -> bool:
        return super().available and self.power == "on"

    async def async_press(self) -> None:
        await run_command(partial(self.data.client.remote, "hide"))


class JvcInstallationMemoryButton(JvcEntity, ButtonEntity):
    """Loads an installation memory: lens position, masking and the rest.

    The projector can't report which memory is loaded, so this is a button rather than a select.
    """

    _attr_translation_key = "installation_memory"

    def __init__(self, data: JvcRuntimeData, index: int) -> None:
        super().__init__(data, f"installation_memory_{index}")
        self.index = index
        self._attr_translation_placeholders = {"number": str(index)}

    @property
    def available(self) -> bool:
        return super().available and self.power == "on"

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        name = self.coordinator.installation_names.get(self.index)
        return {"memory_name": name} if name else None

    async def async_press(self) -> None:
        await self.coordinator.async_set("installation_mode", f"memory_{self.index}")


class JvcLensStepButton(JvcEntity, ButtonEntity):
    """Moves one lens motor by one step. The projector runs one motor at a time.

    For setting up: a stray press moves a focused lens, so these start disabled.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, data: JvcRuntimeData, motor: str) -> None:
        super().__init__(data, f"lens_{motor}")
        self.motor = motor
        self._attr_translation_key = f"lens_{motor}"

    @property
    def available(self) -> bool:
        return super().available and self.power == "on"

    async def async_press(self) -> None:
        await run_command(partial(self.data.client.lens_step, self.motor))


class JvcTheaterOptimizerButton(JvcEntity, ButtonEntity):
    """Starts Theater Optimizer's analysis of the screen size and gain [CMD25; CMD21; LIB for NX]."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "theater_optimizer_processing"

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "theater_optimizer_processing")

    @property
    def available(self) -> bool:
        return super().available and self.power == "on"

    async def async_press(self) -> None:
        command = lookup("theater_optimizer_processing")
        # The value that starts it is the second in the table ("Processing Start", or "Set" on NX).
        start = command.option_keys(self.data.model.code)[-1]
        await run_command(partial(self.data.client.trigger, command, start))
