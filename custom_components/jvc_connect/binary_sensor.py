"""Binary sensors for JVC Connect."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ON_STATES
from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([JvcPowerSensor(entry.runtime_data), JvcSignalSensor(entry.runtime_data)])


class JvcPowerSensor(JvcEntity, BinarySensorEntity):
    """On while on or warming, as core's integration reports it."""

    _attr_translation_key = "power"
    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "power")

    @property
    def is_on(self) -> bool:
        return self.power in ON_STATES


class JvcSignalSensor(JvcEntity, BinarySensorEntity):
    """Whether an input signal is present. Unknown unless the projector is on."""

    _attr_translation_key = "signal"

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "signal")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.signal
