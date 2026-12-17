#!/usr/bin/env python3
"""Accurate first-party source code LOC counter for SupplySync.

Excludes third-party directories, build artifacts, lockfiles, and blank/comment-only lines
to report genuine source lines of code across languages and architectural categories.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".vite",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "htmlcov",
    "coverage",
    "playwright-report",
    "test-results",
}

EXCLUDED_FILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
}

EXT_TO_LANG = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (TSX)",
    ".js": "JavaScript",
    ".jsx": "JavaScript (JSX)",
    ".css": "CSS",
    ".html": "HTML",
    ".sql": "SQL",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".sh": "Shell",
    ".md": "Markdown",
    ".ini": "INI",
    ".toml": "TOML",
    ".json": "JSON",
}


def count_file_lines(path: Path, ext: str) -> tuple[int, int]:
    """Return (total_non_blank_lines, code_lines_excluding_single_line_comments)."""
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return (0, 0)

    non_blank = 0
    code = 0
    in_block_comment = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        non_blank += 1

        if ext in {".ts", ".tsx", ".js", ".jsx", ".css"}:
            if in_block_comment:
                if "*/" in line:
                    in_block_comment = False
                continue
            if line.startswith("/*"):
                if "*/" not in line:
                    in_block_comment = True
                continue
            if line.startswith("//"):
                continue
        elif ext in {".py", ".yml", ".yaml", ".sh", ".toml", ".ini"}:
            if line.startswith("#"):
                continue
        elif ext == ".sql":
            if line.startswith("--"):
                continue

        code += 1

    return (non_blank, code)


def classify_bucket(rel_path: Path) -> str:
    parts = rel_path.parts
    if not parts:
        return "root"
    if "tests" in parts or "__tests__" in parts or rel_path.name.startswith("test_"):
        return "tests"
    if "ml" in parts or "analytics" in parts:
        return "analytics_ml"
    if parts[0] == "backend":
        return "backend"
    if parts[0] == "frontend":
        return "frontend"
    if parts[0] in {"docs"} or rel_path.suffix == ".md":
        return "documentation"
    return "infrastructure"


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    by_lang: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "code": 0, "non_blank": 0})
    by_bucket: dict[str, int] = defaultdict(int)
    total_files = 0
    total_code = 0
    total_non_blank = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for fname in filenames:
            if fname in EXCLUDED_FILES:
                continue
            fpath = Path(dirpath) / fname
            ext = fpath.suffix.lower()
            if ext not in EXT_TO_LANG:
                continue

            lang = EXT_TO_LANG[ext]
            non_blank, code = count_file_lines(fpath, ext)
            rel = fpath.relative_to(root)
            bucket = classify_bucket(rel)

            by_lang[lang]["files"] += 1
            by_lang[lang]["code"] += code
            by_lang[lang]["non_blank"] += non_blank
            by_bucket[bucket] += code
            total_files += 1
            total_code += code
            total_non_blank += non_blank

    report = {
        "total_files": total_files,
        "total_code_loc": total_code,
        "total_non_blank_loc": total_non_blank,
        "by_bucket_code_loc": dict(sorted(by_bucket.items())),
        "by_language": {
            lang: stats
            for lang, stats in sorted(by_lang.items(), key=lambda item: item[1]["code"], reverse=True)
        },
    }

    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print("=== SupplySync First-Party LOC Report ===")
        print(f"Total Files:         {total_files}")
        print(f"Total Code LOC:      {total_code}")
        print(f"Total Non-Blank LOC: {total_non_blank}")
        print("\nBy Category (Code LOC):")
        for bucket, loc in sorted(by_bucket.items()):
            print(f"  {bucket:<18} {loc}")
        print("\nBy Language:")
        for lang, stats in report["by_language"].items():
            print(f"  {lang:<20} files={stats['files']:<4} code={stats['code']:<7} non_blank={stats['non_blank']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
