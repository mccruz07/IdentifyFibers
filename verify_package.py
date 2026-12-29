"""Verify packaged or installed plugin files using only Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def plugin_sources(plugin):
    yield plugin / "identifyfibers.py"
    yield plugin / "estimatefiberwidths.py"
    yield from sorted((plugin / "identifyfibers_engine").rglob("*.py"))


def hashes(plugin):
    return {p.relative_to(plugin).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in plugin_sources(plugin) if p.is_file()}


def verify(plugin):
    expected = json.loads((ROOT / "PLUGIN_SHA256.json").read_text(encoding="utf-8"))
    actual = hashes(plugin)
    required = {"identifyfibers.py", "estimatefiberwidths.py", "identifyfibers_engine/__init__.py"}
    if not required.issubset(expected):
        raise ValueError("Incomplete plugin manifest")
    problems = []
    for key in sorted(set(expected) | set(actual)):
        if key not in expected:
            problems.append("Unexpected Python file in engine: " + key)
        elif key not in actual:
            problems.append("Missing: " + key)
        elif actual[key] != expected[key]:
            problems.append("Changed: " + key)
    if problems:
        raise ValueError("\n".join(problems))
    return len(actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin_directory", nargs="?", type=Path, default=ROOT / "active_plugins")
    try:
        count = verify(parser.parse_args().plugin_directory.expanduser())
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
    version = (ROOT / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0]
    print(f"OK: all {count} plugin files match {version}.")
    print("Restart CellProfiler after replacing both module files and the engine folder.")
