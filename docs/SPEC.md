# JVC projector integration: build spec

Nov 7, 2026 · @pixelpusher15

## Goal and scope

Build one Home Assistant integration that fully controls and reports on JVC D-ILA projectors over the LAN control protocol, good enough to publish on GitHub and HACS. It replaces the two integrations the maintainer runs today: core `jvc_projector` (library `pyjvcprojector`) and the custom `jvc_projector_ha`. Today the dashboard takes its remote and status from one and its picture settings and signal info from the other.

- **Target hardware for testing:** JVC DLA-NZ500 on the maintainer's network. Gate every feature on the model code the projector reports.
- **Model support:** see the table below. RS, N and V models with the same model code count as the NZ or NP model they share it with.

| Level | Models | Model codes | Basis |
| --- | --- | --- | --- |
| Full, tested | NZ500 | D8A2 | JVC documents and the maintainer's projector |
| Full, untested | NZ700, NZ900, NZ800, NZ9, NZ8, NZ7, NP5 | D8A1, B8A1, B8A2, B5A1, B5A2, B5A3, B5B1 | JVC documents; needs a tester who owns one |
| Full, untested | NX9, NX7, NX5 | A2B1, A2B2, A2B3; B2A1, B2A2, B2A3 | JVC's 2018 document \[CMD18\], plus `pyjvcprojector` for values from later firmware and the B2A codes (PROTOCOL.md §7a) |
| Basic | Z1, X-series, unknown codes | A0A0, XH… | `pyjvcprojector` model codes only, no JVC document. Power, status, input, signal, light source hours, firmware and the remote. |
- **In scope:** power with the warming/cooling state machine, input, every picture setting the protocol exposes, live signal info (resolution, HDR mode, colour space, colorimetry, bit depth, link rate), laser/lamp hours, model and firmware info, the full remote key set, lens memories and installation modes, and diagnostics.
- **Out of scope:** firmware updates and anything that needs JVC's Windows calibration software. The calibration controls the protocol does expose (white balance, gamma, colour management, HDMI input level, custom gamma upload) are in scope as a later milestone, since the maintainer calibrates their projector.
- **Separate from:** the Denon integration. These are two independent repos and integrations.
- **Success:** every capability in the parity checklist below works at least as well as today, the dashboard needs nothing from the old integrations, and both can be removed.

## Quality bar for public release

Aim for the Home Assistant integration quality scale at Gold, so the integration behaves like a well-made core integration even though it ships through HACS.

- **Setup:** UI config flow (host, port defaulting to 20554, network password when the model requires one). The flow connects, reads the model code and refuses with a clear message if the password is wrong or another client holds the connection. Reconfigure flow for host and password. No options flow: HA's appropriate-polling rule keeps the polling interval out of config flows. No YAML.
- **Discovery:** JVC projectors don't announce themselves on the network reliably. Offer DHCP discovery by JVC MAC prefixes where it works; otherwise manual entry is acceptable. Done: DHCP discovery by the OUI seen on the NZ500 (PROTOCOL.md §1.4).
- **Identity:** unique ID from the projector's MAC address (or model plus serial if MAC isn't available); one device per projector.
- **Entities:** `has_entity_name: true` with translated names; picture settings as `select` entities with translated option labels; signal info and hours as diagnostic sensors; niche settings disabled by default.
- **Updates:** the projector has no push, so poll. Poll power status every 5 s whenever the projector isn't in standby, and every 10 s in standby. Cooling lasts about 12 s, so a slower poll while on would miss it when the projector is turned off with its own remote. Poll right away after HA sends a power command; poll signal info only while the projector is on; poll picture settings slowly and right after any change. All traffic goes through one serialized connection. A dashboard can ask for the settings it shows to be read now and on every poll for a while (`jvc_connect.refresh`), on top of this, never instead of it.
- **Robustness:** reject setting changes while the projector is warming, cooling or in standby with a clear error instead of sending them; retry once on a dropped connection; entities go unavailable when the projector is unreachable, and power state stays readable in standby.
- **Diagnostics:** config entry diagnostics with model code, firmware, the full state and the last raw exchanges, MAC and password redacted.
- **Translations:** `strings.json` and `translations/en.json` for every entity, option, error and service.
- **Tests:** pytest with `pytest-homeassistant-custom-component` and a fake projector (a local TCP server speaking the handshake and replaying recorded replies from the NZ500), at least 90% coverage of the library and the config flow.
- **CI:** GitHub Actions running ruff, mypy (strict for the library and the integration), pytest, `hassfest` and the HACS validation action on every push, with the tools pinned in `requirements-dev.txt` and `requirements-ha.txt`.
- **Packaging:** `hacs.json`, `manifest.json` with version, codeowners, `iot_class: local_polling`, `integration_type: device`, issue tracker link. MIT license. A README with supported models, setup, entity list and troubleshooting.

## Architecture and repo layout

Split the code in two: an async protocol library with no Home Assistant imports, and a thin integration on top. Unlike the Denon, the projector has no push channel and serves one client at a time, so the library's core job is a single serialized connection that every request waits its turn for.

Library `pyjvclink` owns the single connection, the codec and the command table. The integration sits on top; its coordinators and entities all call the one client. (The drawn diagram is in the source doc.)

The coordinators poll through the client, and entity commands go through the same client, so a key press never collides with a status poll.

**Names**: display name **JVC Connect**, domain `jvc_connect`, library `pyjvclink`, repo `pixelpusher15/jvc-connect`. Renamed from JVC Projector Link (`jvc_projector_link`) on 2026-12-05, to pair with the maintainer's Denon Connect. The domain doesn't clash with core `jvc_projector` or the custom `jvc_projector_ha` and `jvc_projectors`.

**Library responsibilities**

- Open the TCP connection, run the handshake (and the password step on models that need it), and hold an `asyncio.Lock` so exactly one request is on the wire at a time.
- Decide connection lifetime from testing on the NZ500: keep it open with a keep-alive if the projector allows it, otherwise connect per batch of requests and close promptly so the JVC app or remote software can still connect.
- Encode and decode packets: operation, reference, ACK and response, with the unit ID and terminator from the spec.
- A declarative command table (code, value map, read/write, model support, power states it's allowed in) generated from the spec, so adding a setting means adding a row.
- A client with typed `get`, `set`, `remote(key)` and `power(on/off)` methods, plus a power-state guard that refuses writes while warming, cooling or in standby.
- Model detection from the model code reference, mapping to a capability set.

**Integration responsibilities**

- Config flow, reconfigure, reauth and DHCP discovery.
- Two `DataUpdateCoordinator`s: a fast one for power and signal info, a slow one for picture settings and hours, both sharing the one client.
- Platforms: `remote`, `select`, `sensor`, `binary_sensor`, `switch`, `button`, `number`, `text`.
- Actions on the remote entity: `lens_move`, `lens_stop`, `save_installation_memory` and `get_gamma_curve` (`services.py`). The `send_command` and `refresh` services planned here weren't built: `remote.send_command` takes raw 4-hex key codes, and `homeassistant.update_entity` refreshes.
- Diagnostics and repairs (for example, a repair issue when the password is rejected).

**Repo layout**

```
jvc-connect/
  custom_components/jvc_connect/
    __init__.py  config_flow.py  const.py  coordinator.py  entity.py
    helpers.py  services.py  remote.py  select.py  sensor.py
    binary_sensor.py  switch.py  number.py  text.py  button.py
    diagnostics.py  services.yaml  strings.json  manifest.json
    translations/en.json  icons.json
    pyjvclink/   (vendored copy of lib/pyjvclink)
  lib/pyjvclink/
    connection.py  codec.py  commands.py  client.py  models.py
    errors.py  remote.py  screens.py  families.py (generated)
  scripts/
    capture.py  vendor.py  families/ (build.py and one JSON per family)
  tests/
    fixtures/nz500/   (recorded exchanges from the maintainer's projector)
    lib/  integration/  tools/
  .github/workflows/   (lint, test, hassfest, hacs)  .github/dependabot.yml
  hacs.json  pyproject.toml  requirements-dev.txt  requirements-ha.txt
  README.md  LICENSE
```

While the library is unpublished, the integration vendors it inside `custom_components/jvc_connect/` so HACS installs work without PyPI.

## Protocol summary

The projector speaks a binary command protocol over one TCP connection on port 20554, and serves one client at a time. The full command tables, key codes, encodings and sources are in the [PROTOCOL.md](PROTOCOL.md); these are the rules that shape the design.

**Connecting**

1. Open TCP to port 20554. The projector sends `PJ_OK` (or `PJ_NG` when busy: back off and retry).
2. Send `PJREQ`, or `PJREQ_` plus the password hash when a network password is set. The projector answers `PJACK`, or `PJNAK` for a wrong password.
3. Finish this within 5 s of `PJ_OK`, then send commands on the same socket.

**Password:** the NZ500 requires a network password (8 to 10 characters). It accepts `PJREQ_` + the lower-case hex SHA-256 of `password + "JVCKWPJ"`. JVC's 2021 LAN specification has the older models take the plain password padded to 16 bytes; `pyjvcprojector` tries plain first, then the hash, and caches what worked. `pyjvclink` does the same in the other order (hash first, since the NZ500 needs it), and accepts a pre-hashed value too.

**Standby control:** LAN control only works in standby when ECO Mode is Off. Read `FUEM` and raise a repair issue if ECO is on.

**Framing:** operation, reference, ACK and response packets with the unit ID and a line-feed terminator (exact bytes in PROTOCOL.md). Write each packet in a single write: a gap of 50 ms or more inside a packet makes the projector discard it. Never send the next command before the ACK for the previous one.

**One client at a time.** Both existing libraries treat a refused connection or `PJ_NG` as "someone else is connected" and retry. JVC's LAN specification confirms this: `PJ_NG` means another controller is connected, and the projector drops a connection idle for over 60 s. Confirm both on the NZ500 in milestone 1. Until then, copy `pyjvcprojector`'s policy: connect on demand, close 0.5 s after the last command, wait at least 0.75 s between connections, and serialize everything with one lock.

**Power state machine:** standby, warming (about 28 s on the NZ500), on, cooling (about 12 s), error. Both were timed on the NZ500, and `PW` keeps answering throughout. The older spec marks the warming value "reserved", but the NZ500 reports it, and JVC's NZ500 command specification lists it as "Sequence of power-on". The power command's ACK takes more than 2 s on the NZ500, which is why core's power command logs timeouts; allow at least 5 s, or treat a missing ACK as unknown and confirm by polling status.

**What is refused when**

- Picture adjustments and information references get no reply unless the projector is on; signal information also needs a signal present. Gate polling on power state and signal.
- Colour profile writes are rejected unless valid for the current picture mode; read back after every write.
- Some settings are write-only (installation mode load has no reference reply), so show them as buttons, not selects.

**Spec coverage update (2026-11-07):** JVC command and LAN specifications for the NZ900/800, NZ700/500 and the 2021 models turned up after this spec was written. They outrank the sources below where they differ. See `docs/specs/README.md`.

**Spec coverage:** The maintainer's PDF (v1.5, November 2023) covers the NZ7, NZ8, NZ9 and NP5 and describes serial framing only. The NZ500's LAN handshake, password rules and 20 remote codes come from JVC's online NZ500 manual and the two libraries; PROTOCOL.md tags each fact with its source.

## Parity summary

The new integration must cover everything both old ones expose: one row per entity and command, mapped to its protocol code, is in the [PARITY.md](PARITY.md). Treat that tab as the definition of done.

|  | Core `jvc_projector` | Custom `jvc_projector_ha` v0.1.4 |
| --- | --- | --- |
| Entities | 18 (13 of them off by default; the maintainer turned them on) | 14 (10 enabled, 4 off by default) |
| What it covers | Remote, power, status, input, light time, 7 picture selects, 6 signal sensors | Remote with 33 named buttons, power state, light time, source display, content type, colorimetry, picture mode, input, dynamic control, LD power (1 to 100), plus model, signal present and input display (off) |
| Polling | every 10 s in standby, 5 s otherwise | every 10 s |
| Used by the maintainer's dashboard and scripts | all of it | nothing |

**Bugs in the old integrations not to copy** (found in code, logs and 10 days of history)

- Core: power commands time out because the NZ500's ACK takes more than 2 s (4 to 8 timeout errors in the log).
- Core: Dynamic Control and Clear Motion Drive never get a value on the NZ500, because reading them depends on a Low Latency setting the NZ500 doesn't have.
- Core: Installation Mode is a select, but the projector can't report it, so it never has a value. Make it buttons.
- Core: HDR Processing offers `hdr10p`, which can't be written; choosing it raises an error.
- Custom: selects and the number swallow write failures and show the value they wished for.
- Custom: its README says the password hash is MD5; it's SHA-256.
- Both: they poll the same projector at the same time and fight over its single connection.

**Design choice:** one device per projector. Signal info as diagnostic sensors, picture settings as selects and numbers, with options filtered to what the current picture mode and model allow.

## New capabilities beyond the existing integrations

Two groups: fixes the dashboard needs for 1.0, and calibration controls for a later release. Full command codes are in the PARITY.md's gaps section.

**For 1.0**

| Capability | What to build | Why |
| --- | --- | --- |
| Power that reports correctly | `switch` or `media_player` power that waits out the slow ACK and confirms through status | Removes wrapper scripts that swallow the timeout errors |
| Power status with warming and cooling | Enum `sensor` with standby, warming, on, cooling and error (`PW` reference `0`, `3`, `1`, `2`, `4`), plus a power `binary_sensor` that is on while on or warming, as core does | The dashboard shows warming and cooling today through core's status sensor |
| Every picture setting readable | Picture mode, light power, Dynamic Control, Clear Motion Drive, HDR processing, anamorphic, colour profile, colour temperature, gamma, with options filtered per model and picture mode | Three of today's selects never show a value on the NZ500 |
| Installation modes | One `button` per installation memory, named from the projector's own memory names | Today a select that can never show its state |
| Richer signal info | Exact resolution and refresh rate (23.98 vs 24), HDMI input level, MaxCLL and MaxFALL, content type | Today's resolution sensor rounds to a list of 32 values |
| Remote | Every documented key, plus `num_repeats`, `delay_secs` and `hold_secs` | Today's two remotes each cover part of the list |
| Signal present | `binary_sensor`, used to gate polling and for automations | Exists only disabled in the custom integration |
| ECO mode check | Diagnostic `switch` for ECO mode, plus a repair issue when it's on, since it blocks control in standby | Neither integration warns about it |
| Raw command service | `jvc_connect.send_command` for an operation or a reference, returning the reply | Core has no raw access. Not built: `remote.send_command` takes raw 4-hex key codes. The actions that exist are `lens_move`, `lens_stop`, `save_installation_memory` and `get_gamma_curve` |

**Later milestone: calibration controls**

| Capability | Entities or services |
| --- | --- |
| White balance | Gain (R, G, B) and offset (R, G, B) as numbers, for the colour temperatures that allow it |
| Gamma | Gamma table and correction selects; picture tone, bright level and dark level per channel as numbers |
| Custom gamma | Upload and download services for the 256-point tables (Custom 1 to 3), only while the projector is on |
| Colour management | On/off switch; hue, saturation and brightness for six colours as numbers |
| Basic picture | Contrast, brightness, colour, tint |
| HDR tone mapping | HDR level, mapping level, Deep Black |
| Light output | Lens aperture and LD current as numbers |
| Lens | Focus, zoom and shift moves, lens memory load, test pattern |

All calibration writes must read back the value and show what the projector actually accepted.

## Migration from the existing integrations

Only one client can hold the projector's connection, so an old JVC integration has to be disabled, not run alongside, and a failed setup says another controller is connected. The steps for users are in the README ("Moving from another JVC integration").

**Known problem the new integration fixes:** the NZ500 often answers the power command after the core library's read timeout, so core raises an error although the projector obeys (PROTOCOL.md). JVC Connect waits for the ACK and confirms through the power status.

## Test plan, acceptance criteria and milestones

The build is done when every parity row passes on the maintainer's NZ500.

**Automated tests**

- **Codec:** encode and decode every command in the table; malformed and truncated replies; NAK and timeout handling.
- **Fake projector:** a local asyncio TCP server that speaks the handshake (with and without a password), answers references from a state dict, ACKs operations, models the warming and cooling states and their timing, refuses a second client while one is connected, and can delay a reply past the timeout to reproduce the NZ500 power behaviour.
- **Library:** request serialization under concurrent callers, power state guard, reconnect after the projector drops the connection, model detection.
- **Integration:** config flow (manual, wrong password, unreachable, already configured), reconfigure, options, entity creation per model, availability in standby, services, diagnostics redaction.

**Acceptance on real hardware**

- [ ] Every row of the parity checklist matches what the old integrations showed (captured before they were disabled), or a documented better value.
- [ ] Power on and off report success and move through warming or cooling to on or standby, with no errors in the log.
- [ ] Signal info updates within 10 seconds of a source change (SDR to HDR10, 4K to 1080p).
- [ ] Every picture setting can be changed from HA and matches the projector's on-screen menu.
- [ ] Every remote key in the list works, including the menu shortcut keys and user picture modes.
- [ ] The JVC remote app or calibration software can still connect when HA is idle (confirms the connection lifetime choice).
- [ ] Unplugging the projector's network for 2 minutes recovers on its own.
- [ ] The Home Assistant log stays free of warnings in a week of normal use.

**Milestones**

1. **Library core:** connection, handshake and auth, codec, command table, client, recorded fixtures from the NZ500. No HA code yet.
2. **Integration skeleton:** config flow, device, power, status, input, remote, diagnostics. Installable through HACS from the GitHub repo.
3. **Picture settings and signal info:** every select and sensor in the parity checklist, with power-state rules.
4. **New capabilities and services.**
5. **Discovery and polish:** DHCP discovery if workable, translations, README. (An options flow for polling was dropped: HA's appropriate-polling rule.)
6. **Switch-over:** dashboard and scripts moved, old integrations removed, version 1.0.0 tagged.

## Progress

Updated 2026-12-05.

- **Milestone 1, done.** `lib/pyjvclink` with about 120 commands, the fake projector, 92 tests at 96% coverage. Fixtures recaptured from the NZ500 on 2026-11-07 (findings in PROTOCOL.md §9).
- **Milestone 2, installed and reading live.** Config flow (user, reconfigure, reauth), status and light-time sensors, power and signal binary sensors, input select, remote, diagnostics. CI runs the library, integration, hassfest and HACS jobs; HACS is skipped while the repo is private, because its action can't read private repos.
  - Installed on the maintainer's HA on 2026-11-29 by copying the folder, since a private repo can't be installed through HACS. The old integrations stay disabled, and the maintainer's scripts use the new entities.
  - Still to try on the projector: power off and on (the maintainer asked not to power-cycle it yet), an input change and remote keys.
- **Milestone 3, installed and reading live.** No write has been tried on the projector yet.
  - Picture and signal selects; adjustment and white-balance numbers (white balance starts disabled); signal sensors (resolution, HDR, content type, colorimetry, colour space and depth, link rate, active resolution, refresh rate, MaxCLL, MaxFALL, mastering peak, LD current); installation-memory buttons named from the projector.
  - The coordinator polls only what enabled entities show. Power, input, signal and four fast keys are read every poll, the rest five at a time, and everything again after a picture mode, content or signal change. HDR-only and SDR-only commands aren't sent in the other mode, since the projector ACKs them without answering.
  - 46 integration tests at 98% coverage. On 2026-11-29 every entity read a value from the NZ500 during HDR10 playback.
  - Second batch, same day: switches (colour management, mask, lens lock, lens image pattern, screen adjust, panel alignment, high altitude, ECO mode, source display, logo, plus hide ECO and Control4 off by default); selects (installation style, aspect, SDR and HDR10 default picture modes, FILMMAKER MODE auto, off timer, back colour, menu position, language); numbers (CMS hue for six colours, SDR gamma picture tone, bright and dark level with the colour channels off by default, mask edges); a calibrator-info sensor; and a repair issue while ECO mode is on. Installation and setup values are polled one per poll. Colour temperature correction (`PMCC`) is offered only while colour temperature is Custom 1 or 2: in both recordings the projector was on, at 6500K and High Bright, and ACKed `PMCC` without answering, and its options are the presets a custom temperature starts from. That condition is inferred, not yet confirmed on the projector. 54 integration tests at 98% coverage.
- **Write speed, 2026-11-29.** The maintainer saw lag when tapping several settings. Two causes, both fixed:
  - A picture mode, content type, input or colour temperature write waited for a full re-read of every setting (10 s or more) before the service call returned, and HA queues writes to the same platform behind it. The re-read now runs in the background and covers only the picture settings.
  - Every write paused the full 1 s operation gap before reading back. Quick writes now read back after 0.25 s and retry for up to 1.5 s, or once more if the projector ignores the query; slow operations (picture mode, input, content type) keep the 1 s gap.
- **Write speed, 2026-12-01.** The maintainer still saw some lag, with no sign of waiting. The connection closed 0.5 s after the last command and the next connection had to wait 0.75 s, so a tap shortly after another paid about a second before anything was sent. The connection now stays open for 5 s after a write, so a run of taps reuses it. Not yet timed on the projector (it was in standby).
- Smoothing (`PMST`, 0..10) is now a number, grouped with Graphic mode and Enhance as MPC on the card. LD current shows as a percentage of JVC's Low (109) to High (219) preset range.
- **More controls, 2026-12-01.** Every command in \[CMD24\] is now in the library. New in HA:
  - Selects: gamma table (the choices each picture mode allows \[MAN\]), gamma correction (only while a Custom gamma table is selected), screen aspect.
  - Numbers: CMS saturation and brightness for six colours (−30..+30), keystone (−7..+7), whole-screen pixel adjust (−2..+2), LD power (0–100 % of 109..219).
  - Switches: Deep Black (HDR content only), pixel adjust pattern. Sensors: detected colour profile, horizontal frequency.
  - Text: names of the four user picture modes and five installation memories. Buttons: one lens step for each of focus, zoom and shift.
  - Actions on the remote entity: `lens_move` / `lens_stop`, `save_installation_memory`, `get_gamma_curve`.
  - Tried live with the projector on and no source, each written, read back and restored: gamma table and correction, CMS saturation and brightness, keystone, pixel adjust, pixel adjust pattern, screen aspect, LD power (writable; the Light Power preset still read High at 50 %), a picture mode name, one focus step each way, and reading the Custom 1 gamma curves (three 10-bit curves).
  - Names only take when the 10 characters follow the operation's ACK, like the gamma curves; sent inline the projector ignores them.
  - Not tried live: Deep Black (needs an HDR source), `lens_move` (a held move can't be undone exactly), `save_installation_memory` (overwrites a memory), Writing a gamma curve isn't offered: the NZ500 ACKed no upload of the identical Custom 1 red curve, sent the way \[CMD24\] describes or with the data straight after the command, and each time the curve read back unchanged.
- **Screen, 2026-12-01.** `select.…_screen` picks the screen by name from JVC's Screen Adjustment Mode Table (211 screens, `lib/pyjvclink/screens.py`). The projector ignores it while Screen adjust is off, so HA says so instead of timing out. Tried live: modes 1 and 174 read back, then restored to 0 with Screen adjust off.
- **Choices follow the content, 2026-12-01.** Picture mode offers only the modes for the current content (the Content type setting, or what the projector detected), colour temperature only those the picture mode allows, and gamma table likewise, each as the manual lists them, plus the value in use.
- **More models, 2026-12-01.** The NZ900/NZ800, NZ9/NZ8/NZ7/NP5 and NX families now get the full feature set their JVC documents describe, with their own value tables, ranges and per-model limits (`lib/pyjvclink/families.py`, generated by `scripts/families/build.py`; see PROTOCOL.md §7a). New controls they have and the NZ500 lacks: Low latency, Motion Enhance, noise reduction, Theater Optimizer (with screen size and gain on the NZ900), 8K e-shift, CMS axis on NX, six user-mode names and ten installation memories. Nothing for these families has been tried on hardware; the NX's firmware-era commands come from pyjvcprojector, not JVC.
- **Dashboard, 2026-12-01 to 2026-12-05.** The maintainer's own dashboard card, kept outside this repo, uses the new entities and the lens and memory actions.
- **Next:** selects, numbers, switches and names have been written live (see "More controls"). Still to try on the projector, reading first and restoring afterwards: an installation memory load, Deep Black and the HDR10+ levels with an HDR source, Clear Motion Drive High and Low, then a power cycle. After that, milestones 4 to 6.
- **Soundness review, 2026-12-01** (branch `review/soundness`). A review of the library, integration, family tables and docs found, and this branch fixed:
  - Connection: a cancelled request now drops the socket (its late reply used to be taken by the next request); a failed handshake closes its socket; a socket the projector closed while idle is reopened before the next request; a non-ASCII password on the 2021 scheme is an auth error; `client.close()` is final, so a write still running during unload can't reopen the connection; the name payload is logged as hex (diagnostics crashed on it).
  - Families: power status `3` is warming everywhere; NX B2A codes get the A2B model limits; no lens aperture on the NP5; mask edges on the NZ9 and NX families; NX colour profiles `12`/`22` as Pana_PQ_HL/BL; NZ9 firmware-era values from pyjvcprojector; no Russian on the NZ700/NZ500. `build.py --check` runs in CI.
  - Integration: lens step buttons only on the NZ700/NZ500; selects offer only writable values plus the current one; HDR level shows Low/Mid/High in HDR10+ (NZ700/NZ500, NZ900/NZ800); NX SDR/HDR-only settings follow the HDR status; reconfigure keeps a blank password; the ECO repair issue goes with the entry; the first full read runs in the background; `always_update=False`; duplicate screen names show the screen number.
  - CI: pinned tools in `requirements-dev.txt` and `requirements-ha.txt` (HA 2026.10.4), Dependabot, read-only permissions, library tests on Python 3.13 and 3.14, checks that `families.py` and `en.json` are current. README, PROTOCOL.md, PARITY.md and this file brought up to date.
  - Left open on purpose: lens moves, memory save and gamma curves stay on the NZ700/NZ500, although other documents list lens commands; NX gamma HDR(Auto)/Pana_PQ have no NX codes; commands not yet transcribed (OSD dark mode, 3D); no brand images; no DHCP discovery or options flow; Clear Motion Drive High/Low and the HDR10+ levels need a live check.
- **Trigger, ALLM, screens and the entity audit, 2026-12-03.**
  - Trigger output (`FUTR`) on the NZ900/NZ800 (Inst. 1..5), NZ9 family and NX (Inst. 1..10) \[CMD25; CMD21; CMD18\]; \[CMD24\] has none. ALLM (`ISAL`) on the NZ900/NZ800 \[CMD25\], which JVC added in firmware 2.00.
  - Screen select on every family, from the per-family columns of JVC's screen table \[SCR\]: NZ900/NZ800 as the NZ500, NZ9 family 0..203, NX 0..172. NP5 lens aperture −15..0 from JVC's NP5 page \[WEB-NP5\]. NZ9 Theater Optimizer level Auto(Wide) \[SPEC; LIB\]. NX aperture −15..0 from the maintainer \[OWNER\]; no JVC source gives the NX range.
  - Entity audit against HA's rules (`homeassistant/exposed_entities.py`: uncategorised switches go to voice assistants; `helpers/target.py`: area actions skip categorised entities) and what users ask for. Per-picture-mode selects and the picture switches except low latency moved to Configuration; LD power moved to the main card; refresh rate to Diagnostic. CMS numbers, keystone, pixel adjust, lens step buttons, test patterns, menu settings, LD current, link rate, DSC mode and horizontal frequency start disabled. NZ500: 78 enabled (21 main, 46 configuration, 11 diagnostic), 60 disabled. Pinned in `tests/integration/test_categories.py`. Existing installs keep their enabled state.
- **Hide picture button, 2026-12-05.** A second research pass on what JVC owners ask for (HA forum, core and custom-integration issues) found no reason to change the audit's defaults, but two NZ500 owners wanted Hide on a dashboard. `button.…_hide_picture` presses the remote's HIDE key (`RC` `731D`) on every family \[MAN; MAN-NZ900; MAN-NZ9; MAN-NX\]; there is no reference for it, so it's a button, not a switch. NZ500: 79 enabled (22 main).
- **Brand images, 2026-12-05.** `custom_components/jvc_connect/brand/` holds icon, logo and their dark and @2x versions, which HA 2026.10 serves for custom integrations (`components/brands`). After the rename: JVC's wordmark (from HA's brand images for core `jvc_projector`) over a spaced CONNECT, side by side with a divider in the logo. The CONNECT mark is shared with Denon Connect, which sets the core integrations' JVC-only icon apart. `scripts/brand.py` redraws them; `tests/tools/test_brand.py` checks sizes and transparency.
- **Renamed to JVC Connect, 2026-12-05.** Domain `jvc_connect`, display name JVC Connect, to pair with Denon Connect. Entity IDs come from the device name, so they don't change; actions move from `jvc_projector_link.*` to `jvc_connect.*`. HA treats a new domain as a new integration, so an existing install is either removed and added again or moved in place. The maintainer's was moved in place, keeping entity IDs, enabled state, Assist exposure and history.
- **Privacy pass, 2026-12-05.** No password, password hash, IP or full MAC is in the tree or any commit, and no JVC PDF was ever committed. Removed the SSH and backup details, the dashboard card's history and the maintainer's household entities from SPEC.md and PARITY.md; the README gained a migration section. The repo was renamed `pixelpusher15/jvc-connect`. Still to do when going public: tag a release, and the HACS job switches itself on.
- **Milestone 5: discovery, 2026-12-05.** DHCP discovery for MAC addresses starting `E0DADC`, JVC KENWOOD's OUI \[OUI\] and the NZ500's prefix \[LIVE\], and for projectors already set up (`registered_devices`), which updates a moved projector's address. A discovered device must greet on port 20554 before it is offered; a password it needs is asked for on the confirm step. No options flow: HA's appropriate-polling rule says the polling interval is not a config-flow field. Not tried live: the NZ500 is already set up, so on the maintainer's HA discovery can only update its address.
- **Soundness review, 2026-12-05** (branch `claude/review-soundness-2-0f20e6`), after going public. Fixed:
  - A write that finished while a poll was under way was lost when the poll ended: the poll had copied the values before the write, so the coordinator went back to the old value until the setting's turn to be read came round again (up to a minute for the slower settings). Writes made during a poll now win over it.
  - Loading an installation memory now reads every setting again, since it changes the mask, aspect, anamorphic, screen and the rest, most of which are read one per poll.
  - Reauthentication checks the MAC address, as reconfigure does, so a password for another projector now at the same address isn't stored.
  - Tests for the pre-hashed password the README offers, a device that greets with something other than `PJ_OK`, and stray frames ahead of a reply.
- **Review leftovers, 2026-12-05.** ECO mode is read for its repair issue even while its switch is disabled, so the issue clears once ECO mode is off. A reply of 64 KiB with no line end is a `JvcProtocolError` that drops the socket, not a stray `LimitOverrunError`.
- **Row-by-row check against JVC's documents, 2026-12-05.** PROTOCOL.md checked against \[CMD24\] and \[LAN24\]/\[LAN21\], and the family transcriptions against \[CMD25\], \[CMD21\] and \[CMD18\], with the check marks (operation, reference, per model) read from the PDFs rather than the text. Rows now carry the tag of the document that confirms them. Fixed:
  - The NZ700/NZ500 reports 32 sources, not the 59 of the other documents \[CMD24 Table 3-60\]: no interlaced, 3D, 120 Hz or 8K. The NZ900 and NZ9 families list their own 59.
  - The NZ900/NZ800 trigger output runs to Inst. 10; the transcription had stopped at a page break at Inst. 5 \[CMD25 Table 4-72 pp.41–42\].
  - HDR level offers Low/Mid/High in HDR Vivid (mode `19`) on the NZ900/NZ800, as in HDR10+ \[CMD25 Table 4-34; MAN-NZ900\].
  - Stale text: the NP5 aperture and the screen and NX aperture exclusions in §7a, the old libraries' "no gain support", and which NX values come from pyjvcprojector.
  - Left as the documents have them, with a note: NZ7 colour temperature Custom1 (\[CMD21\] marks it absent, the manual doesn't), NX colour profiles `12`/`22` and `24`. Can't be checked here: the pyjvcprojector values for the NX, the remote key codes.
  - \[SPEC\] Ver. 1.5 (2023, NZ9 family) was found the same day and checked the same way. Everything tagged only \[SPEC\] matches it. It confirms the NZ9-family values that rested on pyjvcprojector (picture modes `17`–`19`, HDR10 picture modes `C`/`D`, Dynamic CTRL Mode3, Graphic mode High-res2 and Off, HDR level and Theater Optimizer level Auto(Wide)), which the transcription now takes from it. It adds LD Current Value (`PMCV`, NZ9/NZ8/NZ7, 109..219 from its LD power presets) and the FILMMAKER MODE setting (`ISFS`, all four), which the NZ9 family now has.

- **Refresh settings, 2026-12-12.** The projector never reports a change made with its own remote, and the slow settings take a minute or two to come round, so the maintainer's card looked stale. `jvc_connect.refresh` targets setting entities: it reads them at once (those not already being read every poll), then on every poll for the duration, up to `SHOWN_PER_POLL` (12, about 2 to 4 s at the measured reply times) with more taking turns. A shown setting's usual turn is skipped without costing the others theirs, and the wait before the next poll shrinks by the time the shown settings took (down to 1 s), so the regular reads keep their pace. A value read while a poll is under way wins when the poll ends, as a write does. The usual polling is unchanged.

**Found since milestone 1, still open**

- [x] Does the NZ500 accept writes to `PMCV` (LD current) and `PMBK` (Deep Black)? Both are writable in the library per \[CMD24\]. `PMCV` 164 read back live; a `PMBK` write still needs an HDR source to try.
- [x] Value tables for `PMGT`, `PMGC`, `INNA` and `INP2` on the NZ500: from \[CMD24\] Tables 3-23, 3-24 and 3-51, and \[MAN\] for the pixel adjust pattern; writes read back live.
- [x] The v1.5 NZ9/8/7/NP5 command specification: found 2026-12-05 and checked (see Progress).
- [ ] The per-model key code specifications (see `docs/specs/README.md`).

## Open questions and handoff notes

**Open questions** (answer before or during milestone 1)

- [x] Final names and owner: see **Names** above. Owner is the `pixelpusher15` GitHub account.
- [ ] Does the NZ500 accept a second client while one is connected, and how long does it keep an idle connection? This decides short sessions versus a persistent one. JVC's December 2024 LAN specification answers both on paper: `PJ_NG` means connected to another controller, and the projector drops a connection idle for over 60 s. Confirm on the NZ500.
- [ ] Do the remote codes beyond the 20 in the NZ500 manual (user modes `mode-1` to `mode-10`, the menu shortcuts) do anything on the NZ500? Test each before listing it as supported. JVC's command specifications point to separate "key code specifications" for each model, which aren't in the repo yet.
- [x] Check `docs/PROTOCOL.md` row by row against the JVC command specifications, including the per-model marks that need the rendered pages. Done 2026-12-05; fixed the NZ700/NZ500 source table, the NZ900/NZ800 trigger and HDR level in HDR Vivid. What couldn't be checked is listed under the source key in `docs/PROTOCOL.md`.
- [ ] How the 0 to 100 LD Power value in the menu maps to the protocol value.
- [ ] A `media_player` entity (power, input) in addition to the remote, or not?
- [ ] Which calibration controls the maintainer wants first for the later milestone.

**Handoff notes for Claude Code**

- Done at repo setup: this doc is `docs/SPEC.md` and its two tabs are `docs/PROTOCOL.md` and `docs/PARITY.md`. Add the maintainer's PDF as `docs/specs/jvc-external-control.pdf`, and save JVC's online NZ500 manual pages on LAN control and installation settings next to it, since the PDF doesn't cover the NZ500's LAN handshake.
- Write a `CLAUDE.md` that points at those files and states the hard rules: no Home Assistant imports in the library, one connection owner with one lock, every write read back, every fact about the projector comes from the spec, the manual, PROTOCOL.md or a recorded fixture.
- **Only one client can talk to the projector.** Before any live testing, the maintainer disables both old JVC integrations (disable, don't delete). Re-enable them only if rolling back.
- Milestone 1 starts with a capture script that connects, runs every reference command the model supports and logs each exchange to `tests/fixtures/nz500/`. It sends references only. Any test that changes a setting must read it first and restore it afterwards. Never power-cycle the projector in a loop: each cycle is about 40 s of warming and cooling, and the laser is the expensive part.
- The projector's IP and network password are in the core integration's config entry in Home Assistant; get them from the maintainer rather than scanning the network, and never commit the password.
- Useful references, read for behaviour, not copied: `pyjvcprojector` on PyPI and `github.com/mjmcg/jvc_projector_ha` v0.1.4 (check both licences before reusing anything).
