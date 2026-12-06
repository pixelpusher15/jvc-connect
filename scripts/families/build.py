"""Generate lib/pyjvclink/families.py from the per-family transcriptions in this folder.

Usage, from the repository root: python scripts/families/build.py [--check]
With --check it writes nothing and fails if families.py differs from what it would write (CI runs this).

Each <family>.json was transcribed from JVC's command document and user manual for that family
(docs/specs/, sources in docs/PROTOCOL.md) and checked: every value label appears in the document,
every range quotes the manual. The tables below the sources are the deliberate exceptions, each with
its reason.
"""

import json
import pathlib
import pprint
import subprocess
import sys

docs = pathlib.Path(__file__).resolve().parent
repo = docs.parent.parent
FAMILIES = {
    "nz900_nz800": "[CMD25] JVC External Command Communication Specification Ver. 2.0, 8 Oct 2025; manual B5A-4578-21",
    "nz9_nz8_nz7_np5": "[CMD21] JVC External Command Communication Specification Ver. 1.0, 27 Jul 2021;"
    " manual B5A-3961-41",
    "nx": "[CMD18] JVC External Command Communication Specification Ver. 1.2, 9 Oct 2018; manual B5A-2809-71.\n"
    "  Content type, HDR level and processing, HDR10/SDR/HLG picture modes, Theater Optimizer, and picture\n"
    "  modes 0B and 16, colour profiles 12, 22 and 24-26, HDR value 3, anamorphic D, installation memory\n"
    "  codes 0-9 and model codes B2A1-B2A3 come from pyjvcprojector 2.0 (CS20191) [LIB]",
}

# Left out on purpose, with the reason. These are the "safe to add" calls. The transcriptions also leave out,
# for every family, commands the library offers on no model: 3D (IS3D, IS3P, ISLV, ISCA, ISS3), OSD Dark Mode
# and Brightness Sync (DSDM, DSBL), picture position and original resolution (ISPH, ISPV, PMRP, NX), panel
# alignment zone data (PR, PB) and gamma data through PM (PMDR, PMDG, PMDB; the NZ700/NZ500 reads GR/GG/GB).
SKIP = {
    # No data table for INNA in [CMD21], and the manual lists no values.
    ("nz9_nz8_nz7_np5", "screen_aspect"): "no value table",
    # Mask edges are kept: footnote (*2) of [CMD21] and [CMD18] says they need a "Custom1-3" mask, which
    # these mask tables don't have, but both manuals say Mask On hides the Top/Bottom/Left/Right ranges
    # (NZ9 manual p.84, NX manual p.66), as [CMD25] does for the NZ900. The footnote is old wording.
    # Two-byte screen size and gain with no documented encoding [CMD21].
    ("nz9_nz8_nz7_np5", "screen_size"): "no documented encoding",
    ("nz9_nz8_nz7_np5", "screen_gain"): "no documented encoding",
}
# Values left out, by code.
DROP_OPTIONS: dict[tuple[str, str], set[str]] = {}
# Values renamed, by code: the 2018 document says Custom5 / Custom6 for 12 and 22, but manual 3.50's Color
# Profile lists (p.30-32) have no Custom5/6 and have Pana_PQ_HL / Pana_PQ_BL instead, which pyjvcprojector
# gives as 12 and 22 [LIB CS20191]. Its Factory Reset text (p.71) still says "Custom1 to Custom6": check on
# hardware.
RELABEL = {("nx", "color_profile"): {"12": "pana_pq_hl", "22": "pana_pq_bl"}}
# Values added from pyjvcprojector 2.0 (CS20221) [LIB] for NZ9-family firmware newer than [CMD21]. The NZ9
# manual names these modes (FILMMAKER MODE and Frame Adapt HDR2/3 p.41, Dynamic CTRL Mode 3 p.66,
# Graphic Mode High-res 2 p.74). The Ver. 1.5 document for the NZ9 family [SPEC] has the same codes:
# picture modes 17-19 (docs/PROTOCOL.md 7.2), Dynamic CTRL 3 Mode3 (Table 4-26), Graphic mode 2 High-res2
# and F Off (Table 4-34), HDR level 6 Auto(Wide) (Table 4-35), Theater Optimizer level 6 Auto(Wide)
# (Table 4-38). As (code, key, models, writable).
EXTRA_OPTIONS = {
    ("nz9_nz8_nz7_np5", "picture_mode"): (
        ("17", "filmmaker", None, True),
        ("18", "frame_adapt_hdr2", None, True),
        ("19", "frame_adapt_hdr3", None, True),
    ),
    ("nz9_nz8_nz7_np5", "hdr10_picture_mode"): (
        ("C", "frame_adapt_hdr2", None, True),
        ("D", "frame_adapt_hdr3", None, True),
    ),
    ("nz9_nz8_nz7_np5", "dynamic_control"): (("3", "mode3", None, True),),
    ("nz9_nz8_nz7_np5", "graphic_mode"): (("2", "high_res2", None, True), ("F", "off", None, False)),
    ("nz9_nz8_nz7_np5", "hdr_level"): (("6", "auto_wide", None, True),),
    ("nz9_nz8_nz7_np5", "theater_optimizer_level"): (("6", "auto_wide", None, True),),
}
# Same as the NZ700/NZ500. Power: [CMD21] and [CMD18] call status 3 "Reserved", but the NZ500, whose
# document calls it "Sequence of power-on", reports 3 while warming [CMD24; CAP], and pyjvcprojector reads
# 3 as warming on every model [LIB].
INHERIT = {
    ("nz9_nz8_nz7_np5", "power"),
    ("nx", "power"),
}
# Only some models of the family. The NP5's aperture was limited to the NZ9/NZ8/NZ7 here while only the
# manual was known (Auto 1 / Auto 2 / Manual with no range, p.66); JVC's NP5 product page gives "Range: -15
# (stops down) to 0 (opens up)" [WEB-NP5], the same as the rest of the family, so it has no limit now.
MODELS: dict[tuple[str, str], tuple[str, ...]] = {}
# Screen numbers: the documents list INSA as Numeric with no table [CMD25; CMD21; CMD18]. JVC's Screen
# Adjustment Mode Table [SCR] has a column per family: the NZ900/NZ800 has every mode the NZ700/NZ500 has,
# the NZ9 family modes 0 to 203 and the NX modes 0 to 172 (none has 119). Older firmware may know fewer:
# the table shows the current list only, and a write is read back.
SCREENS_UP_TO = {"nz9_nz8_nz7_np5": 203, "nx": 172}
# The NX9, NX7 and NX5 also report B2A1, B2A2 and B2A3 [LIB CS20191]. [CMD18] Table 4-16 gives only A2B*,
# so every model restriction there covers its B2A twin too.
TWINS = {"A2B1": "B2A1", "A2B2": "B2A2", "A2B3": "B2A3"}
# The NZ900/NZ800 document has the same LD power presets as the NZ500 (Low 109, Mid 160, High 219)
# [CMD25 Table 4-30], which is where the NZ500 range comes from [CMD24 Table 3-28].
# The NX manual gives Aperture no range (p.50); the maintainer confirmed the NX uses the same -15..0 as the other
# families [OWNER 2026-12-03].
RANGE = {("nz900_nz800", "ld_current"): (109, 219), ("nx", "lens_aperture"): (-15, 0)}

sys.path.insert(0, str(repo / "lib"))
from pyjvclink.commands import _COMMANDS  # noqa: E402  (the NZ700/NZ500 table, before other families)
from pyjvclink.screens import SCREENS  # noqa: E402

library = {c.key: {"kind": c.kind.value, "writable": c.writable} for c in _COMMANDS}
variants: dict = {}
new: dict = {}
skipped = []


def with_twins(models):
    """A model list, with each NX code's B2A twin [LIB]."""
    return tuple(dict.fromkeys(code for model in models for code in (model, TWINS.get(model)) if code))


def options(entry):
    out = []
    for o in entry["options"]:
        out.append(
            (
                o["code"],
                o["key"],
                with_twins(o["only_models"]) if o.get("only_models") else None,
                not o.get("read_only", False),
            )
        )
    return tuple(out)


for family in FAMILIES:
    data = json.loads((docs / f"{family}.json").read_text(encoding="utf-8"))
    entries = [(k, v, False) for k, v in data["commands"].items()] + [(n["key"], n, True) for n in data["new_commands"]]
    for key, entry, is_new in entries:
        if not is_new and not entry["supported"]:
            continue
        if (family, key) in SKIP:
            skipped.append(f"{family} {key}: {SKIP[(family, key)]}")
            continue
        kind = entry.get("kind") or library[key]["kind"]
        writable = entry.get("writable", library.get(key, {}).get("writable", False))
        value_range = RANGE.get((family, key)) or (tuple(entry["value_range"]) if entry.get("value_range") else None)
        if kind == "numeric" and writable and value_range is None:
            skipped.append(f"{family} {key}: no range in the manual")
            continue
        if key in ("model", "mac_address", "software_version"):
            continue  # already on every family
        if (
            kind == "text"
            and not key.startswith(("picture_mode_name_", "installation_mode_name_"))
            and key != "calibrator_info"
        ):
            skipped.append(f"{family} {key}: text value with no documented use")
            continue
        variant = {}
        if (family, key) in INHERIT:
            variants.setdefault(key, {})[family] = variant
            continue
        if entry.get("options"):
            opts = options(entry)
            drop = DROP_OPTIONS.get((family, key), set())
            relabel = RELABEL.get((family, key), {})
            opts = tuple((c, relabel.get(c, k), m, w) for c, k, m, w in opts if c not in drop)
            extra = EXTRA_OPTIONS.get((family, key), ())
            assert not {o[0] for o in extra} & {o[0] for o in opts}, (family, key)
            variant["options"] = opts + extra
        elif (family, key) in EXTRA_OPTIONS:
            raise SystemExit(f"{family} {key}: extra values for a command without its own table")
        if key == "screen_adjust_data" and family in SCREENS_UP_TO:
            limit = SCREENS_UP_TO[family]
            variant["options"] = tuple(
                (f"{mode:04X}", f"mode_{mode}", None, True) for mode, _, _ in SCREENS if mode <= limit
            )
        if value_range is not None:
            variant["value_range"] = value_range
        models = MODELS.get((family, key)) or entry.get("only_models")
        if models:
            variant["models"] = with_twins(models)
        if is_new:
            spec = new.setdefault(
                key,
                {
                    "code": entry["code"],
                    "kind": kind,
                    "readable": entry.get("readable", True),
                    "writable": writable,
                    "variants": {},
                },
            )
            assert spec["code"] == entry["code"], (key, spec["code"], entry["code"])
            spec["variants"][family] = variant
        else:
            variants.setdefault(key, {})[family] = variant

header = (
    '''"""Command support for the families beyond the NZ700/NZ500. Generated: do not edit by hand.

Sources, one per family (docs/PROTOCOL.md):
'''
    + "".join(f"- {f}: {s}\n" for f, s in FAMILIES.items())
    + """
VARIANTS maps a library command key to, per family, how that family differs: "options" as
(code, key, model codes or None, writable), "value_range", and "models" when only some models have
it. A family listed with {} has the command exactly as the NZ700/NZ500 does. NEW holds commands the
NZ700/NZ500 doesn't have.

Left out on purpose:
"""
    + "".join(f"- {s}\n" for s in skipped)
    + '''"""

from __future__ import annotations

from typing import Any

'''
)
body = (
    "VARIANTS: dict[str, dict[str, dict[str, Any]]] = " + pprint.pformat(variants, width=110, sort_dicts=True) + "\n\n"
)
body += "NEW: dict[str, dict[str, Any]] = " + pprint.pformat(new, width=110, sort_dicts=True) + "\n"
target = repo / "lib" / "pyjvclink" / "families.py"
formatted = subprocess.run(
    [sys.executable, "-m", "ruff", "format", "--stdin-filename", str(target), "-"],
    input=(header + body).encode("utf-8"),
    capture_output=True,
    check=True,
).stdout
if "--check" in sys.argv[1:]:
    if target.read_bytes().replace(b"\r\n", b"\n") != formatted.replace(b"\r\n", b"\n"):
        raise SystemExit("lib/pyjvclink/families.py is stale: run python scripts/families/build.py")
    print("lib/pyjvclink/families.py matches the transcriptions.")
else:
    target.write_bytes(formatted)
    print(len(variants), "commands with family support,", len(new), "new commands,", len(skipped), "skipped")
    for s in skipped:
        print("  skip", s)
