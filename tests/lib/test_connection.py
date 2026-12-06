"""Connection behaviour against the fake projector."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
from collections.abc import Awaitable, Callable

import pytest
from conftest import FAST_TIMING, Factory

from pyjvclink import (
    JvcAuthError,
    JvcBusyError,
    JvcConnectionError,
    JvcNoAckError,
    JvcNoReplyError,
    JvcProtocolError,
)
from pyjvclink.connection import AuthMode


async def test_hash_auth_is_used_for_2024_models(make: Factory) -> None:
    fake, client = await make()
    assert client.connection.auth_mode is AuthMode.HASH
    assert fake.connections == 1


async def test_plain_auth_is_the_fallback_for_2021_models(make: Factory) -> None:
    fake, client = await make(auth="plain")
    assert client.connection.auth_mode is AuthMode.PLAIN
    assert fake.connections == 2  # hash rejected, then plain accepted
    await client.get("picture_mode")
    assert fake.connections == 2  # the working scheme is remembered


async def test_no_password(make: Factory) -> None:
    _, client = await make(password=None, auth="none")
    assert client.connection.auth_mode is AuthMode.NONE


async def test_pre_hashed_password(make: Factory) -> None:
    # The README offers pasting the 64-character SHA-256 hash instead of the password.
    hashed = hashlib.sha256(b"test-passwordJVCKWPJ").hexdigest()
    fake, client = await make(password=hashed)
    assert client.connection.auth_mode is AuthMode.HASH
    assert fake.connections == 1


async def test_pre_hashed_password_is_not_sent_plain(make: Factory) -> None:
    # A hash can't be the 2021 models' plain password, so it isn't tried as one.
    hashed = hashlib.sha256(b"test-passwordJVCKWPJ").hexdigest()
    fake, client = await make(password=hashed, auth="plain", connect=False)
    with pytest.raises(JvcAuthError):
        await client.connect()
    assert fake.connections == 1


async def test_wrong_password(make: Factory) -> None:
    with pytest.raises(JvcAuthError):
        await make(password="wrong-password")


async def test_busy_projector(make: Factory) -> None:
    fake, client = await make(connect=False, busy=True)
    with pytest.raises(JvcBusyError):
        await client.connect()
    assert fake.connections == FAST_TIMING.busy_retries + 1


async def test_unreachable() -> None:
    from conftest import FAST_TIMEOUTS

    from pyjvclink import JvcProjector

    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    server.close()
    await server.wait_closed()
    client = JvcProjector("127.0.0.1", port, "x", timing=FAST_TIMING, timeouts=FAST_TIMEOUTS)
    with pytest.raises(JvcConnectionError):
        await client.connect()


async def test_concurrent_requests_never_overlap(make: Factory) -> None:
    fake, client = await make()
    codes = ["picture_mode", "contrast", "input", "signal", "light_time", "source"] * 5
    await asyncio.gather(*(client.get(code) for code in codes))
    # Every packet after the first arrives after the ACK for the one before it.
    sent = fake.packets_at[1:]
    assert len(sent) == len(codes)
    for index in range(1, len(sent)):
        assert sent[index] >= fake.acks_sent[index]


async def test_idle_connection_closes(make: Factory) -> None:
    fake, client = await make()
    await asyncio.sleep(FAST_TIMING.idle_close * 4)  # type: ignore[operator]
    assert not client.connection.is_open
    assert fake.disconnections == 1
    await client.get("power")
    assert fake.connections == 2


async def test_connection_stays_open_for_a_while_after_a_write(make: Factory) -> None:
    fake, client = await make(timing=dataclasses.replace(FAST_TIMING, operation_hold=0.3))
    await client.set("contrast", 2)
    # Past the idle close, but still inside the hold after a write: the next change reuses the socket.
    await asyncio.sleep(FAST_TIMING.idle_close * 3)  # type: ignore[operator]
    assert client.connection.is_open
    await client.set("contrast", 0)
    assert fake.connections == 1
    await asyncio.sleep(0.5)
    assert not client.connection.is_open


async def test_persistent_connection_when_idle_close_is_off(make: Factory) -> None:
    fake, client = await make(timing=dataclasses.replace(FAST_TIMING, idle_close=None))
    await asyncio.sleep(0.2)
    await client.get("power")
    assert fake.connections == 1


async def test_reference_is_retried_once_after_a_drop(make: Factory) -> None:
    fake, client = await make(connect=False, drop_after=1)
    await client.connect()
    assert fake.connections == 2
    assert client.model is not None


async def test_operation_is_not_retried_after_a_drop(make: Factory) -> None:
    fake, client = await make()
    fake.drop_after = len(fake.received) + 1  # drop on the key press
    with pytest.raises(JvcConnectionError):
        await client.remote("menu")
    assert fake.keys == []


async def test_no_ack_for_an_unknown_command(make: Factory) -> None:
    _, client = await make()
    with pytest.raises(JvcNoAckError):
        await client.send_reference("PMLL")


async def test_ack_without_reply(make: Factory) -> None:
    _, client = await make(fixture="sdr")
    with pytest.raises(JvcNoReplyError):
        await client.get("hdr_processing")  # an HDR setting while showing SDR [CAP]
    # The connection is reset so a late reply can't be mistaken for the next one.
    assert await client.get("picture_mode") == "natural"


async def test_history_keeps_packets_but_not_the_handshake(make: Factory) -> None:
    _, client = await make()
    await client.get("picture_mode")
    history = list(client.connection.history)
    assert ("tx", b"?\x89\x01PMPM\n".hex()) in history
    assert ("rx", b"@\x89\x01PM03\n".hex()) in history
    assert not any(b"PJREQ".hex() in packet for _, packet in history)


async def test_adjustments_are_ignored_in_standby(make: Factory) -> None:
    _, client = await make(fixture="standby", power="0")
    assert await client.get_power() == "standby"
    with pytest.raises(JvcNoAckError):
        await client.get("picture_mode")


async def test_cancelled_request_does_not_poison_the_next(make: Factory) -> None:
    # Cancelled before its ACK, a read used to leave the ACK and reply on the socket, and the next
    # read in the same family took them for its own (PMPM's "03" read as PMPR's).
    # The projector holds the dropped session for a moment and answers PJ_NG, as the real one does, so
    # the reconnect needs a back-off longer than the 50 ms the fake takes to notice.
    timing = dataclasses.replace(FAST_TIMING, busy_retries=4, busy_backoff=0.05)
    _, client = await make(timing=timing, ack_delay={"PMPM": 0.05})
    task = asyncio.create_task(client.get("picture_mode"))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not client.connection.is_open
    assert await client.get("color_profile") == "auto"
    assert await client.get("picture_mode") == "natural"


async def test_shutdown_during_a_write_leaves_nothing_open(make: Factory) -> None:
    # Unloading in Home Assistant while a write runs must not let its read-back reopen the socket.
    timing = dataclasses.replace(FAST_TIMING, idle_close=0.05, operation_hold=5.0)
    fake, client = await make(timing=timing, ack_delay={"PMPM": 0.05})
    task = asyncio.create_task(client.set("picture_mode", "cinema"))
    await asyncio.sleep(0.02)
    await client.close()
    with pytest.raises((JvcConnectionError, asyncio.CancelledError)):
        await task
    await asyncio.sleep(0.05)
    assert not client.connection.is_open
    assert fake.disconnections == fake.connections
    with pytest.raises(JvcConnectionError):
        await client.get("picture_mode")


async def test_a_server_that_never_greets_is_closed() -> None:
    from conftest import FAST_TIMEOUTS

    from pyjvclink import JvcProjector

    closed = asyncio.Event()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read()  # returns once the client closes its side
        closed.set()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    timing = dataclasses.replace(FAST_TIMING, handshake_timeout=0.1)
    client = JvcProjector("127.0.0.1", port, "pw", timing=timing, timeouts=FAST_TIMEOUTS)
    with pytest.raises(JvcConnectionError):
        await client.connect()
    await asyncio.wait_for(closed.wait(), 1.0)
    server.close()
    await server.wait_closed()


async def serve(handle: Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]) -> asyncio.Server:
    return await asyncio.start_server(handle, "127.0.0.1", 0)


async def test_something_else_on_the_port_is_refused() -> None:
    # A device that isn't a JVC projector (discovery probes every JVC KENWOOD address) greets otherwise.
    from conftest import FAST_TIMEOUTS

    from pyjvclink import JvcProjector

    closed = asyncio.Event()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"HELLO")
        await writer.drain()
        await reader.read()
        closed.set()
        writer.close()

    server = await serve(handle)
    client = JvcProjector(
        "127.0.0.1", server.sockets[0].getsockname()[1], "pw", timing=FAST_TIMING, timeouts=FAST_TIMEOUTS
    )
    with pytest.raises(JvcProtocolError):
        await client.connect()
    await asyncio.wait_for(closed.wait(), 1.0)
    server.close()
    await server.wait_closed()


async def test_stray_frames_before_the_reply_are_skipped() -> None:
    # A late ACK of another command, or noise, mustn't be taken for this request's ACK or reply.
    from conftest import FAST_TIMEOUTS

    from pyjvclink import JvcProjector

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"PJ_OK")
        await reader.read(5)
        writer.write(b"PJACK")
        await reader.readuntil(b"\n")
        writer.write(b"\x06\x89\x01PW\n" + b"junk\n" + b"\x06\x89\x01MD\n" + b"@\x89\x01PW1\n")
        writer.write(b"@\x89\x01MDILAFPJ -- D8A2\n")
        await writer.drain()
        await reader.read()
        writer.close()

    server = await serve(handle)
    client = JvcProjector(
        "127.0.0.1", server.sockets[0].getsockname()[1], None, timing=FAST_TIMING, timeouts=FAST_TIMEOUTS
    )
    model = await client.connect()
    assert model.code == "D8A2"
    await client.close()
    server.close()
    await server.wait_closed()


async def test_a_reply_too_long_for_the_buffer_is_a_protocol_error() -> None:
    # 64 KiB without a line end overruns the stream's buffer; that has to be a library error.
    from conftest import FAST_TIMEOUTS

    from pyjvclink import JvcProjector

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"PJ_OK")
        await reader.read(5)
        writer.write(b"PJACK")
        await reader.readuntil(b"\n")
        writer.write(b"x" * 70_000)
        await writer.drain()
        await reader.read()
        writer.close()

    server = await serve(handle)
    client = JvcProjector(
        "127.0.0.1", server.sockets[0].getsockname()[1], None, timing=FAST_TIMING, timeouts=FAST_TIMEOUTS
    )
    with pytest.raises(JvcProtocolError, match="too long"):
        await client.connect()
    await client.close()
    server.close()
    await server.wait_closed()


async def test_non_ascii_password_on_a_2021_model(make: Factory) -> None:
    # The hash is refused, and the 2021 scheme can only send ASCII [LAN21].
    with pytest.raises(JvcAuthError):
        await make(password="pässword", auth="plain")


async def test_operation_after_the_projector_dropped_an_idle_socket(make: Factory) -> None:
    timing = dataclasses.replace(FAST_TIMING, idle_close=None)
    fake, client = await make(timing=timing)
    fake.drop_clients()
    await asyncio.sleep(0.05)
    await client.remote("menu")  # never sent on the dead socket, so not lost
    assert fake.keys == ["732E"]
    assert fake.connections == 2


async def test_name_payload_is_kept_as_hex(make: Factory) -> None:
    _, client = await make()
    await client.set("picture_mode_name_2", "Daytime")
    sent = [packet for direction, packet in client.connection.history if direction == "tx"]
    assert b"Daytime   ".hex() in sent
    for packet in sent:
        bytes.fromhex(packet)  # diagnostics decode every entry


async def test_shutdown_stops_a_power_command_waiting_for_its_state(make: Factory) -> None:
    # Unloading while a power command waits for the state used to spin until the deadline.
    _, client = await make(power="0", ignore_power=True)
    task = asyncio.create_task(client.power_on())
    await asyncio.sleep(0.05)
    await client.close()
    with pytest.raises(JvcConnectionError, match="shut down"):
        await asyncio.wait_for(task, 0.5)
    assert client.connection._idle_handle is None
