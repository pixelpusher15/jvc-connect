# JVC Connect

A Home Assistant integration for JVC D-ILA projectors over the LAN control protocol. It reads and sets the picture, signal, lens and installation settings JVC's command documents describe, through one serialized connection.

Not affiliated with or endorsed by JVCKENWOOD. D-ILA is a trademark of JVCKENWOOD Corp.

## Status

Version 0.1.0. It has run live on the author's DLA-NZ500 since November 2026, where its reads and writes have been checked against the projector. Every other model is untested on hardware: its support comes from JVC's documents for that model, and reports from owners are welcome.

## Supported models

RS, N and V models count as the NZ or NX model they share a model code with. The source documents are listed in [docs/specs/README.md](docs/specs/README.md).

| Family | Models | Model codes | Source | Tested |
| --- | --- | --- | --- | --- |
| NZ700/NZ500 | NZ700, NZ500, RS2200, RS1200, N899, N888, N800, N799, N788, N700, Z7, Z5 | D8A1, D8A2 | JVC command specification, Nov 2024 | NZ500: yes. NZ700: no |
| NZ900/NZ800 | NZ900, NZ800, RS4200, RS3200, N1188, N988, V900R, V800R | B8A1, B8A2 | JVC command specification, Oct 2025 | No |
| NZ9/NZ8/NZ7/NP5 | NZ9, NZ8, NZ7, NP5, RS4100, RS3100, RS2100, RS1100, N11, N98, N88, N78(7), V90R, V80R, V70R, V50 | B5A1, B5A2, B5A3, B5B1 | JVC command specification, Jul 2021, plus values for later firmware from pyjvcprojector | No |
| NX | NX9, NX7, NX5, RS3000, RS2000, RS1000, NX11, V9R, N8, V7, N5, N6, V5 | A2B1–A2B3, B2A1–B2A3 | JVC command specification, Oct 2018, plus values for firmware 3.50 from pyjvcprojector | No |
| Z1 and X-series | DLA-Z1/RS4500, 2012 to 2017 X-series | A0A0, XH… | pyjvcprojector | No |

The Z1, the X-series and any model code the integration doesn't know get the basic commands only: power, status, input, signal, light source hours, firmware and the remote. An unknown code that shares its first three characters with a known one is treated as that model's family.

## Requirements

- Home Assistant 2026.10 or later.
- Network control on the projector, with a network password where the model asks for one (the NZ700/NZ500 does).
- ECO Mode off on the projector. With it on, the projector turns off network control in standby, so Home Assistant can't turn it on.
- One controller at a time. The projector serves a single network client. Disable other JVC integrations and close the JVC app or calibration software while this one runs.

## Installation

### HACS

1. In HACS, open the menu, choose **Custom repositories**, and add `https://github.com/pixelpusher15/jvc-connect` with type **Integration**.
2. Install **JVC Connect**.
3. Restart Home Assistant.

### Manual

1. Copy `custom_components/jvc_connect` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.

## Configuration

When Home Assistant sees a JVC projector join the network, it offers it under **Settings → Devices & services → Discovered**: choose **Add**, then enter the network password if the projector has one. Otherwise go to **Settings → Devices & services → Add integration** and choose **JVC Connect**.

If a projector you've set up gets a new address, discovery updates it.

| Field | Notes |
| --- | --- |
| Host | The projector's IP address or host name. |
| Port | 20554 unless you changed it on the projector. |
| Network password | Optional. The password set on the projector. You can also paste its 64-character SHA-256 hash instead. |

Setup connects, reads the model and MAC address, and refuses with a clear message if the password is wrong or another controller holds the connection. To change the host, port or password later, use **Reconfigure** on the integration. Leave the password blank there to keep the stored one.

## Moving from another JVC integration

The projector accepts one controller at a time, so JVC Connect can't run alongside the core **JVC Projector** integration or `jvc_projector_ha`.

1. In **Settings → Devices & services**, open the old integration's menu and choose **Disable** (disable, don't delete, so going back is one click).
2. Add JVC Connect as above.
3. Point dashboards, scripts and automations at the new entities. Entity IDs start with the device name, such as `select.jvc_dla_nz500_picture_mode`.
4. Once you're happy, delete the old integration's entry.

Scripts that worked around core's power timeout (the NZ500 answers the power command after core gives up) can go: JVC Connect waits for the projector and confirms through its power status.

## What you get

One device per projector. Settings show as selects, numbers and switches, each written and then read back, so the entity shows what the projector accepted. Choices follow the model; on the NZ700/NZ500 they also follow the content and picture mode, as JVC's manual lists them.

On the NZ500 the integration creates 139 entities: 22 on the device's main card, 46 under Configuration and 11 under Diagnostic, with 60 more disabled by default. Other families get between 146 and 159, depending on their commands.

What goes where:

- **Main card** (also what voice assistants and area actions see): power, signal, status, resolution, HDR and content type; input, picture mode, light power and LD power, Dynamic Control, Clear Motion Drive, HDR processing and level, anamorphic, and on other families low latency, motion enhance and intelligent lens aperture; the installation memory buttons and Hide picture, which blanks the picture until pressed again.
- **Configuration**: settings made once per picture mode or at installation, such as colour profile, colour temperature, gamma, graphic mode, content type, the automatic picture modes, contrast and the other picture numbers, Deep Black and colour management, mask, screen, aspect, off timer, ECO mode, and the user mode and memory names. Being under Configuration keeps them out of voice assistants and out of "turn off everything in this room".
- **Diagnostic**: light source hours, refresh rate, colour space, colorimetry, colour depth, detected colour profile, HDR metadata and calibrator note.
- **Disabled by default** (enable them on the entity's settings page): colour management hue, saturation and brightness; the red, green and blue channels of picture tone, bright and dark level; white balance gain and offset; keystone and pixel adjust; the lens step buttons; the lens image and pixel adjust patterns, high altitude, source display, logo, Hide ECO and Control4; installation style, menu colour, menu position and language; LD current, link rate, DSC mode and horizontal frequency. Disabled entities aren't read, so they cost nothing.

| Platform | NZ500 | What |
| --- | --- | --- |
| Remote | 1 | Power on and off, and remote keys |
| Binary sensor | 2 | Power (on or warming), signal present |
| Sensor | 18 (3 disabled) | Status (standby, warming, on, cooling, error), light source hours, resolution, active resolution, refresh rate, horizontal frequency, HDR, detected content type, colour space, colorimetry, colour depth, link rate, detected colour profile, MaxCLL, MaxFALL, mastering peak, LD current, calibrator note |
| Select | 28 (4 disabled) | Input, picture mode, colour profile, colour temperature and its correction, gamma table and correction, light power, Dynamic Control, Clear Motion Drive, graphic mode, HDR processing, HDR level, content type, anamorphic, SDR and HDR10 default picture modes, FILMMAKER MODE auto, HDMI input level and colour space, aspect, screen aspect, screen (by name, from JVC's screen table), installation style, off timer, back colour, menu position, language. Other families add the trigger output, and the NZ900/NZ800 ALLM |
| Number | 53 (38 disabled) | Contrast, brightness, colour, tint, lens aperture, enhance, smoothing, LD power, colour management hue, saturation and brightness for six colours, picture tone and bright and dark level, white balance gain and offset, mask edges, keystone, pixel adjust |
| Switch | 14 (7 disabled) | Colour management, Deep Black, mask, lens lock, lens image pattern, pixel adjust pattern, screen adjust, panel alignment, high altitude, ECO mode, source display, logo, Hide ECO, Control4 |
| Button | 14 (8 disabled) | Hide picture, load installation memory 1 to 5, and one lens step for focus, zoom and shift in each direction |
| Text | 9 | Names of the four user picture modes and five installation memories |

These defaults apply when the projector is added. Entities that already exist keep their enabled or disabled state; categories update on restart.

The remote's `remote.send_command` takes key names such as `menu`, `up`, `ok`, `back`, `info`, `hide`, `picture-mode`, `hdmi1` or `mode-1` (`_` works for `-`), or a raw 4-character key code, with `num_repeats` and `delay_secs`.

### Actions

Each acts on the projector's remote entity, except `refresh`, which acts on the setting entities themselves.

| Action | What it does |
| --- | --- |
| `jvc_connect.lens_move` | Runs one lens motor (focus, zoom or shift, in one direction) until `lens_stop`, the duration (at most 10 s), or the motor's limit. |
| `jvc_connect.lens_stop` | Stops a move started with `lens_move`. |
| `jvc_connect.save_installation_memory` | Saves the current lens position, masking and installation settings to memory 1 to 5, replacing what it held. |
| `jvc_connect.get_gamma_curve` | Returns the red, green and blue curves of the selected Custom gamma table. |
| `jvc_connect.refresh` | Reads the targeted settings now, then on every poll for the duration (60 s by default, at most 600 s), on top of the usual polling. A dashboard calls it while it shows them, so changes made with the projector's own remote show up within a poll. Up to 12 are read per poll and more take turns; the wait before the next poll shrinks by the time they took, so nothing else is read less often. Nothing is read unless the projector is on. |

Lens moves, the lens step buttons, memory saves and gamma curves are offered on the NZ700/NZ500 family only, the one they were checked on.

### Diagnostics

The diagnostics download has the model, firmware, every value read and the last packets exchanged. The password, address and MAC are removed.

## Limitations

- Discovery finds projectors whose MAC address starts `E0:DA:DC`, the prefix seen on the NZ500, on port 20554. Others, and projectors with a changed control port, are added by address.
- Polling runs every 5 s outside standby and every 10 s in standby. Home Assistant doesn't let integrations make this a setting; to poll at other times, call `homeassistant.update_entity` from an automation.
- No press-and-hold on the remote. The protocol sends one key press per command; use `num_repeats`.
- One client at a time. While this integration is connected, the JVC app and other controllers can't connect. It closes the connection 0.5 s after its last command, or 5 s after a write or key press.
- The projector refuses settings in standby, while warming and while cooling. The integration says so instead of sending them.
- Signal sensors have values only while there is a signal, and HDR settings only with HDR content.
- Writing a gamma curve isn't offered: the NZ500 didn't accept an upload.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| "Another controller is connected" during setup, or entities unavailable | The projector answered `PJ_NG`: something else holds its single connection. Disable other JVC integrations and close the JVC app or calibration software. |
| "The projector rejected the network password" | Home Assistant asks for the password again (reauthentication). Enter the password set on the projector, or its SHA-256 hash. |
| Repair issue "ECO mode is on" | Turn ECO mode off on the projector or with the ECO mode switch. The issue clears once the integration reads ECO mode as off, which it can only do while the projector is on. |
| "The projector must be on for this" | The setting can only change while the projector is on. |
| A select shows fewer choices than the menu | The choices follow the content and picture mode; the value in use always shows. |

For anything else, download the diagnostics and open an issue.

## Removal

1. Go to **Settings → Devices & services → JVC Connect**, open the menu on the entry and choose **Delete**. Its ECO mode repair issue goes with it.
2. If you installed through HACS, remove the integration there; otherwise delete `custom_components/jvc_connect`.
3. Restart Home Assistant.

## Credits

- [pyjvcprojector](https://github.com/SteveEasley/pyjvcprojector) by Steve Easley (MIT) is the source of some NX and NZ9 values for firmware newer than JVC's documents, and of the NX's B2A model codes, the Z1 and X-series codes. This integration doesn't use its code.
- The screen list comes from JVC's [Screen Adjustment Mode Table](https://www.jvc.com/global/projector/screen/).
- Protocol facts and their sources are in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Development

The library (`lib/pyjvclink`) has no Home Assistant code; the integration vendors a copy of it. Setup, checks and tests are in [CLAUDE.md](CLAUDE.md), and the design and progress in [docs/SPEC.md](docs/SPEC.md).

## License

[MIT](LICENSE)
