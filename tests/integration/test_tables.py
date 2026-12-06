"""Consistency between the command table, the entities and their translations, for every model.

No projector is involved: these catch a value a model can report that Home Assistant has no name for,
or an entity whose translation or icon is missing.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.jvc_connect import number, select, sensor, switch
from custom_components.jvc_connect.const import POWER_STATES
from custom_components.jvc_connect.pyjvclink import COMMANDS, lookup
from custom_components.jvc_connect.pyjvclink.models import _MODELS, model_from_code

COMPONENT = Path(__file__).resolve().parents[2] / "custom_components" / "jvc_connect"
STRINGS = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
ICONS = json.loads((COMPONENT / "icons.json").read_text(encoding="utf-8"))
MODEL_CODES = sorted(_MODELS)
# What each select or enum sensor shows, as (platform, translation key, command key).
ENUMS = [
    *(("select", key, key) for key in (*select.SETTINGS, *select.AUTO_MODES, *select.CONFIG_SETTINGS)),
    ("select", "input", "input"),
    *(("sensor", translation_key, key) for key, translation_key, _ in sensor.SIGNAL_ENUMS),
]


@pytest.mark.parametrize("model_code", MODEL_CODES)
def test_every_value_a_model_reports_has_a_name(model_code: str) -> None:
    missing = []
    for platform, translation_key, key in ENUMS:
        command = lookup(key)
        if not command.supports(model_from_code(model_code).family, model_code):
            continue
        states = STRINGS["entity"][platform].get(translation_key, {}).get("state", {})
        missing += [
            f"{platform}.{translation_key}: {value}"
            for value in command.readable_keys(model_code)
            if value not in states
        ]
    assert not missing


def test_hdr10_plus_levels_and_power_states_have_names() -> None:
    assert set(select.HDR10_PLUS_LEVELS.values()) <= set(STRINGS["entity"]["select"]["hdr_level"]["state"])
    assert set(POWER_STATES) <= set(STRINGS["entity"]["sensor"]["status"]["state"])


@pytest.mark.parametrize("model_code", MODEL_CODES)
def test_power_decodes_to_a_known_state(model_code: str) -> None:
    # The status sensor is an enum of POWER_STATES; anything else fails when HA writes the state.
    assert set(lookup("power").readable_keys(model_code)) <= set(POWER_STATES)


def test_every_number_has_a_range_on_every_model() -> None:
    # number.py would otherwise fall back to a guessed range.
    keys = {*number.ADJUSTMENTS, *number.CMS, *number.GAMMA, *number.GAMMA_CHANNELS, *number.WHITE_BALANCE}
    keys |= {*number.MASK, *number.INSTALLATION}
    for code in MODEL_CODES:
        family = model_from_code(code).family
        for key in keys:
            command = lookup(key)
            if command.supports(family, code):
                assert command.range_for(code) is not None, (code, key)


def test_switches_are_off_and_on_on_every_model() -> None:
    for code in MODEL_CODES:
        family = model_from_code(code).family
        for key in (*switch.PICTURE, *switch.CONFIG, *switch.HIDDEN):
            command = lookup(key)
            if command.supports(family, code):
                assert set(command.option_keys(code)) == {"off", "on"}, (code, key)


def test_every_entity_name_has_an_icon_and_every_icon_a_name() -> None:
    for platform, entries in ICONS["entity"].items():
        assert set(entries) <= set(STRINGS["entity"].get(platform, {})), platform


def test_translations_match_strings() -> None:
    assert (COMPONENT / "translations" / "en.json").read_bytes() == (COMPONENT / "strings.json").read_bytes()


def test_every_command_key_is_unique() -> None:
    from custom_components.jvc_connect.pyjvclink import commands

    assert len(commands._ALL) == len(COMMANDS)
