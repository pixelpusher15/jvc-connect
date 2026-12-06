"""Diagnostics for JVC Connect."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import JvcConfigEntry

TO_REDACT = {CONF_HOST, CONF_PASSWORD, "unique_id", "mac"}


def redact_packet(packet_hex: str) -> str:
    """Zero the value of LAN setup replies, which carry the MAC and addresses."""
    raw = bytes.fromhex(packet_hex)
    if len(raw) > 6 and raw[3:5] == b"LS":
        raw = raw[:5] + b"0" * (len(raw) - 6) + raw[-1:]
    return raw.hex()


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: JvcConfigEntry) -> dict[str, Any]:
    data = entry.runtime_data
    connection = data.client.connection
    return {
        "entry": async_redact_data({"data": dict(entry.data), "unique_id": entry.unique_id}, TO_REDACT),
        "model": {"code": data.model.code, "name": data.model.name, "family": str(data.model.family)},
        "software_version": data.coordinator.software_version,
        "auth_mode": str(connection.auth_mode) if connection.auth_mode else None,
        "state": asdict(data.coordinator.data) if data.coordinator.data else None,
        "picture_mode_names": data.coordinator.picture_mode_names,
        "installation_names": data.coordinator.installation_names,
        "last_update_success": data.coordinator.last_update_success,
        "recent_packets": [[direction, redact_packet(packet)] for direction, packet in connection.history],
    }
