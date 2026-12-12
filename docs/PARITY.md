# JVC projector parity checklist

Target: a new integration that matches or beats both of these:

- **Core `jvc_projector`**: HA `dev` branch, pyjvcprojector 2.1.1, codeowner @SteveEasley.
- **Custom `jvc_projector_ha`**: https://github.com/mjmcg/jvc\_projector\_ha **v0.1.4** (HACS; HEAD 850aca6; vendors a forked pyjvcprojector 1.1.2).

The maintainer's unit: DLA-NZ500, model code D8A2, spec family CS20242. Protocol details and source tags (\[SPEC\], \[MAN\], \[LIB\], \[CORE\], \[CUST\], \[LIVE\]) are defined in [PROTOCOL.md](PROTOCOL.md).

Status as of 2026-12-01: each row in §1 and §3 says **Done** with the entity that covers it, or why it is still a gap. Entity IDs are shortened, as in `sensor.…_status`; on the NZ500 the `…` is `jvc_dla_nz500`.

## 0. What the old integrations create

Observed on the maintainer's HA with both integrations loaded against the NZ500 \[LIVE\]. The custom integration was installed after the projector's last use, so its controls have no live track record.

**The entity-id prefixes are not what the names suggest.** Registry `platform` field \[LIVE\]:

| Entity ids | Owner |
| --- | --- |
| `select.jvc_projector_*` and `sensor.jvc_projector_resolution/hdr/color_space/colorimetry/color_depth/link_rate` | **core `jvc_projector`**. The prefix comes from core's hard-coded device name `"JVC Projector"` at creation \[CORE entity.py `name=NAME`\]. |
| `remote.<device>`, `sensor.<device>_status`, `select.<device>_input`, `sensor.<device>_light_time` | also **core**, named from the device |
| `*_<device>_projector_*`, `binary_sensor.jvc_projector_power`, `binary_sensor.jvc_projector_signal_present`, `sensor.jvc_projector_input_display`, `sensor.jvc_projector_model` | **custom `jvc_projector_ha`** |

In the tables below `<device>` was `home_theater_jvc_nz500`.

### Core `jvc_projector`: 18 entities

| entity\_id | Domain | Name | Example state | Attributes / options | entity\_category | Disabled by default (code) |
| --- | --- | --- | --- | --- | --- | --- |
| remote.home\_theater\_jvc\_nz500 | remote | (device name) | off | supported\_features 0 | — | no |
| binary\_sensor.home\_theater\_jvc\_nz500\_power | binary\_sensor | Power | off | — | — | no |
| select.home\_theater\_jvc\_nz500\_input | select | Input | hdmi2 | hdmi1, hdmi2 | — | no |
| sensor.home\_theater\_jvc\_nz500\_status | sensor (enum) | Status | standby | standby, on, cooling, warming, error | — | no |
| sensor.home\_theater\_jvc\_nz500\_light\_time | sensor (duration, h) | Light Time | 485 | unit h; display precision 2 | diagnostic | no |
| select.jvc\_projector\_picture\_mode | select | Picture Mode | unknown (seen: natural, frame\_adapt\_hdr) | cinema, natural, frame\_adapt\_hdr, sdr\_1, sdr\_2, hdr1, hdr2, hlg, hdr10p, filmmaker\_mode, frame\_adapt\_hdr2, vivid | — | **yes** (user enabled) |
| select.jvc\_projector\_light\_power | select | Light Power | unknown (seen: high) | low, high, mid | — | yes |
| select.jvc\_projector\_dynamic\_control | select | Dynamic Control | unknown (**never had a value**) | off, low, high, balanced | — | yes |
| select.jvc\_projector\_hdr\_processing | select | HDR Processing | unknown (seen: frame\_by\_frame) | hdr10p, static, frame\_by\_frame, scene\_by\_scene | — | yes |
| select.jvc\_projector\_clear\_motion\_drive | select | Clear Motion Drive | unknown (**never had a value**) | off, high, low | — | yes |
| select.jvc\_projector\_anamorphic | select | Anamorphic | unknown (seen: off) | off, a, b, c, d | — | yes |
| select.jvc\_projector\_installation\_mode | select | Installation Mode | unknown (**never had a value**) | memory-1 … memory-5 | — | yes |
| sensor.jvc\_projector\_resolution | sensor (enum) | Resolution | unknown (seen: 4k-3840-24, 4k-3840-60, 1080p-60, no-signal) | 32 options (CS20242 IFIS subset) | diagnostic | yes |
| sensor.jvc\_projector\_hdr | sensor (enum) | HDR | unknown (seen: smpte-st-2084, sdr, none) | sdr, hdr, smpte-st-2084, hybrid-log, hdr10p, none | diagnostic | yes |
| sensor.jvc\_projector\_color\_space | sensor (enum) | Color Space | unknown (seen: ycbcr-422, ycbcr-444, rgb) | rgb, ycbcr-422, ycbcr-444, ycbcr-420 | diagnostic | yes |
| sensor.jvc\_projector\_colorimetry | sensor (enum) | Colorimetry | unknown (seen: bt-2020-non-constant-luminance, bt-709, no-data) | 13 options (no-data … dci-p3-theater) | diagnostic | yes |
| sensor.jvc\_projector\_color\_depth | sensor (enum) | Color Depth | unknown (seen: 12-bit, 8-bit) | 8-bit, 10-bit, 12-bit | diagnostic | yes |
| sensor.jvc\_projector\_link\_rate | sensor (enum) | Link Rate | unknown (seen: **only** disable) | disable, 3-gbps-3-lanes, 6-gbps-3-lanes, 6-gbps-4-lanes, 8-gbps-4-lanes, 10-gbps-4-lanes | diagnostic | yes |

Notes on the core table:

- All 18 are currently enabled; `disabled_by: null` \[LIVE\].
- The "unknown" states are because the projector is in standby. "Seen" values come from 10-day recorder history \[LIVE\].
- Defined in code but **not created on NZ500**, because `supports()` is false for CS20242:
  - `select motion_enhance` (PMME)
  - `switch low_latency_mode` (PMLL)
  - `switch eshift` (PMUS)
  - Deprecated `sensor hdr_processing` and `sensor picture_mode` are only kept if they are already registered \[CORE select.py, switch.py, sensor.py\].

### Custom `jvc_projector_ha`: 14 entities

| entity\_id | Domain | Name | Example state | Attributes / options | entity\_category | Disabled by default |
| --- | --- | --- | --- | --- | --- | --- |
| remote.home\_theater\_jvc\_nz500\_projector | remote | (device name) | off | supported\_features 4 (ACTIVITY); activity\_list = 33 buttons (standby, on, menu, up, down, left, right, ok, back, mpc, hide, info, input, advanced\_menu, picture\_mode, color\_profile, lens\_control, setting\_memory, gamma\_settings, cmd, mode\_1–3, hdmi\_1, hdmi\_2, lens\_ap, anamo, gamma, color\_temp, 3d\_format, pic\_adj, natural, cinema); current\_activity null | — | no |
| sensor.home\_theater\_jvc\_nz500\_projector\_power\_state | sensor (enum) | Power State | standby | on, standby, warming, cooling, error | diagnostic | no |
| sensor.home\_theater\_jvc\_nz500\_projector\_light\_source\_time | sensor (duration, h) | Light Source Time | unknown (always unknown when not on) | unit h | diagnostic | no |
| sensor.home\_theater\_jvc\_nz500\_projector\_source\_display | sensor (enum) | Source Display | unknown | 32 options: "No Signal", "Out of Range", "480p" … "4k(3840)24" … "WQHD60" | diagnostic | no |
| sensor.home\_theater\_jvc\_nz500\_projector\_content\_type | sensor (enum) | Content Type | unknown | sdr, hdr10+, hdr10, hlg (from **PMAT**) | diagnostic | no |
| sensor.home\_theater\_jvc\_nz500\_projector\_colorimetry | sensor (enum) | Colorimetry | unknown | no\_data, bt601, bt709, xvycc601, xvycc709, sycc601, adobe\_ycc601, adobe\_rgb, bt2020(constant\_luminance), bt2020(non-constant\_luminance), srgb, dci\_p3\_d65, dci\_p3\_theater | diagnostic | no |
| select.home\_theater\_jvc\_nz500\_projector\_picture\_mode | select | Picture Mode | unavailable (projector off) | cinema, natural, frame\_adapt\_hdr, sdr1, sdr2, hdr1, hdr2, hlg, hdr10+, filmmaker, frame\_adapt\_hdr2, vivid (filtered by content type) | **config** | no |
| select.home\_theater\_jvc\_nz500\_projector\_input | select | Input | unavailable | hdmi1, hdmi2 | config | no |
| select.home\_theater\_jvc\_nz500\_projector\_dynamic\_control | select | Dynamic Control | unavailable | off, low, high, balanced | config | no |
| number.home\_theater\_jvc\_nz500\_projector\_ld\_power | number | LD Power | unavailable | min 1, max 100, step 1, mode auto | config | no |
| binary\_sensor.jvc\_projector\_power | binary\_sensor (power) | Power | (no state; disabled) | — | diagnostic | **yes** |
| binary\_sensor.jvc\_projector\_signal\_present | binary\_sensor (connectivity) | Signal Present | (disabled) | — | diagnostic | yes |
| sensor.jvc\_projector\_input\_display | sensor (enum) | Input Display | (disabled) | hdmi1, hdmi2 (IFIN) | diagnostic | yes |
| sensor.jvc\_projector\_model | sensor | Model | (disabled) | — | diagnostic | yes |

Entity counts:

| Integration | Total | Enabled | Disabled |
| --- | --- | --- | --- |
| Core | 18 | 18 | 0 |
| Custom | 14 | 10 | 4 |

The custom README also lists an "LD Current Value" sensor, which does not exist in the code (only the LD Power number does).

---

## 1. Parity checklist

Columns: Capability | Core `jvc_projector` | `jvc_projector_ha` | Protocol source | Notes (gating, polling, bugs).

### 1.1 Power / status

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Power on/off | `remote.turn_on/turn_off` → `PW1`/`PW0`, then sleep 1 s and refresh | `remote.turn_on/turn_off` → `PW1`/`PW0` (under command\_lock, 0.75 s guard), then 0.3 s and refresh; also RC `7305`/`7306` via send\_command `on`/`standby` | `PW` op; RC 7305/7306 | **Core bug \[LIVE\]:** PW op uses the 2 s default read timeout, and the NZ500 often ACKs later. That raises `JvcProjectorReadWriteTimeoutError` (4–8 occurrences in the system log); the maintainer works around it with a fire-and-forget script. New integration: long PW timeout (≥ 10 s) and confirm by polling. Neither offers a `switch`/`media_player`-style power entity. **Done:** `remote.turn_on`/`turn_off` allow the slow ACK, then confirm by polling status until on or standby. |
| Power state (5-state) | `sensor.home_theater_jvc_nz500_status` (enum standby/on/cooling/warming/error) | `sensor.…_power_state` (enum, diagnostic) | `PW` ref (`0`..`4`) | Spec calls `3` "Reserved"; NZ500 reports it as warming \[LIVE history: \~30 s warming, \~9 s cooling per cycle\]. **Done:** `sensor.…_status`. |
| Is-on boolean | `binary_sensor.…_power` (on or warming); `remote` is\_on | `binary_sensor.jvc_projector_power` (disabled); `remote` is\_on | `PW` | **Done:** `binary_sensor.…_power` (on or warming); `remote` is\_on. |
| Signal present | — (polled `SC` internally, no entity) | `binary_sensor.jvc_projector_signal_present` (disabled) | `SC` ref | `SC` gets no reply unless powered on \[SPEC §4.8\]. **Done:** `binary_sensor.…_signal`. |
| Availability semantics | Coordinator entities go unavailable only on UpdateFailed (12 timeout retries); selects stay available in standby (state unknown) | Selects and number are `available` only when `PW` = on | — | Pick one deliberately. Custom's "unavailable when off" blocks pre-setting values. **Done:** status, power, remote and light time stay available in standby; settings and signal entities are unavailable unless the projector is on and the setting applies to the content, since the projector doesn't answer them. |
| Poll interval | 10 s in standby, 5 s otherwise | 10 s fixed | — | Core polls **only commands with enabled entities** (`async_contexts`). Custom polls a fixed list. **Done:** 5 s outside standby, 10 s in standby; only what enabled entities show, the slow settings a few per poll. `jvc_connect.refresh` reads the settings a dashboard shows on every poll as well, for as long as it asks. |
| Connection model | pyjvcprojector: on-demand socket, closed 0.5 s after last cmd, ≥ 0.75 s between connects, lock-serialised, 1 s gap after ops | Connect → NULL test → poll → always disconnect; remote ops keep socket 2 s | §1.3 protocol doc | **Both run at once against one projector \[LIVE\]**, contending for the single control session. **Done:** one connection and one lock; closes 0.5 s after the last command, 5 s after an operation. |
| Error/emergency surfacing | status = error | power\_state = error | `PW`=`4` | Neither exposes error details; the spec has no error-code command. **Done:** status = error. |

### 1.2 Input / signal info

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Input select | `select.home_theater_jvc_nz500_input` (hdmi1/hdmi2) | `select.…_projector_input` (config) | `IP` op/ref `6`/`7` | Op timeout 10 s \[LIB\]. Core polls `IP` when on. Custom polls `IP` with `PW` but stops if not on. **Done:** `select.…_input`. |
| Input display (actual) | — | `sensor.jvc_projector_input_display` (disabled) | `IFIN` | Not done: `IFIN` is in the library, no entity; the input select shows the same. |
| Resolution / source | `sensor.jvc_projector_resolution` (32 slugs) | `sensor.…_source_display` (32 display strings) | `IFIS` | Custom forces "No Signal" when standby/cooling. Custom option strings contain spaces/parentheses/capitals ("4k(3840)24"), which is not HA-translation-key compliant. Core translation has 64 keys (superset). **Done:** `sensor.…_resolution`, with translated labels. |
| HDR / EOTF | `sensor.jvc_projector_hdr` | — | `IFHR` | \[LIVE\] smpte-st-2084, sdr, none. **Done:** `sensor.…_hdr`. |
| Content type (auto-detected) | — | `sensor.…_content_type` (PMAT) | `PMAT` (ref only) | Custom also uses it to filter picture-mode options. **Done:** `sensor.…_detected_content_type`; it also filters the picture-mode choices. |
| Content type setting | — | — | `PMCT` op/ref | In pyjvcprojector (ContentType) but no entity anywhere. **Done:** `select.…_content_type`. |
| Color space | `sensor.jvc_projector_color_space` | — | `IFXV` | **Done:** `sensor.…_color_space`. |
| Colorimetry | `sensor.jvc_projector_colorimetry` | `sensor.…_colorimetry` | `IFCM` | **Custom bug:** translation keys (`bt2020_cl`, `bt2020_ncl`) do not match the emitted values (`bt2020(constant_luminance)` …); custom forces `no_data` when off. **Done:** `sensor.…_colorimetry`. |
| Color depth | `sensor.jvc_projector_color_depth` | — | `IFDC` | **Done:** `sensor.…_color_depth`. |
| Link rate (TMDS/FRL) | `sensor.jvc_connect_rate` | — | `IFLR` | \[LIVE\] always "disable" = TMDS. **Done:** `sensor.…_link_rate`. |
| DSC mode | — | — | `IFDS` | lib: CS20241/221 only. **Done** on the NZ900/NZ800 and NZ9 families: `sensor.…_dsc_mode`. Not on the NZ500. |
| Exact H/V resolution | — | — | `IFRH`/`IFRV` | **Done:** `sensor.…_active_resolution`, such as 3840×2160. |
| Exact H/V frequency (e.g. 23.976) | — | — | `IFFH`/`IFFV` (×100) | **Done 2026-12-01:** `sensor.…_refresh_rate` (IFFV) and `sensor.…_horizontal_frequency` (IFFH) |
| MaxCLL / MaxFALL | — | — | `IFMC`/`IFMF` | **Done:** `sensor.…_maxcll`, `sensor.…_maxfall`, plus `sensor.…_max_mastering_luminance` (`IFMD`). |
| Auto color profile | — | — | `PMAF` (ref only) | **Done 2026-12-01:** `sensor.…_detected_color_profile` |
| Signal-loss handling | Clears signal-derived state on `SC` → none; keeps LightTime/Version | Values just stop updating | — | **Done:** signal entities go unavailable without a signal; resolution shows no signal. |

### 1.3 Picture settings

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Picture mode | `select.jvc_projector_picture_mode` (12 options, snake\_case) | `select.…_picture_mode` (12; filtered by PMAT content type) | `PMPM` (2-char) | **Core concern (dev strings.json):** `select.picture_mode` translations list only frame\_adapt\_hdr/2/3, hdr1, hdr10, hdr10\_ll, hdr2, last\_setting, pana\_pq, user\_4–6. They miss cinema, natural, sdr\_1, sdr\_2, hlg, hdr10p, filmmaker\_mode, vivid, so raw keys may show in the UI (UNVERIFIED in UI). Custom `select_option` swallows errors and timeouts (logs only, no exception). **Done:** `select.…_picture_mode`, choices for the current content on the NZ700/NZ500, user mode names as an attribute, writes read back. |
| Picture mode shortcuts | remote `picture-mode`, `natural`, `cinema`, `mode-1`..`mode-10` | remote `picture_mode`, `natural`, `cinema`, `mode_1`..`mode_3` | RC 73F4/736A/7368/73D8… | MODE codes are not in the NZ500 manual's key table, so their NZ500 effect is unverified. **Done:** the remote sends `picture-mode`, `natural`, `cinema` and `mode-1`..`mode-10`. |
| Per-content default picture mode | — | — | `ISHD`, `ISS2` (NZ500), `ISHL`/`ISS3` (others) | **Done:** `select.…_sdr_picture_mode`, `select.…_hdr10_picture_mode`, and `select.…_hlg_picture_mode` on families with `ISHL`. |
| FILMMAKER MODE auto-switch | — | — | `ISFS` | **Done:** `select.…_filmmaker_mode_auto`. |
| Light power preset | `select.jvc_projector_light_power` (low/high/mid) | — | `PMLP` | \[LIVE\] high. **Done:** `select.…_light_power`. |
| LD power (continuous) | — | `number.…_ld_power` 1–100 (maps 109..219) | `PMCV` | **Done 2026-12-01:** `number.…_ld_power` 0–100 % of 109..219; writes read back live. That the menu's 0–100 matches is inferred from the presets, not confirmed |
| Dynamic control | `select.jvc_projector_dynamic_control` | `select.…_dynamic_control` | `PMDC` | **Core bug \[LIVE, code\]:** `DynamicControl.depends = {LowLatencyMode: off}`, but CS20242 has no `PMLL`. The dependency is therefore never satisfied, so core **never polls PMDC on NZ500** (state never set in 10 days; writes still work). Custom polls it. **Done:** `select.…_dynamic_control`, polled with no Low latency dependency. |
| Clear Motion Drive | `select.jvc_projector_clear_motion_drive` (off/high/low) | — | `PMCM` (NZ500 `0`/`6`/`7`) | **Same core bug:** never polled on NZ500 \[LIVE never had a value\]. **Done:** `select.…_clear_motion_drive`, polled. High and Low use the ASCII codes `6`/`7` (PROTOCOL.md §7.3) and need a live check. |
| HDR processing | `select.jvc_projector_hdr_processing` | — | `PMHP` | Options come from the read map and include `hdr10p`, but the CS20242 write map lacks `0`. **Selecting hdr10p raises CommandError.** Polled only with HDR input (depends on IFHR). \[LIVE\] frame\_by\_frame. **Done:** `select.…_hdr_processing`; HDR10+ shows while in use but isn't offered. |
| HDR level / Quantizer | — | — | `PMHL` | **Done:** `select.…_hdr_level`; Low/Mid/High while the picture mode is HDR10+ \[CMD24 Table 3-30\]. |
| Color profile | — (remote key only) | — (remote key only) | `PMPR` | **Done:** `select.…_color_profile`; picture-mode-dependent acceptance \[SPEC (\*1)\], writes read back. |
| Color temp / correction | — (remote key `color-temp`) | — | `PMCL`/`PMCC` | **Done:** `select.…_color_temperature` and `select.…_color_temperature_correction` (offered only while it applies). |
| Gamma table / correction | — (remote keys) | — | `PMGT`/`PMGC` | **Done 2026-12-01:** `select.…_gamma_table` (choices per picture mode \[MAN\]) and `select.…_gamma_correction` (Custom tables only); writes read back live. Curves: `jvc_connect.get_gamma_curve` (read only; the NZ500 didn't take an upload \[LIVE\]) |
| Graphic mode (MPC) | — (remote `mpc`) | — | `PMGM` (NZ500 High/Low/Off) | **Done:** `select.…_graphic_mode`. |
| Low latency | (switch exists but not on NZ500) | — | `PMLL` | **Done** on families that have it: `switch.…_low_latency`. Not CS20242. |
| E-shift | (switch exists but not on NZ500) | — | `PMUS` | **Done** on families that have it: `switch.…_eshift`. Not on NZ500. |
| Motion enhance | (select exists but not on NZ500) | — | `PMME` | **Done** on families that have it: `select.…_motion_enhance`. Not CS20242. |
| Deep Black | — | — | `PMBK` (lib CS20241 only) | **Added 2026-12-01:** `switch.…_deep_black` (HDR content only); write not yet tried live |
| Mask | — | — | `ISMA` (+ `ISML/R/T/B`) | **Done:** `switch.…_mask` and `number.…_mask_top/bottom/left/right` (edges apply while Mask is On). |
| Aspect | — | — | `ISAS` | **Done:** `select.…_aspect`. |
| HDMI input level | — | — | `ISIL` | **Done:** `select.…_hdmi_input_level`. |
| HDMI color space | — | — | `ISHS` | **Done:** `select.…_hdmi_color_space`. |

### 1.4 Lens / installation

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Installation mode (lens memory) | `select.jvc_projector_installation_mode` (memory-1..5) | — | `INML` op (60 s timeout in lib) | **Spec: INML has no reference** (PDF p.28). \[LIVE\] the select never had a value, and each poll probably burns a 2 s timeout. New integration: write-only select/buttons plus an "assumed state" for the last loaded memory. **Done:** `button.…_installation_memory_1`..`5` (10 on other families), each with its `memory_name`; no assumed state. |
| Anamorphic | `select.jvc_projector_anamorphic` (off/a/b/c/d) | — (remote `anamo`) | `INVS` | \[LIVE\] off. **Done:** `select.…_anamorphic`. |
| Lens control (focus/zoom/shift) | — (remote `lens-control` opens the menu) | — (same) | `INFN`/`INFF`/`INZT`/`INZW`/`INSL`/`INSR`/`INSU`/`INSD` (start/stop), `IN1x` (one shot) | **Done 2026-12-01:** `button.…_lens_*` one-step buttons (ACKed live), `jvc_connect.lens_move` / `lens_stop` for continuous moves (not tried live) |
| Lens aperture | — (remote `lens-aperture`) | — (`lens_ap`) | `PMLA` numeric (−15..0 on NZ500) | **Done:** `number.…_lens_aperture` (−15..0). |
| Installation style, keystone, screen adjust, pixel adjust, lens lock, image pattern, high altitude | — | — | `INIS`, `INKV`, `INSA/INSC`, `INXR…`, `INLL`, `INIP`, `INHA` | **Done 2026-12-01:** keystone, pixel adjust and its pattern, screen aspect, plus the earlier style, screen adjust, lens lock, image pattern and high altitude. Writes read back live. Screen (`INSA`): `select.…_screen`, JVC's screen list by name \[SCR\] |
| Installation mode names | — | — | `INM1..INMA` (ref) | **Done:** `text.…_installation_memory_N_name`, also shown on the memory buttons. |
| Trigger | — | — | `FUTR` (not CS20242 in lib) | Done for NZ900/NZ800, NZ9 family and NX (Trigger output select) \[CMD25; CMD21; CMD18\]. \[CMD24\] has no `FUTR`, so none on the NZ700/NZ500. |

### 1.5 Remote keys

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| `remote.send_command` | 37 named commands (menu, up, down, left, right, ok, back, mpc, hide, info, input, cmd, advanced-menu, picture-mode, color-profile, lens-control, setting-memory, gamma-settings, hdmi1, hdmi2, mode-1..mode-10, gamma, natural, cinema, color-temp, anamorphic, lens-aperture, 3d-format). `_` accepted for `-`; legacy `anamo`, `lens_ap`. Unknown names raise HomeAssistantError. | 33 named buttons (see activity\_list), plus `REMOTE_*` names, plus **raw 4-hex codes** | `RC` + 4 hex | Core lacks standby/on/picture-adjust keys. Custom lacks mode-4..10. Neither supports `num_repeats`/`delay_secs`/`hold_secs` (core ignores kwargs). **Done:** 40 named keys, `_` for `-`, the legacy names, raw 4-hex codes, `num_repeats` and `delay_secs`. `hold_secs` is refused: the protocol has no press-and-hold. |
| Activities | — (supported\_features 0) | `RemoteEntityFeature.ACTIVITY`; `turn_on(activity=X)` sends key X; current\_activity = last key | — | Custom misuses activities as a key-press hack. Not done on purpose: keys go through `send_command`. |
| Services | none beyond remote | `services.yaml` declares `info` and `send_command` under its domain, but **no services are registered in code** (doc-only) | — | **Done:** `lens_move`, `lens_stop`, `save_installation_memory`, `get_gamma_curve` on the remote entity. |
| Lovelace card | — | `lovelace/jvc_remote_card.yaml` example | — | Not part of the integration: the maintainer's theater remote card is separate. |
| IR A/B custom code | — | — | `SU RC 0/1` (0x73/0x63) | Gap: `SU RC` isn't in the library; keys are sent with the A code (`73`). |

### 1.6 Maintenance info

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Light source hours | `sensor.home_theater_jvc_nz500_light_time` (duration h, diagnostic; keeps last value in standby; \[LIVE\] 485) | `sensor.…_light_source_time` (unknown whenever not on) | `IFLT` (hex) | Core polls it only when on, but caches. **Done:** `sensor.…_light_source_time`, read while on, keeps its last value in standby. |
| Software version | Device registry `sw_version` from `IFSV` (fetched once while on). \[LIVE\] `"1.02  "`: trailing spaces not stripped | Never populated (`device._version` never set) → null | `IFSV` (6 chars) | **Done:** device `sw_version` from `IFSV`, trimmed ("1.02"). |
| Model | Device registry model = `D8A2` | Device model "DLA-NZ500" (MODEL\_MAPPING; maps B8A2 to NZ900 by mistake); `sensor.jvc_projector_model` (disabled) | `MD` | **Done:** device model "DLA-NZ500", model ID `D8A2`. |
| MAC | unique\_id + `CONNECTION_NETWORK_MAC` | same | `LSMA` | **Done:** unique ID and device connection. |
| ECO mode / off timer / hide eco | — | — | `FUEM`/`FUOT`/`FUHE` (lib has them) | ECO must be Off for LAN in standby \[MAN\]. A diagnostic/repair warning would help. **Done:** `switch.…_eco_mode` with a repair issue while on, `select.…_off_timer`, `switch.…_hide_eco` (disabled by default). |
| Network settings | — | — | `LS DS/IP/SM/DG/PT` refs | Gap: `LS` settings aren't shown; diagnostics zero their replies. |
| Diagnostics download | — (no diagnostics.py) | — | — | **Done:** model, firmware, state, names and recent packets, with host, password and MAC redacted. |

### 1.7 Config / discovery

| Capability | Core | Custom | Protocol | Notes |
| --- | --- | --- | --- | --- |
| Config flow fields | host (required), port (required, default 20554), password (optional, secret) | host, port (default 20554), password (optional; UI text says "Hashed network password (required)") | — | Core validates host with `is_host_valid` and gets the MAC via `LSMA` for unique\_id; aborts if already configured, updating host/port/password. Custom does the same. **Done:** host, port (default 20554), optional password; a 64-hex pre-hashed value is accepted. |
| Errors | invalid\_host, cannot\_connect (timeout), invalid\_auth | invalid\_host, cannot\_connect, invalid\_auth, unknown | — | **Done:** cannot\_connect, invalid\_auth, busy (`PJ_NG`), unknown. |
| Reauth | yes (`ConfigEntryAuthFailed` → reauth\_confirm with password) | yes | `PJNAK` | **Done:** `reauth_confirm` with the password. |
| Reconfigure / options flow | no / no | no / no | — | Reconfigure **done** (host, port, password; a blank password keeps the stored one). No options flow: HA's appropriate-polling rule keeps the polling interval out of config flows. |
| Discovery | none (no zeroconf/dhcp/ssdp in manifest) | none | — | Gap. Projector supports Control4 SDDP (`FUCF`, \[MAN\]); HA has no SDDP. **Done 2026-12-05:** DHCP discovery by the JVC KENWOOD OUI `E0DADC*` \[OUI\] and of projectors already set up, confirmed by the handshake (PROTOCOL.md §1.4). |
| Auth schemes | plain (NUL-padded to 16) then SHA-256(pw+"JVCKWPJ") fallback | SHA-256 only (or pre-hashed 64-hex) | `PJREQ_…` | **Done:** SHA-256 first, then plain; a 64-hex value is sent as is. |
| Model support | 10 spec families, prefix fallback, limp mode | NZ500 family only (hard-coded 2024 maps) | `MD` | **Done:** NZ700/NZ500, NZ900/NZ800, NZ9/NZ8/NZ7/NP5 and NX families from JVC documents; Z1, X-series and unknown codes get the basic commands. |
| HA quality items | `has_entity_name`, translations, entity\_category, disabled-by-default, deprecation repairs | translations (some keys broken), `requirements: []` yet imports `aiodns` (present in HA core), coordinator created without `config_entry` | — | **Done:** `has_entity_name`, translated names and options, entity categories, niche settings disabled by default, repair issue for ECO mode, coordinator with `config_entry`. |
| Entity naming | device name hard-coded "JVC Projector", hence `select.jvc_projector_*` ids | device name "JVC Projector" | — | New integration: name from model ("JVC DLA-NZ500"). Plan entity-id migration for the maintainer's scripts. **Done:** device "JVC DLA-NZ500", so entity IDs are `*.jvc_dla_nz500_*`. |

---

## 2. Bugs and limits to design around (summary)

1. **Single control session.** Two integrations currently contend for it \[LIVE\]. The new integration must own the projector alone, serialise every command, and either:
   - use short sessions (connect → batch → close, ≥ 0.75 s between connects), or
   - keep a persistent session if the NZ500 tolerates it. Its idle-drop behaviour is not documented; test before relying on it.

   Handled: one connection and one lock; short sessions (closed 0.5 s after the last command, 5 s after an operation). \[LAN24\] says the projector drops a connection idle for over 60 s.
2. **PW op ACK is slow** on the NZ500 (> 2 s) \[LIVE logs\]. Handled: a long power timeout, then status polling to confirm.
3. **Core never reads PMDC/PMCM on NZ500**, because it depends on unsupported PMLL \[LIVE\]. Handled: both are read.
4. **INML has no reference reply** per \[SPEC\]. The core select never populates \[LIVE\]. Handled: buttons.
5. **Core HDR Processing offers a non-writable option** (`hdr10p`) \[LIB/CORE\]. Handled: selects offer only writable values, plus the one in use.
6. Adjustment/IF commands get **no reply unless powered on** \[SPEC\]. Gate polling on `PW` = on and on `SC` = signal. Handled, and SDR-only and HDR-only settings are read only with that content.
7. Color-profile writes are rejected unless valid for the current picture mode \[SPEC (\*1)\]. Read back after every write. Handled: every write is read back, and a refused one raises an error with the value the projector kept.
8. Remote codes beyond the 20 in the NZ500 manual are unverified on NZ500. Still open.
9. Custom selects/number swallow write failures and use optimistic state. Handled: no optimistic state.

---

## 3. Gaps neither integration covers that the spec supports

Prioritised for a calibration-minded owner. The maintainer calibrates their display and contributes to HCFR.

**Calibration / picture pipeline**

| Feature | Commands | Suggested entity / service | Status |
| --- | --- | --- | --- |
| Color temp table | `PMCL` | Select: 5500K, 6500K, 7500K, 9300K, High Bright, Custom1/2, HDR10, HLG, HDR10+ | Done: `select.…_color_temperature` |
| Color temp correction | `PMCC` | Select | Done: `select.…_color_temperature_correction` |
| White balance | `PMGR/PMGG/PMGB` gain −255..0; `PMOR/PMOG/PMOB` offset −50..+50 | Number entities. Only effective for HDR10/HLG/Custom1/2 \[MAN\] | Done: `number.…_gain_*`, `number.…_offset_*` (disabled by default) |
| Gamma | `PMGT` gamma table, `PMGC` gamma correction (1.8–2.6, Cinema1/2, Import, HDR(PQ)/HDR(HLG)) | Selects | Done: `select.…_gamma_table`, `select.…_gamma_correction` |
| Gamma fine adjust | `PMFW/FR/FG/FB` picture tone ±16; `PMRW..RB` bright level ±7; `PMKW..KB` dark level ±7 | Number entities | Done: `number.…_picture_tone_*`, `_bright_level_*`, `_dark_level_*` (colour channels disabled by default) |
| Custom gamma LUT | `GR/GG/GB` or `PMDR/PMDG/PMDB`: 512-byte, 256-point, LE binary | **Upload/download service**; only when the gamma table is Custom1–3 and powered on. Directly useful for HCFR/DisplayCAL workflows. | Download done (`get_gamma_curve`). Upload not offered: the NZ500 didn't take one \[LIVE\] |
| Color management | `PMCB` on/off; `PMH*`, `PMS*`, `PML*` hue/sat/brightness for R/Y/G/C/B/M (±30) | Switch + 18 numbers | Done: `switch.…_color_management` and 18 numbers |
| Color profile | `PMPR` | Select, with options filtered per picture mode | Done: `select.…_color_profile` |
| Auto color profile | `PMAF` | Read-only sensor | Done: `sensor.…_detected_color_profile` |
| Basic picture controls | `PMCN`/`PMBR`/`PMCO`/`PMTI` contrast/brightness/color/tint (±50) | Number entities | Done: `number.…_contrast`, `_brightness`, `_color`, `_tint` |
| HDR tone mapping | `PMHL` HDR level/Quantizer (Auto/Auto-Wide/−2..+2; nit clip points in \[MAN\]); `PMTL` mapping level; Deep Black (`PMBK`, NZ500 code unverified) | Select / number / switch | Done: `select.…_hdr_level`, `switch.…_deep_black`; `number.…_mapping_level` on families with `PMTL` |
| Content handling | `PMCT` content type override; `ISFS` FILMMAKER auto; `ISHD`/`ISS2` per-content default picture modes | Selects / switch | Done: `select.…_content_type`, `_filmmaker_mode_auto`, `_sdr_picture_mode`, `_hdr10_picture_mode` |
| Signal format | `ISIL` HDMI input level (16-235/0-255/16-255/Auto); `ISHS` HDMI color space | Selects. Critical for correct black/white levels when calibrating | Done: `select.…_hdmi_input_level`, `_hdmi_color_space` |
| Signal metadata | `IFMC`/`IFMF` MaxCLL/MaxFALL; `IFRH`/`IFRV` exact resolution; `IFFH`/`IFFV` exact refresh (e.g. 23.98 vs 24) | Sensors | Done: `sensor.…_maxcll`, `_maxfall`, `_active_resolution`, `_refresh_rate`, `_horizontal_frequency` |
| Processing | `PMGM` graphic mode, `PMEN` enhance, `PMST` smoothing, `PMRN`/`PMBN`/`PMQN` noise reduction | Selects / numbers | Done: `select.…_graphic_mode`, `number.…_enhance`, `_smoothing`; noise reduction numbers on families that have them |
| Light output | `PMCV` LD current (precise, numeric); `PMLA` lens aperture (−15..0) | Numbers | Done: `number.…_ld_power`, `sensor.…_ld_current`, `number.…_lens_aperture` |
| Names | `PMU1`–`PMU6` user picture-mode names; `INM1`–`INMA` installation-mode names | Use as friendly select labels | Done: `text.…_*_name`; user names on the picture mode select |
| Calibrator info | `PMCI` (18 chars) | Sensor/attribute | Done: `sensor.…_calibrator_info` |

**Lens / installation**

- Lens focus/zoom/shift start/stop and one-shot steps (`INF*/INZ*/INS*`, `IN1*`): buttons or a `jvc_connect.lens_move` service. Done on the NZ700/NZ500: step buttons and `lens_move` / `lens_stop`.
- `INIP` lens test pattern, `INLL` lens lock. Done: switches.
- Installation-mode load as buttons; read the names. Done: buttons, name texts, and `save_installation_memory` (NZ700/NZ500).
- `INIS` style, `INKV` keystone, `INSC`/`INSA` screen adjust, `INX*/INY*` pixel adjust, `INHA` high altitude, `INNS`/`INNG`/`INNA` screen size/gain/aspect. Done; screen size and gain only on the NZ900/NZ800, the screen (`INSA`) only on the NZ700/NZ500.
- `ISMA` mask plus `ISML/R/T/B` edges. Done.
- `ISAS` aspect. Done.

**System**

- `FUEM` ECO mode, with a repair issue if On, since it kills LAN control in standby. Done.
- `FUOT` off timer, `FUHE` hide eco, `FUTR` trigger, `FUCF` Control4. All done; `FUTR` on the families whose documents have it.
- `DSBC`/`DSMP`/`DSSD`/`DSLO`/`DSLA` back color, menu position, source display, logo, language. Done.
- LAN info (`LS*` refs) and `IFSV` as diagnostics. `IFSV` is the device firmware; LAN info not shown.
- A diagnostics download. Done.

**HA platform features neither has**

- A `media_player` entity (power + source). Not done; still an open question in SPEC.md.
- Remote `num_repeats`/`delay_secs`/`hold_secs`. Done for `num_repeats` and `delay_secs`; `hold_secs` is refused, since the protocol has no press-and-hold.
- Raw-code passthrough (custom has it; core does not). Done: raw 4-hex key codes.
- Reconfigure flow; options for poll interval and timeouts. Reconfigure done; no options, by HA's appropriate-polling rule.
- DHCP discovery. Done.
- Repair issues: ECO mode, auth, and conflict with another integration on the same host. ECO mode done; a wrong password starts reauthentication; no conflict issue.
- Event entity for signal/HDR-format changes. Not done.
- Per-picture-mode option filtering using the per-model maps already in pyjvcprojector. Done on the NZ700/NZ500, from JVC's manual; other families filter by model only.
