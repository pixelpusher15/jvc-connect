"""Text entities for JVC Connect: names of user picture modes and installation memories."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import INSTALLATION_NAMES, PICTURE_MODE_NAMES, JvcConfigEntry, JvcRuntimeData, picture_mode_for_name
from .entity import JvcEntity

PARALLEL_UPDATES = 1

# Up to 10 letters, digits, symbols and spaces, not starting or ending with a space [MAN User Name Edit].
NAME_PATTERN = r"^[!-~]([ -~]{0,8}[!-~])?$"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    async_add_entities(
        JvcNameText(data, key) for key in (*PICTURE_MODE_NAMES, *INSTALLATION_NAMES) if data.client.supports(key)
    )


class JvcNameText(JvcEntity, TextEntity):
    """The name the projector shows for a user picture mode or an installation memory."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min = 1
    _attr_native_max = 10
    _attr_pattern = NAME_PATTERN

    def __init__(self, data: JvcRuntimeData, key: str) -> None:
        super().__init__(data, key)
        self.key = key
        self.picture_mode: str | None = None
        self.index = 0
        if key in PICTURE_MODE_NAMES:
            self.picture_mode = picture_mode_for_name(data.client, key)
            self._attr_translation_key = f"{self.picture_mode}_name"
        else:
            self.index = INSTALLATION_NAMES[key]
            self._attr_translation_key = "installation_memory_name"
            self._attr_translation_placeholders = {"number": str(self.index)}

    @property
    def available(self) -> bool:
        return super().available and self.power == "on" and self.native_value is not None

    @property
    def native_value(self) -> str | None:
        if self.picture_mode is not None:
            return self.coordinator.picture_mode_names.get(self.picture_mode)
        return self.coordinator.installation_names.get(self.index)

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_set_name(self.key, value)
