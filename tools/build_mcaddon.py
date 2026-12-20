#!/usr/bin/env python3
"""
Builds the distributable Minecraft Bedrock .mcaddon archive:
  Larsons-Medieval-Mod-2026.mcaddon

Layout (standard Bedrock .mcaddon):
  LarsonsMedieval_BP/   <- Behavior Pack (manifest.json at folder root)
  LarsonsMedieval_RP/   <- Resource Pack (manifest.json at folder root)
"""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
RP = ROOT / "packs" / "RP"
OUT = ROOT / "Larsons-Medieval-Mod-2026.mcaddon"

IGNORE_NAMES = {".DS_Store", "Thumbs.db", "__pycache__"}


def add_folder(zf: zipfile.ZipFile, src_dir: Path, arc_prefix: str) -> int:
    count = 0
    for path in sorted(src_dir.rglob("*")):
        if path.is_dir():
            continue
        if any(part in IGNORE_NAMES for part in path.parts):
            continue
        rel = path.relative_to(src_dir)
        arcname = f"{arc_prefix}/{rel.as_posix()}"
        zf.write(path, arcname)
        count += 1
    return count


def main():
    if OUT.exists():
        OUT.unlink()

    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        bp_n = add_folder(zf, BP, "LarsonsMedieval_BP")
        rp_n = add_folder(zf, RP, "LarsonsMedieval_RP")

    # Verify archive integrity
    with zipfile.ZipFile(OUT, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Zip integrity failure on entry: {bad}")
        names = set(zf.namelist())
        assert "LarsonsMedieval_BP/manifest.json" in names, "Missing BP manifest in archive"
        assert "LarsonsMedieval_RP/manifest.json" in names, "Missing RP manifest in archive"

    size_kb = OUT.stat().st_size / 1024.0
    print(f"Built {OUT.name} ({size_kb:.1f} KB) — {bp_n} BP files + {rp_n} RP files = {bp_n + rp_n} total files.")


if __name__ == "__main__":
    main()
