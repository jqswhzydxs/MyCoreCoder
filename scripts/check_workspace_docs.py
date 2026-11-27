"""Validate maintained document names, local links and duplicate document bodies."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+"[^"\n]*")?\)')


def check() -> list[str]:
    errors = []
    seen = {}
    docs = [ROOT / "项目说明.md", *sorted((ROOT / "文档").rglob("*.md"))]
    for path in docs:
        if not re.search(r"[\u4e00-\u9fff]", path.stem):
            errors.append(f"{path.relative_to(ROOT)}: document name needs Chinese purpose text")
        text = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(text.encode()).hexdigest()
        if digest in seen:
            errors.append(f"{path.relative_to(ROOT)}: duplicates {seen[digest]}")
        seen[digest] = path.relative_to(ROOT)
        # Links inside fenced examples are data rather than navigation.
        text = re.sub(r"(?ms)^```[^\n]*\n.*?^```[^\n]*$", "", text)
        for match in LINK.finditer(text):
            link = unquote(match[1].strip("<>"))
            if link.startswith(("#", "http:", "https:", "mailto:", "data:", "codex:", "plugin:")):
                continue
            target = link.split("#", 1)[0]
            target = re.sub(r":\d+(?::\d+)?$", "", target)
            resolved = (path.parent / target).resolve()
            # External evidence remains outside this repository's governance scope.
            if not resolved.is_relative_to(ROOT.parent):
                continue
            if not resolved.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing {target}")
    return errors


def main() -> int:
    errors = check()
    for error in errors:
        print(error)
    if not errors:
        print("Document names, links and duplicate checks passed.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
