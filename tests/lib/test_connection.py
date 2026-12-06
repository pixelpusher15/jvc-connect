"""Connection behaviour against the fake projector."""

from __future__ import annotations

import asyncio
import dataclasses

import pytest
from conftest import FAST_TIMING, Factory

from pyjvclink import (
    JvcAuthError,
    JvcBusyError,
    JvcConnectionError,
    JvcNoAckError,
    JvcNoReplyError,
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
