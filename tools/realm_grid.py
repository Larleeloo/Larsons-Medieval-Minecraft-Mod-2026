#!/usr/bin/env python3
"""The placement grids that every big generated landmark shares.

A Bedrock structure set puts at most one structure in each grid cell and picks
one whose biome fits. Sets know nothing about each other, so towns, citadels
and race strongholds in sets of their own would sometimes land on top of one
another. Everything therefore draws from one grid per dimension.

tools/gen_jigsaw_structures.py and tools/gen_race_strongholds.py both call
write_grids() when they finish. A new structure only needs a line here: the
number is its share of the cells whose biome it accepts.

Writes packs/BP/worldgen/structure_sets/{realm_landmarks,nether_strongholds}.json
"""
from __future__ import annotations

import json
from pathlib import Path

NS = "larsons_medieval"
SETS_DIR = Path(__file__).resolve().parent.parent / "packs" / "BP" / "worldgen" / "structure_sets"
FORMAT = "1.26.70"

# spacing: cell size in chunks. separation: least distance in chunks between the corners
# where two neighbours start (10 chunks clears a town next to a winged stronghold).
GRIDS = {
    "realm_landmarks": dict(salt=1286, spacing=22, separation=10, members={
        # tools/gen_jigsaw_structures.py
        "market_town_heartland": 5, "market_town_timber": 5, "market_town_sandstone": 5, "market_town_savanna": 5,
        "royal_citadel": 2, "brigand_watchfort": 3, "mountain_monastery": 3, "stilt_hamlet": 4, "mining_hold": 4,
        # tools/gen_race_strongholds.py
        "race_goblin": 3, "race_dark_elf": 2, "race_high_elf": 2, "race_wood_elf": 2, "race_druid": 2,
        "race_vampire": 2, "race_centaur": 2, "race_minotaur": 2, "race_gargoyle": 2, "race_giant_snake": 2,
        "race_harpy": 2, "race_treant": 2, "race_frost_wyrm": 1, "race_void_drake": 1,
    }),
    "nether_strongholds": dict(salt=7101, spacing=22, separation=7, members={
        "race_dartatzal": 2, "race_neanae": 2, "race_infernal_wyrm": 1,
    }),
}


def write_grids() -> list[Path]:
    SETS_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for name, g in GRIDS.items():
        path = SETS_DIR / f"{name}.json"
        path.write_text(json.dumps({"format_version": FORMAT, "minecraft:structure_set": {
            "description": {"identifier": f"{NS}:{name}"},
            "placement": {"type": "minecraft:random_spread", "salt": g["salt"], "spacing": g["spacing"],
                          "separation": g["separation"], "spread_type": "triangular"},
            "structures": [{"structure": f"{NS}:{s}", "weight": w} for s, w in g["members"].items()],
        }}, indent=2) + "\n")
        out.append(path)
    return out


if __name__ == "__main__":
    for p in write_grids():
        print("wrote", p.name)
