"""Sensors for JVC Connect."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfFrequency, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import POWER_STATES
from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcCommandEntity, JvcEntity
from .select import readable_options

PARALLEL_UPDATES = 0

NITS = "cd/m²"

# Signal details: (command key, translation key, diagnostic)
SIGNAL_ENUMS = (
    ("source", "resolution", False),
    ("hdr", "hdr", False),
    ("content_type_detected", "detected_content_type", False),
    ("color_space", "color_space", True),
    ("colorimetry", "colorimetry", True),
    ("color_depth", "color_depth", True),
    ("link_rate", "link_rate", True),
    ("color_profile_detected", "detected_color_profile", True),
    ("dsc_mode", "dsc_mode", True),
)
# Link details few people look at: they start disabled.
DISABLED_SIGNALS = frozenset(("link_rate", "dsc_mode"))
# HDR metadata from the source, in nits. 0 means the source didn't send it.
LUMINANCE = (
    ("max_cll", "maxcll"),
    ("max_fall", "maxfall"),
    ("max_dml", "max_mastering_luminance"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    supports = data.client.supports
    entities: list[SensorEntity] = [JvcStatusSensor(data), JvcLightTimeSensor(data)]
    entities += [
        JvcEnumSensor(data, key, name, diagnostic=diagnostic) for key, name, diagnostic in SIGNAL_ENUMS if supports(key)
    ]
    if supports("horizontal_resolution") and supports("vertical_resolution"):
        entities.append(JvcActiveResolutionSensor(data))
    if supports("vertical_frequency"):
        entities.append(JvcRefreshRateSensor(data))
    if supports("horizontal_frequency"):
        entities.append(JvcLineFrequencySensor(data))
    entities += [JvcLuminanceSensor(data, key, name) for key, name in LUMINANCE if supports(key)]
    if supports("ld_current"):
        entities.append(JvcLdCurrentSensor(data))
    if supports("calibrator_info"):
        entities.append(JvcCalibratorSensor(data))
    async_add_entities(entities)


class JvcStatusSensor(JvcEntity, SensorEntity):
    """Power status, including warming and cooling."""

    _attr_translation_key = "status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = POWER_STATES

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "status")

    @property
    def native_value(self) -> str:
        return self.power


class JvcLightTimeSensor(JvcEntity, SensorEntity):
    """Hours on the laser or lamp. Read while on; keeps its last value in standby."""

    _attr_translation_key = "light_time"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "light_time")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.light_time


class JvcEnumSensor(JvcCommandEntity, SensorEntity):
    """A signal detail with a fixed set of values."""

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, data: JvcRuntimeData, key: str, translation_key: str, *, diagnostic: bool) -> None:
        super().__init__(data, key)
        self._attr_translation_key = translation_key
        self._attr_options = readable_options(self.commands[0], data.model.code)
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_entity_registry_enabled_default = key not in DISABLED_SIGNALS

    @property
    def available(self) -> bool:
        if self.key == "source":  # reports "no signal" too
            return self.coordinator.last_update_success and self.power == "on"
        return super().available

    @property
    def native_value(self) -> str | None:
        value = self.reported()
        return value if isinstance(value, str) and value in (self._attr_options or ()) else None


class JvcActiveResolutionSensor(JvcCommandEntity, SensorEntity):
    """The exact active resolution, such as 3840×2160."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "active_resolution", ("horizontal_resolution", "vertical_resolution"))

    @property
    def native_value(self) -> str | None:
        width, height = self.reported("horizontal_resolution"), self.reported("vertical_resolution")
        if isinstance(width, int) and isinstance(height, int) and width and height:
            return f"{width}×{height}"
        return None


class JvcRefreshRateSensor(JvcCommandEntity, SensorEntity):
    """The exact vertical refresh rate, such as 23.98 Hz. The resolution sensor already shows the rate."""

    _attr_device_class = SensorDeviceClass.FREQUENCY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfFrequency.HERTZ
    _attr_suggested_display_precision = 2

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "refresh_rate", ("vertical_frequency",))

    @property
    def native_value(self) -> float | None:
        value = self.reported("vertical_frequency")
        return float(value) if isinstance(value, int | float) else None


class JvcLineFrequencySensor(JvcCommandEntity, SensorEntity):
    """The horizontal scan frequency of the input, such as 54.0 kHz."""

    _attr_device_class = SensorDeviceClass.FREQUENCY
    _attr_native_unit_of_measurement = UnitOfFrequency.KILOHERTZ
    _attr_suggested_display_precision = 2
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "horizontal_frequency")

    @property
    def native_value(self) -> float | None:
        value = self.reported()
        return float(value) if isinstance(value, int | float) else None


class JvcLuminanceSensor(JvcCommandEntity, SensorEntity):
    """HDR metadata in nits."""

    _attr_native_unit_of_measurement = NITS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, data: JvcRuntimeData, key: str, translation_key: str) -> None:
        super().__init__(data, key)
        self._attr_translation_key = translation_key

    @property
    def native_value(self) -> int | None:
        value = self.reported()
        return value if isinstance(value, int) else None


# The Low and High light power presets set LD current to 109 and 219 [CMD24 Table 3-28].
LD_LOW = 109
LD_HIGH = 219


class JvcLdCurrentSensor(JvcCommandEntity, SensorEntity):
    """Laser drive current as a share of the range from the Low preset (0%) to the High preset (100%).

    The LD power number shows the same value, so this starts disabled.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "ld_current")

    @property
    def native_value(self) -> int | None:
        value = self.reported()
        if not isinstance(value, int):
            return None
        return round((value - LD_LOW) * 100 / (LD_HIGH - LD_LOW))

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        value = self.reported()
        return {"raw_value": value} if isinstance(value, int) else None


class JvcCalibratorSensor(JvcCommandEntity, SensorEntity):
    """The note a calibrator stored in the projector. Unknown when none is stored."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "calibrator_info", rare=True)

    @property
    def native_value(self) -> str | None:
        value = self.reported()
        return value.strip() or None if isinstance(value, str) else None
