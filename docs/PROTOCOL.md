# JVC projector protocol reference

For implementers of a new Home Assistant integration. Target unit: **DLA-NZ500**, model code **D8A2**, over LAN. Facts only. Every fact carries a source tag.

## Source key

| Tag | Source |
| --- | --- |
| **\[SPEC §x p.N\]** | `docs/specs/jvc-external-control.pdf` / `jvc.txt`: *D-ILA External Command Communication Specification Ver. 1.5, 2 Nov 2023, Doc PJ11010004B*. **It covers DLA-NZ9/NZ8/NZ7/NP5 (RS4100/3100/2100/1100, model codes B5A1/B5A2/B5A3/B5B1).** It does **not** cover the NZ500. It describes RS-232C framing only: no LAN handshake, no remote key table. Its check marks are a private-use glyph that plain text extraction drops; the 2026-12-05 check recovered them in their columns. Against \[CMD21\] it adds `PMCV` LD Current Value (NZ9/NZ8/NZ7) and `ISFS` FILMMAKER MODE Setting (all four), the later firmware's values (§7a) and note (\*8) on `PMLP`, and renumbers the tables from 4-31 (LD power and lamp power now separate tables). |
| **\[MAN\]** | JVC online manual for DLA-NZ700/NZ500/RS2200/RS1200 (manual3.jvckenwood.com, b5a-4685-en): pages "TCP/IP Connection", "Command Format", "Communications Example", "Remote Control Code", "Installation Settings", "Picture Settings". This is the only NZ500-specific JVC source I found. |
| **\[LIB file\]** | pyjvcprojector **2.1.1** (`pip download`). Used by core HA (`requirements: pyjvcprojector==2.1.1`). |
| **\[CORE file\]** | `home-assistant/core` `dev` branch, `homeassistant/components/jvc_projector/`. |
| **\[CUST file\]** | `mjmcg/jvc_projector_ha` **v0.1.4** (HEAD 850aca6). It vendors a forked pyjvcprojector 1.1.2 in `custom_components/jvc_projector_ha/jvcprojector/`. |
| **\[LIVE\]** | The maintainer's running HA: read-only observation (registry, states, 10-day history, system log), and from 2026-12-01 writes made through this integration on the NZ500, each read back and restored. |
| **\[SCR\]** | JVC Screen Adjustment Mode Table, https://www.jvc.com/global/projector/screen/ (read 2026-12-01): brand, screen and mode, with a column per projector family. Every listed screen is marked for the NZ700/NZ500 family. Copied to `lib/pyjvclink/screens.py`. Re-read 2026-12-03: the NZ900/NZ800 column marks the same 211 modes, the NZ9/NZ8/NZ7/NP5 column modes 0 to 203 and the NX column 0 to 172 (none has 119). JVC's firmware notes add screens in updates, so older firmware may know fewer. |
| **\[WEB-NP5\]** | JVC's DLA-NP5 product page, https://www.jvc.com/ae/projectors/d-ila/dla-np5/ (read 2026-12-03): "Manual Aperture: Yes / Range: -15 (stops down) to 0 (opens up)". |
| **\[CMD24\]** | External Command Communication Specification Ver. 1.0, 6 Nov 2024, Doc PJ14020001B: NZ700, NZ500 and siblings. Takes priority for those models. |
| **\[CMD25\]** | External Command Communication Specification Ver. 2.0, 8 Oct 2025, Doc PJ14010001B: NZ900, NZ800 and siblings. |
| **\[CMD21\]** | External Command Communication Specification Ver. 1.0, 27 Jul 2021: NZ9, NZ8, NZ7, NP5 and siblings. Older than \[SPEC\]. |
| **\[CMD18\]** | External Command Communication Specification Ver. 1.2, 9 Oct 2018, Doc PJ09020002B: DLA-RS3000/NX9/NX11/V9R (A2B1), RS2000/NX7/N8/V7 (A2B2), RS1000/NX5/N5/N6/V5 (A2B3). Predates the 2019 Frame Adapt HDR and 2020 Theater Optimizer firmware. |
| **\[MAN-NZ900]** / **\[MAN-NZ9]** / **\[MAN-NX]** | JVC user manuals: NZ900/NZ800 B5A-4578-21; NZ9/NZ8/NZ7/NP5 B5A-3961-41; NX9/NX7/NX5 for software 3.50 and later B5A-2809-71. Ranges for these families come from them. |
| **\[LAN24\]** | LAN connection specification Version 1.0, 9 Dec 2024: NZ900, NZ800, NZ700, NZ500 and siblings. |
| **\[LAN21\]** | LAN connection specification, "2021 Model", Version 1.0, 20 Jul 2021. |
| **\[OUI\]** | IEEE MA-L registry entry for `E0:DA:DC`, read through https://maclookup.app/macaddress/e0dadc on 2026-12-05: JVC KENWOOD Corporation, Yokohama, registered 24 Sep 2011. |
| **\[OWNER\]** | The project owner, from their own knowledge of the projectors, with the date. Used only where no JVC source gives the fact. |

This reference was written before the \[CMD\] and \[LAN\] documents were found. On 2026-12-05 it was checked row by row against them: every command row (codes, value tables, operation and reference marks, and the per-model marks, read with the check marks recovered from the PDFs) against \[CMD24\] for the NZ700/NZ500, and the family transcriptions in `scripts/families/` against \[CMD25\], \[CMD21\] and \[CMD18\]; §1 against \[LAN24\] and \[LAN21\]. Rows now carry the tag of the document that confirms them. What changed is noted in the rows: the NZ700/NZ500 source table (`IFIS`, §7.8), the NZ900/NZ800 trigger (`FUTR`, §7.7) and HDR level in HDR Vivid (`PMHL`, §7.3). \[SPEC\] Ver. 1.5 was found the same day and checked the same way: every fact tagged only \[SPEC\] matches it, and the NZ9-family values that had come from pyjvcprojector (picture modes `17`–`19`, HDR10 picture modes `C`/`D`, Dynamic CTRL `3`, Graphic mode `2` and `F`, HDR level and Theater Optimizer level `6`) are in it with the same codes, so the transcription now takes them from \[SPEC\], and LD current and the FILMMAKER MODE setting were added for that family (§7a). What couldn't be checked: the values that come from pyjvcprojector \[LIB\] (§7a), the screen modes \[SCR\] and the NP5 aperture \[WEB-NP5\] are web or library sources; and the remote key codes (§6) need JVC's key code specifications, which aren't in the repo.

Spec families as named by pyjvcprojector \[LIB command/command.py\]:

| Family | Model codes | Products |
| --- | --- | --- |
| CS20241 | B8A2, B8A1 | B8A2 = NZ800/RS3200/N988/V800R; B8A1 = NZ900/RS4200/N1188/V900R |
| **CS20242** | **D8A2**, D8A1 | **D8A2 = NZ500**/RS1200/N799/N788/N700/Z5; D8A1 = NZ700/RS2200/N899/N888/N800/Z7 |
| CS20221 | B5A3, B5A2, B5A1, B5B1 | NZ7, NZ8, NZ9, NP5 (this is what \[SPEC\] documents) |
| CS20191 | B2A3/A2B3, B2A2/A2B2, B2A1/A2B1 | NX5, NX7, NX9 |
| CS20172 | A0A0 | Z1/RS4500 |
| CS20171 | XHR1/XHS1, XHR3/XHS3 | 2017 X-series |
| CS20161 | XHP1–3 | 2016 X-series |
| CS20141 | XHK1–3 | 2014 X-series |
| CS20131 | XHG1, XHH1, XHH4 | 2013 X-series |
| CS20121 | XHE, XHF | 2012 X-series |

&#91;LIVE\]: the core device registry reports model **"D8A2"** and sw\_version **"1.02  "** for the maintainer's NZ500.

### Commands that differ by family

Compared from \[CMD25\], \[CMD24\] and \[CMD21\], with their operation, reference and per-model marks (checked 2026-12-05). The three documents share most of their commands; this table lists the differences. Within a document, few commands are limited to some models: \[CMD25\] marks every command for both models (only some values are, such as screen sizes `15`–`1E` on the NZ900); \[CMD21\] limits Intelligent lens aperture to the NP5 and Dynamic CTRL, 8K e-shift and Hide Eco to the NZ9/NZ8/NZ7; \[CMD18\] limits 8K e-shift to the NX9. Value tables carry their own model marks (Film, THX, Anime, Xenon and the like). \[CMD21\] predates \[SPEC\]: the Ver. 1.5 document adds `PMCV` (NZ9/NZ8/NZ7) and `ISFS`, and the NZ9 family supports both through it; it has none of the other "no" entries.

| Feature | Codes | NZ900/800 \[CMD25\] | NZ700/500 \[CMD24\] | NZ9/8/7, NP5 \[CMD21\] |
| --- | --- | --- | --- | --- |
| Theater Optimizer | `PMNM`, `PMNL`, `PMNP` | yes | no | yes |
| Mapping Level | `PMTL` | yes | no | yes |
| Low Latency | `PMLL` | yes | no | yes |
| Motion Enhance | `PMME` | yes | no | yes |
| 8K e-shift | `PMUS` | yes | no | yes |
| Noise reduction | `PMRN`, `PMBN`, `PMQN` | yes | no | yes |
| User picture mode names 5, 6 | `PMU5`, `PMU6` | yes | no | yes |
| HLG and SDR(3D) default picture mode | `ISHL`, `ISS3` | yes | no | yes |
| 3D | `IS3D`, `IS3P`, `ISCA`, `ISLV` | yes | no | yes |
| Installation mode names 6 to 10 | `INM6` to `INMA` | yes | no | yes |
| Screen size and gain | `INNS`, `INNG` | yes | no | yes |
| Trigger | `FUTR` | yes | no | yes |
| DSC mode | `IFDS` | yes | no | yes |
| Highlight Color | `PMBE` | yes | no | no |
| ALLM | `ISAL` | yes | no | no |
| OSD Dark Mode, OSD Brightness Sync | `DSDM`, `DSBL` | yes | no | no |
| Deep Black | `PMBK` | yes | yes | no |
| LD Current Value | `PMCV` | yes | yes | no; \[SPEC\] Ver. 1.5 adds it for the NZ9/NZ8/NZ7 |
| Smoothing (NZ700/500, numeric 0..10) / Smoother (NZ900/800, On/Off) | `PMST` | yes (Smoother) | yes (Smoothing) | no |
| FILMMAKER MODE setting | `ISFS` | yes | yes | no; \[SPEC\] Ver. 1.5 adds it |
| Intelligent Lens Aperture | `PMDI` | no | no | yes |
| Installation Mode Save | `INMS` | no | yes | no |
| Max DML | `IFMD` | no | yes | no |

---

## 1. Transport

| Item | Value | Source |
| --- | --- | --- |
| Medium | TCP over the LAN terminal. The network carries control only, no video. | \[MAN Connecting to the LAN Terminal\] |
| Port | **20554** by default. Configurable through `LS PT`; the spec's reference example returns `504A` (0x504A = 20554). Ports 1024 to 65535. | \[SPEC §4.11 p.48–51\]; \[CMD24 §3.11, Table 3-67, Ex.3 p.45\]; \[LAN24 Table 2, §3.1.3\]; \[LIB projector.py DEFAULT\_PORT=20554\]; \[CORE config\_flow default\] |
| Serial alternative | RS-232C, 19200 bps, 8N1, no flow control, ASCII. Same framing as LAN. | \[SPEC §3.1 p.6\] |
| Standby reachability | "If LAN communication is performed in Standby mode, set ECO Mode to Off." With ECO Mode On, LAN control is unavailable in standby. ECO On also auto-standbys after 15 min with no signal or operation. Control4 also requires ECO Off. | \[MAN Connecting to the LAN Terminal; Installation Settings\] |
| Command `FUEM` (ECO mode) | Readable and writable through the protocol (see §7.7). | \[SPEC Table 4-18\]; \[CMD24 Table 3-18 p.26, Table 3-57\]; \[LIB EcoMode\] |

### 1.1 Connection handshake (LAN only)

1. The client opens a TCP connection.
2. The projector sends `PJ_OK` (5 ASCII bytes, no terminator), or `PJ_NG` when another controller is connected or it is busy \[MAN TCP/IP Connection; LAN24 §3.1.2; LIB device.py\].
   - The libraries treat `PJ_NG` here as **"busy"** and retry: pyjvcprojector sleeps 0.2·n s, then reconnects; the fork sleeps 0.25·n s \[LIB device.py; CUST device.py\].
3. The client sends `PJREQ`, or `PJREQ_<auth>` when a network password is set (see §1.2).
4. The projector answers `PJACK` (accepted) or `PJNAK` (auth failed) \[LIB device.py; MAN TCP/IP Connection; LAN24 §3.1.2\].
5. **Rule: the PJREQ/PJACK exchange must complete within 5 seconds of `PJ_OK`.** If it does not, or if you receive `PJ_NG`/`PJNAK`, check the projector state and restart from the TCP connect. \[MAN TCP/IP Connection\]
6. After `PJACK`, binary-framed commands (§2) flow on the same socket.

### 1.2 Network password / authentication

| Item | Fact | Source |
| --- | --- | --- |
| Password required? | On the NZ500 a network password must be configured before connecting to the LAN terminal. Third-party IP control systems must include it in the protocol. | \[MAN Installation Settings; Connecting to the LAN Terminal\] |
| Password rules | 8–10 characters; upper/lower-case letters, numerals, symbols. The 2021 models take 8–16. | \[MAN Installation Settings\]; \[LAN24 Table 2\]; \[LAN21 Table 2\] |
| Scheme A, "plain" (older models) | `PJREQ_` + password encoded and **NUL-padded to at least 16 bytes** (`struct.pack(f"{max(16,len(pw))}s", pw)`). | \[LIB device.py\] |
| Scheme B, SHA-256 (newer models) | `PJREQ_` + **lower-case hex SHA-256 of `password + "JVCKWPJ"`** (64 ASCII chars). Salt constant `AUTH_SALT = "JVCKWPJ"`. | \[LIB device.py\]; \[CUST device.py, command.py\] |
| pyjvcprojector strategy | Sends scheme A first. On `PJNAK` it sends `PJREQ_<sha256>` **on the same socket**, then caches whichever worked for later connections. If it still gets `PJNAK`, it raises `JvcProjectorAuthError`. With no password it sends a bare `PJREQ`. | \[LIB device.py `_connect`\] |
| Fork strategy (custom) | Always scheme B, with no fallback. If the configured password is already 64 hex chars, it is sent as-is ("pre-hashed"). | \[CUST device.py\] |
| Which generation uses which | **2024 models use scheme B:** an 8 to 10 character password plus `JVCKWPJ`, sent as the 64-character SHA-256 hex, case-insensitive. **2021 models use scheme A:** an 8 to 16 character password, NUL-padded to 16 bytes. Whether later firmware changed the 2021 models is unknown, so keep the fallback. | \[LAN24 §3.1\]; \[LAN21\] |
| Doc bug | The custom README says "Generate the MD5 hash" but the code and the linked tool use SHA-256. | \[CUST README.md\] |
| pyjvclink strategy | Sends scheme B first, then scheme A on a new connection, and keeps whichever worked. A password that is already 64 hex characters is sent as is (pre-hashed), with no fallback. A non-ASCII password can't be sent with scheme A, so it raises an auth error rather than a crash. | `lib/pyjvclink/connection.py`; \[LAN21\] (ASCII) |

### 1.3 Connection lifetime and exclusivity

| Fact | Source |
| --- | --- |
| The client must not send the next command until it receives the ACK whose unit ID and command match. | \[SPEC §3.8 p.9\]; \[CMD24 §2.8\] |
| If the gap between bytes of one message is ≥ 50 ms, the projector discards the partial message. Write each packet in one `write()`. | \[SPEC §3.8 p.9\]; \[CMD24 §2.7\] |
| Handshake must finish within 5 s of `PJ_OK`. | \[MAN TCP/IP Connection\] |
| **Single client.** Both libraries handle `ConnectionRefusedError`/connect timeout (retry with backoff: pyjvcprojector up to 12×, sleeping 0.25·(n+1) s; fork up to 10×, 0.2·n s) and `PJ_NG` "busy" (retry). This is the behaviour seen while another client holds the session. JVC confirms it: `PJ_NG` means "Connected to another CTRL or in other processing", and the client should close the connection. | \[LIB device.py\]; \[CUST device.py\]; \[LAN24 §3.1.2\] |
| **Idle timeout.** The projector disconnects when no command has arrived for more than 60 s and it isn't doing command processing or a time-consuming job such as a picture mode switch. A controller could keep a connection open with a NULL command, but holding it would lock out other clients. | \[LAN24 §3.1.2\]; \[LAN21\] |
| pyjvcprojector session policy: **short sessions**. Connect on demand, then auto-disconnect **0.5 s** after the last command (`KEEPALIVE_TTL = 0.5`). Wait at least **0.75 s** between successive connection opens. One `asyncio.Lock` serialises all commands. | \[LIB device.py\] |
| Fork session policy: the coordinator connects, runs one poll, and **always disconnects** ("projector prefers short sessions"). Remote/op commands keep the socket for 2 s (`KEEPALIVE_TTL = 2`). A shared `command_lock` serialises polls and remote commands; select and number writes do not take that lock and rely on the device lock. | \[CUST coordinator.py, device.py, remote.py\] |
| pyjvclink socket rules (design, `lib/pyjvclink/connection.py`): a request that times out or is cancelled mid-exchange drops the socket, since its late ACK or reply would otherwise be read as the next request's (fixed 2026-12-01; before, a cancelled request's reply could be taken by the next one). A failed handshake closes its socket. A socket the projector closed while idle is reopened before the next request instead of failing it. `close()` is final: once Home Assistant unloads the entry, a write still running can't reopen the connection. A dropped connection retries a reference once, never an operation, since resending could repeat it. | — |
| **Consequence:** core `jvc_projector` and `jvc_projector_ha` are **both loaded against the same NZ500** in the maintainer's HA \[LIVE\]. They poll independently (core every 10 s in standby and 5 s when not standby; custom every 10 s), so their sessions collide. Each sees the other's session as refused/busy and burns retries. The new integration must be the **only** client: one serialised command queue, one socket owner, and the other two integrations removed. | \[LIVE\]; \[CORE coordinator.py\]; \[CUST coordinator.py\] |

### 1.4 Discovery

| Fact | Source |
| --- | --- |
| The NZ500's MAC address starts `E0:DA:DC`. | \[LIVE\] |
| `E0:DA:DC` is registered to JVC KENWOOD Corporation. JVC KENWOOD holds other OUIs; which ones other projectors use isn't known. | \[OUI\] |
| The projector announces itself only through Control4 SDDP (`FUCF`), which HA doesn't listen to. | \[MAN\] |
| JVC Connect matches DHCP traffic from `E0DADC*` and from projectors it already knows (`registered_devices`), then tries the handshake on port 20554 with no password: `PJ_OK` followed by `PJACK` or `PJNAK`, or `PJ_NG`, means a JVC projector; anything else aborts. | design; \[MAN TCP/IP Connection\] |

---

## 2. Packet framing

`Header(1) | UnitID(2) | Command(2) | Data(n) | End(1)` \[SPEC §3.2 p.6; MAN Command Format; CMD24 §2\]

| Field | Bytes | Values | Source |
| --- | --- | --- | --- |
| Header | 1 | `0x21 '!'` operation (PC→PJ); `0x3F '?'` reference (PC→PJ); `0x40 '@'` response (PJ→PC); `0x06` ACK (PJ→PC) | \[SPEC §3.3 p.6; MAN Command Format\] |
| Unit ID | 2 | `0x89 0x01`, fixed | \[SPEC §3.4 p.7; MAN; CMD24 §2.3\] |
| Command | 2 | 2 ASCII chars, e.g. `PW`, `IP`, `RC`, `PM`, `IS`, `IN`, `DS`, `FU`, `IF`, `LS`, `SU`, `MD`, `SC`, `GR/GG/GB`, `PR/PB`, `SS`; NULL `0x00 0x00` | \[SPEC §3.5 p.7; CMD24 §2.4\] |
| Data | n | ASCII. For `PM/IS/IN/DS/FU/IF/LS/SU` the data starts with a 2-char **sub-command**, e.g. `PMPM`, `IFLT`. | \[SPEC §4.10 p.26; CMD24 Tables 3-17, 3-18\] |
| End | 1 | `0x0A` (LF) | \[SPEC §3.7 p.9; CMD24 §2.6\] |

### 2.1 Exchanges

- **Operation:** `21 89 01 <cmd> <data> 0A` → ACK `06 89 01 <cmd2> 0A`. The ACK echoes **only the 2-byte command**, e.g. `PM`, not `PMPM` \[SPEC §4.10 Op. ex. p.44; MAN Communications Example\].
  - The ACK is returned **after** the operation is performed \[SPEC §3.9 p.10\].
  - If received during user (IR remote) operation, the projector returns **nothing** \[SPEC §3.9\].
  - A new operation cancels one in progress \[SPEC §3.9\].
- **Reference:** `3F 89 01 <cmd> [<sub>] 0A`
  - → ACK `06 89 01 <cmd2> 0A`, sent immediately
  - → response `40 89 01 <cmd2> <value> 0A`
  - **The response also echoes only the 2-byte command.** Example: `?PMPM` → `@PM03` (Natural) \[SPEC §4.10.6 p.45; CMD24 §3.10.7 Ex.1 p.39\]. Value = bytes after header(3) + cmd(2), minus the LF \[LIB device.py `data[HEAD_LEN+2:-1]`\].
  - During user operation, the response is delayed until the operation completes \[SPEC §3.9\].
- **NULL / connection check:** `21 89 01 00 00 0A` → `06 89 01 00 00 0A`. Usable in standby \[SPEC §4.1 p.11; MAN Command Format, Communications Example; CMD24 Table 3-1\]. The fork sends this ("TEST", `"\0\0"`) after every connect \[CUST projector.py `test()`\].
- **Silently ignored:** unknown header/command, an undefined parameter, a foreign unit ID \[SPEC §3.8; CMD24 §2.7\]. A valid, ACKed command may still be ignored depending on projector state \[SPEC §3.8; CMD24 §2.7\].
- **Doc quirk:** in the IFSV example the response header is printed as `0x06` instead of `0x40` \[SPEC §4.10.6 Ex.4 p.47; CMD24 §3.10.7 Ex.4 p.41\]. Libraries expect `@` \[LIB, CUST\], and the NZ500 sends `@` \[CAP\].

### 2.2 Parameter encodings \[SPEC §3.6, §4.10 Parameter2 p.30; CMD24 §2.5, Parameter2 p.27\]

The NZ700/NZ500 uses Numeric, Special, Special 2, 3, 4, 10 and 14 only \[CMD24 p.27\]; the other types are from \[SPEC\].

| Type | Length | Encoding |
| --- | --- | --- |
| Numeric | 4 | Signed 16-bit as 4 ASCII hex chars: +20 = `0014`, −2 = `FFFE`, −3 = `FFFD` |
| Special | 1 | One ASCII char from a table. \[CMD24\] types `PMPR`, `PMCL`, `PMCC` and `PMGT` as Special (Table 3-18 p.24), which is 1 byte (p.27), but their data tables (3-20 to 3-23) give 2 characters, and the NZ500 answers `PMPR`, `PMCL` and `PMGT` with 2 \[CAP\]. The library sends 2 |
| Special2 | 512 | Binary gamma data (256 points × 16-bit LE) |
| Special3 | 18 | ASCII, calibrator info (PMCI) |
| Special4 | 2 | Two ASCII chars, e.g. picture mode `03` |
| Special5/7 | 384 | Binary |
| Special6/13 | 2 | ASCII |
| Special9 | 1 (op) / 3 (ref) | ASCII |
| Special10 | 10 | ASCII name (user picture mode / installation mode names) |
| Special14 | 6 | ASCII software version, 4-char front-aligned, space-padded |

Live: the NZ500 IFSV yields "1.02  " in the core device registry \[LIVE\]. Core formats `int(v[:2]).v[2:]` without stripping, which is consistent with a raw value of `"0102  "` (inferred). Trim trailing spaces.

---

## 3. Timing rules

| Rule | Value | Source |
| --- | --- | --- |
| Inter-byte gap inside a message | < 50 ms, or the message is discarded | \[SPEC §3.8\] |
| Wait for ACK before the next command | mandatory | \[SPEC §3.8\] |
| Handshake deadline | 5 s after `PJ_OK` | \[MAN\] |
| Default read timeout | pyjvcprojector 2.0 s; fork 15 s (the coordinator wraps each call in 30 s) | \[LIB projector.py; CUST projector.py, coordinator.py\] |
| Per-command op ACK timeouts (pyjvcprojector) | `IP` 10 s, `PMPM` 10 s, `PMCT` 10 s, `INML` **60 s**; everything else uses the 2 s default | \[LIB command.py `operation_timeout`\] |
| **Power op ACK can exceed 2 s on the NZ500.** HA logs show `JvcProjectorReadWriteTimeoutError: Read timeout for command Power (PW)` 4–8 times from core `remote.turn_off`/`turn_on`. The maintainer's `script.theater_jvc_power` notes "The NZ500 often answers the power command after the library's read timeout... the projector obeys". **Use ≥ 10 s for `PW` ops and treat a PW timeout as unconfirmed, then verify by polling.** | \[LIVE system log, script config\] |  |
| Gap after a reference | 0.1 s before the next send | \[LIB device.py `_next_send`\] |
| Gap after an operation | **1.0 s** before the next send ("give ops more time to take effect") | \[LIB device.py\] |
| Gap between connections | ≥ 0.75 s | \[LIB device.py\]; \[CUST device.py\] |
| pyjvclink connection lifetime | Closes 0.5 s after the last command, or 5 s after the last operation (a choice, not a projector rule; the projector drops a connection idle for over 60 s) | \[LAN24 §3.1.2\] |
| Fork throttle | 0.1 s between commands in one session; remote key guard 0.15 s; power guard 0.75 s | \[CUST device.py, remote.py\] |
| Signal-loss timeouts | Core retries timeouts up to 12× with 1 s sleeps: "Timeouts are expected when the projector loses signal and ignores commands briefly." | \[CORE coordinator.py\] |
| Lens motors | Only one motor can be driven at a time; a request while another is moving is rejected. | \[SPEC Table 4-18 note (\*3)\]; \[CMD24 Table 3-18 note (\*3)\] |

### 3.1 State gating (what is rejected when)

- `PM*`, `IS*`, `IN*`, `DS*`, `FU*`, `IF*` (Adjustment family), `SC`, `GR/GG/GB`, `PR/PB`: "When the projector is not powered on and it receives the command, the projector ignores the command and **does not respond**" \[SPEC §4.6, §4.7, §4.8, §4.10 p.30; CMD24 §3.6, §3.7, §3.8, p.27\]. That means no ACK, so the client times out. **Only poll these when `PW` = on (`1`).**
- Commands available in standby: `NULL` (connection check), `PW` op/ref, `MD`, `LSMA` \[MAN Command Format: "0000 connection check, performed during standby"; LIB `limp_mode=True` set: MD, LSMA, IFSV, PW, IP, SC, IFLT, RC\]. `IP` is listed "when powered on" \[MAN\].
- Power op in the same state is ignored (on while on) \[SPEC §4.2.1 p.12\]. Power ON is accepted only in standby; OFF only when on \[MAN Command Format\]. A power-on during cooling may be ignored \[SPEC §3.8\].
- Signal-dependent values (HDR, colorimetry, picture mode, and so on): core polls them only when `SC` = signal \[CORE coordinator.py\]. They are cleared on signal loss, keeping LightTime and Version \[CORE\].
- Picture-mode/content gating:
  - Color Profile operations are accepted only for profiles valid for the current Picture Mode; for example Natural accepts Video and rejects Anime1 \[SPEC note (\*1) p.29\], or on the NZ700/NZ500 rejects Custom1, and Cinema rejects Auto \[CMD24 note (\*1) p.26\]. If only one profile is valid, the set is ignored \[SPEC; CMD24\].
  - HDR settings are unavailable for SDR/HLG input and for HDR1/HDR2 modes \[MAN Picture Settings\].
  - Graphic Mode `F`=Off is reference-only, in FILMMAKER MODE \[SPEC Table 4-34\].
  - Mask L/R/T/B adjustments apply only when Mask (`ISMA`) is On \[CMD24 note (\*2) p.26; CMD25 note (\*2)\]. The older \[SPEC\], \[CMD21\] and \[CMD18\] say "Custom1-3", a mask mode their mask tables don't have; their manuals say Mask On hides the edge ranges \[MAN-NZ9 p.84; MAN-NX p.66\], so that wording is stale.
- `PMHP` read depends on HDR input. pyjvcprojector declares `depends={Hdr: hdr|hdr10+|hybrid-log|smpte-st-2084}` \[LIB HdrProcessing\].
- `PMDC` and `PMCM` declare `depends={LowLatencyMode: off}` \[LIB\]. **CS20242 has no `PMLL`** (nor has \[CMD24\]), so core never polls them on an NZ500 (see the parity doc).

---

## 4. Power state machine

`PW` reference values:

| Value | \[SPEC Table 4-4\] (NZ7/8/9) | \[CMD24 Table 3-4\] (NZ700/500) | \[MAN\] (NZ500) | \[LIB\]/\[CUST\] mapping |
| --- | --- | --- | --- | --- |
| `0` | Standby | Standby | standby | standby |
| `1` | Lamp On | Power On | on | on |
| `2` | Cooling | Cooling | cool-down | cooling |
| `3` | **Reserved** | Sequence of power-on | *(not listed)* | **warming** |
| `4` | Emergency | Emergency | error | error |

&#91;LIVE\] 10-day history of `sensor.home_theater_jvc_nz500_status`:

| State | Periods | Total time | Average per period |
| --- | --- | --- | --- |
| warming | 5 | 153 s | \~31 s |
| cooling | 5 | 46 s | \~9 s |

So the **NZ500 does report `3` = warming**, despite the spec marking it "Reserved". Those durations come from 5–10 s polling, so they are coarse. \[CMD24\] and \[CMD25\] name `3` "Sequence of power-on". Timed at 1 s resolution \[CAP\]: warming about 28 s, cooling about 12 s (§9).

**`3` is warming on every family.** \[CMD21\] and \[CMD18\] still call it "Reserved", but the NZ500 reports it while warming \[CAP\], and pyjvcprojector reads `3` as warming on every model \[LIB\]. The library maps it so for every family (`INHERIT` in `scripts/families/build.py`).

Operation: `!PW1` power on (from standby); `!PW0` to standby (from on) \[SPEC Table 4-3; MAN; CMD24 Table 3-3\]. Power data in the current state is ignored \[CMD24 §3.2.1\].

```
standby(0) --PW1--> warming(3) --(~30 s observed)--> on(1)
on(1) --PW0--> cooling(2) --(~10 s observed; coarse)--> standby(0)
any --fault--> error/emergency(4)
```

- Ignore or queue power commands sent during warming/cooling \[SPEC §3.8; MAN\].
- Libraries treat `on` and `warming` as "is\_on" \[CORE binary\_sensor/remote ON\_STATUS; CUST remote\].

---

## 5. Model detection

| Item | Fact | Source |
| --- | --- | --- |
| `?MD` | Response is 14 ASCII bytes: ` ILAFPJ --  ` + 4-char model code (`ILAFPJ` SP `--` SP + code). NZ9 = `B5A1`, NZ8 = `B5A2`, NZ7 = `B5A3`, NP5 = `B5B1` \[SPEC §4.9 p.25; the hex row there shows "XH", a leftover typo\]. NZ500 raw = `ILAFPJ -- D8A2` \[CUST const.py MODEL\_MAPPING keys\]; JVC gives `D8A1` for the NZ700 and `D8A2` for the NZ500 \[CMD24 Table 3-16\]. | \[SPEC\]; \[CMD24\]; \[CUST\] |
| Parse | pyjvcprojector strips `ILAFPJ\W+` → `D8A2` | \[LIB base.py ModelParameter\] |
| Spec match | 1) Exact match top-down over SPECIFICATIONS. 2) Else match on the first 3 chars ("D8A9" → D8A2's family). 3) Else **limp mode**: only commands flagged `limp_mode` (MD, LSMA, IFSV, PW, IP, SC, IFLT, RC). | \[LIB projector.py `connect`, command.py header\] |
| Per-model values | A value tuple `(value, Model, ...)` restricts that value to the listed model codes. Example: CS20242 Color Temp Xenon1/2 only on D8A1 (NZ700), matching \[MAN\] "Xenon … NZ700 and RS2200 only". | \[LIB base.py MapParameter.resolve\] |
| Fork mapping bug | `MODEL_MAPPING` maps both `B8A1` and **`B8A2` → "DLA-NZ900"**; pyjvcprojector says B8A2 = NZ800. | \[CUST const.py\] |
| Unique ID | Both integrations use `format_mac(?LSMA)` = `e0:da:dc:xx:xx:xx` | \[LIVE registry\] |

---

## 6. Remote control pass-through `RC`

Format: `!` `89 01` `RC` + 4 ASCII hex chars. Example: MENU = `21 89 01 52 43 37 33 32 45 0A`; ACK `06 89 01 52 43 0A` \[SPEC §4.4 p.16–17; MAN Communications Example\]. Operation only, no reference \[SPEC Table 4-7; CMD24 Tables 3-7, 3-8\]. The codes themselves are in JVC's separate key code specification for each model \[CMD24 §3.4\], which isn't in the repo.

The first byte is the remote "custom code". `!SU RC 0` selects A code (`0x73`); `!SU RC 1` selects B code (`0x63`) \[SPEC §4.5 Table 4-10; CMD24 Table 3-10\]. If the projector is set to B code, RC codes presumably need `63xx` (inferred; neither library handles it).

### 6.1 Key codes

✓ marks the sources that list each code.

| Key | Code | \[MAN\] NZ500 table | \[LIB\] pyjvcprojector name | \[CORE\] remote command | \[CUST\] button |
| --- | --- | --- | --- | --- | --- |
| STANDBY | 7306 | ✓ | — | — | `standby` |
| ON | 7305 | ✓ | — | — | `on` |
| INPUT | 7308 | ✓ | input | `input` | `input` |
| SETTING MEMORY | 73D4 | ✓ | setting-memory | `setting-memory` | `setting_memory` |
| LENS CONTROL | 7330 | ✓ | lens-control | `lens-control` | `lens_control` |
| HIDE | 731D | ✓ | hide | `hide` | `hide` |
| INFO | 7374 | ✓ | info | `info` | `info` |
| UP | 7301 | ✓ | up | `up` | `up` |
| DOWN | 7302 | ✓ | down | `down` | `down` |
| RIGHT | 7334 | ✓ | right | `right` | `right` |
| LEFT | 7336 | ✓ | left | `left` | `left` |
| OK | 732F | ✓ | ok | `ok` | `ok` |
| MENU | 732E | ✓ | menu | `menu` | `menu` |
| BACK | 7303 | ✓ | back | `back` | `back` |
| PICTURE MODE | 73F4 | ✓ | picture-mode | `picture-mode` | `picture_mode` |
| COLOR PROFILE | 7388 | ✓ | color-profile | `color-profile` | `color_profile` |
| GAMMA SETTINGS | 73F5 | ✓ | gamma-settings | `gamma-settings` | `gamma_settings` |
| C.M.D. | 738A | ✓ | cmd | `cmd` | `cmd` |
| MPC | 73F0 | ✓ | mpc | `mpc` | `mpc` |
| ADVANCED MENU | 7373 | ✓ | advanced-menu | `advanced-menu` | `advanced_menu` |
| HDMI 1 | 7370 | — | hdmi1 | `hdmi1` | `hdmi_1` |
| HDMI 2 | 7371 | — | hdmi2 | `hdmi2` | `hdmi_2` |
| MODE 1 | 73D8 | — | mode-1 | `mode-1` | `mode_1` |
| MODE 2 | 73D9 | — | mode-2 | `mode-2` | `mode_2` |
| MODE 3 | 73DA | — | mode-3 | `mode-3` | `mode_3` |
| MODE 4 | 73E5 | — | mode-4 | `mode-4` | — |
| MODE 5 | 73E6 | — | mode-5 | `mode-5` | — |
| MODE 6 | 73E7 | — | mode-6 | `mode-6` | — |
| MODE 7 | 73E8 | — | mode-7 | `mode-7` | — |
| MODE 8 | 73E9 | — | mode-8 | `mode-8` | — |
| MODE 9 | 73EA | — | mode-9 | `mode-9` | — |
| MODE 10 | 73EB | — | mode-10 | `mode-10` | — |
| LENS APERTURE | 7320 | — | lens-aperture | `lens-aperture` (legacy `lens_ap`) | `lens_ap` |
| PICTURE ADJUST | 7372 | — | picture-adjust | — (not in COMMANDS) | `pic_adj` |
| ANAMORPHIC | 73C5 | — | anamorphic | `anamorphic` (legacy `anamo`) | `anamo` |
| GAMMA | 7375 | — | gamma | `gamma` | `gamma` |
| COLOR TEMP | 7376 | — | color-temp | `color-temp` | `color_temp` |
| 3D FORMAT | 73D6 | — | 3d-format | `3d-format` | `3d_format` |
| NATURAL | 736A | — | natural | `natural` | `natural` |
| CINEMA | 7368 | — | cinema | `cinema` | `cinema` |

HIDE blanks the picture and a second press brings it back. Every family's manual has the key \[MAN-NZ900 PDF p.26; MAN-NZ9 PDF p.34; MAN-NX PDF p.22\]; no reference command reads its state. HA offers it as `button.…_hide_picture`.

Notes:

- The NZ500 manual's table has exactly the 20 codes marked ✓ \[MAN Remote Control Code\]. All other codes come from libraries written for older remotes. Their effect on an NZ500 is **unverified**. The maintainer's dashboard uses `mode-1`..`mode-10`; whether those map to anything on an NZ500 is unconfirmed.
- Core accepts `_` or `-` spellings and the legacy names `anamo`, `lens_ap`, `hdmi1`, `hdmi2` \[CORE remote.py RENAMED\_COMMANDS\].
- The custom integration also accepts `REMOTE_*` names and **raw 4-hex codes** \[CUST remote.py\].

---

## 7. Command families

Columns: Function | Command code | Operation values | Reference reply | Models/notes. Values are ASCII. "NZ500 (lib)" = what pyjvcprojector 2.1.1 resolves for **CS20242/D8A2**. "Spec" = \[SPEC\] for NZ7/8/9/NP5. Where they differ, both are shown.

Every row was checked against \[CMD24\] Table 3-18 (operation and reference marks) and its value tables on 2026-12-05: where \[CMD24\] has the command, the "NZ500" values and the library's table (`lib/pyjvclink/commands.py`) match it unless the row says otherwise. A row with no \[CMD24\] tag is a command the NZ700/NZ500 document doesn't have. The other families' values are in `scripts/families/` (§7a).

### 7.1 Basic

| Function | Code | Operation values | Reference reply | Models/notes |
| --- | --- | --- | --- | --- |
| Null / connection check | `00 00` | (none) | n/a | All; works in standby \[SPEC §4.1; MAN; CMD24 Table 3-1\] |
| Power | `PW` | `0` off→standby, `1` on | `0` standby, `1` on, `2` cooling, `3` warming (\[CMD24\]/\[CMD25\] "Sequence of power-on"; \[SPEC\]/\[CMD21\]/\[CMD18\] "Reserved"; warming on every family, see §4), `4` error/emergency | All \[SPEC §4.2; MAN; CMD24 Tables 3-3, 3-4; LIB Power\]. Op timeout: see §3 |
| Input | `IP` | `6` HDMI-1, `7` HDMI-2 | same | All. Op timeout 10 s \[LIB\]. Spec "Data length 1 or 2" \[SPEC §4.3; CMD24 Table 3-6\]. Older X-series also `0` S-video, `1` video, `2` component, `3` PC \[CUST formatter, legacy\] |
| Signal present | `SC` | (ref only) | `0` no signal/out of range, `1` signal | Not answered when not powered on \[SPEC §4.8; CMD24 §3.8, Table 3-14\] |
| Model | `MD` | (ref only) | `ILAFPJ -- XXXX` (14 bytes) | §5 |
| Remote pass-through | `RC` | 4-hex key code | (op only) | §6 \[CMD24 Table 3-7\] |
| Setup | `SU` + `RS1` (compatible protocol) / `RC0`/`RC1` (IR A/B code) | (op) | `SURC` ref ✓; `SURS` no ref | \[SPEC §4.5; CMD24 Table 3-10\]. Not used by either integration |
| Gamma data upload | `GR`/`GG`/`GB` | ACK, then 512 bytes binary (256 × 16-bit LE), then a second ACK | ACK, then 512 bytes | Only when gamma table is Custom1/2/3 and powered on. Written to EEPROM immediately \[SPEC §4.6; CMD24 3.6\]. NZ500: read live 2026-12-01 at Custom 1: three 10-bit curves, 0 to 1023. An upload of the identical red curve got no ACK, whether the 512 bytes followed the ACK or the command at once, and the curve read back unchanged \[LIVE\] |
| Panel alignment zone data | `PR`/`PB` | ACK, then 256 bytes (11×11 zones, H/V, −31..+31, LE) | 256 bytes | \[SPEC §4.7; CMD24 §3.7, Table 3-12\]: one byte per value, horizontal then vertical, 242 bytes of zones and bytes 243 to 256 reserved (the document's "121 × 2 + 13 (reserved) = 256" miscounts). Not in the library |
| LAN setup | `LS` + `DS` DHCP (`0`/`1`), `IP`/`SM`/`DG` (8 hex), `MA` MAC (ref, 12 chars), `RS1` network restart, `PT` port (4 hex) |  |  | \[SPEC §4.11; CMD24 §3.11, Table 3-67\]: `MA` is reference only and `RS` operation only. MAC via `?LSMA` \[LIB MacAddress\] |
| Service setup | `SS` | — | — | Listed only \[SPEC §3.5; CMD24 §2.4\] |

### 7.2 Picture: modes and profiles (`PM…`)

| Function | Code | Operation values | Reference reply | Models/notes |
| --- | --- | --- | --- | --- |
| Picture mode | `PMPM` (Special4, 2 chars) | **NZ500 (lib):** `01` Cinema, `03` Natural, `0B` Frame Adapt HDR (1), `0C` SDR1, `0D` SDR2, `0E` HDR1, `0F` HDR2, `14` HLG, `15` HDR10+, `17` FILMMAKER MODE, `18` Frame Adapt HDR2, `1B` Vivid. **Spec (NZ7-9):** `00` Film (NZ9/8), `01`, `03`, `04` HDR10, `0B` FA-HDR1, `0C`–`11` User1–6, `14` HLG, `15` HDR10+, `16` PanaPQ, `17` FMM, `18` FA-HDR2, `19` FA-HDR3. CS20241 (NZ800/900) adds `1B` Vivid, `1C` Natural LL, `1D` HDR10 LL, `1E` HLG LL. | same | \[SPEC Table 4-19 p.31\]; \[LIB PictureMode\]. Op timeout 10 s. Matches \[MAN\] NZ500 list: Natural, Vivid, SDR1, SDR2, Cinema, FA-HDR1/2, HDR1/2, FMM, HDR10+, HLG. \[CMD24 Table 3-19\] has exactly these 12 codes. Fork maps the same 12 codes \[CUST select.py\] |
| Picture mode per content (defaults) | `ISHD` HDR10 / `ISHL` HLG / `ISS2` SDR(2D) / `ISS3` SDR(3D) | **NZ500 (lib) ISHD:** `4` HDR1, `5` HDR2, `8` FA-HDR, `C` FA-HDR2, `F` Last Setting. **ISS2:** `1` Natural, `2` SDR1, `3` SDR2, `8` Cinema, `E` Vivid, `F` Last \[CMD24 Tables 3-40, 3-41\]. ISHL/ISS3: **not mapped for CS20242**, and not in \[CMD24\]. **Spec:** ISHD `1` HDR10, `5`–`7` User4–6, `8` FA-HDR, `9` PanaPQ, `C` FA-HDR2, `D` FA-HDR3, `F` Last; ISHL `1` HLG, `5`–`7` User4–6, `F`; ISS2/ISS3 `1` Natural, `2`–`4` User1–3, `8` Cinema, `9` Film (NZ9/8), `F` Last | same | \[SPEC Tables 4-48..51 p.37–38\]; \[LIB\] |
| FILMMAKER MODE auto | `ISFS` | `0` Manual, `1` Auto | same | CS20241/242/221 \[SPEC Table 4-52; CMD24 Table 3-42; LIB\] |
| Content type (set) | `PMCT` | `0` Auto, `1` SDR, `2` HDR10+, `3` HDR10, `4` HLG | same | CS20241/242/221 (CS20191 lacks 2) \[SPEC Table 4-37; CMD24 Table 3-32; LIB\]. Op timeout 10 s |
| Content type auto-detected | `PMAT` | **ref only** (op "-") | `1` SDR, `2` HDR10+, `3` HDR10, `4` HLG | \[SPEC Table 4-18 (op "-", from PDF p.27), Table 4-41; CMD24 Table 3-18 (op "-"), Table 3-33\]. Not in pyjvcprojector. Used by the custom integration \[CUST\] |
| Color profile auto-detected | `PMAF` | **ref only** | NZ500: \[CMD24 Table 3-34\], the colour profile codes without Auto and Anime | Captured `03` BT.709 in SDR, `24` BT.2020 (Normal) in HDR10 \[CAP\] |
| Color profile | `PMPR` (2 chars) | **NZ500 (lib):** `00` Off, `03` BT.709, `04` Cinema, `06` Anime (NZ700 only), `08` Video, `0B` BT.2020 Wide (NZ700 only), `0E`–`11` Custom1–4, `21` DCI, `23` Vivid, `24` BT.2020 Normal, `25` Off Wide (NZ700 only), `26` Auto. **Spec:** adds `01`/`02` Film1/2, `12` Custom5, `22` Custom6 (NZ7/8/9/NP5 per model) | same | Picture-mode dependent acceptance \[SPEC note (\*1); CMD24 note (\*1)\]. \[SPEC Table 4-21; CMD24 Table 3-20 (Anime, BT.2020 (Wide) and Off (Wide) marked for the NZ700 only); LIB ColorProfile\] |
| Color temp table | `PMCL` (2 chars) | **NZ500 (lib):** `00` 5500K, `02` 6500K, `04` 7500K, `08` 9300K, `09` High Bright, `0A` Custom1, `0B` Custom2, `0C` HDR10, `0D`/`0E` Xenon1/2 (NZ700 only), `14` HLG, `15` HDR10+ | same | The spec's own example sends a single `2` for 6500K (`!PMCL` + `0x32`), but Table 4-22 gives the 2-char `02`. The spec contradicts itself; libraries send 2 chars \[SPEC p.44 vs Table 4-22; LIB\]. \[CMD24\] repeats both: Example 1 p.38 sends `0x32`, Table 3-21 gives `02` (and prints HEX `0x30 0x34`/`0x30 0x35` beside ASCII `1 4`/`1 5` for HLG and HDR10+, a copy slip). The NZ500 answers `02` \[CAP\] |
| Color temp correction | `PMCC` | `00` 5500K, `02` 6500K, `04` 7500K, `08` 9300K, `09` High Bright, `0D`/`0E` Xenon1/2 (NZ700) | same | \[SPEC Table 4-23; CMD24 Table 3-22; LIB\] |
| Gain R/G/B | `PMGR` `PMGG` `PMGB` | Numeric (NZ500 menu −255..0) | Numeric | \[SPEC Table 4-18; CMD24 Table 3-18\]; range \[MAN Picture Settings\]. Applies when Color Temp is HDR10/HLG/Custom1/2 \[MAN\]. Neither old library supports it; JVC Connect does |
| Offset R/G/B | `PMOR` `PMOG` `PMOB` | Numeric (−50..+50) | Numeric | Same as above |
| Gamma table | `PMGT` (2 chars) | NZ500: `00` 2.2, `01` Cinema1, `02` Cinema2, `04`–`06` Custom1–3, `07` HDR(HLG), `08` 2.4, `09` 2.6, `0C` HDR(PQ), `15` HDR(Auto), `16` Vivid | same | \[CMD24 Table 3-23\]; the menu offers the same set, and which ones depend on the picture mode \[MAN Gamma/Tone Mapping\]. Captured `04` in SDR and `15` in HDR10 \[CAP\]; writes read back live \[LIVE\] |
| Gamma correction | `PMGC` (Special4) | NZ500: `01` Cinema1, `02` Cinema2, `04` Import, `05`–`0D` 1.8…2.6 (0.1 steps), `14` HDR(HLG), `15` HDR(PQ), `17` Vivid | same | \[CMD24 Table 3-24\]. The base of a Custom gamma table \[MAN\]: answered at Custom 1 (`0A`), silent at HDR(Auto) \[CAP\]. Writes read back live \[LIVE\] |
| Gamma data R/G/B (via PM) | `PMDR` `PMDG` `PMDB` (Special2) | 512 bytes binary | 512 bytes | \[SPEC Table 4-18, Ex.3 p.45; CMD24 Table 3-18, §3.10.6 Ex.3 p.39\]. The library reads the curves with `GR`/`GG`/`GB` instead |
| Picture tone W/R/G/B | `PMFW` `PMFR` `PMFG` `PMFB` | Numeric (−16..+16 on NZ500) | Numeric | \[SPEC; CMD24; MAN\] |
| Bright level W/R/G/B | `PMRW` `PMRR` `PMRG` `PMRB` | Numeric (−7..+7) | Numeric | \[SPEC; CMD24; MAN\] |
| Dark level W/R/G/B | `PMKW` `PMKR` `PMKG` `PMKB` | Numeric (−7..+7) | Numeric | \[SPEC; CMD24; MAN\] |
| Contrast / Brightness / Color / Tint | `PMCN` / `PMBR` / `PMCO` / `PMTI` | Numeric (−50..+50) | Numeric | \[SPEC Table 4-18; CMD24 Table 3-18; MAN\]. Ref example `?PMBR` → `FFFD` = −3 \[SPEC p.46; CMD24 Ex.2 p.40\] |
| Color management on/off | `PMCB` | `0` Off, `1` On | same | \[SPEC Table 4-27; CMD24 Table 3-26; LIB ColorManagement\] |
| CMS hue (R/Y/G/C/B/M) | `PMHR` `PMHY` `PMHG` `PMHC` `PMHB` `PMHM` | Numeric (−30..+30) | Numeric | \[SPEC; CMD24; MAN\] |
| CMS saturation | `PMSR` `PMSY` `PMSG` `PMSC` `PMSB` `PMSM` | Numeric −30..+30 | Numeric | \[CMD24; MAN Color Management\]. Writes read back live \[LIVE\] |
| CMS brightness | `PMLR` `PMLY` `PMLG` `PMLC` `PMLB` `PMLM` | Numeric −30..+30 | Numeric | \[CMD24; MAN Color Management\]. Writes read back live \[LIVE\] |
| User picture mode names | `PMU1`..`PMU6` (Special10) | 10 ASCII chars, space-padded, sent after the operation's ACK and ACKed again | 10 chars, **unframed** (see §9) | \[SPEC Table 4-18, §4.10.4\]. NZ500: `PMU1` SDR1, `PMU2` SDR2, `PMU3` HDR1, `PMU4` HDR2 \[CMD24 §3.10.5; CAP\]. Up to 10 letters, digits, symbols and spaces, no leading or trailing space \[MAN\]. Sent inline (`PMU2` + 10 chars + LF), the NZ500 doesn't ACK \[LIVE\]. Same for `INM1`–`INM5` |
| Calibrator info | `PMCI` (Special3, 18 chars) | ASCII | ASCII | \[SPEC Table 4-18; CMD24 Table 3-18, p.27\]. The library reads it only |

### 7.3 Light source / dynamic / HDR

| Function | Code | Operation values | Reference reply | Models/notes |
| --- | --- | --- | --- | --- |
| Light (LD/lamp) power preset | `PMLP` | `0` Low, `1` High, `2` Mid | same | LD models: `0` = current 109, `1` = 219, `2` = 160 \[SPEC Tables 4-31/4-32\]. Note (\*8): "From v3.00 onwards, LD Power sets the current value corresponding to the conventional parameters (Low/Mid/High)". NZ500 (lib): low/high/mid, as \[CMD24 Table 3-28\] (`0` 109, `1` 219, `2` 160; note (\*5) as (\*8) above). Older lamp models: `0` Normal, `1` High \[LIB LightPower\]. \[LIVE\] reads "high" |
| LD current value | `PMCV` | Numeric (4 hex) | Numeric | Spec: NZ9/8/7 ✓, NP5 ✗ \[SPEC Table 4-18 p.27, red row\]. pyjvcprojector CS20241/242: value = (n−109)/110 → 0.0..1.0; write `round(110·v+109)` as `%04X` \[LIB LaserPowerParameter\]. Fork: maps 109..219 linearly to 1..100 \[CUST number.py\]. NZ500 menu "LD Power 0 to 100" \[MAN\]. **The exact relation between the 0–100 menu value and the protocol value is UNVERIFIED.** Both libraries assume 109..219. \[CMD24 Table 3-28\] (LD Power data for `PMLP`) gives the presets as Low 109, High 219, Mid 160, and the NZ500 reported `00DB` = 219 at High \[CAP\]. \[CMD24\] lists `PMCV` as Numeric with operation and reference but gives no range: 109..219 is the presets' span, which pyjvcprojector also uses \[LIB\]. A write of 164 read back as 164 \[LIVE 2026-12-01\]. The integration shows LD current as a percentage of 109..219. |
| Lens aperture | `PMLA` | Numeric (NZ500 menu −15..0) | Numeric | \[SPEC; CMD24; MAN\]. Not in libs. −15..0 on the NZ900/NZ800 and NZ9/NZ8/NZ7 \[MAN-NZ900; MAN-NZ9\] and the NP5 \[WEB-NP5\]. No JVC source gives an NX range; the maintainer confirmed the NX uses the same −15..0 \[OWNER 2026-12-03\] |
| Intelligent lens aperture | `PMDI` | `0` Off, `1` Auto1, `2` Auto2 | same | NP5 and older only \[SPEC Table 4-20; LIB\]. Not NZ500: not in \[CMD24\] |
| Dynamic control | `PMDC` | **NZ500 (lib):** `0` Off, `1` Low, `2` High, `3` Balanced. **Spec (NZ9/8/7):** `0` Off, `1` Mode1, `2` Mode2, `3` Mode3; NP5 ✗ | same | \[SPEC Table 4-26; CMD24 Table 3-25; LIB DynamicControl; MAN "Off, Low, High, Balanced"\]. lib `depends={LowLatencyMode: off}` |
| Deep Black | `PMBK` | `0` Off, `1` On | same | \[CMD24 Table 3-35\] lists it for the NZ700/500 family with operation and reference. \[MAN\] Not in HDR10+ mode. Answers only with HDR content \[CAP\]. A write isn't tested yet: it needs an HDR source playing |
| Highlight color | `PMBE` | `0` Low, `1` Mid, `2` High | same | lib: CS20241 only. Not in \[CMD24\] |
| HDR level / HDR Quantizer | `PMHL` | `0` Auto(Normal), `1` −2, `2` −1, `3` 0, `4` +1, `5` +2, `6` Auto(Wide) | same | \[SPEC Table 4-35; LIB HdrLevel (CS20241/242/221)\]. NZ500: FA-HDR1/2 and FMM clip points −2 = 600, −1 = 400, 0 = 300, +1 = 200, +2 = 150 nits. HDR10+ mode uses Low/Mid/High instead \[MAN\], sent as `2` Low, `3` Mid, `4` High (the codes of −1, 0, +1) \[CMD24 Table 3-30 p.30; CMD25 Table 4-34\]. On the NZ900/NZ800 the same goes for HDR Vivid, picture mode `19` ("Frame Adapt HDR 3 / HDR Vivid") \[CMD25 Tables 4-19, 4-34\]; its manual has HDR Vivid with High/Mid/Low and no Frame Adapt HDR 3 \[MAN-NZ900 p.63\]. On the NZ9 family `19` is Frame Adapt HDR 3 with the full range. The integration offers Low/Mid/High while the picture mode is HDR10+ on the NZ700/NZ500 and NZ900/NZ800, or HDR Vivid on the NZ900/NZ800 (added 2026-12-05). Not yet tried live |
| HDR processing | `PMHP` | `1` Static, `2` Frame-by-Frame, `3` Scene-by-Scene (`0` HDR10+ is **read-only** on CS20241/242 per lib) | `0` HDR10+, `1`, `2`, `3` | \[SPEC Table 4-36; CMD24 Table 3-31: HDR10+ "valid only for reference when Picture Mode is HDR10+"; LIB\]. Readable only with HDR input. \[LIVE\] read "frame\_by\_frame" during HDR10 |
| Mapping level | `PMTL` | Numeric | Numeric | \[SPEC Table 4-18\]. Not in the old libraries or \[CMD24\] |
| Theater Optimizer | `PMNM` / `PMNL` / `PMNP` | `0`/`1`; level `0` Auto(Normal), `1`..`5` = −2..+2, `6` Auto(Wide); processing `1` = start | same | \[SPEC Tables 4-38..40\]. lib: CS20241/221/191, **not CS20242** (NZ500 menu does not list it \[MAN\], nor does \[CMD24\]) |
| Low latency | `PMLL` | `0` Off, `1` On | same | \[SPEC Table 4-28\]. lib: **not CS20242**; not in \[CMD24\] |
| ALLM | `ISAL` | `0` Off, `1` On | same | \[CMD25 Table 4-54\]: NZ900/NZ800 only. Not in \[CMD24\], \[CMD21\] or \[CMD18\]. lib: CS20241 only. Switch entity, not yet tested live |
| Clear Motion Drive | `PMCM` | **NZ500 (lib):** `0` Off, `6` High, `7` Low. **Spec / others:** `0` Off, `3` Low, `4` High, `5` Inverse Telecine | same | \[SPEC Table 4-29; LIB ClearMotionDrive\]. lib `depends={LowLatencyMode: off}`. \[CMD24 Table 3-27 p.30\] contradicts itself: HEX `0x33`/`0x34` but ASCII `'6'`/`'7'` for High/Low. The library uses ASCII `6`/`7`, as pyjvcprojector does for CS20242 \[LIB\]. Only Off (`0`) has been seen on the NZ500 \[CAP\]; High and Low need a live check |
| Motion enhance | `PMME` | `0` Off, `1` Low, `2` High | same | lib: not CS20242; not in \[CMD24\] |
| 8K e-shift | `PMUS` | `0` Off, `1` On | same | 8K models; NP5 ✗ \[SPEC Table 4-33\]; lib: not CS20242; not in \[CMD24\] |
| Graphic mode | `PMGM` | **NZ500 (lib):** `0` High, `1` Low, `2` Off. **Spec:** `0` Standard, `1` High-res, `2` High-res2, `F` Off (ref only, in FMM) | same | \[SPEC Table 4-34; CMD24 Table 3-29; LIB GraphicMode; MAN "Off, Low, High"\] |
| Enhance | `PMEN` | Numeric (0..10) | Numeric | \[SPEC; CMD24; MAN\] |
| Smoothing | `PMST` | NZ500: Numeric \[CMD24\], 0..10 \[MAN\]; captured `0000` in SDR and HDR10 \[CAP\]. lib CS20241: `0000` On / `0001` Off | same | The CS20241 on/off encoding doesn't apply to the NZ500 family |
| NR / Block NR / Mosquito NR | `PMRN` / `PMBN` / `PMQN` | Numeric | Numeric | \[SPEC\]. Not in \[CMD24\] |

### 7.4 Input signal (`IS…`)

| Function | Code | Operation values | Reference reply | Models/notes |
| --- | --- | --- | --- | --- |
| HDMI input level | `ISIL` | `0` Standard (16-235), `1` Enhanced (0-255), `2` Super White (16-255), `3` Auto | same | \[SPEC Table 4-43; CMD24 Table 3-36; LIB\] |
| HDMI color space | `ISHS` | `0` Auto, `1` YCbCr 4:4:4, `2` YCbCr 4:2:2, `3` RGB | same | \[SPEC Table 4-44; CMD24 Table 3-37; LIB\] |
| HDMI 2D/3D | `IS3D` | `0` 2D, `1` Auto, `3` SbS, `4` T&B | same | \[SPEC Table 4-45\]. Not in \[CMD24\]: the NZ700/NZ500 has no 3D commands, though pyjvcprojector offers `IS3D` on CS20242 |
| 3D phase / parallax / crosstalk | `IS3P` / `ISLV` / `ISCA` | Numeric | Numeric | \[SPEC\]. Not in \[CMD24\] |
| Aspect | `ISAS` | `2` Zoom, `3` Auto, `4` Native | same | \[SPEC Table 4-46; CMD24 Table 3-38; LIB\] |
| Mask | `ISMA` | `1` On, `2` Off | same | \[SPEC Table 4-47; CMD24 Table 3-39; LIB\]. NZ500: Off/On, each edge 0..220 \[MAN\] |
| Mask L/R/T/B | `ISML` `ISMR` `ISMT` `ISMB` | Numeric | Numeric | Only when Mask is On \[CMD24 note (\*2) p.26\], which \[CMD24\] marks in the operation column instead of a tick; see §3.1 for the older documents' "Custom1-3" wording |

### 7.5 Installation (`IN…`)

| Function | Code | Operation values | Reference reply | Models/notes |
| --- | --- | --- | --- | --- |
| Lens focus near/far, zoom tele/wide, shift L/R/U/D (continuous) | `INFN` `INFF` `INZT` `INZW` `INSL` `INSR` `INSU` `INSD` | `0` Stop, `1` Start | same | \[SPEC Table 4-53; CMD24 Table 3-43\]. One motor at a time; a request while another runs is rejected, and a motor stops at its limit \[CMD24 (\*3)\]. Not tried live |
| Lens one-shot steps | `IN1N` `IN1F` `IN1T` `IN1W` `IN1L` `IN1R` `IN1U` `IN1D` | none | — | \[SPEC Table 4-18; CMD24 Table 3-18\]. \[CMD24\] ticks reference too, but with data type "None" there is nothing to read; the library sends them as operations only. `IN1N` then `IN1F` ACKed live \[LIVE\] |
| Lens image pattern / lens lock | `INIP` / `INLL` | `0` Off, `1` On | same | \[SPEC Table 4-54; CMD24 Table 3-44\] |
| Pixel adjust H/V R/B | `INXR` `INXB` `INYR` `INYB`; pattern `INP2` | Numeric −2..+2 pixels; `INP2` `0` Off, `1` On | same | Whole-screen pixel adjust −2..+2, pattern Off/On \[MAN Pixel Adjust\]. Captured `INXR` `FFFF` (−1) \[CAP\]; −2 and the pattern switch read back live \[LIVE\]. Zone data is `PR`/`PB`, 256 bytes binary \[CMD24 3.7\], not in the library |
| Installation style | `INIS` | `0` Front, `1` Ceiling(F), `2` Rear, `3` Ceiling(R) | same | \[SPEC Table 4-55; CMD24 Table 3-45\] |
| Keystone V | `INKV` | Numeric −7..+7 | Numeric | \[CMD24; MAN Keystone\]. Writes read back live \[LIVE\] |
| Anamorphic | `INVS` | `0` Off, `1` A, `2` B, `3` C, `4` D | same | \[SPEC Table 4-56; CMD24 Table 3-46; LIB (CS20241/242/221/191)\]. NZ500: A = vertical stretch 2.35:1 at 3840 width; B = horizontal compress 16:9; C/D = Panamorph DCR only \[MAN\]. \[LIVE\] reads "off" |
| Screen adjust data / switch | `INSA` / `INSC` | Numeric / `0`,`1` | same | \[SPEC Table 4-57; CMD24 Table 3-18 (Numeric), Table 3-47\]. `INSA` is the Screen No.: a mode per screen model from JVC's table, 0 to 211 with no 119; 0 to 3 for screens not listed \[SCR\]. Captured `0000` \[CAP\]. The projector ignores a write (no ACK) while `INSC` is off \[MAN; LIVE\]; with it on, modes 1 and 174 (`00AE`) read back \[LIVE\] |
| Panel alignment switch | `INPA` | `0` Off, `1` On | same | \[SPEC Table 4-58; CMD24 Table 3-48\] |
| **Installation mode load** | `INML` | `0`..`9` = Memory 1..10 (**NZ500: 5 memories**, Mode 1–5 \[MAN\]; lib CS20242 `0`..`4`) | **Spec: reference NOT supported** (Operation ✓, Reference "-", PDF p.28); the same in \[CMD24 Table 3-18 p.26\], for Save (`INMS`) too, with `0`..`4` = Memory 1..5 \[CMD24 Table 3-49\]. The library writes both and reads neither | lib marks it reference=True, op timeout **60 s**. \[LIVE\] core's `select.jvc_projector_installation_mode` has **never had a value** over 10 days, consistent with no reference reply (or with not being polled; see parity) |
| Installation mode names | `INM1`..`INM9`, `INMA` (Special10) | 10 chars | 10 chars | \[SPEC\]. NZ500: `INM1`..`INM5` \[CMD24 Table 3-18\], names up to 10 chars \[MAN\] |
| High altitude | `INHA` | `0`/`1` | same | \[SPEC Table 4-60; CMD24 Table 3-50\] |
| Screen size / gain / aspect | `INNS` / `INNG` (Special4) / `INNA` |  |  | \[SPEC Table 4-18\]. NZ500 has `INNA` only: `0` 16:9, `1` 17:9, `2` CinemaScope \[CMD24 Table 3-51\]; writes read back live \[LIVE\] |

Installation memories store lens, pixel adjust, mask, anamorphic, screen setting, installation style, keystone and aspect \[MAN\].

### 7.6 Display (`DS…`)

| Function | Code | Values | Notes |
| --- | --- | --- | --- |
| Back color | `DSBC` | `0` Blue, `1` Black | \[SPEC Table 4-61; CMD24 Table 3-52\] |
| Menu position | `DSMP` | `0`..`6` = Left-Top, Right-Top, Center, Left-Bottom, Right-Bottom, Left, Right | \[SPEC Table 4-62; CMD24 Table 3-53\] |
| Source display / Logo | `DSSD` / `DSLO` | `0`/`1` | \[SPEC Table 4-63; CMD24 Table 3-54\] |
| Language | `DSLA` | `0` JA, `1` EN, `2` DE, `3` ES, `4` IT, `5` FR, `6` PT, `7` NL, `8` PL, `9` NO, `A` RU, `B` zh-Hans, `C` zh-Hant | \[SPEC Table 4-64\]. The NZ700/NZ500 has no `A` Russian \[CMD24 Table 3-55 p.34\], nor does the NZ900/NZ800 \[CMD25 Table 4-69\]; the NZ9 and NX families have it \[CMD21 Table 4-62; CMD18 Table 4-47\] |

### 7.7 Function (`FU…`)

| Function | Code | Values | Notes |
| --- | --- | --- | --- |
| Trigger | `FUTR` | `0` Off, `1` Power, `2` Anamo, `3`..`C` = Inst.1..10 | \[SPEC Table 4-65\]. NZ900/NZ800: `0`..`C` (Inst. 1..10) \[CMD25 Table 4-72 pp.41–42\] (fixed 2026-12-05: the transcription stopped at the page break, at Inst. 5); NZ9 family `0`..`C` \[CMD21 Table 4-63\]; NX `0`..`C` \[CMD18 Table 4-48\]. \[CMD24\] has no `FUTR`, so the NZ700/NZ500 gets no trigger entity. lib: **not CS20242** |
| Off timer | `FUOT` | `0` Off, `1`..`4` hours | \[SPEC Table 4-66; CMD24 Table 3-56; LIB generic\] |
| ECO mode | `FUEM` | `0` Off, `1` On | **Must be Off for LAN control in standby** \[MAN\]. \[CMD24 Table 3-57\] |
| Hide Eco | `FUHE` | `0`/`1` | NP5 ✗ \[SPEC\]; lib CS20241/242/172. \[CMD24 Table 3-57\] |
| Control4 | `FUCF` | `0`/`1` | \[SPEC Table 4-68; CMD24 Table 3-58\] |

### 7.8 Information (`IF…`, reference only)

| Function | Code | Reply | Models/notes |
| --- | --- | --- | --- |
| Input display | `IFIN` | `6` HDMI-1, `7` HDMI-2 | \[SPEC Table 4-69; CMD24 Table 3-59\]. Custom integration polls it \[CUST\] |
| Source / resolution | `IFIS` (2 chars) | `02` 480p, `03` 576p, `04` 720p50, `05` 720p60, `06` 1080i50, `07` 1080i60, `08` 1080p24, `09` 1080p50, `0A` 1080p60, `0B` No Signal, `0C` 720p3D, `0D` 1080i3D, `0E` 1080p3D, `0F` Out of Range, `10`–`14` 4K(4096) 60/50/30/25/24, `15`–`19` 4K(3840) 60/50/30/25/24, `1C` 1080p25, `1D` 1080p30, `1E`–`22` 2048×1080 p24/25/30/50/60, `23` 3840×2160p120, `24` 4096×2160p120, `25` VGA, `26` SVGA, `27` XGA, `28` SXGA, `29` WXGA 1280×768, `2A` WXGA+, `2B` WSXGA+, `2C` WUXGA, `2D` WXGA 1280×800, `2E` FWXGA, `2F` WXGA++, `30` UXGA, `31` QXGA, `32` WQXGA, `34` 4096×2160 100Hz, `35` 3840×2160 100Hz, `36` 1080p100, `37` 1080p120, `38`–`3C` 8K 60/50/30/25/24, `3D` WQHD60, `3E` WQHD120, `3F` 8K48 | \[SPEC Table 4-70 p.41\]; the same 59 codes in \[CMD25 Table 4-77\] and \[CMD21 Table 4-68\]; \[CMD18 Table 4-53\] stops at `32`. The NZ700/NZ500 lists 32: `02,03,04,05,08,09,0A,0B,0F,10–19,1C–22,25,26,2C,30,31,3D` (no interlaced, 3D, 100/120 Hz or 8K) \[CMD24 Table 3-60\], the same subset as pyjvcprojector's CS20242 \[LIB Source\]. Fixed 2026-12-05: the library gave the NZ700/NZ500 all 59. \[LIVE\] seen: 4k-3840-24, 4k-3840-60, 1080p-60, no-signal |
| Horizontal / vertical resolution | `IFRH` / `IFRV` | Numeric (pixels) | \[SPEC\]. **In neither integration** |
| Horizontal / vertical frequency | `IFFH` / `IFFV` | Numeric = value × 100 (63.98 kHz → `18FE`) | \[SPEC note (\*4)\]. **In neither** |
| Color depth | `IFDC` | `0` 8-bit, `1` 10-bit, `2` 12-bit | \[SPEC Table 4-71; CMD24 Table 3-61\]. \[LIVE\] 12-bit (HDR10), 8-bit (SDR) |
| Color space | `IFXV` | `0` RGB, `1` YCbCr 4:2:2, `2` YCbCr 4:4:4, `3` YCbCr 4:2:0 | \[SPEC Table 4-72; CMD24 Table 3-62\]. Older models `0` RGB, `1` YUV (`2` xvColor) \[LIB\]. \[LIVE\] ycbcr-422, ycbcr-444, rgb |
| Colorimetry | `IFCM` | `0` No Data, `1` BT.601, `2` BT.709, `3` xvYCC601, `4` xvYCC709, `5` sYCC601, `6` AdobeYCC601, `7` AdobeRGB, `8` BT.2020 CL, `9` BT.2020 NCL, `A` sRGB, `B` DCI-P3 (D65), `C` DCI-P3 (theater) | \[SPEC Table 4-73; CMD24 Table 3-63\]. \[LIVE\] bt-2020-ncl (HDR10), bt-709 |
| HDR (EOTF) | `IFHR` | `0` SDR, `1` HDR, `2` SMPTE ST.2084, `3` Hybrid Log, `4` HDR10+, `F` None | \[SPEC Table 4-74; CMD24 Table 3-64 (with `F` None); LIB\]. \[LIVE\] smpte-st-2084, sdr, none |
| Light source time | `IFLT` | Numeric, hex hours | \[SPEC; CMD24 Table 3-18\]. lib `int(v,16)`. \[LIVE\] 485 h. Available in standby? lib marks limp\_mode, but core polls it only when on |
| Software version | `IFSV` (Special14, 6 chars) | e.g. `03-005` → "03.005" (spec example). NZ500 replies `0102PJ`: the version is the first 4 characters, so 1.02 | \[SPEC §4.10.5, Ex.4\]; \[CMD24 §3.10.6\]; \[CAP\] |
| MaxCLL / MaxFALL | `IFMC` / `IFMF` | Numeric (nits) | \[SPEC Table 4-18 p.28; CMD24 Table 3-18\]. **In neither old integration.** Valuable for HDR. Max DML `IFMD` too, on the NZ700/NZ500 only \[CMD24\] |
| DSC mode | `IFDS` | `0` Off, `1` On | \[SPEC Table 4-75\]. lib: CS20241/221 only. Not in \[CMD24\] |
| Link rate | `IFLR` | `0` Disable (TMDS mode), `1` 3 Gbps/3 lanes, `3` 6/3, `4` 6/4, `5` 8/4, `6` 10/4 (FRL); `2` undefined | \[SPEC Table 4-76; CMD24 Table 3-65\]. \[LIVE\] always "disable" (TMDS) |
| MAC | `LSMA` | 12 chars, e.g. `008088123456` | \[SPEC §4.11.2 Ex.2\]; `E0DADC123456` in \[CMD24 §3.11.2 Ex.2\] |

---

## 7a. Families beyond the NZ700/NZ500

`lib/pyjvclink/families.py` gives the other families their commands, value tables, ranges and model limits. It is generated by `scripts/families/build.py` from `scripts/families/<family>.json`, which were transcribed from \[CMD25\], \[CMD21\] (with what \[SPEC\] Ver. 1.5 adds) and \[CMD18\] with the ranges from the matching manual. Every value label was checked to appear in its document, and every range quotes its manual. The deliberate exceptions are tables in the generator, each with its reason: `SKIP`, `DROP_OPTIONS`, `RELABEL`, `EXTRA_OPTIONS`, `INHERIT`, `MODELS`, `TWINS` and `RANGE`. `python scripts/families/build.py --check` fails if `families.py` is stale, and CI runs it. **None of it has been tried on hardware.**

| Family | Models | Notable differences from the NZ500 |
| --- | --- | --- |
| NZ900/NZ800 | B8A1, B8A2 | Picture modes `0C`–`11` are User1–6 (not SDR1/2, HDR1/2), plus Film, Frame Adapt HDR 3 and low-latency modes; Graphic mode Standard/High-res/High-res2; CMD `3`/`4`/`5`; `PMST` is Smoother (On `0000` / Off `0001`), not Smoothing; 10 installation memories, and a trigger output for each \[CMD25 Table 4-72\]; no Russian menu language \[CMD25 Table 4-69\]; adds Low latency, Motion Enhance, NR, Theater Optimizer with screen size and gain, 8K e-shift, Highlight color, ALLM. Picture mode `19` is HDR Vivid \[MAN-NZ900\]. HDR level in HDR10+ and HDR Vivid is Low/Mid/High as on the NZ500 \[CMD25 Table 4-34\]. |
| NZ9/NZ8/NZ7/NP5 | B5A1, B5A2, B5A3, B5B1 | User1–6 modes; Film only on NZ9/NZ8; CMD `3`/`4`/`5`; LD current on the NZ9/NZ8/NZ7 only, as 109..219 like the NZ500 (\[SPEC\] Ver. 1.5 adds `PMCV` with no range and the same LD power presets, Table 4-31); FILMMAKER MODE setting (`ISFS`, \[SPEC Table 4-52\]); no Deep Black or Smoothing; lens aperture −15..0 on all four (\[CMD21\] marks `PMLA` for the NP5 too; its manual gives no range \[MAN-NZ9 p.66\], JVC's product page does \[WEB-NP5\]); Intelligent lens aperture NP5 only; Dynamic CTRL, e-shift and Hide Eco not on the NP5; Colour temperature Custom1 not on the NZ7 \[CMD21 Table 4-22\], though the manual lists Custom 1 and 2 without model marks (p.68–69); the library follows the document; Russian menu language \[CMD21 Table 4-62\]. The 2021 document predates firmware the manual describes. The manual names FILMMAKER MODE and Frame Adapt HDR 2/3 (p.41), Dynamic CTRL Mode 3 (p.66) and Graphic mode High-res 2 (p.74); \[SPEC\] Ver. 1.5 gives their codes: picture modes `17` FILMMAKER MODE, `18`/`19` Frame Adapt HDR 2/3 (Table 4-19), HDR10 picture modes `C`/`D` Frame Adapt HDR 2/3, Dynamic CTRL `3` Mode3 (Table 4-26), Graphic mode `2` High-res2 and `F` Off, reference only (Table 4-34), HDR level `6` Auto(Wide) (Table 4-35), Theater Optimizer level `6` Auto(Wide) (Table 4-38). pyjvcprojector 2.0 (CS20221) has the same codes \[LIB\]; until 2026-12-05 they rested on it. HDR level has no HDR10+ column in \[SPEC\], so the Low/Mid/High levels stay on the NZ700/NZ500 and NZ900/NZ800. |
| NX | A2B1, A2B2, A2B3; B2A1–B2A3 as alternative codes \[LIB\] | Lamp power Normal/High; Film on NX9/NX7, THX on NX9; 10 memories; CMS axis position; e-shift NX9 only; Russian menu language \[CMD18 Table 4-47\]. Every per-model limit in \[CMD18\] covers the B2A twin too (\[CMD18\] Table 4-16 gives only A2B codes). Colour profiles `12`/`22` are Pana_PQ_HL / Pana_PQ_BL: the 2018 document says Custom5/6, but manual 3.50's Color Profile lists have no Custom5/6 and list Pana_PQ_HL/BL (p.30–32), which pyjvcprojector gives as `12`/`22` \[LIB\]; the manual's Factory Reset text still says "Custom1 to Custom6" (p.71), so this needs a hardware check. Content type, HDR level and processing, the per-content picture modes, Theater Optimizer, picture modes `0B`/`16`, colour profiles `24`–`26`, HDR value `3`, anamorphic `4` D (Table 4-41 stops at C; the manual describes D, p.66) and the installation memory codes `0`–`9` (no table for `INML`) also come from pyjvcprojector 2.0 (CS20191) \[LIB\], not a JVC document. The manual marks BT.2020(Normal) for the NX9/NX7 and gives the NX5 a plain BT.2020 with no JVC code; `24` is left on all three. The NX has no content type reference (`PMAT`), so the integration reads its SDR-only and HDR-only settings according to the HDR status (`IFHR`). Gamma HDR(Auto) and Pana_PQ have no NX codes. |

Every family: power status `3` is warming (§4), and mask edges (`ISML`/`ISMR`/`ISMT`/`ISMB`) are supported, since the manuals say Mask On hides the edge ranges (§3.1).

Left out on purpose (see `SKIP` in the generator): NZ9 screen aspect, size and gain (no value table or encoding). Also left out on every family, because the library offers them nowhere: 3D (`IS3D`, `IS3P`, `ISLV`, `ISCA`, `ISS3`), OSD Dark Mode and Brightness Sync (`DSDM`, `DSBL`), the NX's picture position and original resolution (`ISPH`, `ISPV`, `PMRP`), panel alignment zone data (`PR`/`PB`) and gamma data through `PM` (`PMDR`/`PMDG`/`PMDB`). The calibrator information (`PMCI`) is writable in every document but read only in the library. Lens moves, lens steps, installation memory save and gamma curves stay on the NZ700/NZ500 (`JvcProjector.supports_lens_and_gamma`), although the other documents list lens commands. Choice narrowing by content and picture mode (`select.py`) applies to the NZ700/NZ500 only.

## 8. What each integration polls

| Integration | Interval | Sequence / gating |
| --- | --- | --- |
| **Core** | 10 s when `PW` = standby; **5 s otherwise** | `PW` always. If on: `SC`, `IP`, `IFLT`. If signal: every command that has a **subscribed (enabled) entity** (`async_contexts()`); commands with `depends` are deferred and polled only if the dependency value is met. `IFSV` is fetched once while on. On timeout the whole poll retries up to 12× (1 s sleep). Per-command timeouts after `PW` keep cached values. Signal loss clears signal-derived state. \[CORE coordinator.py\] |
| **Custom (fork)** | 10 s fixed | Connect → NULL test → `PW`, `IP`, `SC` (stops after `PW` if not on) → `MD` once. If on: `IFLT`, `IFIS`, `IFIN`, `IFCM`, `PMAT`, `PMCV`, `PMDC`, `PMPM`. Then disconnect. Each call has a 30 s timeout. When off, sets IFLT to `"power_off"`. \[CUST coordinator.py\] |

---

## 9. Live captures from the NZ500

Tag **\[CAP\]**: read-only captures from the maintainer's NZ500 (model `D8A2`, software `0102PJ`) on 2026-11-07, in `tests/fixtures/nz500/`. Files: `standby`, `sdr` (3840×2160p60, Natural), `hdr10` (3840×2160p24, Frame Adapt HDR), and the power watches `power-on` and `power-off`. Each watch reads `PW` once a second.

| Finding | Detail |
| --- | --- |
| Standby | Only `PW`, `MD` and the `LS` commands answer. `IP`, `SC`, `IFSV`, `IFLT` and `FUEM` get no ACK, so read the light-source hours and firmware while the projector is on. |
| Unframed replies | `PMU1`–`PMU4`, `INM1`–`INM5` and `PMCI` answer an ACK, then 10 (or 18 for `PMCI`) ASCII bytes with no `@` header and no LF. A reader that waits for LF swallows the next command's ACK. |
| ACK, then no reply | A command that doesn't apply to the current mode is ACKed but never answered. SDR: `PMHL`, `PMHP`, `PMBK`, `PMCC`. HDR10: `PMGC`, `PMCC`, and picture tone, bright level and dark level (`PMF*`, `PMR*`, `PMK*`). Polling must not wait the full timeout for these, so gate them by content type and gamma. |
| Readable on the NZ500 | `PMDC` Dynamic Control (`2`) and `PMCM` Clear Motion Drive (`0`) answer, so core's failure to show them is its own bug. `PMBK` Deep Black (`1` in HDR10) and `PMCV` LD current (`00DB` = 219, matching `PMLP` High) answer too. |
| Write support | `PMCV` LD current accepts writes on the NZ500: 164 read back as 164, and the Light Power preset still read High \[LIVE 2026-12-01\]. `PMBK` is untested until an HDR source plays. |
| Exact signal info | `IFRH`/`IFRV` give 3840 × 2160 in both. `IFFV` gives `095E` = 23.98 Hz for the HDR10 source (`IFIS` `19`, 4K(3840)24) and `176C` = 59.96 Hz for the SDR one (`IFIS` `15`, 4K(3840)60). `IFFH` gives `1514` = 53.96 kHz and `34B3` = 134.91 kHz. `IFMC`/`IFMF`/`IFMD` gave 1242/436/4000 nits for the HDR10 source and 0 for SDR. |
| Names | `PMU1`–`PMU4` read "Max Con.", "SDR 2", "HDR 1", "HDR 2" (the maintainer renamed SDR1). `INM1`–`INM5` read "Mode 1" to "Mode 5". `PMCI` is 18 spaces. |
| Other values | `PMLP` `1` (High), `DSBC` `1` (Black), `PMGC` `0A` in SDR. |
| Other families' commands | All 31 commands from other families' documents got no ACK, which matches "Commands that differ by family" above. |
| Timing | Every ACK arrived within 50 ms and every reply within 260 ms. |
| Power on | `0` standby, then `3` warming for about **28 s**, then `1` on. |
| Power off | `1` on, then `2` cooling for about **12 s**, then `0` standby. |
| Connection through power changes | One connection stayed open through warming and cooling, and every `PW` read answered within 80 ms. The NZ500 doesn't drop LAN control during a power change. |
