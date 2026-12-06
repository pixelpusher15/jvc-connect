"""Polling coordinator for JVC Connect."""

from __future__ import annotations

import logging
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from functools import partial

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, INTERVAL_ACTIVE, INTERVAL_STANDBY
from .helpers import run_command
from .pyjvclink import (
    Command,
    Content,
    JvcAuthError,
    JvcBusyError,
    JvcError,
    JvcProjector,
    JvcProtocolError,
    JvcTimeoutError,
    JvcUnsupportedError,
    Model,
    lookup,
)

_LOGGER = logging.getLogger(__name__)

# Read every poll while on: they decide what else applies, and the dashboard shows them.
FAST_KEYS = ("content_type_detected", "picture_mode", "source", "hdr")
ALWAYS_READ = frozenset({"content_type_detected", "picture_mode", "hdr"})
# A change in any of these can change many other settings, so everything is read again.
TRIGGER_KEYS = ("content_type_detected", "picture_mode", "source", "hdr")
# Describe the incoming signal. Not read without a signal.
SIGNAL_KEYS = frozenset(
    {
        "content_type_detected",
        "source",
        "hdr",
        "color_space",
        "colorimetry",
        "color_depth",
        "link_rate",
        "horizontal_resolution",
        "vertical_resolution",
        "vertical_frequency",
        "horizontal_frequency",
        "color_profile_detected",
        "dsc_mode",
        "max_cll",
        "max_fall",
        "max_dml",
    }
)
# Everything else is read a few per poll, so a key press never waits long behind a poll.
SLOW_PER_POLL = 5
# Installation and setup values rarely change except from Home Assistant, which reads them back.
RARE_PER_POLL = 1

# Names the projector stores for user picture modes and installation memories [CAP]. Name N belongs
# to the picture mode with code 0B + N: SDR1..HDR2 on the NZ500, User1..User6 elsewhere [CMD24; CMD25;
# CMD21; CMD18]. Models have four or six user modes and five or ten memories.
PICTURE_MODE_NAMES = {f"picture_mode_name_{index}": f"{0x0B + index:02X}" for index in range(1, 7)}
INSTALLATION_NAMES = {f"installation_mode_name_{index}": index for index in range(1, 11)}


def picture_mode_for_name(client: JvcProjector, key: str) -> str | None:
    """The picture mode whose name a picture_mode_name_N command holds, such as "sdr1" or "user1"."""
    if client.model is None:
        return None
    code = PICTURE_MODE_NAMES[key]
    return next((o.key for o in lookup("picture_mode").options_for(client.model.code) if o.code == code), None)


# Changing one of these changes other settings with it.
WIDE_WRITES = frozenset({"picture_mode", "content_type", "input", "color_temperature", "gamma_table"})
# Loading an installation memory changes the lens, mask, anamorphic, screen, style, keystone, pixel adjust and
# aspect together [MAN; CMD24 Table 3-49], most of which are otherwise read one per poll.
READ_ALL_WRITES = frozenset({"installation_mode"})
# Settings that only apply while another setting has certain values. Colour temperature
# correction picks the preset a custom colour temperature starts from; the NZ500 ACKed it
# without answering while colour temperature was 6500K or High Bright [CAP].
DEPENDS_ON: dict[str, tuple[str, frozenset[str]]] = {
    "color_temperature_correction": ("color_temperature", frozenset({"custom1", "custom2"})),
    # The base of a Custom gamma table [MAN Correction Value]: answered at Custom 1, silent at HDR(Auto) [CAP].
    "gamma_correction": ("gamma_table", frozenset({"custom1", "custom2", "custom3"})),
}
HDR_CONTENT = frozenset({"hdr10", "hdr10_plus", "hlg"})


@dataclass(frozen=True, slots=True)
class JvcState:
    """What the coordinator knows about the projector."""

    power: str
    input: str | None = None
    signal: bool | None = None
    light_time: int | None = None
    values: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class JvcRuntimeData:
    """Stored on the config entry while it is loaded."""

    client: JvcProjector
    coordinator: JvcCoordinator
    model: Model
    mac: str


type JvcConfigEntry = ConfigEntry[JvcRuntimeData]


class JvcCoordinator(DataUpdateCoordinator[JvcState]):
    """Reads power state, and while on, input, signal and the settings that enabled entities show."""

    config_entry: JvcConfigEntry

    def __init__(self, hass: HomeAssistant, entry: JvcConfigEntry, client: JvcProjector, mac: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=INTERVAL_STANDBY,
            always_update=False,
        )
        self.client = client
        self.mac = mac
        self.software_version: str | None = None
        self.picture_mode_names: dict[str, str] = {}
        self.installation_names: dict[int, str] = {}
        self._names_read = False
        # ECO mode turns off network control in standby, so it is read for the repair issue even
        # while its switch is disabled; otherwise the issue could never clear.
        self._wanted: Counter[str] = Counter({"eco_mode": 1})
        self._queue: deque[str] = deque()
        self._rare: set[str] = {"eco_mode"}
        self._rare_queue: deque[str] = deque()
        self._read_all = True
        self._read_slow = False
        # Values written since the current poll began. The poll copied the values before them, and may
        # have read a setting just before its write, so these win when the poll ends.
        self._written: dict[str, object] = {}

    @callback
    def want(self, keys: Iterable[str], *, rare: bool = False) -> Callable[[], None]:
        """Poll these keys until the returned callback is called. Rare keys are polled one at a time."""
        keys = tuple(keys)
        self._wanted.update(keys)
        if rare:
            self._rare.update(keys)
        self._read_all = True

        @callback
        def release() -> None:
            self._wanted.subtract(keys)
            self._wanted = +self._wanted  # drop keys nobody wants

        return release

    def applies(self, command: Command, values: Mapping[str, object] | None = None) -> bool:
        """Whether the projector answers this command in its current state."""
        state = self.data
        if state is None or state.power != "on":
            return False
        return _answers(command, signal=bool(state.signal), values=values if values is not None else state.values)

    async def async_set(self, key: str, value: object) -> None:
        """Write a setting, then show the value the projector reports."""
        actual = await run_command(partial(self.client.set, key, value))
        self._written[key] = actual
        self.async_set_updated_data(self._with_writes(self.data, {key: actual}))
        if key in WIDE_WRITES or key in READ_ALL_WRITES:
            # Other settings follow this one: read them on a poll started now, without making the
            # caller wait for it.
            if key in READ_ALL_WRITES:
                self._read_all = True
            else:
                self._read_slow = True
            self.config_entry.async_create_background_task(
                self.hass, self.async_request_refresh(), f"{DOMAIN} refresh after {key}"
            )

    async def async_set_name(self, key: str, name: str) -> None:
        """Rename a user picture mode or an installation memory, and show the name the projector kept."""
        actual = str(await run_command(partial(self.client.set, key, name)))
        if key in PICTURE_MODE_NAMES:
            mode = picture_mode_for_name(self.client, key)
            if mode is not None:
                self.picture_mode_names[mode] = actual
        else:
            self.installation_names[INSTALLATION_NAMES[key]] = actual
        self.async_update_listeners()

    @staticmethod
    def _with_writes(state: JvcState, written: Mapping[str, object]) -> JvcState:
        """The state with these written values in it."""
        if not written:
            return state
        values = {key: value for key, value in written.items() if key != "input"}
        return replace(
            state,
            input=str(written["input"]) if "input" in written else state.input,
            values={**state.values, **values},
        )

    async def _async_update_data(self) -> JvcState:
        self._written = {}
        state = await self._poll()
        if state.power != "on":
            return state
        written, self._written = self._written, {}
        return self._with_writes(state, written)

    async def _poll(self) -> JvcState:
        try:
            power = await self.client.get_power()
        except JvcAuthError as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        except JvcBusyError as err:
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="busy") from err
        except JvcError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err

        self.update_interval = INTERVAL_STANDBY if power == "standby" else INTERVAL_ACTIVE
        # Light hours keep their last value when the projector stops answering for them.
        previous = self.data or JvcState(power=power)
        state = JvcState(power=power, light_time=previous.light_time)
        if power != "on":
            self._read_all = True
            self._names_read = False
            return state

        source = await self._optional("input")
        signal = await self._optional("signal")
        state = replace(
            state,
            input=source if isinstance(source, str) else None,
            signal=None if signal is None else signal == "signal",
        )
        light_time = await self._optional("light_time")
        if isinstance(light_time, int):
            state = replace(state, light_time=light_time)
        if self.software_version is None:
            await self._read_software_version()
        if not self._names_read:
            await self._read_names()
        values = await self._read_values(state, previous)
        return replace(state, values=values)

    async def _read_values(self, state: JvcState, previous: JvcState) -> dict[str, object]:
        """Read the wanted settings: the fast ones every poll, the rest a few at a time."""
        values: dict[str, object] = dict(previous.values) if previous.power == "on" else {}
        wanted = [key for key in self._wanted if self.client.supports(key)]
        if not state.signal:
            for key in SIGNAL_KEYS:
                values.pop(key, None)
            if "source" in self._wanted:
                values["source"] = "no_signal"  # SC says so; IFIS isn't asked without a signal

        # Content type, HDR status and picture mode decide which settings answer and which choices
        # apply, so they're read even when their entities are disabled.
        fast = [key for key in FAST_KEYS if key in ALWAYS_READ or key in wanted]
        for key in fast:
            values[key] = await self._read(key, state, values)
        changed = any(values.get(key) != previous.values.get(key) for key in TRIGGER_KEYS)

        slow = [key for key in wanted if key not in FAST_KEYS and key not in self._rare]
        rare = [key for key in wanted if key in self._rare]
        if self._read_all:
            batch = slow + rare
            self._read_all = False
            self._queue.clear()
            self._rare_queue.clear()
        elif changed or self._read_slow:
            batch = slow
            self._read_slow = False
            self._queue.clear()
        else:
            batch = _take(self._queue, slow, SLOW_PER_POLL) + _take(self._rare_queue, rare, RARE_PER_POLL)
        for key in batch:
            if key in self._wanted:
                values[key] = await self._read(key, state, values)
        self._update_eco_issue(values.get("eco_mode"))
        return values

    def _update_eco_issue(self, eco_mode: object) -> None:
        """ECO mode turns off network control in standby, so say so while it is on."""
        if eco_mode == "on":
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"eco_mode_{self.config_entry.entry_id}",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="eco_mode_on",
            )
        elif eco_mode == "off":
            ir.async_delete_issue(self.hass, DOMAIN, f"eco_mode_{self.config_entry.entry_id}")

    async def _read(self, key: str, state: JvcState, values: Mapping[str, object]) -> object:
        if key in SIGNAL_KEYS and not state.signal:
            return values.get(key)
        if not _answers(lookup(key), signal=bool(state.signal), values=values):
            return None  # the projector ACKs these but never answers in this state [CAP]
        return await self._optional(key)

    async def _optional(self, key: str) -> object:
        """Read a value that the projector may briefly ignore, as after a signal change."""
        try:
            return await self.client.get(key)
        except (JvcTimeoutError, JvcProtocolError, JvcUnsupportedError) as err:
            _LOGGER.debug("No usable answer for %s: %s", key, err)
            return None
        except JvcAuthError as err:
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
        except JvcError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err

    async def _read_names(self) -> None:
        """Read the projector's names for user picture modes and installation memories, once per power-on."""
        for key in PICTURE_MODE_NAMES:
            mode = picture_mode_for_name(self.client, key)
            if mode is None or not self.client.supports(key):
                continue
            name = await self._optional(key)
            if isinstance(name, str) and name.strip():
                self.picture_mode_names[mode] = name.strip()
        for key, index in INSTALLATION_NAMES.items():
            if not self.client.supports(key):
                continue
            name = await self._optional(key)
            if isinstance(name, str) and name.strip():
                self.installation_names[index] = name.strip()
        self._names_read = True

    async def _read_software_version(self) -> None:
        try:
            self.software_version = await self.client.software_version()
        except JvcError:
            return
        registry = dr.async_get(self.hass)
        device = registry.async_get_device_by_identifier((DOMAIN, self.mac), self.config_entry.entry_id)
        if device is not None:
            registry.async_update_device(device.id, sw_version=self.software_version)


def _take(queue: deque[str], keys: list[str], count: int) -> list[str]:
    """Take the next keys from a round-robin queue, refilling it when empty."""
    if not queue:
        queue.extend(keys)
    return [queue.popleft() for _ in range(min(count, len(queue)))]


def _answers(command: Command, *, signal: bool, values: Mapping[str, object]) -> bool:
    """Whether the projector answers this command, given the signal and the other settings."""
    if command.key in SIGNAL_KEYS and not signal:
        return False
    dependency = DEPENDS_ON.get(command.key)
    if dependency is not None and values.get(dependency[0]) not in dependency[1]:
        return False
    if command.answers_in is None:
        return True
    content = values.get("content_type_detected")
    if content is not None:
        return (content in HDR_CONTENT) is (command.answers_in is Content.HDR)
    # Models with no content type reference (the NX [CMD18]) still report the HDR signal.
    hdr = values.get("hdr")
    if hdr is None or hdr == "none":
        return False
    return (hdr != "sdr") is (command.answers_in is Content.HDR)
