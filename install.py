"""Assemble the unified research directory without installing Python packages."""
import argparse
import shutil
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {Path("research") / dest: src for dest, src in (
    ("SKILL.md", "research.md"), ("academic.md", "academic.md"),
    ("research-add-items.md", "research-add-items.md"),
    ("research-add-fields.md", "research-add-fields.md"),
    ("research-deep.md", "research-deep.md"),
    ("research-report.md", "research-report.md"),
    ("validate_json.py", "validate_json.py"), ("evidence.py", "evidence.py"),
    ("rounds.py", "rounds.py"),
)}

def install(target, restore=None):
    root = target.expanduser().resolve()
    source = restore.resolve() if restore else HERE
    if restore and not (source / "research").is_dir():
        raise ValueError("Invalid backup directory")
    pairs = {}
    for rel, name in FILES.items():
        src = source / (rel if restore else name)
        dst = root / rel
        if dst.resolve() != dst or src.resolve() != src:
            raise ValueError(f"Unexpected linked path {rel}")
        if not src.is_file():
            if restore:
                continue
            raise FileNotFoundError(src)
        if dst.exists() and not dst.is_file():
            raise ValueError(dst)
        if dst.exists() and dst.read_bytes() == src.read_bytes():
            continue
        pairs[dst] = src
    existing = [dst for dst in pairs if dst.exists()]
    if existing:
        backup = root.parent / ("research-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        backup.mkdir(parents=True, exist_ok=False)
        for dst in existing:
            saved = backup / dst.relative_to(root)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, saved)
        print("Backup:", backup)
    for dst, src in pairs.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if dst.read_bytes() != src.read_bytes():
            raise OSError(f"Verification failed: {dst}")
    print(f"Updated {len(pairs)} files in {root}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--target", type=Path, default=HERE / "dist" / "skills")
    p.add_argument("--restore", type=Path, help="Restore backed-up files without deleting new files")
    args = p.parse_args()
    install(args.target, args.restore)
