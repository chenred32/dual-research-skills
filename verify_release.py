"""Check a local research installation against an independently sourced manifest."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    data = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def compare(root, manifest):
    bad = []
    for name, expected in manifest["files"].items():
        if name in ("", ".", "..") or "/" in name or "\\" in name or ":" in name:
            raise ValueError("Invalid filename")
        path = root / name
        if path.is_symlink() or not path.is_file():
            bad.append((name, "missing or linked"))
        elif digest(path) != expected:
            bad.append((name, "changed"))
    return bad


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Path to the directory containing SKILL.md")
    args = parser.parse_args()
    metadata = json.loads(Path(__file__).with_name("release.json").read_text(encoding="utf-8"))
    problems = compare(args.folder, metadata)
    print("Version", metadata["version"], "| mismatches:", len(problems))
    for item in problems:
        print(*item)
    raise SystemExit(int(bool(problems)))
