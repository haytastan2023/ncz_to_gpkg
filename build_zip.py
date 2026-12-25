#!/usr/bin/env python3
"""Build ncz_to_gpkg.zip from this folder.

QGIS refuses plugin ZIP files that contain a __pycache__ folder, so this
script skips __pycache__ folders, *.pyc files, .DS_Store and Thumbs.db. It
also skips itself and other files that QGIS does not need.

Run it from the plugin folder:

    python build_zip.py
"""

import os
from pathlib import Path
import sys
import zipfile

PLUGIN_NAME = "ncz_to_gpkg"
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {".DS_Store", "Thumbs.db", "README.md", "logo.jpg", "build_zip.py"}
SKIP_SUFFIXES = (".pyc",)


def build_zip(src: Path, zip_path: Path) -> list[str]:
    if not (src / "metadata.txt").is_file():
        raise SystemExit(f"error: {src / 'metadata.txt'} not found")

    entries: list[str] = []
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(src, src.name + "/")
        for base, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for name in sorted(files):
                if name in SKIP_FILES or name.startswith(".") or name.endswith(SKIP_SUFFIXES):
                    continue
                full = Path(base, name)
                arcname = (Path(src.name) / full.relative_to(src)).as_posix()
                zf.write(full, arcname)
                entries.append(arcname)
        entries.insert(0, src.name + "/")
    return entries


def main() -> int:
    here = Path(__file__).resolve().parent
    zip_path = here.parent / f"{PLUGIN_NAME}.zip"
    if len(sys.argv) > 1:
        zip_path = Path(sys.argv[1]).resolve()
    entries = build_zip(here, zip_path)
    bad = [e for e in entries if "__pycache__" in e or e.endswith(SKIP_SUFFIXES)]
    if bad:
        print("error: ZIP contains skipped entries:", *bad, sep="\n  ")
        return 1
    print(f"Built {zip_path} ({len(entries)} entries)")
    for e in entries:
        print(" ", e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
PY