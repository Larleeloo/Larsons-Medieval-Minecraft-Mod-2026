"""Village-free copies of the vanilla biomes that spawn villages.

Removing ``minecraft:village_type`` stops vanilla villages from generating
there; every other component and every biome tag is kept exactly as shipped
so other features (trees, mobs, seasons) behave the same.  Regenerate from a
Mojang/bedrock-samples checkout with ``BEDROCK_SAMPLES=<path>``.
"""
import json
from pathlib import Path

from .core import BP

VILLAGE_BIOMES = ["plains", "sunflower_plains", "meadow", "desert", "savanna", "taiga", "taiga_hills",
                  "cold_taiga", "cold_taiga_hills", "ice_plains"]


def write_overrides(samples: Path):
    src = samples / "behavior_pack" / "biomes"
    out = BP / "biomes"
    out.mkdir(parents=True, exist_ok=True)
    for name in VILLAGE_BIOMES:
        data = json.loads((src / f"{name}.biome.json").read_text())
        comps = data["minecraft:biome"]["components"]
        comps.pop("minecraft:village_type", None)
        (out / f"{name}.biome.json").write_text(json.dumps(data, indent=2) + "\n")
