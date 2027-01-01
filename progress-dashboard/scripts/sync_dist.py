#!/usr/bin/env python3
"""Copy progress-dashboard static files into dist/ for Qoder Sites publishing."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
FILES = ("index.html", "styles.css", "app.js", "data.js")


def sync(dest=DIST):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(ROOT / name, dest / name)
    return [dest / name for name in FILES]


def main():
    files = sync()
    print(f"synced {len(files)} files to {DIST.relative_to(ROOT.parent).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
