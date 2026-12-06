"""A fake JVC projector that replays recorded NZ500 captures.

It speaks the LAN handshake, answers references from a fixture, models the
power state machine with scaled-down warming and cooling, refuses a second
client with PJ_NG, and can delay or drop replies to reproduce failures.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "nz500"
SALT = "JVCKWPJ"
# References that answer in standby [CAP standby.jsonl].
STANDBY_ANSWERS = {"PW", "MD", "LSDS", "LSIP", "LSSM", "LSDG", "LSMA", "LSPT"}
# Unframed replies [CAP].
RAW = {f"PMU{index}" for index in "123456"} | {f"INM{index}" for index in "123456789A"} | {"PMCI"}
# Operations that only ACK: lens motors and installation memory save [CMD24].
LENS = {f"IN{motor}" for motor in ("FN", "FF", "ZT", "ZW", "SL", "SR", "SU", "SD")} | {
    f"IN1{motor}" for motor in "NFTWLRUD"
}
# Gamma curves answer with 512 binary bytes, only with a Custom gamma table [CMD24 3.6].
GAMMA = {"GR", "GG", "GB"}
CUSTOM_GAMMA = {"04", "05", "06"}


def load_fixture(name: str) -> dict[str, str | None]:
    """Map each code to its recorded value, or None for ACK without a reply."""
    state: dict[str, str | None] = {}
    with (FIXTURES / f"{name}.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("type") == "meta":
                continue
            if row["status"] == "ok":
                state[row["cmd"]] = row["value"]
            elif row["status"] == "no_response":
                state[row["cmd"]] = None
    return state


@dataclass
class FakeProjector:
    fixture: str = "sdr"
    password: str | None = "test-password"
    auth: str = "hash"  # "hash", "plain" or "none"
    power: str = "1"
    warm_time: float = 0.28  # 28 s scaled by 1/100
    cool_time: float = 0.12  # 12 s scaled by 1/100
    power_ack_delay: float = 0.0
    ack_delay: dict[str, float] = field(default_factory=dict)  # code -> seconds before its ACK
    ignore_power: bool = False  # ACK power commands without acting on them
    ignore_writes: set[str] = field(default_factory=set)
    silent_references: set[str] = field(default_factory=set)  # queries ignored, as while busy
    drop_after: int | None = None
    busy: bool = False
    received: list[bytes] = field(default_factory=list)
    acks_sent: list[float] = field(default_factory=list)
    packets_at: list[float] = field(default_factory=list)
    connections: int = 0
    disconnections: int = 0
    keys: list[str] = field(default_factory=list)
    state: dict[str, str | None] = field(default_factory=dict)
    operations: list[str] = field(default_factory=list)  # lens moves and memory saves, as code + data
    gamma: dict[str, bytes] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.state = load_fixture(self.fixture)
        # A straight line, distinct per colour, as stand-in curves.
        self.gamma = {
            code: b"".join(min(0xFFFF, point * 256 + offset).to_bytes(2, "little") for point in range(256))
            for offset, code in enumerate(sorted(GAMMA))
        }
        self.state["PW"] = self.power
        self._active = False
        self._server: asyncio.Server | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._writers: set[asyncio.StreamWriter] = set()

    async def start(self) -> int:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        return int(self._server.sockets[0].getsockname()[1])

    def drop_clients(self) -> None:
        """Close every client socket from the projector's side, as its idle timeout does."""
        for writer in self._writers:
            writer.close()

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    def _auth_value(self) -> bytes:
        if self.auth == "none" or self.password is None:
            return b"PJREQ"
        if self.auth == "plain":
            raw = self.password.encode()
            return b"PJREQ_" + raw + b"\x00" * max(0, 16 - len(raw))
        return b"PJREQ_" + hashlib.sha256((self.password + SALT).encode()).hexdigest().encode()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        self._writers.add(writer)
        try:
            if self.busy or self._active:
                writer.write(b"PJ_NG")
                await writer.drain()
                return
            self._active = True
            try:
                await self._session(reader, writer)
            finally:
                self._active = False
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            self.disconnections += 1
            self._writers.discard(writer)
            writer.close()

    async def _session(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"PJ_OK")
        await writer.drain()
        expected = self._auth_value()
        try:
            request = await asyncio.wait_for(reader.read(256), 1.0)
        except TimeoutError:
            writer.write(b"PJNAK")
            return
        if request != expected:
            writer.write(b"PJNAK")
            await writer.drain()
            return
        writer.write(b"PJACK")
        await writer.drain()
        while True:
            line = await reader.readuntil(b"\n")
            loop = asyncio.get_running_loop()
            self.received.append(line)
            self.packets_at.append(loop.time())
            if self.drop_after is not None and len(self.received) >= self.drop_after:
                self.drop_after = None
                return
            await self._answer(line, reader, writer)

    async def _ack(self, writer: asyncio.StreamWriter, family: bytes, code: str = "") -> None:
        if code in self.ack_delay:
            await asyncio.sleep(self.ack_delay[code])
        writer.write(b"\x06\x89\x01" + family + b"\n")
        await writer.drain()
        self.acks_sent.append(asyncio.get_running_loop().time())

    async def _answer(self, line: bytes, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        header, body = line[0], line[3:-1]
        if body[:2] == b"\x00\x00":
            await self._ack(writer, b"\x00\x00")
            return
        code = body[:4].decode() if body[:2] in {b"PM", b"IS", b"IN", b"DS", b"FU", b"IF", b"LS"} else body[:2].decode()
        family = body[:2]
        powered = self.state["PW"] == "1"
        if code in GAMMA:
            await self._gamma(header, code, reader, writer, powered)
            return
        if header == 0x3F:  # reference
            if (
                code not in self.state
                or code in self.silent_references
                or (not powered and code not in STANDBY_ANSWERS)
            ):
                return  # ignored, as the projector does
            await self._ack(writer, family, code)
            value = self.state[code]
            if value is None:
                return  # ACK without a reply
            if code in RAW:
                writer.write(value.encode("latin-1"))
            else:
                writer.write(b"\x40\x89\x01" + family + value.encode("latin-1") + b"\n")
            await writer.drain()
            return
        data = body[len(code) :].decode("latin-1")
        if code == "PW":
            await self._power(data, writer)
        elif code == "RC":
            self.keys.append(data)
            await self._ack(writer, family)
        elif code in RAW and powered:
            # Names: inline data is ignored; the bytes follow the ACK, which is then repeated [LIVE].
            if data:
                return
            await self._ack(writer, family)
            value = (await reader.readexactly(len(self.state[code] or ""))).decode("latin-1")
            await self._ack(writer, family)
            if code not in self.ignore_writes:
                self.state[code] = value
        elif code in self.state and powered:
            await self._ack(writer, family, code)
            # The screen is ignored while Screen Adjust is off [MAN; LIVE].
            ignored = code == "INSA" and self.state.get("INSC") == "0"
            if code not in self.ignore_writes and not ignored:
                self.state[code] = data
        elif code == "INML" and powered:
            await self._ack(writer, family)
        elif (code in LENS or code == "INMS") and powered:
            self.operations.append(code + data)
            await self._ack(writer, family)

    async def _gamma(
        self, header: int, code: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, powered: bool
    ) -> None:
        if not powered or self.state.get("PMGT") not in CUSTOM_GAMMA:
            return  # ignored, with no ACK [CMD24 3.6]
        if header == 0x3F:
            await self._ack(writer, code.encode())
            writer.write(self.gamma[code])
            await writer.drain()
            return
        # The NZ500 ACKed no upload, with or without the data following at once [LIVE].

    async def _power(self, data: str, writer: asyncio.StreamWriter) -> None:
        current = self.state["PW"]
        if self.ignore_power:
            await self._ack(writer, b"PW")
            return
        if data == "1" and current == "0":
            self._transition("3", "1", self.warm_time)
        elif data == "0" and current == "1":
            self._transition("2", "0", self.cool_time)
        else:
            return  # ignored in the same or a transitional state
        if self.power_ack_delay:
            await asyncio.sleep(self.power_ack_delay)
        await self._ack(writer, b"PW")

    def _transition(self, during: str, after: str, duration: float) -> None:
        self.state["PW"] = during

        async def finish() -> None:
            await asyncio.sleep(duration)
            self.state["PW"] = after

        task = asyncio.get_running_loop().create_task(finish())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
