"""Shared helpers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from . import const
from .const import DOMAIN
from .pyjvclink import (
    JvcError,
    JvcPowerStateError,
    JvcProjector,
    JvcUnsupportedError,
    JvcWriteError,
)


def create_client(host: str, port: int, password: str | None) -> JvcProjector:
    """Create a client with the integration's timing settings."""
    return JvcProjector(host, port, password or None, timing=const.TIMING, timeouts=const.TIMEOUTS)


async def run_command[T](action: Callable[[], Awaitable[T]]) -> T:
    """Run a projector command, turning library errors into translated HA errors."""
    try:
        return await action()
    except JvcPowerStateError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_on",
            translation_placeholders={"power": str(err.power)},
        ) from err
    except JvcUnsupportedError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unsupported",
            translation_placeholders={"error": str(err)},
        ) from err
    except JvcWriteError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="write_not_applied",
            translation_placeholders=_values(err.requested, err.actual),
        ) from err
    except JvcError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"error": str(err)},
        ) from err


def _values(requested: Any, actual: Any) -> dict[str, str]:
    return {"requested": str(requested), "actual": str(actual)}
