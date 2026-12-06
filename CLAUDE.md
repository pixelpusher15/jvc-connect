# JVC Connect

Home Assistant integration for JVC D-ILA projectors over LAN. Display name **JVC Connect**, domain `jvc_connect`, library `pyjvclink`. Test hardware is a DLA-NZ500, model code D8A2.

## Read first

- `docs/SPEC.md`: scope, architecture, quality bar, milestones. Start here.
- `docs/PROTOCOL.md`: protocol reference, every fact tagged with its source.
- `docs/PARITY.md`: definition of done, one row per capability of the old integrations.
- `docs/specs/README.md`: JVC source documents and which one wins.

## Layout and commands

- `lib/pyjvclink/`: the protocol library. `commands.py` is the command table; add a setting by adding a row.
- Other families (NZ900/NZ800, NZ9/NZ8/NZ7/NP5, NX) come from `lib/pyjvclink/families.py`, which is generated: edit `scripts/families/<family>.json` or the rules in `scripts/families/build.py`, then run `python scripts/families/build.py`. Never edit `families.py` by hand.
- `scripts/capture.py`: read-only capture tool. `tests/fixtures/nz500/`: its recordings.
- `tests/lib/fake_projector.py`: a fake projector that replays the recordings.
- Set up: `python -m venv .venv`, then `.venv/Scripts/python -m pip install -r requirements-dev.txt`. Dev tools are pinned in `requirements-dev.txt` (library) and `requirements-ha.txt` (integration); Dependabot keeps them current. Tests find the library through `pythonpath` in `pyproject.toml`.
- Check: `ruff check lib tests scripts custom_components`, `ruff format --check lib tests scripts custom_components`, `python scripts/vendor.py --check`, `python scripts/families/build.py --check`, `mypy`, `pytest tests/lib tests/tools --cov=pyjvclink`. In `.venv-ha`: `mypy --strict --python-version 3.14 custom_components/jvc_connect`, `pytest tests/integration`. CI runs the same, and checks that `translations/en.json` equals `strings.json`.
- `custom_components/jvc_connect/`: the integration. Its `pyjvclink/` is a copy of `lib/pyjvclink`: never edit it, run `python scripts/vendor.py` after changing the library. CI fails if the copy is stale.
- Integration tests need Python 3.14 and `pytest-homeassistant-custom-component`: a separate `.venv-ha`, then `pytest tests/integration`. Set up with `uv venv --python 3.14 .venv-ha` and `uv pip install --python .venv-ha -r requirements-ha.txt ruff`. Home Assistant only runs on Linux; on Windows, copy `scripts/windows-ha-stubs/fcntl.py` and `resource.py` into `.venv-ha/Lib/site-packages`, and `tests/integration/conftest.py` relaxes the socket guard. CI runs them on Linux unchanged.
- Live scripts read `JVC_HOST` and `JVC_PASSWORD` from `.env` (git-ignored, template in `.env.example`). On a new computer, get the values from the maintainer or from the core integration's config entry.
- Where the work stands and what's next: "Progress" in `docs/SPEC.md`.
- Home Assistant 2026.10 uses `probatio` for schemas, not voluptuous.

## Hard rules

- No Home Assistant imports in the library (`lib/pyjvclink/`).
- One connection owner with one lock. Every request goes through it.
- Read back every write and report what the projector accepted.
- Every fact about the projector comes from a JVC document, `docs/PROTOCOL.md` or a recorded fixture. Don't guess codes or values.
- Never commit the projector's password, IP or MAC, including in fixtures. Redact them when recording.
- Never commit JVC's PDFs. `docs/specs/*.pdf` stays ignored.

## Live hardware

- Only one client can talk to the projector. Before live testing, the maintainer disables both old JVC integrations (disable, don't delete).
- The capture script sends references only. A test that changes a setting reads it first and restores it afterwards.
- Never power-cycle the projector in a loop. Each cycle is about 40 s of warming and cooling, and the laser is the expensive part.
- Get the IP and password from the maintainer. Don't scan the network.
