"""Client behaviour against the fake projector."""

from __future__ import annotations

import asyncio

import pytest
from conftest import Factory

from pyjvclink import (
    Family,
    JvcPowerStateError,
    JvcTimeoutError,
    JvcUnsupportedError,
    JvcWriteError,
)


async def test_connect_reads_the_model(make: Factory) -> None:
    _, client = await make()
    assert client.model is not None
    assert (client.model.code, client.model.name, client.model.family) == ("D8A2", "DLA-NZ500", Family.NZ700_NZ500)


async def test_reads_from_the_sdr_capture(make: Factory) -> None:
    _, client = await make(fixture="sdr")
    assert await client.get("picture_mode") == "natural"
    assert await client.get("input") == "hdmi2"
    assert await client.get("picture_mode_name_1") == "Max Con."
    assert await client.get("installation_mode_name_5") == "Mode 5"
    assert await client.get("light_power") == "high"
    assert await client.software_version() == "1.02"


async def test_reads_from_the_hdr10_capture(make: Factory) -> None:
    _, client = await make(fixture="hdr10")
    assert await client.get("hdr") == "smpte_st_2084"
    assert await client.get("vertical_frequency") == 23.98
    assert await client.get("max_cll") == 1242


async def test_mac_address_formatting(make: Factory) -> None:
    fake, client = await make()
    fake.state["LSMA"] = "AABBCC112233"
    assert await client.mac_address() == "aa:bb:cc:11:22:33"


async def test_set_reads_back(make: Factory) -> None:
    fake, client = await make()
    assert await client.set("picture_mode", "cinema") == "cinema"
    assert fake.state["PMPM"] == "01"
    assert await client.set("contrast", -3) == -3
    assert fake.state["PMCN"] == "FFFD"


async def test_set_reports_a_value_the_projector_kept(make: Factory) -> None:
    _, client = await make(ignore_writes={"PMPM"})
    with pytest.raises(JvcWriteError) as info:
        await client.set("picture_mode", "cinema")
    assert info.value.actual == "natural"


async def test_set_waits_for_a_change_that_lands_late(make: Factory) -> None:
    fake, client = await make(ignore_writes={"PMCN"})

    async def apply_later() -> None:
        await asyncio.sleep(0.08)
        fake.state["PMCN"] = "0005"

    task = asyncio.create_task(apply_later())
    assert await client.set("contrast", 5) == 5
    await task


async def test_set_retries_a_read_back_the_projector_ignores(make: Factory) -> None:
    fake, client = await make()
    fake.silent_references.add("PMBR")

    async def answer_later() -> None:
        await asyncio.sleep(0.05)
        fake.silent_references.clear()

    task = asyncio.create_task(answer_later())
    # The write lands, but the first read-back gets no ACK; a retry reads the new value.
    assert await client.set("brightness", 2) == 2
    await task


async def test_set_gives_up_when_the_projector_keeps_ignoring_the_read_back(make: Factory) -> None:
    fake, client = await make()
    fake.silent_references.add("PMBR")
    with pytest.raises(JvcTimeoutError):
        await client.set("brightness", 1)


@pytest.mark.parametrize(("power", "state"), [("0", "standby"), ("3", "warming"), ("2", "cooling")])
async def test_set_is_refused_unless_on(make: Factory, power: str, state: str) -> None:
    fake, client = await make(fixture="standby", power=power)
    sent = len(fake.received)
    with pytest.raises(JvcPowerStateError) as info:
        await client.set("picture_mode", "cinema")
    assert info.value.power == state
    assert all(not packet.startswith(b"!") for packet in fake.received[sent:])


async def test_write_only_installation_mode(make: Factory) -> None:
    fake, client = await make()
    assert await client.set("installation_mode", "memory_2") == "memory_2"
    assert fake.received[-1] == b"!\x89\x01INML1\n"


async def test_unsupported_values_are_refused_before_sending(make: Factory) -> None:
    fake, client = await make()
    sent = len(fake.received)
    with pytest.raises(JvcUnsupportedError):
        await client.set("color_profile", "anime")  # NZ700 only
    assert len(fake.received) == sent


async def test_power_on_goes_through_warming(make: Factory) -> None:
    fake, client = await make(fixture="standby", power="0")
    assert await client.power_on() == "warming"
    assert fake.received[-2] == b"!\x89\x01PW1\n"


async def test_power_on_survives_a_slow_ack(make: Factory) -> None:
    # The NZ500 can ACK a power command after the timeout; the state confirms it.
    _, client = await make(fixture="standby", power="0", power_ack_delay=0.5)
    assert await client.power_on() in {"warming", "on"}


async def test_power_off_goes_through_cooling(make: Factory) -> None:
    _, client = await make(power="1")
    assert await client.power_off() == "cooling"


async def test_power_on_when_already_on_sends_nothing(make: Factory) -> None:
    fake, client = await make(power="1")
    sent = len(fake.received)
    assert await client.power_on() == "on"
    assert all(not packet.startswith(b"!") for packet in fake.received[sent:])


async def test_power_on_while_cooling_is_refused(make: Factory) -> None:
    _, client = await make(fixture="standby", power="2")
    with pytest.raises(JvcPowerStateError):
        await client.power_on()


async def test_power_command_ignored_times_out(make: Factory) -> None:
    fake, client = await make(fixture="standby", power="0")
    fake.state["PW"] = "0"
    fake.warm_time = 10
    fake.ignore_writes.add("PW")
    original = fake._power

    async def ignore(data: str, writer: object) -> None:
        return None

    fake._power = ignore  # type: ignore[method-assign]
    with pytest.raises(JvcTimeoutError):
        await client.power_on()
    fake._power = original  # type: ignore[method-assign]


async def test_remote_keys(make: Factory) -> None:
    fake, client = await make()
    await client.remote("menu")
    await client.remote("mode_1")
    assert fake.keys == ["732E", "73D8"]


async def test_unknown_model_gets_only_basic_commands(make: Factory) -> None:
    fake, client = await make(connect=False)
    fake.state["MD"] = "ILAFPJ -- ZZZZ"
    model = await client.connect()
    assert model.family is Family.UNKNOWN
    assert await client.get("power") == "on"
    with pytest.raises(JvcUnsupportedError):
        await client.get("picture_mode")
