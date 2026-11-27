"""Run an explicit command and save its exit code, duration and project-redacted output."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("provide a command after --")
    started = time.monotonic()
    process = subprocess.run(command, check=False, text=True, encoding="utf-8", errors="replace",
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    report = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "command": command,
        "exit_code": process.returncode,
        "elapsed_seconds": time.monotonic() - started,
        "output": process.stdout.replace(str(Path.cwd()), "<PROJECT>"),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(process.stdout, end="")
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
