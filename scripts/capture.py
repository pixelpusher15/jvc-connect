#!/usr/bin/env python3
"""Record read-only exchanges with a JVC projector as test fixtures.

This script sends reference packets only. It has no way to build an
operation packet, so it can't change a setting, press a key or power-cycle
the projector.

Before running:
  - Disable every other client, including both old JVC integrations in HA.
  - Put JVC_HOST and JVC_PASSWORD in .env.
  - Turn the projector on and play a source. In standby only a few commands
    answer, and signal information needs a signal.
  - Leave the remote alone: user operation delays replies.

Run one capture per state, for example:
  python scripts/capture.py --label standby
  python scripts/capture.py --label sdr-1080p
  python scripts/capture.py --label hdr10-4k

To time a power change, start a watch, then power the projector on or off:
  python scripts/capture.py --label power-on --watch 180

A watch reads PW once a second and stops soon after the projector settles.

Replies to LS (LAN setup) commands are zeroed, so the projector's MAC and
network addresses never reach a fixture. Before saving, the file is scanned
for the host, password and those addresses, and it isn't saved if one appears.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_VERSION = 1
DEFAULT_PORT = 20554
AUTH_SALT = "JVCKWPJ"

UNIT_ID = b"\x89\x01"
HEADER_REFERENCE = 0x3F
HEADER_ACK = 0x06
HEADER_RESPONSE = 0x40
END = b"\n"

HANDSHAKE_TIMEOUT = 5.0
RECONNECT_GAP = 0.75
DRAIN_TIME = 0.5

# Commands that may answer in standby or while warming or cooling.
BASIC = ("PW", "MD", "IP", "SC", "IFSV", "IFLT", "FUEM")
LAN = ("LSDS", "LSIP", "LSSM", "LSDG", "LSMA", "LSPT")

# Reference commands listed in JVC's NZ700/NZ500 specification (Nov 2024).
# Left out on purpose: lens moves and one-shots (INF*, INZ*, INS*, IN1*),
# INML and INMS (no reference), and PMDR/PMDG/PMDB (binary gamma data).
DOCUMENTED = (
    # Information
    "IFIN",
    "IFIS",
    "IFRH",
    "IFRV",
    "IFFH",
    "IFFV",
    "IFDC",
    "IFXV",
    "IFCM",
    "IFHR",
    "IFLR",
    "IFMC",
    "IFMF",
    "IFMD",
    # Picture
    "PMPM",
    "PMPR",
    "PMAT",
    "PMAF",
    "PMCT",
    "PMCL",
    "PMCC",
    "PMGT",
    "PMGC",
    "PMGR",
    "PMGG",
    "PMGB",
    "PMOR",
    "PMOG",
    "PMOB",
    "PMFW",
    "PMFR",
    "PMFG",
    "PMFB",
    "PMRW",
    "PMRR",
    "PMRG",
    "PMRB",
    "PMKW",
    "PMKR",
    "PMKG",
    "PMKB",
    "PMCN",
    "PMBR",
    "PMCO",
    "PMTI",
    "PMCB",
    "PMHR",
    "PMHY",
    "PMHG",
    "PMHC",
    "PMHB",
    "PMHM",
    "PMSR",
    "PMSY",
    "PMSG",
    "PMSC",
    "PMSB",
    "PMSM",
    "PMLR",
    "PMLY",
    "PMLG",
    "PMLC",
    "PMLB",
    "PMLM",
    "PMU1",
    "PMU2",
    "PMU3",
    "PMU4",
    "PMCI",
    "PMLP",
    "PMCV",
    "PMLA",
    "PMDC",
    "PMBK",
    "PMCM",
    "PMGM",
    "PMEN",
    "PMST",
    "PMHL",
    "PMHP",
    # Input signal
    "ISIL",
    "ISHS",
    "ISAS",
    "ISMA",
    "ISML",
    "ISMR",
    "ISMT",
    "ISMB",
    "ISHD",
    "ISS2",
    "ISFS",
    # Installation
    "INIP",
    "INLL",
    "INXR",
    "INXB",
    "INYR",
    "INYB",
    "INP2",
    "INIS",
    "INKV",
    "INVS",
    "INSA",
    "INSC",
    "INPA",
    "INHA",
    "INNA",
    "INM1",
    "INM2",
    "INM3",
    "INM4",
    "INM5",
    # Display and function
    "DSBC",
    "DSMP",
    "DSSD",
    "DSLO",
    "DSLA",
    "FUOT",
    "FUHE",
    "FUCF",
)

# These answer an ACK followed by fixed-length ASCII, with no header or LF.
RAW_REPLIES = {
    **{f"PMU{index}": 10 for index in "123456"},
    **{f"INM{index}": 10 for index in "123456789A"},
    "PMCI": 18,
}

POWER_NAMES = {"0": "standby", "1": "on", "2": "cooling", "3": "warming", "4": "error"}

# In JVC's specifications for other families, not the NZ700/NZ500's. The
# projector ignores what it doesn't know, so these only cost a timeout, and
# they show what this model really answers.
PROBES = (
    "PMLL",
    "PMME",
    "PMUS",
    "PMRN",
    "PMBN",
    "PMQN",
    "PMNM",
    "PMNL",
    "PMTL",
    "PMU5",
    "PMU6",
    "PMBE",
    "PMDI",
    "ISAL",
    "ISHL",
    "ISS3",
    "IS3D",
    "IS3P",
    "ISCA",
    "ISLV",
    "INM6",
    "INM7",
    "INM8",
    "INM9",
    "INMA",
    "INNS",
    "INNG",
    "FUTR",
    "IFDS",
    "DSDM",
    "DSBL",
)


class CaptureError(Exception):
    """A problem to report to the user without a traceback."""


@dataclass
class Exchange:
    cmd: str
    source: str
    tx: bytes
    status: str = "no_ack"
    ack: bytes | None = None
    response: bytes | None = None
    ack_ms: int | None = None
    response_ms: int | None = None
    strays: list[bytes] = field(default_factory=list)

    @property
    def raw(self) -> bool:
        return self.cmd in RAW_REPLIES

    @property
    def value(self) -> bytes | None:
        if self.response is None:
            return None
        return self.response if self.raw else self.response[5:-1]


def password_hash(password: str) -> str:
    """Return the auth value: a pre-hashed password as is, or the SHA-256."""
    if re.fullmatch(r"[0-9a-fA-F]{64}", password):
        return password
    return hashlib.sha256((password + AUTH_SALT).encode()).hexdigest()


def build_reference(cmd: str) -> bytes:
    """Build a reference packet. Nothing else in this file writes a command."""
    if not re.fullmatch(r"[A-Z0-9]{2}(?:[A-Z0-9]{2})?", cmd):
        raise ValueError(f"not a reference command: {cmd!r}")
    return bytes([HEADER_REFERENCE]) + UNIT_ID + cmd.encode("ascii") + END


def redact_frame(frame: bytes) -> bytes:
    """Zero the value of an LS reply, keeping its length."""
    if frame[3:5] == b"LS":
        return frame[:5] + b"0" * (len(frame) - 6) + frame[-1:]
    return frame


class Session:
    """One TCP session with the projector."""

    def __init__(self, host: str, port: int, auth: str, ack_timeout: float, response_timeout: float):
        self.host = host
        self.port = port
        self.auth = auth
        self.ack_timeout = ack_timeout
        self.response_timeout = response_timeout
        self.sock: socket.socket | None = None
        self.buffer = b""

    def connect(self) -> None:
        self.close()
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout=HANDSHAKE_TIMEOUT)
            greeting = self._read_exact(5)
            if greeting == b"PJ_NG":
                raise CaptureError(
                    "The projector is busy with another client. Disable both old "
                    "JVC integrations in Home Assistant and close any JVC app."
                )
            if greeting != b"PJ_OK":
                raise CaptureError(f"Unexpected greeting from the projector: {greeting!r}")
            self.sock.sendall(b"PJREQ_" + self.auth.encode("ascii"))
            reply = self._read_exact(5)
        except OSError as err:
            self.close()
            raise CaptureError(f"Can't reach the projector: {err}") from err
        if reply == b"PJNAK":
            self.close()
            raise CaptureError("The projector rejected the password.")
        if reply != b"PJACK":
            self.close()
            raise CaptureError(f"Unexpected handshake reply: {reply!r}")

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()
        self.sock = None
        self.buffer = b""

    def _read_exact(self, size: int) -> bytes:
        assert self.sock is not None
        self.sock.settimeout(HANDSHAKE_TIMEOUT)
        data = b""
        while len(data) < size:
            chunk = self.sock.recv(size - len(data))
            if not chunk:
                raise CaptureError("The projector closed the connection during the handshake.")
            data += chunk
        return data

    def _read_frame(self, deadline: float) -> bytes | None:
        """Return the next LF-terminated frame, or None at the deadline."""
        assert self.sock is not None
        while END not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self.sock.settimeout(remaining)
            try:
                chunk = self.sock.recv(4096)
            except TimeoutError:
                return None
            if not chunk:
                raise ConnectionError("projector closed the connection")
            self.buffer += chunk
        frame, _, self.buffer = self.buffer.partition(END)
        return frame + END

    def _read_raw(self, size: int, deadline: float) -> bytes | None:
        """Return exactly size bytes, or None at the deadline."""
        assert self.sock is not None
        while len(self.buffer) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self.sock.settimeout(remaining)
            try:
                chunk = self.sock.recv(4096)
            except TimeoutError:
                return None
            if not chunk:
                raise ConnectionError("projector closed the connection")
            self.buffer += chunk
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data

    def _await(self, header: int, family: bytes, timeout: float, strays: list[bytes]) -> bytes | None:
        deadline = time.monotonic() + timeout
        while True:
            frame = self._read_frame(deadline)
            if frame is None:
                return None
            if len(frame) >= 6 and frame[0] == header and frame[3:5] == family:
                return frame
            strays.append(frame)

    def _drain(self, strays: list[bytes]) -> None:
        """Collect late replies so they aren't taken for the next command's."""
        deadline = time.monotonic() + DRAIN_TIME
        while (frame := self._read_frame(deadline)) is not None:
            strays.append(frame)

    def reference(self, cmd: str, source: str) -> Exchange:
        assert self.sock is not None
        tx = build_reference(cmd)
        family = cmd[:2].encode("ascii")
        exchange = Exchange(cmd=cmd, source=source, tx=tx)
        started = time.monotonic()
        self.sock.sendall(tx)

        exchange.ack = self._await(HEADER_ACK, family, self.ack_timeout, exchange.strays)
        if exchange.ack is None:
            self._drain(exchange.strays)
            return exchange
        exchange.ack_ms = round((time.monotonic() - started) * 1000)

        exchange.status = "no_response"
        if exchange.raw:
            deadline = time.monotonic() + self.response_timeout
            exchange.response = self._read_raw(RAW_REPLIES[cmd], deadline)
        else:
            exchange.response = self._await(HEADER_RESPONSE, family, self.response_timeout, exchange.strays)
        if exchange.response is None:
            self._drain(exchange.strays)
            return exchange
        exchange.response_ms = round((time.monotonic() - started) * 1000)
        exchange.status = "ok"
        return exchange


def record(exchange: Exchange) -> dict:
    """Return the JSON record for an exchange, with LS values zeroed."""
    response = exchange.response
    if response is not None and not exchange.raw:
        response = redact_frame(response)
    value = response if exchange.raw else response[5:-1] if response else None
    return {
        "cmd": exchange.cmd,
        "source": exchange.source,
        "status": exchange.status,
        "tx": exchange.tx.hex(),
        "ack": exchange.ack.hex() if exchange.ack else None,
        "rx": response.hex() if response else None,
        "value": value.decode("latin-1") if value is not None else None,
        "ack_ms": exchange.ack_ms,
        "rx_ms": exchange.response_ms,
        "strays": [redact_frame(frame).hex() for frame in exchange.strays],
    }


def secrets_from(host: str, password: str, auth: str, exchanges: list[Exchange]) -> set[str]:
    """Return the strings a fixture must never contain, in lower case."""
    secrets = {host, password, auth}
    for exchange in exchanges:
        frames = [exchange.response] if exchange.response and not exchange.raw else []
        frames += exchange.strays
        for frame in frames:
            if frame[3:5] != b"LS":
                continue
            value = frame[5:-1]
            if len(value) >= 8 and value.strip(b"0"):
                secrets.update((value.decode("latin-1"), value.hex()))
    return {secret.lower() for secret in secrets if secret}


def save_fixture(path: Path, lines: list[dict], secrets: set[str]) -> None:
    """Write the fixture atomically, or refuse if a secret is in it."""
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    lowered = text.lower()
    if any(secret in lowered for secret in secrets):
        raise CaptureError("A secret was found in the capture, so it was not saved.")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as temp:
        temp.write(text)
    os.replace(temp_name, path)


def run_capture(
    session: Session,
    include_probes: bool,
    gap: float,
    progress=lambda message: None,
) -> tuple[dict, list[Exchange]]:
    """Run the references and return the summary and the exchanges."""
    session.connect()
    exchanges: list[Exchange] = []
    complete = True

    def ask(cmd: str, source: str) -> Exchange:
        try:
            exchange = session.reference(cmd, source)
        except (ConnectionError, TimeoutError):
            progress(f"Connection dropped at {cmd}, reconnecting.")
            time.sleep(RECONNECT_GAP)
            session.connect()
            exchange = session.reference(cmd, source)
        exchanges.append(exchange)
        time.sleep(gap)
        return exchange

    try:
        power = ask("PW", "basic")
        for cmd in BASIC[1:] + LAN:
            ask(cmd, "basic")
        if power.value == b"1":
            plan = [(cmd, "documented") for cmd in DOCUMENTED]
            if include_probes:
                plan += [(cmd, "probe") for cmd in PROBES]
            for index, (cmd, source) in enumerate(plan, start=1):
                if index % 25 == 0:
                    progress(f"{index} of {len(plan)} commands sent.")
                ask(cmd, source)
    except (ConnectionError, TimeoutError, CaptureError) as err:
        progress(f"Stopped early: {err}")
        complete = False
    finally:
        session.close()

    first = {exchange.cmd: exchange for exchange in reversed(exchanges)}

    def text_of(cmd: str) -> str | None:
        exchange = first.get(cmd)
        if exchange is None or exchange.value is None:
            return None
        return exchange.value.decode("latin-1").strip()

    counts: dict[str, int] = {}
    for exchange in exchanges:
        counts[exchange.status] = counts.get(exchange.status, 0) + 1
    summary = {
        "type": "meta",
        "script_version": SCRIPT_VERSION,
        "complete": complete,
        "model": text_of("MD"),
        "software": text_of("IFSV"),
        "power": text_of("PW"),
        "signal": text_of("SC"),
        "counts": counts,
    }
    return summary, exchanges


def run_watch(
    session: Session,
    seconds: float,
    interval: float,
    settle: float,
    progress=lambda message: None,
) -> tuple[dict, list[dict]]:
    """Read PW until the projector settles after a change, or time runs out."""
    session.connect()
    started = time.monotonic()
    samples: list[dict] = []
    transitions: list[dict] = []
    last: str | None = None
    last_change = started
    changed = False

    while (elapsed := time.monotonic() - started) < seconds:
        sample: dict = {"type": "sample", "t_ms": round(elapsed * 1000)}
        try:
            exchange = session.reference("PW", "watch")
            state = exchange.value.decode("latin-1") if exchange.value else None
            sample.update(status=exchange.status, value=state, rx_ms=exchange.response_ms)
        except (ConnectionError, TimeoutError):
            state = None
            sample.update(status="dropped", value=None, rx_ms=None)
            progress(f"{elapsed:6.1f} s  connection dropped, reconnecting")
            time.sleep(RECONNECT_GAP)
            try:
                session.connect()
            except CaptureError as err:
                sample["status"] = "reconnect_failed"
                progress(f"{elapsed:6.1f} s  {err}")
        samples.append(sample)

        if state is not None and state != last:
            if last is not None:
                changed = True
                transitions.append({"t_ms": sample["t_ms"], "from": last, "to": state})
            last, last_change = state, time.monotonic()
            progress(f"{elapsed:6.1f} s  {POWER_NAMES.get(state, state)}")
        if changed and last in ("0", "1") and time.monotonic() - last_change >= settle:
            break
        time.sleep(interval)
    session.close()

    summary = {
        "type": "meta",
        "mode": "watch",
        "script_version": SCRIPT_VERSION,
        "complete": changed,
        "final": last,
        "transitions": transitions,
    }
    return summary, samples


def load_env(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines from a file. Real environment variables win."""
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip("\"'")
    for key in ("JVC_HOST", "JVC_PASSWORD", "JVC_PORT"):
        if key in os.environ:
            values[key] = os.environ[key]
    return values


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Record read-only exchanges with a JVC projector.")
    parser.add_argument("--label", required=True, help="state being captured, such as hdr10-4k")
    parser.add_argument("--env", type=Path, default=root / ".env", help="file with JVC_HOST and JVC_PASSWORD")
    parser.add_argument("--output-dir", type=Path, default=root / "tests" / "fixtures" / "nz500")
    parser.add_argument("--no-probes", action="store_true", help="skip commands from other families' documents")
    parser.add_argument("--force", action="store_true", help="replace an existing capture with this label")
    parser.add_argument("--watch", type=float, metavar="SECONDS", help="time a power change instead of capturing")
    parser.add_argument("--ack-timeout", type=float, default=2.0)
    parser.add_argument("--response-timeout", type=float, default=3.0)
    parser.add_argument("--gap", type=float, default=0.1, help="seconds between commands")
    return parser.parse_args(argv)


def watch(args, session: Session, path: Path, host: str, password: str, auth: str) -> int:
    print("Watching. Power the projector on or off now.")
    try:
        summary, samples = run_watch(session, args.watch, 1.0, 5.0, print)
        summary["label"] = args.label
        summary["captured_on"] = dt.date.today().isoformat()
        save_fixture(path, [summary, *samples], secrets_from(host, password, auth, []))
    except CaptureError as err:
        print(err, file=sys.stderr)
        return 1
    print(f"Saved {path}")
    if not summary["complete"]:
        print("No power change was seen.")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.label):
        print("Use lower-case letters, digits and hyphens in --label.", file=sys.stderr)
        return 2
    env = load_env(args.env)
    host, password = env.get("JVC_HOST"), env.get("JVC_PASSWORD")
    if not host or not password:
        print(f"Set JVC_HOST and JVC_PASSWORD in {args.env}.", file=sys.stderr)
        return 2
    path = args.output_dir / f"{args.label}.jsonl"
    if path.exists() and not args.force:
        print(f"{path} already exists. Use --force to replace it.", file=sys.stderr)
        return 2

    auth = password_hash(password)
    session = Session(host, int(env.get("JVC_PORT", DEFAULT_PORT)), auth, args.ack_timeout, args.response_timeout)
    if args.watch is not None:
        return watch(args, session, path, host, password, auth)
    try:
        summary, exchanges = run_capture(session, not args.no_probes, args.gap, print)
        summary["label"] = args.label
        summary["captured_on"] = dt.date.today().isoformat()
        lines = [summary, *[record(exchange) for exchange in exchanges]]
        save_fixture(path, lines, secrets_from(host, password, auth, exchanges))
    except CaptureError as err:
        print(err, file=sys.stderr)
        return 1

    print(f"Saved {path}")
    print(f"Model {summary['model']}, software {summary['software']}")
    print(f"Power {summary['power']}, signal {summary['signal']}")
    print(f"Results: {summary['counts']}")
    if summary["power"] != "1":
        print("The projector wasn't on, so only the basic commands ran.")
    elif summary["signal"] != "1":
        print("There was no signal, so signal information may be missing.")
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
