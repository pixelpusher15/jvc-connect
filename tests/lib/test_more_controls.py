"""Gamma, CMS, installation, names, lens and gamma curves against the fake projector."""

from __future__ import annotations

import pytest
from conftest import Factory

from pyjvclink import JvcPowerStateError, JvcUnsupportedError, JvcWriteError


async def test_reads_gamma_and_installation_from_the_sdr_capture(make: Factory) -> None:
    _, client = await make(fixture="sdr")
    assert await client.get("gamma_table") == "custom1"
    assert await client.get("gamma_correction") == "gamma_2_3"
    assert await client.get("color_profile_detected") == "bt709"
    assert await client.get("cms_brightness_red") == -2
    assert await client.get("screen_aspect") == "16_9"
    assert await client.get("keystone_vertical") == 0
    assert await client.get("pixel_adjust_h_red") == -1
    assert await client.get("pixel_adjust_pattern") == "on"


async def test_reads_gamma_and_profile_from_the_hdr10_capture(make: Factory) -> None:
    _, client = await make(fixture="hdr10")
    assert await client.get("gamma_table") == "hdr_auto"
    assert await client.get("color_profile_detected") == "bt2020_normal"
    assert await client.get("deep_black") == "on"
    assert await client.get("cms_saturation_green") == 7


async def test_writes_read_back(make: Factory) -> None:
    fake, client = await make()
    assert await client.set("gamma_table", "gamma_2_4") == "gamma_2_4"
    assert fake.state["PMGT"] == "08"
    assert await client.set("cms_saturation_blue", -12) == -12
    assert fake.state["PMSB"] == "FFF4"
    assert await client.set("keystone_vertical", 3) == 3
    assert await client.set("screen_aspect", "cinemascope") == "cinemascope"
    assert fake.state["INNA"] == "2"
    assert await client.set("ld_current", 160) == 160
    assert fake.state["PMCV"] == "00A0"


async def test_ranges_are_enforced(make: Factory) -> None:
    _, client = await make()
    with pytest.raises(JvcUnsupportedError):
        await client.set("cms_brightness_red", 31)
    with pytest.raises(JvcUnsupportedError):
        await client.set("keystone_vertical", -8)
    with pytest.raises(JvcUnsupportedError):
        await client.set("pixel_adjust_v_blue", 3)
    with pytest.raises(JvcUnsupportedError):
        await client.set("ld_current", 100)


async def test_rename_a_picture_mode(make: Factory) -> None:
    fake, client = await make()
    assert await client.set("picture_mode_name_2", "Day Time") == "Day Time"
    assert fake.state["PMU2"] == "Day Time  "  # padded to 10 characters
    for bad in ("", " Lead", "Trail ", "Eleven char", "Café"):
        with pytest.raises(JvcUnsupportedError):
            await client.set("picture_mode_name_2", bad)


async def test_save_an_installation_memory(make: Factory) -> None:
    fake, client = await make()
    await client.set("installation_mode_save", "memory_3")
    assert fake.operations == ["INMS2"]


async def test_lens_moves(make: Factory) -> None:
    fake, client = await make()
    await client.lens_step("focus_near")
    await client.lens_start("shift_up")
    await client.lens_stop("shift_up")
    assert fake.operations == ["IN1N", "INSU1", "INSU0"]
    with pytest.raises(JvcUnsupportedError):
        await client.lens_step("sideways")


@pytest.mark.parametrize(("fixture", "power"), [("standby", "0")])
async def test_lens_needs_the_projector_on(make: Factory, fixture: str, power: str) -> None:
    fake, client = await make(fixture=fixture, power=power)
    with pytest.raises(JvcPowerStateError):
        await client.lens_step("zoom_tele")
    assert fake.operations == []


async def test_read_gamma_curves(make: Factory) -> None:
    _, client = await make(fixture="sdr")  # gamma table Custom 1
    red = await client.get_gamma("red")
    assert len(red) == 256
    assert red[1] - red[0] == 256
    with pytest.raises(JvcUnsupportedError):
        await client.get_gamma("white")


async def test_gamma_curves_need_a_custom_table(make: Factory) -> None:
    _, client = await make(fixture="hdr10")  # gamma table HDR(Auto)
    with pytest.raises(JvcUnsupportedError, match="Custom gamma table"):
        await client.get_gamma("green")


async def test_screen_from_jvcs_table(make: Factory) -> None:
    fake, client = await make()
    assert await client.get("screen_adjust_data") == "mode_0"
    # With Screen Adjust off the projector ignores the screen, and the read-back says so.
    with pytest.raises(JvcWriteError):
        await client.set("screen_adjust_data", "mode_71")
    assert await client.set("screen_adjust", "on") == "on"
    assert await client.set("screen_adjust_data", "mode_71") == "mode_71"  # Stewart StudioTek 130 G3
    assert fake.state["INSA"] == "0047"
    with pytest.raises(JvcUnsupportedError):
        await client.set("screen_adjust_data", "mode_119")  # not in JVC's table
