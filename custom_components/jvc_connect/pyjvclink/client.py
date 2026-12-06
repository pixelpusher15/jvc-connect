"""High-level projector client."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass

from . import codec
from .commands import (
    CUSTOM_GAMMA_TABLES,
    GAMMA_CHANNELS,
    GAMMA_POINTS,
    LENS_MOTORS,
    NZ500_FAMILY,
    Command,
    lookup,
)
from .connection import Connection, ReplyKind, Request, Timing
from .errors import (
    JvcConnectionError,
    JvcNoAckError,
    JvcPowerStateError,
    JvcTimeoutError,
    JvcUnsupportedError,
    JvcWriteError,
)
from .models import Model, model_from_code, parse_model_reply
from .remote import key_code

POWER = lookup("PW")


@dataclass(frozen=True, slots=True)
class Timeouts:
    """How long to wait for the projector."""

    ack: float = 2.0
    reply: float = 2.0
    # The NZ500 can take more than 2 s to ACK a power command (docs/PROTOCOL.md §3).
    power_ack: float = 10.0
    # How long to poll PW for a power change after the command.
    power_confirm: float = 15.0
    power_poll_interval: float = 1.0
    # Pause after a remote key, from jvc_projector_ha's key guard.
    remote_gap: float = 0.15
    # Reading back a write: first read after this pause, then retry until the window ends.
    # Slow operations (those with their own ACK timeout, such as picture mode) keep the
    # connection's full operation gap before the first read.
    readback_delay: float = 0.25
    readback_retry: float = 0.25
    readback_window: float = 1.5


class JvcProjector:
    """Reads and changes a projector's settings over its one connection."""

    def __init__(
        self,
        host: str,
        port: int = 20554,
        password: str | None = None,
        *,
        timing: Timing | None = None,
        timeouts: Timeouts | None = None,
    ) -> None:
        self.connection = Connection(host, port, password, timing)
        self.timeouts = timeouts or Timeouts()
        self.model: Model | None = None

    async def connect(self) -> Model:
        """Read the model code. Works in standby."""
        data = await self._reference(lookup("MD"))
        self.model = model_from_code(parse_model_reply(data))
        return self.model

    async def close(self) -> None:
        """Close the connection for good. Make a new client to connect again."""
        await self.connection.shutdown()

    def supports(self, command: Command | str) -> bool:
        """Whether this model has the command. Call connect() first."""
        command = lookup(command) if isinstance(command, str) else command
        return self.model is not None and command.supports(self.model.family, self.model.code)

    async def get(self, command: Command | str) -> object:
        """Read a setting and decode it."""
        command = self._resolve(command)
        if not command.readable:
            raise JvcUnsupportedError(f"{command.key} can't be read")
        return command.decode(await self._reference(command), self.model.code if self.model else None)

    async def get_power(self) -> str:
        value = await self.get(POWER)
        assert isinstance(value, str)
        return value

    async def mac_address(self) -> str:
        """Return the MAC as lower-case colon-separated hex."""
        raw = str(await self.get("LSMA")).lower()
        return ":".join(raw[index : index + 2] for index in range(0, len(raw), 2))

    async def software_version(self) -> str:
        """Return the version, such as "1.02" from the reply "0102PJ"."""
        raw = str(await self.get("IFSV"))
        digits = raw[:4]
        if digits.isdigit():
            return f"{int(digits[:2])}.{digits[2:]}"
        return raw.strip()

    async def set(self, command: Command | str, value: object) -> object:
        """Change a setting and return the value the projector reports afterwards.

        Refused unless the projector is on. Raises JvcWriteError when the value
        read back differs from the one requested.
        """
        command = self._resolve(command)
        assert self.model is not None
        data = command.encode(value, self.model.code)
        power = await self.get_power()
        if command.needs_on and power != "on":
            raise JvcPowerStateError(f"can't change {command.key} while the projector is {power}", power)
        quick = command.readable and command.op_timeout is None
        if command.raw_size:
            # Unframed values (names) go like the gamma curves: the command, its ACK, then the
            # bytes and a second ACK. Sent inline, the NZ500 doesn't ACK them [LIVE].
            await self.connection.request(
                Request(
                    codec.operation(command.code),
                    codec.family_of(command.code),
                    ReplyKind.NONE,
                    ack_timeout=self.timeouts.ack,
                    gap_after=self.timeouts.readback_delay,
                    payload=data,
                )
            )
        else:
            await self._operation(
                command.code,
                data,
                command.op_timeout or self.timeouts.ack,
                gap_after=self.timeouts.readback_delay if quick else None,
            )
        if not command.readable:
            return value
        return await self._read_back(command, value)

    async def trigger(self, command: Command | str, value: object) -> None:
        """Send a one-shot operation, such as starting Theater Optimizer's analysis. Not read back:
        the setting doesn't stay at the value sent."""
        command = self._resolve(command)
        assert self.model is not None
        data = command.encode(value, self.model.code)
        power = await self.get_power()
        if command.needs_on and power != "on":
            raise JvcPowerStateError(f"can't send {command.key} while the projector is {power}", power)
        await self._operation(command.code, data, command.op_timeout or self.timeouts.ack)

    async def _read_back(self, command: Command, value: object) -> object:
        """Read a setting until it shows the written value, or the read-back window ends."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeouts.readback_window
        retry_after_timeout = True
        while True:
            try:
                actual = await self.get(command)
            except JvcTimeoutError:
                # The projector can ignore a query while it applies a change: ask once more.
                if not retry_after_timeout:
                    raise
                retry_after_timeout = False
            else:
                if actual == value:
                    return actual
                if loop.time() >= deadline:
                    raise JvcWriteError(f"{command.key} is {actual!r}, not {value!r}", value, actual)
            await asyncio.sleep(self.timeouts.readback_retry)

    async def power_on(self) -> str:
        """Turn on from standby and return the new state (warming, then on)."""
        return await self._power("1", "standby", ("warming", "on"))

    async def power_off(self) -> str:
        """Turn off from on and return the new state (cooling, then standby)."""
        return await self._power("0", "on", ("cooling", "standby"))

    async def remote(self, key: str) -> None:
        """Press a remote key, by name or 4-hex code."""
        code = key_code(key)
        await self._operation("RC", code.encode("ascii"), self.timeouts.ack, gap_after=self.timeouts.remote_gap)

    async def lens_step(self, motor: str) -> None:
        """Move one lens motor by one step, such as "focus_near"."""
        await self._lens(LENS_MOTORS[_motor(motor)][1], b"")

    async def lens_start(self, motor: str) -> None:
        """Start a lens motor. It runs until lens_stop or its limit; only one runs at a time."""
        await self._lens(LENS_MOTORS[_motor(motor)][0], b"1")

    async def lens_stop(self, motor: str) -> None:
        await self._lens(LENS_MOTORS[_motor(motor)][0], b"0")

    async def _lens(self, code: str, data: bytes) -> None:
        await self._require_on("move the lens")
        await self._operation(code, data, self.timeouts.ack, gap_after=self.timeouts.remote_gap)

    async def get_gamma(self, channel: str) -> list[int]:
        """Read one colour's curve of the selected Custom gamma table: 256 points."""
        code = await self._gamma_code(channel)
        data = await self.connection.request(
            Request(
                codec.reference(code),
                codec.family_of(code),
                ReplyKind.RAW,
                raw_size=GAMMA_POINTS * 2,
                ack_timeout=self.timeouts.ack,
                reply_timeout=self.timeouts.reply,
            )
        )
        assert data is not None
        return [int.from_bytes(data[index : index + 2], "little") for index in range(0, len(data), 2)]

    async def _gamma_code(self, channel: str) -> str:
        if channel not in GAMMA_CHANNELS:
            raise JvcUnsupportedError(f"unknown gamma channel {channel!r}")
        await self._require_on("use gamma curves")
        table = await self.get("gamma_table")
        if table not in CUSTOM_GAMMA_TABLES:
            raise JvcUnsupportedError(f"gamma curves need a Custom gamma table, not {table}")
        return GAMMA_CHANNELS[channel]

    @property
    def supports_lens_and_gamma(self) -> bool:
        """Lens moves, memory saves and gamma curves: verified for the NZ700/NZ500 family only [CMD24]."""
        return self.model is not None and self.model.family in NZ500_FAMILY

    async def _require_on(self, action: str) -> None:
        if not self.supports_lens_and_gamma:
            raise JvcUnsupportedError(f"can't {action} on this model")
        power = await self.get_power()
        if power != "on":
            raise JvcPowerStateError(f"can't {action} while the projector is {power}", power)

    async def send_reference(self, code: str) -> bytes:
        """Send any reference and return the raw reply data."""
        data = await self.connection.request(
            Request(
                codec.reference(code),
                codec.family_of(code),
                ReplyKind.FRAME,
                ack_timeout=self.timeouts.ack,
                reply_timeout=self.timeouts.reply,
            )
        )
        assert data is not None
        return data

    async def send_operation(self, code: str, data: bytes = b"") -> None:
        """Send any operation and wait for its ACK."""
        await self._operation(code, data, self.timeouts.ack)

    async def _power(self, data: str, required: str, accepted: tuple[str, ...]) -> str:
        power = await self.get_power()
        if power in accepted:
            return power
        if power != required:
            raise JvcPowerStateError(f"can't change power while the projector is {power}", power)
        # The NZ500 often obeys without a timely ACK, so a missing one is confirmed below.
        with contextlib.suppress(JvcNoAckError):
            await self._operation("PW", data.encode("ascii"), self.timeouts.power_ack)
        deadline = asyncio.get_running_loop().time() + self.timeouts.power_confirm
        while True:
            try:
                power = await self.get_power()
            except (JvcConnectionError, JvcTimeoutError):
                if self.connection.is_shut:
                    raise
                # Still busy with the power command ("in other processing" [LAN24]), or the
                # socket dropped while it switches: keep asking until the deadline.
                power = "unknown"
            if power in accepted:
                return power
            if asyncio.get_running_loop().time() >= deadline:
                raise JvcTimeoutError(f"the projector stayed {power} after the power command")
            await asyncio.sleep(self.timeouts.power_poll_interval)

    def _resolve(self, command: Command | str) -> Command:
        command = lookup(command) if isinstance(command, str) else command
        if self.model is None:
            raise JvcUnsupportedError("call connect() first")
        if not command.supports(self.model.family, self.model.code):
            raise JvcUnsupportedError(f"{command.key} isn't supported on {self.model.name}")
        return command

    async def _reference(self, command: Command) -> bytes:
        reply = ReplyKind.RAW if command.raw_size else ReplyKind.FRAME
        data = await self.connection.request(
            Request(
                codec.reference(command.code),
                codec.family_of(command.code),
                reply,
                raw_size=command.raw_size or 0,
                ack_timeout=self.timeouts.ack,
                reply_timeout=self.timeouts.reply,
            )
        )
        assert data is not None
        return data

    async def _operation(self, code: str, data: bytes, ack_timeout: float, gap_after: float | None = None) -> None:
        await self.connection.request(
            Request(
                codec.operation(code, data),
                codec.family_of(code),
                ReplyKind.NONE,
                ack_timeout=ack_timeout,
                gap_after=gap_after,
            )
        )


def _motor(motor: str) -> str:
    if motor not in LENS_MOTORS:
        raise JvcUnsupportedError(f"unknown lens motor {motor!r}")
    return motor
