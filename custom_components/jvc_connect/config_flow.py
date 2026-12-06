"""Config flow for JVC Connect."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import DEFAULT_PORT, DOMAIN, MANUFACTURER
from .helpers import create_client
from .pyjvclink import JvcAuthError, JvcBusyError, JvcError, Model

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _connection_schema(defaults: Mapping[str, Any]) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_HOST, default=defaults.get(CONF_HOST, probatio.UNDEFINED)): TextSelector(),
            probatio.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): probatio.All(
                NumberSelector(NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)),
                probatio.Coerce(int),
            ),
            probatio.Optional(CONF_PASSWORD): PASSWORD_SELECTOR,
        }
    )


def _discovery_schema() -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_PORT, default=DEFAULT_PORT): probatio.All(
                NumberSelector(NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)),
                probatio.Coerce(int),
            ),
            probatio.Optional(CONF_PASSWORD): PASSWORD_SELECTOR,
        }
    )


async def _probe(host: str, port: int, password: str | None) -> tuple[Model, str]:
    """Connect, then return the model and the formatted MAC address."""
    client = create_client(host, port, password)
    try:
        model = await client.connect()
        mac = format_mac(await client.mac_address())
    finally:
        await client.close()
    return model, mac


async def _validate(data: Mapping[str, Any]) -> tuple[dict[str, str], Model | None, str | None]:
    """Return form errors, or the model and MAC when the projector answered."""
    try:
        model, mac = await _probe(data[CONF_HOST], data[CONF_PORT], data.get(CONF_PASSWORD))
    except JvcAuthError:
        return {"base": "invalid_auth"}, None, None
    except JvcBusyError:
        return {"base": "busy"}, None, None
    except JvcError:
        return {"base": "cannot_connect"}, None, None
    except Exception:
        _LOGGER.exception("Unexpected error while connecting to the projector")
        return {"base": "unknown"}, None, None
    return {}, model, mac


class JvcConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a projector from its address and network password."""

    VERSION = 1

    _discovered_host: str = ""
    _discovered_name: str = ""

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """A device with a JVC KENWOOD MAC address joined the network, or a known projector moved."""
        await self.async_set_unique_id(format_mac(discovery_info.macaddress))
        self._abort_if_unique_id_configured(updates={CONF_HOST: discovery_info.ip})
        # Only a JVC projector greets on its control port with PJ_OK, or PJ_NG while another controller
        # holds it [MAN TCP/IP Connection]. A password the probe can't give still shows it is one.
        try:
            model, _ = await _probe(discovery_info.ip, DEFAULT_PORT, None)
        except (JvcAuthError, JvcBusyError):
            name = f"{MANUFACTURER} projector"
        except JvcError:
            return self.async_abort(reason="not_jvc_projector")
        else:
            name = f"{MANUFACTURER} {model.name}"
        self._discovered_host = discovery_info.ip
        self._discovered_name = name
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: self._discovered_host, **user_input}
            errors, model, mac = await _validate(data)
            if not errors:
                assert model is not None
                if mac != self.unique_id:
                    return self.async_abort(reason="wrong_device")
                return self.async_create_entry(title=f"{MANUFACTURER} {model.name}", data=data)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=self.add_suggested_values_to_schema(_discovery_schema(), user_input or {}),
            description_placeholders={"name": self._discovered_name, "host": self._discovered_host},
            errors=errors,
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, model, mac = await _validate(user_input)
            if not errors:
                assert model is not None and mac is not None
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: user_input[CONF_HOST], CONF_PORT: user_input[CONF_PORT]}
                )
                return self.async_create_entry(title=f"{MANUFACTURER} {model.name}", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(_connection_schema({}), user_input or {}),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            # A blank password keeps the stored one.
            merged = {**entry.data, **user_input}
            errors, _, mac = await _validate(merged)
            if not errors:
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates=merged)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _connection_schema(entry.data), user_input or {CONF_HOST: entry.data[CONF_HOST]}
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input.get(CONF_PASSWORD)}
            errors, _, mac = await _validate(data)
            if not errors:
                # The address may now belong to another projector; its password isn't this one's.
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_PASSWORD: data[CONF_PASSWORD]})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({probatio.Optional(CONF_PASSWORD): PASSWORD_SELECTOR}),
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )
