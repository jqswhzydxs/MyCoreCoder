"""Check or refresh source metrics and exact line counts in project documentation."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDES = (
    (ROOT / "项目说明.md", "当前源码规模由测试自动核对："),
    (ROOT / "文档/使用指南/项目说明（英文）.md", "Current source size: "),
)
LINE_REFERENCE = re.compile(
    r"((?:corecoder/)?(?:tools/)?[a-z_]+\.py)[^()\n]{0,25}?(\d+)\s*(?:lines|行)(?!\s*(?:上下|多|来))"
)


def net_lines(path: Path) -> int:
    return sum(bool(line.strip()) and not line.strip().startswith("#")
               for line in path.read_text(encoding="utf-8").splitlines())


def updates() -> dict[Path, str]:
    package = sorted((ROOT / "corecoder").rglob("*.py"))
    engine = [ROOT / "corecoder" / name for name in ("agent.py", "llm.py", "context.py", "session.py")]
    engine += sorted((ROOT / "corecoder/tools").glob("*.py"))
    actual = {path.relative_to(ROOT).as_posix(): len(path.read_text(encoding="utf-8").splitlines()) for path in package}
    size = (f"`engine-{sum(map(net_lines, engine))}_LoC`; **{len(package)} files**, "
            f"**{sum(actual.values()):,} physical lines**, **{sum(map(net_lines, package)):,} net** lines.")

    def replace(match: re.Match) -> str:
        if "about" in match[0] or "约" in match[0]:
            return match[0]
        ref = match[1]
        count = next((actual[candidate] for candidate in (ref, f"corecoder/{ref}", f"corecoder/tools/{ref.rsplit('/', 1)[-1]}")
                      if candidate in actual), None)
        if count is None:
            return match[0]
        start, end = match.start(2) - match.start(), match.end(2) - match.start()
        return match[0][:start] + str(count) + match[0][end:]

    changed = {}
    prefixes = dict(GUIDES)
    for path in [*prefixes, *sorted((ROOT / "文档/原理教程").glob("*.md"))]:
        original = path.read_text(encoding="utf-8")
        updated = original
        if path in prefixes:
            updated, count = re.subn(re.escape(prefixes[path]) + r".*", prefixes[path] + size, updated)
            if count != 1:
                raise ValueError(f"Expected one source-size paragraph in {path}")
        updated = LINE_REFERENCE.sub(replace, updated)
        if updated != original:
            changed[path] = updated
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Apply updates; otherwise only check.")
    args = parser.parse_args()
    changed = updates()
    for path, text in changed.items():
        print(path.relative_to(ROOT))
        if args.write:
            path.write_text(text, encoding="utf-8")
    return int(bool(changed) and not args.write)


if __name__ == "__main__":
    raise SystemExit(main())
