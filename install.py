"""Assemble or update the five skills. No global settings or packages are changed."""
import argparse
import shutil
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("research", "research-deep", "research-report", "research-add-items", "research-add-fields")
FILES = {Path(n) / "SKILL.md": n + ".md" for n in NAMES}
FILES.update({Path("research") / n: n for n in ("academic.md", "validate_json.py", "evidence.py")})


def install(target, restore=None):
    root = target.expanduser().resolve()
    source = restore.resolve() if restore else HERE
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
