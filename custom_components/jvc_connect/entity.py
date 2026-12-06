"""Base entities for JVC Connect."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import JvcCoordinator, JvcRuntimeData
from .pyjvclink import Command, lookup


class JvcEntity(CoordinatorEntity[JvcCoordinator]):
    """An entity on the projector's device."""

    _attr_has_entity_name = True

    def __init__(self, data: JvcRuntimeData, key: str) -> None:
        super().__init__(data.coordinator)
        self.data = data
        self._attr_unique_id = f"{data.mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, data.mac)},
            connections={(CONNECTION_NETWORK_MAC, data.mac)},
            manufacturer=MANUFACTURER,
            model=data.model.name,
            model_id=data.model.code,
            name=f"{MANUFACTURER} {data.model.name}",
            sw_version=data.coordinator.software_version,
        )

    @property
    def power(self) -> str:
        return self.coordinator.data.power


class JvcCommandEntity(JvcEntity):
    """An entity that shows one or more projector commands. Available while the projector answers them."""

    def __init__(
        self,
        data: JvcRuntimeData,
        key: str,
        read_keys: tuple[str, ...] | None = None,
        *,
        rare: bool = False,
    ) -> None:
        super().__init__(data, key)
        self.key = key
        self.rare = rare
        self.read_keys = read_keys or (key,)
        self.commands: tuple[Command, ...] = tuple(lookup(read_key) for read_key in self.read_keys)
        self._attr_translation_key = key

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.coordinator.want(self.read_keys, rare=self.rare))

    @property
    def available(self) -> bool:
        return super().available and all(self.coordinator.applies(command) for command in self.commands)

    def reported(self, key: str | None = None) -> object:
        return self.coordinator.data.values.get(key or self.key)
