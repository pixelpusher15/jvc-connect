"""Numbers for JVC Connect: picture adjustments, colour management, white balance and installation."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcCommandEntity

PARALLEL_UPDATES = 1

CHANNELS = ("red", "green", "blue")
ADJUSTMENTS = (
    "contrast",
    "brightness",
    "color",
    "tint",
    "lens_aperture",
    "enhance",
    "smoothing",
    # Other families [CMD25; CMD21; CMD18]
    "noise_reduction",
    "block_noise_reduction",
    "mosquito_noise_reduction",
    "mapping_level",
)
# Colour management hue, saturation and brightness, per colour. They take effect only while colour management
# is on and are set while calibrating, so they start disabled, like white balance.
CMS = tuple(
    f"cms_{kind}_{name}"
    for kind in ("hue", "saturation", "brightness", "axis")
    for name in ("red", "yellow", "green", "cyan", "blue", "magenta")
)
# Gamma fine-tuning, SDR only. The white channel is on by default, the colour channels start disabled.
GAMMA = tuple(f"{kind}_white" for kind in ("picture_tone", "bright_level", "dark_level"))
GAMMA_CHANNELS = tuple(
    f"{kind}_{channel}" for kind in ("picture_tone", "bright_level", "dark_level") for channel in CHANNELS
)
# White balance only takes effect for some colour temperatures, so these start disabled.
WHITE_BALANCE = tuple(f"{kind}_{channel}" for kind in ("gain", "offset") for channel in CHANNELS)
# Masking edges: installation values, read a few at a time.
MASK = tuple(f"mask_{edge}" for edge in ("top", "bottom", "left", "right"))
# Keystone and whole-screen pixel adjust: set once at installation, read a few at a time, and start disabled.
INSTALLATION = (
    "keystone_vertical",
    "pixel_adjust_h_red",
    "pixel_adjust_v_red",
    "pixel_adjust_h_blue",
    "pixel_adjust_v_blue",
)
RARE = frozenset((*MASK, *INSTALLATION))
ENABLED = frozenset((*ADJUSTMENTS, *GAMMA, *MASK))
# The Low and High light power presets set LD current to 109 and 219 [CMD24 Table 3-28].
LD_LOW = 109
LD_HIGH = 219


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    entities: list[NumberEntity] = [
        JvcNumber(data, key, enabled=key in ENABLED, rare=key in RARE)
        for key in (*ADJUSTMENTS, *CMS, *GAMMA, *GAMMA_CHANNELS, *WHITE_BALANCE, *MASK, *INSTALLATION)
        if data.client.supports(key)
    ]
    if data.client.supports("ld_current"):
        entities.append(JvcLdPowerNumber(data))
    async_add_entities(entities)


class JvcNumber(JvcCommandEntity, NumberEntity):
    """A numeric picture setting. Writes are read back."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.SLIDER
    _attr_native_step = 1

    def __init__(self, data: JvcRuntimeData, key: str, *, enabled: bool, rare: bool = False) -> None:
        super().__init__(data, key, rare=rare)
        low, high = self.commands[0].range_for(data.model.code) or (-50, 50)
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_entity_registry_enabled_default = enabled

    @property
    def native_value(self) -> float | None:
        value = self.reported()
        return value if isinstance(value, int | float) and not isinstance(value, bool) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set(self.key, round(value))


class JvcLdPowerNumber(JvcCommandEntity, NumberEntity):
    """Laser drive current, from the Low preset (0%) to the High preset (100%).

    Setting it overrides the Low/Mid/High light power preset. The menu's LD Power also runs 0 to 100 [MAN];
    that the two scales match is inferred from the presets, not confirmed. Laser power is changed for the
    room's light, like light power, so it stays on dashboards.
    """

    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "ld_power", ("ld_current",))

    @property
    def native_value(self) -> float | None:
        value = self.reported("ld_current")
        if not isinstance(value, int) or isinstance(value, bool):
            return None
        return round((value - LD_LOW) * 100 / (LD_HIGH - LD_LOW))

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set("ld_current", round(LD_LOW + value * (LD_HIGH - LD_LOW) / 100))
