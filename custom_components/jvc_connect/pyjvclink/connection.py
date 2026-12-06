"""The single connection to the projector (docs/PROTOCOL.md §1–3).

The projector serves one controller at a time. Every request goes through
one lock, waits for its ACK (and reply) before the next is sent, and the
socket closes shortly after the last request so other controllers can
connect.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass
from enum import StrEnum

from .codec import END, Frame, Header, auth_hash, auth_plain, parse_frame
from .errors import (
    JvcAuthError,
    JvcBusyError,
    JvcConnectionError,
    JvcNoAckError,
    JvcNoReplyError,
    JvcProtocolError,
    JvcTimeoutError,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT = 20554
# How long a clean close may take before the socket is dropped.
_CLOSE_TIMEOUT = 1.0


class AuthMode(StrEnum):
    NONE = "none"
    HASH = "hash"  # 2024 models [LAN24]
    PLAIN = "plain"  # 2021 models [LAN21]


class ReplyKind(StrEnum):
    NONE = "none"  # an operation: ACK only
    FRAME = "frame"  # a reference with an LF-terminated response
    RAW = "raw"  # a reference answered with fixed-length unframed ASCII


@dataclass(frozen=True, slots=True)
class Request:
    """One packet and what to expect back."""

    packet: bytes
    family: bytes
    reply: ReplyKind
    raw_size: int = 0
    ack_timeout: float = 2.0
    reply_timeout: float = 2.0
    gap_after: float | None = None  # pause before the next packet; None uses the default
    # Data sent after the operation's ACK, which the projector ACKs again (names [CMD24 3.10.5; LIVE]).
    payload: bytes | None = None

    @property
    def is_reference(self) -> bool:
        return self.reply is not ReplyKind.NONE


@dataclass(frozen=True, slots=True)
class Timing:
    """Pauses and timeouts. Defaults follow pyjvcprojector (docs/PROTOCOL.md §3)."""

    connect_timeout: float = 5.0
    handshake_timeout: float = 5.0
    idle_close: float | None = 0.5  # None keeps the connection open
    # After an operation the socket stays open this long, so the next change from someone
    # tapping through settings doesn't pay for a reconnect and the connect gap.
    operation_hold: float = 5.0
    connect_gap: float = 0.75
    reference_gap: float = 0.1
    operation_gap: float = 1.0
    busy_retries: int = 3
    busy_backoff: float = 0.5


class Connection:
    """Owns the socket. Safe to share between tasks."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        password: str | None = None,
        timing: Timing | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self._password = password or None
        self._timing = timing or Timing()
        self._lock = asyncio.Lock()
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._auth_mode: AuthMode | None = None
        self._last_close = -1e9
        self._hold_until = 0.0
        self._next_send = 0.0
        self._idle_handle: asyncio.TimerHandle | None = None
        self._idle_task: asyncio.Task[None] | None = None
        self._shut = False
        # Recent packets for diagnostics, as ("tx" or "rx", hex). The handshake isn't kept.
        self.history: deque[tuple[str, str]] = deque(maxlen=40)

    @property
    def is_open(self) -> bool:
        return self._writer is not None

    @property
    def is_shut(self) -> bool:
        """Whether shutdown() has been called."""
        return self._shut

    @property
    def auth_mode(self) -> AuthMode | None:
        """The password scheme that worked, once a handshake has succeeded."""
        return self._auth_mode

    async def request(self, request: Request) -> bytes | None:
        """Send one packet and return the reply data (None for an operation)."""
        async with self._lock:
            if self._shut:
                raise JvcConnectionError("the connection has been shut down")
            self._cancel_idle()
            try:
                return await self._request_locked(request)
            finally:
                self._schedule_idle()

    async def close(self) -> None:
        """Close the socket now. The next request opens it again."""
        self._cancel_idle()
        async with self._lock:
            await self._close()

    async def shutdown(self) -> None:
        """Close the socket for good: later requests fail instead of reconnecting.

        A write that is still running when its owner shuts down (Home Assistant unloading
        the entry, say) would otherwise reopen the socket for its read-back and keep the
        projector's single connection busy.
        """
        self._shut = True
        await self.close()
        if self._idle_task is not None and not self._idle_task.done():
            self._idle_task.cancel()
            await asyncio.wait([self._idle_task])

    async def _request_locked(self, request: Request) -> bytes | None:
        for attempt in range(2):
            await self._ensure_open()
            await self._wait_until(self._next_send)
            try:
                return await self._exchange(request)
            except (ConnectionError, asyncio.IncompleteReadError, OSError) as err:
                await self._close()
                # Resending an operation could repeat it, so only references retry.
                if attempt or not request.is_reference:
                    raise JvcConnectionError(f"connection lost: {err}") from err
                _LOGGER.debug("Connection dropped, retrying the reference once")
            except JvcTimeoutError:
                # A reply may still arrive later and be taken for the next one, so start clean.
                await self._close()
                raise
            except asyncio.LimitOverrunError as err:
                # More than the stream's buffer without a line end: nothing on this socket can be
                # trusted to line up with a request again.
                await self._close()
                raise JvcProtocolError(f"reply too long without a line end: {err}") from err
            except BaseException:
                # Cancelled (or anything else) mid-exchange: the ACK or reply may still be on its
                # way and would be taken for the next request's, so drop the socket at once.
                self._abort()
                raise
        raise AssertionError("unreachable")

    async def _exchange(self, request: Request) -> bytes | None:
        assert self._writer is not None and self._reader is not None
        self.history.append(("tx", request.packet.hex()))
        self._writer.write(request.packet)
        await self._writer.drain()
        loop = asyncio.get_running_loop()

        await self._await_frame(Header.ACK, request.family, request.ack_timeout, JvcNoAckError)
        if request.payload is not None:
            self.history.append(("tx", request.payload.hex()))
            self._writer.write(request.payload)
            await self._writer.drain()
            try:
                await self._await_frame(Header.ACK, request.family, request.ack_timeout, JvcNoAckError)
            except JvcNoAckError as err:
                raise JvcNoAckError(f"no ACK for the {len(request.payload)} bytes after {request.family!r}") from err
        if request.reply is ReplyKind.NONE:
            gap = self._timing.operation_gap if request.gap_after is None else request.gap_after
            self._next_send = loop.time() + gap
            self._hold_until = loop.time() + self._timing.operation_hold
            return None

        if request.reply is ReplyKind.RAW:
            try:
                async with asyncio.timeout(request.reply_timeout):
                    data = await self._reader.readexactly(request.raw_size)
                self.history.append(("rx", data.hex()))
            except TimeoutError as err:
                raise JvcNoReplyError(f"no reply to {request.packet!r}") from err
        else:
            frame = await self._await_frame(Header.RESPONSE, request.family, request.reply_timeout, JvcNoReplyError)
            data = frame.data
        gap = self._timing.reference_gap if request.gap_after is None else request.gap_after
        self._next_send = loop.time() + gap
        return data

    async def _await_frame(
        self,
        header: Header,
        family: bytes,
        timeout: float,
        error: type[JvcTimeoutError],
    ) -> Frame:
        assert self._reader is not None
        try:
            async with asyncio.timeout(timeout):
                while True:
                    line = await self._reader.readuntil(END)
                    self.history.append(("rx", line.hex()))
                    try:
                        frame = parse_frame(line)
                    except JvcProtocolError:
                        _LOGGER.debug("Ignoring unparsable data %r", line)
                        continue
                    if frame.header is header and frame.family == family:
                        return frame
                    _LOGGER.debug("Ignoring unexpected frame %r", line)
        except TimeoutError as err:
            raise error(f"no {header.name} for {family!r} within {timeout} s") from err

    async def _ensure_open(self) -> None:
        if self._writer is not None:
            if not self._writer.transport.is_closing() and self._reader is not None and not self._reader.at_eof():
                return
            # The projector closed an idle socket: start again rather than fail the next write.
            await self._close()
        modes = [self._auth_mode] if self._auth_mode else self._candidate_modes()
        for mode in modes:
            packet = self._auth_packet(mode)
            reader, writer = await self._connect_ready()
            try:
                writer.write(packet)
                await writer.drain()
                async with asyncio.timeout(self._timing.handshake_timeout):
                    reply = await reader.readexactly(5)
            except (TimeoutError, OSError, asyncio.IncompleteReadError) as err:
                await self._close_streams(writer)
                raise JvcConnectionError(f"handshake failed: {err!r}") from err
            except BaseException:
                _abort_writer(writer)
                self._last_close = asyncio.get_running_loop().time()
                raise
            if reply == b"PJACK":
                self._reader, self._writer, self._auth_mode = reader, writer, mode
                return
            await self._close_streams(writer)
            if reply != b"PJNAK":
                raise JvcProtocolError(f"unexpected handshake reply {reply!r}")
            _LOGGER.debug("Password scheme %s rejected", mode)
        raise JvcAuthError("the projector rejected the network password")

    def _candidate_modes(self) -> list[AuthMode]:
        if self._password is None:
            return [AuthMode.NONE]
        if len(self._password) == 64 and auth_hash(self._password) == self._password:
            return [AuthMode.HASH]
        return [AuthMode.HASH, AuthMode.PLAIN]

    def _auth_packet(self, mode: AuthMode) -> bytes:
        if mode is AuthMode.NONE or self._password is None:
            return b"PJREQ"
        if mode is AuthMode.HASH:
            return b"PJREQ_" + auth_hash(self._password).encode("ascii")
        try:
            return b"PJREQ_" + auth_plain(self._password)
        except UnicodeEncodeError as err:
            # The 2021 scheme sends the password as ASCII [LAN21], so this one can't be right.
            raise JvcAuthError("the projector rejected the network password") from err

    async def _connect_ready(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Connect and wait for PJ_OK, backing off while the projector is busy."""
        timing = self._timing
        for attempt in range(timing.busy_retries + 1):
            await self._wait_until(self._last_close + timing.connect_gap)
            try:
                async with asyncio.timeout(timing.connect_timeout):
                    reader, writer = await asyncio.open_connection(self.host, self.port)
            except (TimeoutError, OSError) as err:
                self._last_close = asyncio.get_running_loop().time()
                raise JvcConnectionError(f"can't connect to {self.host}:{self.port}: {err!r}") from err
            try:
                async with asyncio.timeout(timing.handshake_timeout):
                    greeting = await reader.readexactly(5)
            except (TimeoutError, OSError, asyncio.IncompleteReadError) as err:
                await self._close_streams(writer)
                raise JvcConnectionError(f"no greeting from {self.host}:{self.port}: {err!r}") from err
            except BaseException:
                _abort_writer(writer)
                self._last_close = asyncio.get_running_loop().time()
                raise
            if greeting == b"PJ_OK":
                return reader, writer
            await self._close_streams(writer)
            if greeting != b"PJ_NG":
                raise JvcProtocolError(f"unexpected greeting {greeting!r}")
            if attempt < timing.busy_retries:
                await asyncio.sleep(timing.busy_backoff * (attempt + 1))
        raise JvcBusyError("the projector is busy with another controller")

    async def _wait_until(self, when: float) -> None:
        delay = when - asyncio.get_running_loop().time()
        if delay > 0:
            await asyncio.sleep(delay)

    async def _close(self) -> None:
        writer, self._reader, self._writer = self._writer, None, None
        if writer is not None:
            await self._close_streams(writer)

    def _abort(self) -> None:
        """Drop the socket without waiting, for paths that can't await (cancellation)."""
        writer, self._reader, self._writer = self._writer, None, None
        if writer is not None:
            _abort_writer(writer)
        self._last_close = asyncio.get_running_loop().time()

    async def _close_streams(self, writer: asyncio.StreamWriter) -> None:
        writer.close()
        try:
            async with asyncio.timeout(_CLOSE_TIMEOUT):
                await writer.wait_closed()
        except (OSError, TimeoutError):
            _abort_writer(writer)
        except BaseException:
            _abort_writer(writer)
            raise
        finally:
            self._last_close = asyncio.get_running_loop().time()

    def _schedule_idle(self) -> None:
        if self._shut or self._timing.idle_close is None or self._writer is None:
            return
        loop = asyncio.get_running_loop()
        delay = max(self._timing.idle_close, self._hold_until - loop.time())
        self._idle_handle = loop.call_later(delay, self._start_idle_close)

    def _start_idle_close(self) -> None:
        self._idle_handle = None
        self._idle_task = asyncio.get_running_loop().create_task(self._idle_close())

    async def _idle_close(self) -> None:
        async with self._lock:
            if self._idle_handle is None:
                await self._close()

    def _cancel_idle(self) -> None:
        if self._idle_handle is not None:
            self._idle_handle.cancel()
            self._idle_handle = None


def _abort_writer(writer: asyncio.StreamWriter) -> None:
    """Close a socket at once, discarding anything unsent."""
    writer.transport.abort()
