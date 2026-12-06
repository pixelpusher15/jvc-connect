#!/usr/bin/env python3
"""Copy lib/pyjvclink into the integration so HACS installs work without PyPI.

lib/pyjvclink is the source of truth. Run this after changing the library.
With --check, report whether the copy is out of date instead (CI runs this).
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "lib" / "pyjvclink"
TARGET = ROOT / "custom_components" / "jvc_connect" / "pyjvclink"
PATTERNS = ("*.py", "py.typed")


def library_files(folder: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for pattern in PATTERNS:
        for path in folder.glob(pattern):
            files[path.name] = path.read_bytes().replace(b"\r\n", b"\n")
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the copy differs from lib/pyjvclink")
    args = parser.parse_args(argv)

    source = library_files(SOURCE)
    target = library_files(TARGET) if TARGET.exists() else {}
    if args.check:
        if source == target:
            print("The vendored library matches lib/pyjvclink.")
            return 0
        changed = sorted(set(source) ^ set(target) | {name for name in source if target.get(name) != source[name]})
        print(f"The vendored library is out of date: {', '.join(changed)}. Run scripts/vendor.py.")
        return 1

    if TARGET.exists():
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)
    for name, content in source.items():
        (TARGET / name).write_bytes(content)
    print(f"Copied {len(source)} files to {TARGET.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
