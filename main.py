"""Sandbox entrypoint for predicted-predictions-week-01.

The race is traded live on predicted.gg by live_bot.py; this program runs
offline in the make.fun sandbox and only copies PREDICTED.json from the
repository root (/bot) to /output/PREDICTED.json, byte for byte.
"""
import os
import shutil
import sys
from pathlib import Path


def locate_receipt() -> Path:
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    candidate = bot_dir / "PREDICTED.json"
    if candidate.is_file():
        return candidate
    return Path(__file__).resolve().parent / "PREDICTED.json"


def main() -> int:
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    output_dir.mkdir(parents=True, exist_ok=True)
    src = locate_receipt()
    try:
        shutil.copyfile(src, output_dir / "PREDICTED.json")
    except OSError as exc:
        print(f"cannot copy PREDICTED.json from {src}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
