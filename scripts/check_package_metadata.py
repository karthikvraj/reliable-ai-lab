"""Check the distribution metadata before a PyPI publication.

Run from the repository root: python scripts/check_package_metadata.py
Exits 0 when every check passes and 1 otherwise. It reads files only and
never uploads anything.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

EXPECTED_NAME = "kv-reliable-ai-lab"
IMPORT_PACKAGE = "reliable_ai_lab"


def check(root: Path) -> list[str]:
    import tomllib

    problems: list[str] = []
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    project = data.get("project", {})
    if project.get("name") != EXPECTED_NAME:
        problems.append(f"distribution name must be {EXPECTED_NAME!r}, found {project.get('name')!r}")
    version = project.get("version")
    init_text = (root / IMPORT_PACKAGE / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', init_text, re.MULTILINE)
    if not match:
        problems.append(f"{IMPORT_PACKAGE}/__init__.py does not define __version__")
    elif match.group(1) != version:
        problems.append(f"__version__ {match.group(1)!r} does not match pyproject version {version!r}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(version or "")):
        problems.append(f"version must be MAJOR.MINOR.PATCH, found {version!r}")
    if not str(project.get("description", "")).strip():
        problems.append("project description is empty")
    if project.get("readme") != "README.md" or not (root / "README.md").is_file():
        problems.append("readme must be README.md and the file must exist")
    if not any("License :: OSI Approved :: MIT License" == c for c in project.get("classifiers", [])):
        problems.append("MIT license classifier is missing")
    if not str(project.get("requires-python", "")).startswith(">="):
        problems.append("requires-python must declare a lower bound")
    urls = project.get("urls", {})
    for key in ("Homepage", "Repository", "Issues", "Changelog"):
        if not str(urls.get(key, "")).startswith("https://"):
            problems.append(f"project URL {key} must be an https URL")
    return problems


def main(argv: list[str] | None = None) -> int:
    root = Path(argv[0]) if argv else Path.cwd()
    problems = check(root)
    for problem in problems:
        print(f"metadata problem: {problem}", file=sys.stderr)
    if not problems:
        print("package metadata checks passed")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
