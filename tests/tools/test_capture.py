"""Tests for scripts/capture.py against a local fake projector."""

from __future__ import annotations

import json
import socket
import threading

import capture
import pytest


@pytest.fixture(autouse=True)
def _short_drain(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fake answers at once, so half a second of draining per unanswered command only slows the tests."""
    monkeypatch.setattr(capture, "DRAIN_TIME", 0.02)


PASSWORD = "test-password"
AUTH = capture.password_hash(PASSWORD)
MAC = b"AABBCC112233"
IP_HEX = b"C0000202"


class FakeProjector:
    """A minimal projector: handshake, then answers to known references."""

    def __init__(self, replies, greeting=b"PJ_OK", drop_after=None, ack_only=(), raw=None, power=None):
        self.replies = replies
        documented_raw = {cmd: b"N" * size for cmd, size in capture.RAW_REPLIES.items() if cmd in capture.DOCUMENTED}
        self.raw = documented_raw if raw is None else raw
        self.power = list(power or [])
        self.greeting = greeting
        self.drop_after = drop_after
        self.ack_only = set(ack_only)
        self.received: list[bytes] = []
        self.connections = 0
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while True:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            with client:
                self.connections += 1
                self._handle(client)

    def _handle(self, client):
        client.sendall(self.greeting)
        if self.greeting != b"PJ_OK":
            return
        request = client.recv(len(b"PJREQ_") + len(AUTH))
        if request != b"PJREQ_" + AUTH.encode():
            client.sendall(b"PJNAK")
            return
        client.sendall(b"PJACK")
        buffer = b""
        while True:
            try:
                chunk = client.recv(4096)
            except OSError:
                return
            if not chunk:
                return
            buffer += chunk
            while b"\n" in buffer:
                frame, _, buffer = buffer.partition(b"\n")
                self.received.append(frame)
                if self.drop_after is not None and len(self.received) == self.drop_after:
                    self.drop_after = None
                    return
                self._answer(client, frame)

    def _answer(self, client, frame):
        cmd = frame[3:].decode()
        if cmd == "PW" and self.power:
            self.replies["PW"] = self.power.pop(0) if len(self.power) > 1 else self.power[0]
        if cmd in self.raw:
            client.sendall(b"\x06\x89\x01" + cmd[:2].encode() + b"\n" + self.raw[cmd])
        elif cmd in self.ack_only:
            client.sendall(b"\x06\x89\x01" + cmd[:2].encode() + b"\n")
        elif cmd in self.replies:
            family = cmd[:2].encode()
            client.sendall(b"\x06\x89\x01" + family + b"\n")
            client.sendall(b"\x40\x89\x01" + family + self.replies[cmd] + b"\n")

    def close(self):
        self.server.close()


def on_replies():
    replies = {cmd: b"0000" for cmd in capture.DOCUMENTED}
    replies.update(
        {
            "PW": b"1",
            "MD": b"ILAFPJ -- D8A2",
            "SC": b"1",
            "IP": b"6",
            "IFSV": b"0102  ",
            "IFLT": b"01E5",
            "FUEM": b"0",
            "LSMA": MAC,
            "LSIP": IP_HEX,
            "LSDS": b"1",
            "LSSM": b"FFFFFF00",
            "LSDG": b"C0000201",
            "LSPT": b"504A",
        }
    )
    return replies


def session_for(projector):
    return capture.Session("127.0.0.1", projector.port, AUTH, 0.05, 0.05)


@pytest.fixture
def fake(request):
    created = []

    def make(*args, **kwargs):
        projector = FakeProjector(*args, **kwargs)
        created.append(projector)
        return projector

    yield make
    for projector in created:
        projector.close()


def test_password_hash_matches_jvc_scheme():
    import hashlib

    assert capture.password_hash("abc12345") == hashlib.sha256(b"abc12345JVCKWPJ").hexdigest()


def test_password_hash_keeps_a_prehashed_value():
    prehashed = "A" * 64
    assert capture.password_hash(prehashed) == prehashed


def test_every_listed_command_builds_a_reference():
    for cmd in capture.BASIC + capture.LAN + capture.DOCUMENTED + capture.PROBES:
        packet = capture.build_reference(cmd)
        assert packet[0] == 0x3F
        assert packet[1:3] == b"\x89\x01"
        assert packet[3:-1] == cmd.encode()
        assert packet[-1:] == b"\n"


@pytest.mark.parametrize("cmd", ["PW1", "INML0", "pw", "", "PMPM03", "PW\n"])
def test_a_command_with_data_is_refused(cmd):
    with pytest.raises(ValueError):
        capture.build_reference(cmd)


def test_no_listed_command_is_duplicated_or_action_only():
    listed = capture.BASIC + capture.LAN + capture.DOCUMENTED + capture.PROBES
    assert len(listed) == len(set(listed))
    action_only = {"INML", "INMS", "LSRS", "SURS", "PMNP", "PMDR", "PMDG", "PMDB"}
    assert not action_only & set(listed)
    assert not [cmd for cmd in listed if cmd[:3] in {"IN1", "INF", "INZ"}]
    assert not {"INSL", "INSR", "INSU", "INSD"} & set(listed)


def test_only_references_reach_the_projector(fake):
    projector = fake(on_replies())
    capture.run_capture(session_for(projector), True, 0)
    assert projector.received
    assert all(frame.startswith(b"?\x89\x01") for frame in projector.received)


def test_on_capture_records_everything_answered(fake):
    projector = fake(on_replies())
    summary, exchanges = capture.run_capture(session_for(projector), False, 0)
    assert summary["model"] == "ILAFPJ -- D8A2"
    assert summary["software"] == "0102"
    assert summary["power"] == "1"
    assert summary["complete"] is True
    assert {exchange.status for exchange in exchanges} == {"ok"}
    assert len(exchanges) == len(capture.BASIC + capture.LAN + capture.DOCUMENTED)


def test_probes_are_optional_and_labelled(fake):
    projector = fake(on_replies())
    _, exchanges = capture.run_capture(session_for(projector), True, 0)
    probes = [exchange for exchange in exchanges if exchange.source == "probe"]
    assert [exchange.cmd for exchange in probes] == list(capture.PROBES)
    assert {exchange.status for exchange in probes} == {"no_ack"}


def test_standby_runs_only_the_basic_commands(fake):
    replies = {"PW": b"0", "MD": b"ILAFPJ -- D8A2", "LSMA": MAC}
    projector = fake(replies)
    summary, exchanges = capture.run_capture(session_for(projector), True, 0)
    assert summary["power"] == "0"
    assert [exchange.cmd for exchange in exchanges] == list(capture.BASIC + capture.LAN)


def test_ack_without_a_response_is_recorded(fake):
    projector = fake({"PW": b"0"}, ack_only=["MD"])
    _, exchanges = capture.run_capture(session_for(projector), False, 0)
    assert exchanges[1].cmd == "MD"
    assert exchanges[1].status == "no_response"
    assert exchanges[1].ack is not None


def test_unframed_names_stay_with_their_commands(fake):
    raw = {
        "PMU1": b"Max Con.  ",
        "PMU2": b"SDR 2     ",
        "PMCI": b" " * 18,
        "INM1": b"Mode 1    ",
    }
    projector = fake(on_replies(), raw=raw)
    _, exchanges = capture.run_capture(session_for(projector), False, 0)
    found = {exchange.cmd: exchange for exchange in exchanges}
    assert found["PMU1"].value == b"Max Con.  "
    assert found["PMU2"].value == b"SDR 2     "
    assert found["PMCI"].value == b" " * 18
    assert found["INM1"].value == b"Mode 1    "
    assert found["PMLP"].status == "ok"
    assert capture.record(found["PMU1"])["value"] == "Max Con.  "
    assert not any(exchange.strays for exchange in exchanges)


def test_watch_records_warming_then_on(fake):
    projector = fake({"PW": b"0"}, power=[b"0", b"3", b"3", b"1"])
    summary, samples = capture.run_watch(session_for(projector), 2, 0.01, 0.05)
    assert summary["complete"] is True
    assert summary["final"] == "1"
    assert [(item["from"], item["to"]) for item in summary["transitions"]] == [("0", "3"), ("3", "1")]
    assert samples[0]["value"] == "0"
    assert all(frame == b"?\x89\x01PW" for frame in projector.received)


def test_watch_records_cooling_then_standby(fake):
    projector = fake({"PW": b"1"}, power=[b"1", b"2", b"0"])
    summary, _ = capture.run_watch(session_for(projector), 2, 0.01, 0.05)
    assert [(item["from"], item["to"]) for item in summary["transitions"]] == [("1", "2"), ("2", "0")]


def test_watch_survives_a_dropped_connection(fake, monkeypatch):
    monkeypatch.setattr(capture, "RECONNECT_GAP", 0)
    projector = fake({"PW": b"3"}, power=[b"3", b"3", b"1"], drop_after=2)
    summary, samples = capture.run_watch(session_for(projector), 2, 0.01, 0.05)
    assert projector.connections == 2
    assert summary["final"] == "1"
    assert any(sample["status"] == "dropped" for sample in samples)


def test_watch_without_a_change_is_incomplete(fake):
    projector = fake({"PW": b"0"})
    summary, _ = capture.run_watch(session_for(projector), 0.1, 0.01, 0.05)
    assert summary["complete"] is False


def test_busy_projector_explains_itself(fake):
    projector = fake({}, greeting=b"PJ_NG")
    with pytest.raises(capture.CaptureError, match="old"):
        session_for(projector).connect()


def test_wrong_password_is_reported(fake):
    projector = fake({})
    session = capture.Session("127.0.0.1", projector.port, capture.password_hash("wrong"), 0.05, 0.05)
    with pytest.raises(capture.CaptureError, match="password"):
        session.connect()


def test_unreachable_projector_is_reported():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
    session = capture.Session("127.0.0.1", port, AUTH, 0.05, 0.05)
    with pytest.raises(capture.CaptureError, match="reach"):
        session.connect()


def test_a_dropped_connection_is_retried_once(fake, monkeypatch):
    monkeypatch.setattr(capture, "RECONNECT_GAP", 0)
    projector = fake(on_replies(), drop_after=3)
    summary, exchanges = capture.run_capture(session_for(projector), False, 0)
    assert projector.connections == 2
    assert summary["complete"] is True
    assert {exchange.status for exchange in exchanges} == {"ok"}


def test_lan_values_are_zeroed_in_records(fake):
    projector = fake(on_replies())
    _, exchanges = capture.run_capture(session_for(projector), False, 0)
    records = {exchange.cmd: capture.record(exchange) for exchange in exchanges}
    assert records["LSMA"]["value"] == "0" * len(MAC)
    assert records["LSIP"]["value"] == "0" * len(IP_HEX)
    assert MAC.hex() not in json.dumps(records).lower()
    assert records["PMPM"]["value"] == "0000"


def test_late_lan_reply_is_zeroed_too():
    stray = b"\x40\x89\x01LS" + MAC + b"\n"
    exchange = capture.Exchange(cmd="PMPM", source="documented", tx=b"", strays=[stray])
    assert MAC.hex() not in json.dumps(capture.record(exchange)).lower()


def test_save_refuses_a_fixture_holding_a_secret(tmp_path):
    path = tmp_path / "state.jsonl"
    with pytest.raises(capture.CaptureError):
        capture.save_fixture(path, [{"value": "10.0.0.1"}], {"10.0.0.1"})
    assert not path.exists()
    assert not list(tmp_path.iterdir())


def test_secrets_include_mac_and_address_forms(fake):
    projector = fake(on_replies())
    _, exchanges = capture.run_capture(session_for(projector), False, 0)
    secrets = capture.secrets_from("10.0.0.1", PASSWORD, AUTH, exchanges)
    assert {"10.0.0.1", PASSWORD, AUTH, MAC.decode().lower(), MAC.hex(), IP_HEX.decode().lower()} <= secrets


def test_main_writes_a_clean_fixture(fake, tmp_path, monkeypatch):
    projector = fake(on_replies())
    env = tmp_path / "env"
    env.write_text(f"JVC_HOST=127.0.0.1\nJVC_PASSWORD={PASSWORD}\nJVC_PORT={projector.port}\n")
    for key in ("JVC_HOST", "JVC_PASSWORD", "JVC_PORT"):
        monkeypatch.delenv(key, raising=False)
    args = [
        "--label",
        "hdr10-4k",
        "--env",
        str(env),
        "--output-dir",
        str(tmp_path / "out"),
        "--ack-timeout",
        "0.05",
        "--response-timeout",
        "0.05",
        "--gap",
        "0",
        "--no-probes",
    ]

    assert capture.main(args) == 0

    fixture = tmp_path / "out" / "hdr10-4k.jsonl"
    lines = [json.loads(line) for line in fixture.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["type"] == "meta"
    assert lines[0]["label"] == "hdr10-4k"
    assert len(lines) == 1 + len(capture.BASIC + capture.LAN + capture.DOCUMENTED)
    text = fixture.read_text(encoding="utf-8").lower()
    assert PASSWORD not in text and AUTH not in text and MAC.hex() not in text

    assert capture.main(args) == 2  # refuses to overwrite


def test_main_rejects_a_bad_label(tmp_path):
    assert capture.main(["--label", "Bad Label", "--env", str(tmp_path / "none")]) == 2


def test_versions_match() -> None:
    import json
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    manifest = json.loads((root / "custom_components" / "jvc_connect" / "manifest.json").read_text())
    project = tomllib.loads((root / "pyproject.toml").read_text())
    assert manifest["version"] == project["project"]["version"]
