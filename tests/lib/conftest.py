"""Fixtures for the library tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
from fake_projector import FakeProjector

from pyjvclink import JvcProjector, Timeouts, Timing

FAST_TIMING = Timing(
    connect_timeout=1.0,
    handshake_timeout=1.0,
    idle_close=0.05,
    operation_hold=0.0,
    connect_gap=0.0,
    reference_gap=0.0,
    operation_gap=0.0,
    busy_retries=2,
    busy_backoff=0.01,
)
FAST_TIMEOUTS = Timeouts(
    ack=0.2,
    reply=0.2,
    power_ack=0.2,
    power_confirm=1.0,
    power_poll_interval=0.02,
    remote_gap=0.0,
    readback_delay=0.0,
    readback_retry=0.02,
    readback_window=0.2,
)

Factory = Callable[..., Awaitable[tuple[FakeProjector, JvcProjector]]]


@pytest.fixture
async def make() -> AsyncIterator[Factory]:
    """Start a fake projector and a client for it."""
    created: list[tuple[FakeProjector, JvcProjector]] = []

    async def factory(
        password: str | None = "test-password",
        connect: bool = True,
        timing: Timing = FAST_TIMING,
        timeouts: Timeouts = FAST_TIMEOUTS,
        **fake_args: Any,
    ) -> tuple[FakeProjector, JvcProjector]:
        fake = FakeProjector(**fake_args)
        port = await fake.start()
        client = JvcProjector("127.0.0.1", port, password, timing=timing, timeouts=timeouts)
        created.append((fake, client))
        if connect:
            await client.connect()
        return fake, client

    yield factory
    for fake, client in created:
        await client.close()
        await fake.stop()
