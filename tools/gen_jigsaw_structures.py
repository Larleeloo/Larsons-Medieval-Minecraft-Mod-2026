#!/usr/bin/env python3
"""Generate Larson's Medieval jigsaw worldgen: templates, pools, structures.

Writes:
  packs/BP/structures/larsons_medieval/jigsaw/**.mcstructure   rigid template pieces
  packs/BP/worldgen/{template_pools,structures}                 data-driven jigsaw JSON
  packs/BP/worldgen/structure_sets                              placement grids (tools/realm_grid.py)
  packs/BP/loot_tables/larsons_medieval/chests/*.json            new chest loot
  packs/BP/biomes/*.biome.json                                  village-free biome overrides
                                                                (only with BEDROCK_SAMPLES set)

Run:  python3 tools/gen_jigsaw_structures.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from medieval_jigsaw import biomes, landmarks, towns  # noqa: E402
from medieval_jigsaw.core import Registry  # noqa: E402
from medieval_jigsaw.loot import write_loot_tables  # noqa: E402
from realm_grid import write_grids  # noqa: E402


def main() -> int:
    reg = Registry()
    towns.register(reg)
    landmarks.register(reg)
    issues = reg.check()
    if issues:
        print(f"JIGSAW CHECK FAILED ({len(issues)} issues):")
        for i in issues[:60]:
            print("  -", i)
        return 1
    reg.write()
    write_grids()
    loot = write_loot_tables()
    samples = os.environ.get("BEDROCK_SAMPLES")
    if samples:
        biomes.write_overrides(Path(samples))
    print(f"Wrote {len(reg.pieces)} jigsaw pieces, {len(reg.pools)} template pools, "
          f"{len(reg.structures)} jigsaw structures, {len(loot)} loot tables.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
