#!/usr/bin/env python3
"""Build dist/cursor-miaoda-driver.zip and dist/SHA256SUMS for a GitHub release."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "cursor-miaoda-driver"
SKILL_DIR = ROOT / "skills" / NAME
DIST = ROOT / "dist"


def main() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    DIST.mkdir(exist_ok=True)
    archive = DIST / f"{NAME}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKILL_DIR.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zf.write(path, Path(NAME) / path.relative_to(SKILL_DIR))
        zf.writestr(f"{NAME}/VERSION", version + "\n")
        zf.write(ROOT / "rules" / "miaoda-driver.mdc", f"{NAME}/rules/miaoda-driver.mdc")
        zf.write(ROOT / "LICENSE", f"{NAME}/LICENSE")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(f"{archive} {digest}")


if __name__ == "__main__":
    main()
