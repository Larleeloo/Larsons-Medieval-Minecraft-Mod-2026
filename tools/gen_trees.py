#!/usr/bin/env python3
"""Generate Larson's tall custom forests for every Overworld surface biome.

* 100+ tree species (the 16 original hand-built trees below plus the growth architects in
  ``tree_architects.py`` driven by the recipes in ``tree_species.py``) are exported as
  ``.mcstructure`` templates with roots sunk into the soil (``ground_level``).
* Each biome group gets one feature rule that scatters a weighted mix of at least six species
  ("grand open forests"), plus bee nests in bee habitats and the ground cover that vanilla's
  own trees used to bring (leaf litter, pale moss).
* Vanilla trees are switched off completely by overriding every vanilla rule that plants one with a
  no-op (``VANILLA_TREE_RULES``). Biomes, their tags and all other vanilla plants stay as they are,
  and saplings still grow vanilla trees.

Zero experimental toggles; Bedrock 1.26.70.
"""

import json
import math
import random
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_structures import NBTByte, NBTInt, StructureBuilder  # noqa: E402
from tree_kit import BRANCH, DECOR, LEAF, TRUNK, VANILLA_LEAVES, Tree, from_legacy  # noqa: E402
import tree_architects as A  # noqa: E402
from tree_species import FORESTS, MANGROVE, PALE, SPECIES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
NS = "larsons_medieval"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def set_leaf(s: StructureBuilder, x: int, y: int, z: int, block: str, overwrite: bool = False) -> None:
    if not (0 <= x < s.sx and 0 <= y < s.sy and 0 <= z < s.sz):
        return
    if not overwrite and s.grid[s._idx(x, y, z)] != -1:
        return
    if block in VANILLA_LEAVES:
        s.set(x, y, z, block, {"persistent_bit": NBTByte(1), "update_bit": NBTByte(0)})
    else:
        s.set(x, y, z, block)


def leaf_blob(
    s: StructureBuilder,
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    primary: str,
    accent: str | None = None,
    accent_chance: float = 0.22,
    rng: random.Random | None = None,
    density: float = 0.92,
) -> None:
    rng = rng or random.Random(42)
    x0, x1 = max(0, int(math.floor(cx - rx))), min(s.sx - 1, int(math.ceil(cx + rx)))
    y0, y1 = max(2, int(math.floor(cy - ry))), min(s.sy - 1, int(math.ceil(cy + ry)))
    z0, z1 = max(0, int(math.floor(cz - rz))), min(s.sz - 1, int(math.ceil(cz + rz)))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                dx = (x - cx) / max(0.1, rx)
                dy = (y - cy) / max(0.1, ry)
                dz = (z - cz) / max(0.1, rz)
                dist = dx * dx + dy * dy + dz * dz
                if dist <= 1.0:
                    # Organic feathered outer shell
                    if dist > 0.72 and rng.random() > density - (dist - 0.72) * 1.4:
                        continue
                    blk = accent if (accent and rng.random() < accent_chance) else primary
                    set_leaf(s, x, y, z, blk)


def draw_branch(
    s: StructureBuilder,
    x0: float,
    y0: float,
    z0: float,
    x1: float,
    y1: float,
    z1: float,
    log_block: str,
) -> tuple[int, int, int]:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)) * 2))
    dx, dy, dz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    axis = "y" if dy >= dx and dy >= dz else ("x" if dx >= dz else "z")
    last = (int(round(x0)), int(round(y0)), int(round(z0)))
    for i in range(steps + 1):
        t = i / steps
        px = int(round(x0 + (x1 - x0) * t))
        py = int(round(y0 + (y1 - y0) * t))
        pz = int(round(z0 + (z1 - z0) * t))
        if 0 <= px < s.sx and 1 <= py < s.sy and 0 <= pz < s.sz:
            s.set_log(px, py, pz, log_block, axis)
            last = (px, py, pz)
    return last


def add_buttress_roots_2x2(s: StructureBuilder, cx: int, cz: int, log_block: str, height: int = 3) -> None:
    """2x2 grounded trunk at y=0, flaring organic buttresses at y=1..height."""
    for x in (cx, cx + 1):
        for z in (cz, cz + 1):
            s.set_log(x, 0, z, log_block, "y")
    roots = [
        (cx - 1, cz), (cx - 1, cz + 1),
        (cx + 2, cz), (cx + 2, cz + 1),
        (cx, cz - 1), (cx + 1, cz - 1),
        (cx, cz + 2), (cx + 1, cz + 2),
    ]
    for i, (rx, rz) in enumerate(roots):
        rh = height if i % 2 == 0 else max(1, height - 1)
        for y in range(1, rh + 1):
            s.set_log(rx, y, rz, log_block, "y")


def add_buttress_roots_1x1(s: StructureBuilder, cx: int, cz: int, log_block: str, height: int = 2) -> None:
    """1x1 grounded trunk at y=0, gentle root flares at y=1..height."""
    s.set_log(cx, 0, cz, log_block, "y")
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        for y in range(1, height + 1):
            s.set_log(cx + dx, y, cz + dz, log_block, "y")


# ==============================================================================
# 16 TALL CUSTOM BIOME TREE ARCHITECTS (18-31 blocks tall, <= 15x32x15)
# ==============================================================================

def build_sovereign_oak() -> StructureBuilder:
    """Plains / Meadow: 24-block majestic Sovereign Oak with golden autumn accents."""
    rng = random.Random(201)
    s = StructureBuilder(15, 25, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:oak_log", height=3)
    for y in range(1, 14):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:oak_log", "y")
    for y in range(14, 19):
        s.set_log(cx, y, cz, "minecraft:oak_log", "y")

    boughs = [
        (cx - 1, 10, cz - 1, 2, 14, 3),
        (cx, 11, cz - 1, 12, 15, 3),
        (cx - 1, 11, cz, 3, 15, 12),
        (cx, 12, cz, 12, 16, 12),
        (cx, 14, cz, 7, 19, 2),
        (cx, 14, cz, 7, 19, 12),
        (cx, 15, cz, 2, 19, 7),
        (cx, 15, cz, 12, 19, 7),
    ]
    for x0, y0, z0, x1, y1, z1 in boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:oak_log")
        leaf_blob(s, tx, ty + 1, tz, 3.2, 2.3, 3.2, "minecraft:oak_leaves",
                  f"{NS}:golden_autumn_leaves", 0.24, rng)

    leaf_blob(s, cx - 0.5, 19.5, cz - 0.5, 5.2, 3.0, 5.2, "minecraft:oak_leaves",
              f"{NS}:golden_autumn_leaves", 0.22, rng)
    leaf_blob(s, cx - 0.5, 22.0, cz - 0.5, 3.3, 2.1, 3.3, "minecraft:oak_leaves",
              f"{NS}:golden_autumn_leaves", 0.30, rng)
    return s


def build_cathedral_oak() -> StructureBuilder:
    """Oak Forest / Flower Forest / Forest Hills: 26-block soaring Cathedral Oak."""
    rng = random.Random(202)
    s = StructureBuilder(15, 27, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:oak_log", height=4)
    for y in range(1, 17):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:oak_log", "y")
    for y in range(17, 22):
        s.set_log(cx, y, cz, "minecraft:oak_log", "y")

    boughs = [
        (cx - 1, 11, cz - 1, 2, 15, 2),
        (cx, 12, cz - 1, 12, 16, 2),
        (cx - 1, 12, cz, 2, 16, 12),
        (cx, 13, cz, 12, 17, 12),
        (cx, 15, cz, 7, 20, 2),
        (cx, 15, cz, 7, 20, 12),
        (cx, 16, cz, 2, 20, 7),
        (cx, 16, cz, 12, 20, 7),
    ]
    for x0, y0, z0, x1, y1, z1 in boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:oak_log")
        leaf_blob(s, tx, ty + 1, tz, 3.1, 2.2, 3.1, "minecraft:oak_leaves",
                  "minecraft:azalea_leaves_flowered", 0.14, rng)

    leaf_blob(s, cx - 0.5, 21.0, cz - 0.5, 5.4, 3.2, 5.4, "minecraft:oak_leaves",
              "minecraft:azalea_leaves_flowered", 0.14, rng)
    leaf_blob(s, cx - 0.5, 24.0, cz - 0.5, 3.4, 2.2, 3.4, "minecraft:oak_leaves",
              "minecraft:azalea_leaves", 0.25, rng)
    return s


def build_silver_birch() -> StructureBuilder:
    """Birch Forest: 25-block tall graceful Silver Birch Spire."""
    rng = random.Random(203)
    s = StructureBuilder(11, 26, 11, fill_void=True)
    cx, cz = 5, 5
    add_buttress_roots_1x1(s, cx, cz, "minecraft:birch_log", height=2)
    for y in range(1, 22):
        s.set_log(cx, y, cz, "minecraft:birch_log", "y")

    # Delicate upward forks
    forks = [
        (cx, 12, cz, cx - 3, 15, cz),
        (cx, 13, cz, cx + 3, 16, cz),
        (cx, 14, cz, cx, 17, cz - 3),
        (cx, 15, cz, cx, 18, cz + 3),
        (cx, 17, cz, cx - 2, 20, cz - 2),
        (cx, 17, cz, cx + 2, 20, cz + 2),
    ]
    for x0, y0, z0, x1, y1, z1 in forks:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:birch_log")
        leaf_blob(s, tx, ty + 0.5, tz, 2.4, 2.0, 2.4, "minecraft:birch_leaves",
                  f"{NS}:golden_autumn_leaves", 0.16, rng)

    leaf_blob(s, cx, 18.5, cz, 4.0, 3.2, 4.0, "minecraft:birch_leaves",
              f"{NS}:golden_autumn_leaves", 0.14, rng)
    leaf_blob(s, cx, 22.0, cz, 3.0, 2.8, 3.0, "minecraft:birch_leaves",
              f"{NS}:golden_autumn_leaves", 0.20, rng)
    leaf_blob(s, cx, 24.5, cz, 1.7, 1.5, 1.7, "minecraft:birch_leaves",
              f"{NS}:golden_autumn_leaves", 0.25, rng)
    return s


def build_shadowwood() -> StructureBuilder:
    """Dark Forest (roofed): 27-block ancient Shadowwood Titan with custom twilight leaves & hanging bough lanterns."""
    rng = random.Random(204)
    s = StructureBuilder(15, 28, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:dark_oak_log", height=4)
    for y in range(1, 16):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:dark_oak_log", "y")
    for y in range(16, 22):
        s.set_log(cx, y, cz, "minecraft:dark_oak_log", "y")

    boughs = [
        (cx - 1, 11, cz - 1, 2, 15, 3),
        (cx, 12, cz - 1, 12, 16, 3),
        (cx - 1, 12, cz, 2, 16, 12),
        (cx, 13, cz, 12, 17, 12),
        (cx, 15, cz, 7, 19, 2),
        (cx, 15, cz, 7, 19, 12),
        (cx, 16, cz, 2, 20, 7),
        (cx, 16, cz, 12, 20, 7),
    ]
    for i, (x0, y0, z0, x1, y1, z1) in enumerate(boughs):
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:dark_oak_log")
        leaf_blob(s, tx, ty + 1.5, tz, 3.3, 2.4, 3.3, f"{NS}:shadowwood_leaves",
                  "minecraft:dark_oak_leaves", 0.32, rng)
        # Hang glowing lantern cleanly directly under solid log branch on 2 opposite boughs!
        if i in (0, 3):
            if s.grid[s._idx(tx, ty - 1, tz)] == -1:
                s.set_lantern(tx, ty - 1, tz, hanging=True, soul=False)

    leaf_blob(s, cx - 0.5, 20.5, cz - 0.5, 5.8, 3.5, 5.8, f"{NS}:shadowwood_leaves",
              "minecraft:dark_oak_leaves", 0.28, rng)
    leaf_blob(s, cx - 0.5, 24.5, cz - 0.5, 3.8, 2.5, 3.8, f"{NS}:shadowwood_leaves",
              "minecraft:dark_oak_leaves", 0.20, rng)
    return s


def build_autumn_poplar() -> StructureBuilder:
    """Dappled Forest: 26-block tall golden-amber Autumn Poplar Spire."""
    rng = random.Random(205)
    s = StructureBuilder(11, 27, 11, fill_void=True)
    cx, cz = 5, 5
    add_buttress_roots_1x1(s, cx, cz, "minecraft:oak_log", height=3)
    for y in range(1, 23):
        s.set_log(cx, y, cz, "minecraft:oak_log", "y")

    # Upright flame-shaped tiered golden crown
    tiers = [
        (10, 3.3, 2.2),
        (13, 3.9, 2.4),
        (16, 3.7, 2.4),
        (19, 3.2, 2.3),
        (22, 2.5, 2.2),
        (24, 1.6, 1.8),
    ]
    for ty, r, ry in tiers:
        for dx, dz in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            if ty <= 19:
                s.set_log(cx + dx // 2, ty, cz + dz // 2, "minecraft:oak_log", "x" if dx else "z")
        leaf_blob(s, cx, ty, cz, r, ry, r, f"{NS}:golden_autumn_leaves",
                  "minecraft:oak_leaves", 0.24, rng)
    set_leaf(s, cx, 26, cz, f"{NS}:golden_autumn_leaves", overwrite=True)
    return s


def build_elder_pale() -> StructureBuilder:
    """Pale Garden: 26-block Elder Pale Oak with cascading pale hanging moss curtains."""
    rng = random.Random(206)
    s = StructureBuilder(13, 27, 13, fill_void=True)
    cx, cz = 6, 6
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:pale_oak_log", height=4)
    for y in range(1, 16):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:pale_oak_log", "y")
    for y in range(16, 22):
        s.set_log(cx, y, cz, "minecraft:pale_oak_log", "y")

    boughs = [
        (cx - 1, 12, cz - 1, 2, 16, 2),
        (cx, 12, cz - 1, 10, 16, 2),
        (cx - 1, 13, cz, 2, 17, 10),
        (cx, 13, cz, 10, 17, 10),
        (cx, 16, cz, 6, 20, 2),
        (cx, 16, cz, 6, 20, 10),
    ]
    for x0, y0, z0, x1, y1, z1 in boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:pale_oak_log")
        leaf_blob(s, tx, ty + 1, tz, 2.8, 2.2, 2.8, "minecraft:pale_oak_leaves", None, 0.0, rng)

    leaf_blob(s, cx - 0.5, 20.5, cz - 0.5, 5.2, 3.0, 5.2, "minecraft:pale_oak_leaves", None, 0.0, rng)
    leaf_blob(s, cx - 0.5, 24.0, cz - 0.5, 3.2, 2.2, 3.2, "minecraft:pale_oak_leaves", None, 0.0, rng)

    # Hang pale_hanging_moss strictly beneath existing pale_oak_leaves!
    for x in range(1, 12):
        for z in range(1, 12):
            for y in range(16, 22):
                if s.grid[s._idx(x, y, z)] != -1 and s.grid[s._idx(x, y - 1, z)] == -1:
                    pal_name = s.palette[s.grid[s._idx(x, y, z)]][0]
                    if pal_name == "minecraft:pale_oak_leaves" and rng.random() < 0.26:
                        length = rng.randint(2, 4)
                        for k in range(1, length + 1):
                            if y - k < 5 or s.grid[s._idx(x, y - k, z)] != -1:
                                # Ensure previous moss block is marked as tip if cut short
                                if k > 1:
                                    s.set(x, y - k + 1, z, "minecraft:pale_hanging_moss", {"tip": NBTByte(1)})
                                break
                            s.set(x, y - k, z, "minecraft:pale_hanging_moss", {"tip": NBTByte(1 if k == length else 0)})
                    break
    return s


def build_titan_redwood() -> StructureBuilder:
    """Taiga / Mega Taiga / Redwood Taiga: 30-block towering Sequoia Redwood Titan."""
    rng = random.Random(207)
    s = StructureBuilder(13, 31, 13, fill_void=True)
    cx, cz = 6, 6
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:spruce_log", height=5)
    for y in range(1, 22):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:spruce_log", "y")
    for y in range(22, 29):
        s.set_log(cx, y, cz, "minecraft:spruce_log", "y")

    # Stacked sweeping conical conifer tiers from y=10 to y=30
    for y in range(10, 30):
        progress = (y - 10) / 19.0
        # Sawtooth evergreen bough tiers
        tier_wave = 1.15 if (y % 3 == 0) else (0.78 if (y % 3 == 1) else 0.95)
        rad = max(0.8, (5.2 * (1.0 - progress * 0.85)) * tier_wave)
        for x in range(13):
            for z in range(13):
                dist = math.hypot(x - (cx - 0.5), z - (cz - 0.5))
                if dist <= rad:
                    if dist > rad - 0.7 and rng.random() < 0.3:
                        continue
                    set_leaf(s, x, y, z, "minecraft:spruce_leaves")
        # Horizontal branch cores every 3 layers
        if y % 3 == 0 and rad >= 2.8:
            b_len = int(rad - 1.2)
            for d in range(1, b_len + 1):
                s.set_log(cx + d, y, cz, "minecraft:spruce_log", "x")
                s.set_log(cx - 1 - d, y, cz - 1, "minecraft:spruce_log", "x")
                s.set_log(cx, y, cz + d, "minecraft:spruce_log", "z")
                s.set_log(cx - 1, y, cz - 1 - d, "minecraft:spruce_log", "z")

    set_leaf(s, cx, 30, cz, "minecraft:spruce_leaves", overwrite=True)
    return s


def build_frostspire_pine() -> StructureBuilder:
    """Cold Taiga / Grove / Snowy Slopes / Frozen Peaks / Ice Plains: 28-block snow-dusted Frostspire Pine."""
    rng = random.Random(208)
    s = StructureBuilder(13, 29, 13, fill_void=True)
    cx, cz = 6, 6
    add_buttress_roots_1x1(s, cx, cz, "minecraft:spruce_log", height=3)
    for y in range(1, 26):
        s.set_log(cx, y, cz, "minecraft:spruce_log", "y")

    for y in range(7, 27):
        progress = (y - 7) / 19.0
        tier_wave = 1.2 if (y % 3 == 1) else (0.72 if (y % 3 == 2) else 0.96)
        rad = max(0.7, (5.2 * (1.0 - progress * 0.86)) * tier_wave)
        for x in range(13):
            for z in range(13):
                dist = math.hypot(x - cx, z - cz)
                if dist <= rad:
                    if dist > rad - 0.65 and rng.random() < 0.25:
                        continue
                    blk = f"{NS}:frost_pine_leaves" if rng.random() < 0.62 else "minecraft:spruce_leaves"
                    set_leaf(s, x, y, z, blk)

    set_leaf(s, cx, 27, cz, f"{NS}:frost_pine_leaves", overwrite=True)
    set_leaf(s, cx, 28, cz, f"{NS}:frost_pine_leaves", overwrite=True)

    # Frost-dust top-exposed leaves with snow_layer (strictly supported by solid block below!)
    for x in range(13):
        for z in range(13):
            for y in range(27, 7, -1):
                if s.grid[s._idx(x, y, z)] != -1:
                    if y + 1 < s.sy and s.grid[s._idx(x, y + 1, z)] == -1 and rng.random() < 0.55:
                        s.set(x, y + 1, z, "minecraft:snow_layer", {"covered_bit": NBTByte(0), "height": NBTInt(0)})
                    break
    return s


def build_jungle_titan() -> StructureBuilder:
    """Jungle / Bamboo Jungle: 31-block emergent Rainforest Giant with dual canopies & leaf curtains."""
    rng = random.Random(209)
    s = StructureBuilder(15, 32, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:jungle_log", height=5)
    for y in range(1, 27):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:jungle_log", "y")

    # Mid-canopy shelf (y=17-19)
    mid_boughs = [
        (cx - 1, 15, cz - 1, 2, 17, 3),
        (cx, 16, cz, 12, 18, 12),
    ]
    for x0, y0, z0, x1, y1, z1 in mid_boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:jungle_log")
        leaf_blob(s, tx, ty + 1, tz, 3.2, 1.8, 3.2, "minecraft:jungle_leaves",
                  f"{NS}:palm_frond_leaves", 0.2, rng)

    # Massive emergent top umbrella crown (y=24-31)
    top_boughs = [
        (cx - 1, 23, cz - 1, 2, 27, 2),
        (cx, 23, cz - 1, 12, 27, 2),
        (cx - 1, 23, cz, 2, 27, 12),
        (cx, 23, cz, 12, 27, 12),
        (cx, 25, cz, 7, 28, 2),
        (cx, 25, cz, 7, 28, 12),
        (cx, 25, cz, 2, 28, 7),
        (cx, 25, cz, 12, 28, 7),
    ]
    for x0, y0, z0, x1, y1, z1 in top_boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:jungle_log")
        leaf_blob(s, tx, ty + 1, tz, 3.2, 2.0, 3.2, "minecraft:jungle_leaves",
                  f"{NS}:palm_frond_leaves", 0.22, rng)

    leaf_blob(s, cx - 0.5, 28.5, cz - 0.5, 6.2, 2.6, 6.2, "minecraft:jungle_leaves",
              f"{NS}:palm_frond_leaves", 0.18, rng)
    leaf_blob(s, cx - 0.5, 30.2, cz - 0.5, 3.8, 1.5, 3.8, "minecraft:jungle_leaves", None, 0.0, rng)

    # Hanging lush leaf tendrils around rim (solid leaf blocks, zero pop-off!)
    for x in range(1, 14):
        for z in range(1, 14):
            dist = math.hypot(x - (cx - 0.5), z - (cz - 0.5))
            if 4.2 <= dist <= 6.2 and s.grid[s._idx(x, 27, z)] != -1 and rng.random() < 0.32:
                drop = rng.randint(2, 5)
                for k in range(1, drop + 1):
                    set_leaf(s, x, 27 - k, z, "minecraft:jungle_leaves")
    return s


def build_elder_willow() -> StructureBuilder:
    """Swamp / Mangrove Swamp: 22-block ancient weeping Elder Willow."""
    rng = random.Random(210)
    s = StructureBuilder(15, 23, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:mangrove_log", height=4)
    # Slightly gnarled curving trunk
    for y in range(1, 13):
        ox = 1 if y >= 9 else 0
        for x in (cx - 1 + ox, cx + ox):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:mangrove_log", "y")

    boughs = [
        (cx, 11, cz - 1, 2, 15, 2),
        (cx + 1, 11, cz - 1, 12, 16, 3),
        (cx, 12, cz, 2, 16, 12),
        (cx + 1, 12, cz, 12, 15, 12),
        (cx, 12, cz, 7, 17, 2),
        (cx, 12, cz, 7, 17, 12),
        (cx, 12, cz, 2, 17, 7),
        (cx + 1, 12, cz, 13, 17, 7),
    ]
    for x0, y0, z0, x1, y1, z1 in boughs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:mangrove_log")
        leaf_blob(s, tx, ty + 1, tz, 3.0, 2.2, 3.0, f"{NS}:elder_willow_leaves",
                  "minecraft:mangrove_leaves", 0.25, rng)

    leaf_blob(s, cx, 18.0, cz, 5.8, 3.0, 5.8, f"{NS}:elder_willow_leaves",
              "minecraft:mangrove_leaves", 0.25, rng)
    leaf_blob(s, cx, 20.5, cz, 3.5, 2.0, 3.5, f"{NS}:elder_willow_leaves", None, 0.0, rng)

    # Signature weeping willow leaf curtains draping gracefully down!
    for x in range(1, 14):
        for z in range(1, 14):
            dist = math.hypot(x - cx, z - cz)
            if 3.2 <= dist <= 6.2 and rng.random() < 0.42:
                top_y = None
                for y in range(18, 12, -1):
                    if s.grid[s._idx(x, y, z)] != -1:
                        top_y = y
                        break
                if top_y is not None:
                    curtain = rng.randint(4, 9)
                    for k in range(1, curtain + 1):
                        if top_y - k >= 4:
                            set_leaf(s, x, top_y - k, z, f"{NS}:elder_willow_leaves")
    return s


def build_umbrella_acacia() -> StructureBuilder:
    """Savanna / Savanna Plateau: 23-block colossal multi-tiered Umbrella Acacia."""
    rng = random.Random(211)
    s = StructureBuilder(15, 24, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_1x1(s, cx, cz, "minecraft:acacia_log", height=3)
    # Leaning graceful trunk
    draw_branch(s, cx, 1, cz, cx + 1, 11, cz, "minecraft:acacia_log")
    # 3 dramatic spreading diagonal limbs supporting flat parasol crowns
    crowns = [
        (cx + 1, 10, cz, 3, 18, 4, 4.4),
        (cx + 1, 11, cz, 11, 20, 4, 4.2),
        (cx + 1, 11, cz, 7, 21, 11, 4.6),
    ]
    for x0, y0, z0, x1, y1, z1, rad in crowns:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:acacia_log")
        # Wide, iconic flat African acacia parasol
        leaf_blob(s, tx, ty + 1, tz, rad, 1.5, rad, "minecraft:acacia_leaves", None, 0.0, rng, density=0.95)
        leaf_blob(s, tx, ty + 2, tz, rad * 0.65, 1.0, rad * 0.65, "minecraft:acacia_leaves", None, 0.0, rng, density=0.9)
    return s


def build_oasis_palm() -> StructureBuilder:
    """Desert / Beach: 21-block gently curved Oasis Palm with arching custom palm fronds."""
    rng = random.Random(212)
    s = StructureBuilder(13, 22, 13, fill_void=True)
    cx, cz = 6, 6
    s.set_log(cx, 0, cz, "minecraft:jungle_log", "y")
    # Graceful curved ringed palm trunk
    trunk_pts = []
    for y in range(1, 18):
        bend = math.sin((y / 17.0) * math.pi * 0.65) * 2.2
        px = int(round(cx + bend))
        pz = int(round(cz + (y / 17.0) * 0.8))
        log_blk = "minecraft:stripped_jungle_log" if y % 3 == 0 else "minecraft:jungle_log"
        s.set_log(px, y, pz, log_blk, "y")
        trunk_pts.append((px, y, pz))

    tx, ty, tz = trunk_pts[-1]
    # Crown heart + coconut cluster
    set_leaf(s, tx, ty + 1, tz, f"{NS}:palm_frond_leaves", overwrite=True)
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        set_leaf(s, tx + dx, ty, tz + dz, f"{NS}:palm_frond_leaves")
        set_leaf(s, tx + dx, ty + 1, tz + dz, f"{NS}:palm_frond_leaves")

    # 6 sweeping arched palm fronds!
    for angle_deg in (0, 60, 120, 180, 240, 300):
        ang = math.radians(angle_deg)
        for step in range(1, 6):
            fx = int(round(tx + math.cos(ang) * step))
            fz = int(round(tz + math.sin(ang) * step))
            # Rise slightly then arch downward gracefully
            fy = ty + 2 if step in (1, 2) else (ty + 1 if step == 3 else (ty if step == 4 else ty - 1))
            set_leaf(s, fx, fy, fz, f"{NS}:palm_frond_leaves", overwrite=True)
            # Side leaflets along middle of frond
            if step in (2, 3):
                px = int(round(-math.sin(ang)))
                pz = int(round(math.cos(ang)))
                set_leaf(s, fx + px, fy, fz + pz, f"{NS}:palm_frond_leaves")
                set_leaf(s, fx - px, fy, fz - pz, f"{NS}:palm_frond_leaves")
    return s


def build_badlands_ironwood() -> StructureBuilder:
    """Mesa / Badlands: 22-block gnarled sun-bleached Badlands Ironwood Cypress."""
    rng = random.Random(213)
    s = StructureBuilder(13, 23, 13, fill_void=True)
    cx, cz = 6, 6
    add_buttress_roots_1x1(s, cx, cz, "minecraft:dark_oak_log", height=3)
    draw_branch(s, cx, 1, cz, cx - 1, 9, cz, "minecraft:dark_oak_log")
    draw_branch(s, cx - 1, 9, cz, cx + 1, 16, cz + 1, "minecraft:stripped_acacia_log")

    limbs = [
        (cx - 1, 8, cz, 2, 13, 3, 2.8),
        (cx, 11, cz, 10, 15, 3, 2.7),
        (cx, 13, cz + 1, 3, 18, 10, 3.0),
        (cx + 1, 15, cz + 1, 9, 19, 9, 3.2),
        (cx + 1, 16, cz + 1, 6, 20, 6, 3.4),
    ]
    for x0, y0, z0, x1, y1, z1, rad in limbs:
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:stripped_acacia_log")
        leaf_blob(s, tx, ty + 1, tz, rad, 1.5, rad, "minecraft:acacia_leaves",
                  f"{NS}:golden_autumn_leaves", 0.35, rng)
    return s


def build_imperial_cherry() -> StructureBuilder:
    """Cherry Grove: 24-block sweeping Imperial Sakura Titan with warm bough lanterns."""
    rng = random.Random(214)
    s = StructureBuilder(15, 25, 15, fill_void=True)
    cx, cz = 7, 7
    add_buttress_roots_2x2(s, cx - 1, cz - 1, "minecraft:cherry_log", height=3)
    for y in range(1, 12):
        for x in (cx - 1, cx):
            for z in (cz - 1, cz):
                s.set_log(x, y, z, "minecraft:cherry_log", "y")

    boughs = [
        (cx - 1, 10, cz - 1, 2, 15, 3),
        (cx, 10, cz - 1, 12, 16, 3),
        (cx - 1, 11, cz, 3, 17, 12),
        (cx, 11, cz, 12, 16, 12),
        (cx, 12, cz, 7, 20, 4),
        (cx, 12, cz, 7, 21, 10),
    ]
    for i, (x0, y0, z0, x1, y1, z1) in enumerate(boughs):
        tx, ty, tz = draw_branch(s, x0, y0, z0, x1, y1, z1, "minecraft:cherry_log")
        leaf_blob(s, tx, ty + 1.2, tz, 3.6, 2.2, 3.6, "minecraft:cherry_leaves", None, 0.0, rng)
        if i in (0, 3):
            if s.grid[s._idx(tx, ty - 1, tz)] == -1:
                s.set_lantern(tx, ty - 1, tz, hanging=True, soul=False)

    leaf_blob(s, cx, 20.0, cz, 5.4, 2.6, 5.4, "minecraft:cherry_leaves", None, 0.0, rng)
    leaf_blob(s, cx, 22.8, cz, 3.2, 1.8, 3.2, "minecraft:cherry_leaves", None, 0.0, rng)

    # Graceful drooping cherry blossom clusters along edges
    for x in range(1, 14):
        for z in range(1, 14):
            for y in range(18, 13, -1):
                if s.grid[s._idx(x, y, z)] != -1 and s.grid[s._idx(x, y - 1, z)] == -1:
                    if s.palette[s.grid[s._idx(x, y, z)]][0] == "minecraft:cherry_leaves" and rng.random() < 0.28:
                        for k in range(1, rng.randint(2, 3)):
                            set_leaf(s, x, y - k, z, "minecraft:cherry_leaves")
                    break
    return s


def build_highland_pine() -> StructureBuilder:
    """Extreme Hills / Stony Peaks / Stone Beach: 25-block windswept Highland Mountain Pine."""
    rng = random.Random(215)
    s = StructureBuilder(13, 26, 13, fill_void=True)
    cx, cz = 6, 6
    add_buttress_roots_1x1(s, cx, cz, "minecraft:spruce_log", height=3)
    # Rugged windswept trunk leaning slightly into the wind
    draw_branch(s, cx, 1, cz, cx + 1, 13, cz, "minecraft:spruce_log")
    draw_branch(s, cx + 1, 13, cz, cx, 22, cz + 1, "minecraft:spruce_log")

    # Asymmetric alpine foliage pads
    pads = [
        (cx - 2, 11, cz, 3.2, 1.6),
        (cx + 3, 13, cz - 1, 3.0, 1.6),
        (cx - 1, 15, cz + 2, 3.4, 1.7),
        (cx + 2, 17, cz + 1, 3.3, 1.7),
        (cx - 1, 19, cz - 1, 3.0, 1.6),
        (cx + 1, 21, cz + 1, 2.8, 1.7),
        (cx, 23.5, cz + 1, 2.0, 1.6),
    ]
    for px, py, pz, r, ry in pads:
        draw_branch(s, cx + (1 if py < 16 else 0), int(py - 1), cz, int(px), int(py), int(pz), "minecraft:spruce_log")
        leaf_blob(s, px, py + 0.5, pz, r, ry, r, "minecraft:spruce_leaves",
                  f"{NS}:frost_pine_leaves", 0.25, rng)
    return s


def build_giant_mycelium() -> StructureBuilder:
    """Mushroom Island: 24-block towering Ancient Fungal Spire."""
    rng = random.Random(216)
    s = StructureBuilder(13, 25, 13, fill_void=True)
    cx, cz = 6, 6
    # Curved mushroom stem stalk
    s.set(cx, 0, cz, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(10)})
    for y in range(1, 20):
        ox = 1 if 8 <= y <= 15 else 0
        s.set(cx + ox, y, cz, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(10)})
        if y <= 5:
            for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if y <= 3 or (dx == 1 and y <= 4):
                    s.set(cx + dx, y, cz + dz, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(10)})

    # Lower brown shelf cap at y=12-13
    for x in range(2, 11):
        for z in range(2, 11):
            d = math.hypot(x - (cx + 1), z - cz)
            if 1.1 <= d <= 3.6:
                s.set(x, 12, z, "minecraft:brown_mushroom_block", {"huge_mushroom_bits": NBTInt(14)})

    # Grand towering red-spotted umbrella canopy at y=18-24
    for y in range(18, 25):
        dy = y - 18
        if dy == 0:
            rmin, rmax = 4.2, 5.6
        elif dy == 1:
            rmin, rmax = 3.8, 5.4
        elif dy == 2:
            rmin, rmax = 3.0, 4.8
        elif dy == 3:
            rmin, rmax = 1.8, 4.0
        elif dy == 4:
            rmin, rmax = 0.0, 3.0
        elif dy == 5:
            rmin, rmax = 0.0, 2.0
        else:
            rmin, rmax = 0.0, 1.0
        for x in range(13):
            for z in range(13):
                d = math.hypot(x - cx, z - cz)
                if rmin <= d <= rmax:
                    s.set(x, y, z, "minecraft:red_mushroom_block", {"huge_mushroom_bits": NBTInt(14)})

    # Bioluminescent shroomlight spores tucked beneath the giant cap!
    for dx, dz in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        s.set(cx + dx, 20, cz + dz, "minecraft:shroomlight")
    return s



# Overworld surface biomes and the vanilla 1.26.70 tags the forest filters look at
SURFACE_BIOMES = {
    "bamboo_jungle": "bamboo jungle",
    "bamboo_jungle_hills": "bamboo hills jungle",
    "beach": "beach warm",
    "birch_forest": "bee_habitat birch forest",
    "birch_forest_hills": "bee_habitat birch forest hills",
    "birch_forest_hills_mutated": "birch forest hills mutated",
    "birch_forest_mutated": "bee_habitat birch forest mutated",
    "cherry_grove": "bee_habitat cherry_grove mountains",
    "cold_beach": "beach cold",
    "cold_taiga": "cold forest taiga",
    "cold_taiga_hills": "cold forest hills taiga",
    "cold_taiga_mutated": "cold forest mutated taiga",
    "dappled_forest": "dappled_forest forest",
    "desert": "desert",
    "desert_hills": "desert hills",
    "desert_mutated": "desert mutated",
    "extreme_hills": "extreme_hills",
    "extreme_hills_edge": "edge extreme_hills mountain",
    "extreme_hills_mutated": "extreme_hills mutated",
    "extreme_hills_plus_trees": "extreme_hills forest mountain",
    "extreme_hills_plus_trees_mutated": "extreme_hills forest mutated",
    "flower_forest": "bee_habitat flower_forest mutated",
    "forest": "bee_habitat forest oak_forest",
    "forest_hills": "bee_habitat forest hills",
    "frozen_peaks": "frozen frozen_peaks mountains",
    "grove": "cold grove mountains",
    "ice_mountains": "frozen ice mountain",
    "ice_plains": "frozen ice ice_plains",
    "ice_plains_spikes": "frozen ice_plains mutated",
    "jagged_peaks": "frozen jagged_peaks mountains",
    "jungle": "jungle rare",
    "jungle_edge": "edge jungle",
    "jungle_edge_mutated": "edge jungle mutated",
    "jungle_hills": "hills jungle",
    "jungle_mutated": "jungle mutated",
    "mangrove_swamp": "mangrove_swamp",
    "meadow": "bee_habitat meadow mountains",
    "mega_taiga": "forest mega rare taiga",
    "mega_taiga_hills": "forest hills mega taiga",
    "mesa": "mesa",
    "mesa_bryce": "mesa mutated",
    "mesa_plateau": "mesa plateau rare",
    "mesa_plateau_mutated": "mesa mutated plateau stone",
    "mesa_plateau_stone": "mesa plateau rare stone",
    "mesa_plateau_stone_mutated": "mesa mutated plateau",
    "mushroom_island": "mooshroom_island",
    "mushroom_island_shore": "mooshroom_island shore",
    "pale_garden": "pale_garden",
    "plains": "bee_habitat plains",
    "redwood_taiga_hills_mutated": "forest hills mega mutated taiga",
    "redwood_taiga_mutated": "forest mega mutated taiga",
    "roofed_forest": "forest roofed",
    "roofed_forest_mutated": "forest mutated roofed",
    "savanna": "savanna",
    "savanna_mutated": "mutated savanna",
    "savanna_plateau": "plateau savanna",
    "savanna_plateau_mutated": "mutated plateau savanna",
    "snowy_slopes": "frozen mountains snowy_slopes",
    "stone_beach": "beach stone",
    "stony_peaks": "mountains",
    "sunflower_plains": "bee_habitat mutated plains",
    "swampland": "swamp",
    "swampland_mutated": "mutated swamp",
    "taiga": "forest taiga",
    "taiga_hills": "forest hills taiga",
    "taiga_mutated": "forest mutated taiga",
}


# ==============================================================================
# FOREST PIPELINE
# ==============================================================================

LEGACY_BUILDERS = {
    "sovereign_oak": build_sovereign_oak,
    "cathedral_oak": build_cathedral_oak,
    "silver_birch": build_silver_birch,
    "shadowwood": build_shadowwood,
    "autumn_poplar": build_autumn_poplar,
    "elder_pale": build_elder_pale,
    "titan_redwood": build_titan_redwood,
    "frostspire_pine": build_frostspire_pine,
    "jungle_titan": build_jungle_titan,
    "elder_willow": build_elder_willow,
    "umbrella_acacia": build_umbrella_acacia,
    "oasis_palm": build_oasis_palm,
    "badlands_ironwood": build_badlands_ironwood,
    "imperial_cherry": build_imperial_cherry,
    "highland_pine": build_highland_pine,
    "giant_mycelium": build_giant_mycelium,
}

ARCHITECTS = {
    "broadleaf": A.broadleaf,
    "conifer": A.conifer,
    "twin_conifer": A.twin_conifer,
    "pine": A.pine,
    "palm": A.palm,
    "parasol": A.parasol,
    "baobab": A.baobab,
    "emergent": A.emergent,
    "banyan": A.banyan,
    "strangler": A.strangler,
    "mangrove": A.mangrove,
    "gnarled": A.gnarled,
    "snag": A.snag,
    "mushroom": A.mushroom,
    "yucca": A.yucca,
}

# Largest template we allow (31 x 64 x 31 was verified to place across chunk borders intact)
MAX_WIDTH, MAX_HEIGHT = 31, 64

PLANTS = [
    "minecraft:short_grass", "minecraft:tall_grass", "minecraft:short_dry_grass", "minecraft:tall_dry_grass",
    "minecraft:fern", "minecraft:large_fern", "minecraft:deadbush", "minecraft:bush", "minecraft:firefly_bush",
    "minecraft:sweet_berry_bush", "minecraft:dandelion", "minecraft:golden_dandelion", "minecraft:poppy",
    "minecraft:azure_bluet", "minecraft:oxeye_daisy", "minecraft:cornflower", "minecraft:lily_of_the_valley",
    "minecraft:allium", "minecraft:blue_orchid", "minecraft:red_tulip", "minecraft:orange_tulip",
    "minecraft:white_tulip", "minecraft:pink_tulip", "minecraft:sunflower", "minecraft:lilac",
    "minecraft:rose_bush", "minecraft:peony", "minecraft:wildflowers", "minecraft:pink_petals",
    "minecraft:leaf_litter", "minecraft:open_eyeblossom", "minecraft:closed_eyeblossom", "minecraft:cactus_flower",
    "minecraft:brown_mushroom", "minecraft:red_mushroom", "minecraft:moss_carpet", "minecraft:pale_moss_carpet",
    "minecraft:snow_layer", "minecraft:vine", "minecraft:glow_lichen", "minecraft:waterlily", "minecraft:seagrass",
    "minecraft:reeds", "minecraft:pale_hanging_moss", "minecraft:hanging_roots", "minecraft:azalea",
    "minecraft:flowering_azalea", "minecraft:cocoa", "minecraft:shelf_mushroom",
]
# Soil and rock the sunken roots may displace (only roots and trunk bases sit below ground level)
SOILS = [
    "minecraft:grass_block", "minecraft:dirt", "minecraft:coarse_dirt", "minecraft:podzol", "minecraft:dirt_with_roots",
    "minecraft:mycelium", "minecraft:mud", "minecraft:muddy_mangrove_roots", "minecraft:mangrove_roots",
    "minecraft:moss_block", "minecraft:pale_moss_block", "minecraft:sand", "minecraft:red_sand", "minecraft:gravel",
    "minecraft:clay", "minecraft:snow", "minecraft:powder_snow", "minecraft:stone", "minecraft:granite",
    "minecraft:diorite", "minecraft:andesite", "minecraft:tuff", "minecraft:calcite", "minecraft:sandstone",
    "minecraft:red_sandstone", "minecraft:hardened_clay", "minecraft:white_terracotta", "minecraft:orange_terracotta",
    "minecraft:yellow_terracotta", "minecraft:brown_terracotta", "minecraft:red_terracotta",
    "minecraft:light_gray_terracotta", "minecraft:packed_ice",
]
CUSTOM_LEAVES = [f"{NS}:{n}" for n in ("golden_autumn_leaves", "frost_pine_leaves", "shadowwood_leaves",
                                        "elder_willow_leaves", "palm_frond_leaves", "wisteria_blossom_leaves",
                                        "moonpetal_blossom_leaves")]
TREE_INTERSECT_ALLOWLIST = (["minecraft:air", "minecraft:water", "minecraft:flowing_water"] + PLANTS
                            + sorted(VANILLA_LEAVES) + CUSTOM_LEAVES + SOILS)

ALL_LOGS = sorted({f"minecraft:{w}_{k}" for w in ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak",
                                                   "mangrove", "cherry", "pale_oak", "poplar")
                   for k in ("log", "wood")})


FIT_STEPS = (1.0, 0.94, 0.88, 0.82, 0.77, 0.72, 0.67, 0.62, 0.58, 0.54, 0.5)


def _grow_once(key: str, snowy: bool, fit: float) -> Tree:
    spec = SPECIES[key]
    seed = spec["seed"] if spec["seed"] is not None else zlib.crc32(key.encode()) & 0xFFFF
    if spec["arch"] == "legacy":
        t = from_legacy(LEGACY_BUILDERS[key](), f"tree_{key}", ground=spec["ground"])
        t.rng = random.Random(seed)
    else:
        t = Tree(f"tree_{key}", seed, ground=spec["ground"])
        t.fit = fit
        ARCHITECTS[spec["arch"]](t, **dict(spec["params"]))
    t.tether()
    for d in spec["deco"]:
        decorate(t, d)
    if snowy and not any(d[0] == "snow" for d in spec["deco"]):
        t.deco_snow(0.75)
    return t


def _fits(t: Tree) -> bool:
    x0, x1, y0, y1, z0, z1 = t.bounds()
    half = (MAX_WIDTH - 1) // 2
    return max(-x0, x1, -z0, z1) <= half and y1 + t.ground + 1 <= MAX_HEIGHT


def grow(key: str, snowy: bool = False) -> Tree:
    """Grow a species, shrinking its horizontal reach until it fits one 31x64x31 structure."""
    t = None
    for fit in FIT_STEPS:
        t = _grow_once(key, snowy, fit)
        if _fits(t) or SPECIES[key]["arch"] == "legacy":
            break
    if t.fit < 1.0:
        t.notes.append(f"crown fitted at {t.fit:.2f}x reach")
    if not _fits(t):
        t.crop((MAX_WIDTH - 1) // 2)
        t.tether()
    return t


def decorate(t: Tree, d: tuple) -> None:
    kind = d[0]
    if kind == "moss":
        t.deco_on_top("minecraft:moss_carpet", d[1], of=("wood",), min_y=2)
    elif kind == "mushrooms":
        t.deco_on_top("minecraft:brown_mushroom", d[1] * 0.6, of=("wood",), min_y=2)
        t.deco_on_top("minecraft:red_mushroom", d[1] * 0.4, of=("wood",), min_y=2)
    elif kind == "snow":
        t.deco_snow(d[1])
    elif kind == "vines_leaves":
        t.deco_vines_from_leaves(d[1], d[2])
    elif kind == "vines_wood":
        t.deco_vines_on_wood(d[1], d[2], min_y=1)
    elif kind == "cocoa":
        t.deco_side("cocoa", d[1], min_y=2)
    elif kind == "shelf":
        t.deco_side("shelf", d[1], min_y=d[2], max_y=d[3])
    elif kind == "lichen":
        t.deco_side("lichen", d[1], min_y=d[2], max_y=d[3])
    elif kind == "lanterns":
        t.deco_under("lantern", d[2], of="wood", max_n=d[1], length=(1, 3), min_y=5)
    elif kind == "curtains":
        t.deco_curtains(d[1], d[2], d[3])
    elif kind == "pale_moss":
        t.deco_under("minecraft:pale_hanging_moss", d[1], of="leaf", length=d[2], only={PALE})
    elif kind == "propagules":
        t.deco_under("propagule", d[1], of="leaf", only={MANGROVE})
    elif kind == "hanging_roots":
        t.deco_under("minecraft:hanging_roots", d[1], of="wood")
    elif kind == "glow_berries":
        t.deco_under("glow_berries", d[1], of="wood", length=d[2])
    elif kind == "spore_blossoms":
        t.deco_under("minecraft:spore_blossom", d[1], of="wood", min_y=6, max_n=5)
    elif kind == "creaking":
        place_creaking_heart(t, d[1])
    else:
        raise ValueError(f"unknown decoration {kind}")


def place_creaking_heart(t: Tree, y_target: int) -> None:
    """Embed a natural creaking heart in an exposed face of a pale oak trunk."""
    log = "minecraft:pale_oak_log"
    best = None
    for (x, y, z), (b, s, p) in t.cells.items():
        if b != log or p != TRUNK or not (y_target - 3 <= y <= y_target + 3):
            continue
        if t.name(x, y + 1, z) != log or t.name(x, y - 1, z) != log:
            continue
        exposed = sum(1 for ox, oz in ((1, 0), (-1, 0), (0, 1), (0, -1)) if t.empty(x + ox, y, z + oz))
        if not exposed:
            continue
        score = abs(y - y_target) - exposed * 0.1
        if best is None or score < best[0]:
            best = (score, (x, y, z))
    if best:
        x, y, z = best[1]
        t.cells[(x, y, z)] = ("minecraft:creaking_heart", {"natural": NBTByte(1), "pillar_axis": "y",
                                                          "creaking_heart_state": "dormant"}, TRUNK)


def tree_feature(sid: str, ground: int, steep: int) -> dict:
    return {
        "format_version": "1.26.70",
        "minecraft:structure_template_feature": {
            "description": {"identifier": f"{NS}:{sid}_feature"},
            "structure_name": f"{NS}:{sid}",
            "adjustment_radius": 2,
            "facing_direction": "random",
            "rotate_around_center": True,
            "ground_level": ground,
            "constraints": {
                "grounded": {},
                "unburied": {},
                "leveled": {"max_steepness": steep},
                "block_intersection": {"block_allowlist": TREE_INTERSECT_ALLOWLIST},
            },
        },
    }


def placements(per_chunk: float, tries: int | None, expected_success: float = 0.65) -> tuple[int, float]:
    """Iterations per chunk and the chance each one picks a tree (the rest pick the no-op)."""
    want = per_chunk / expected_success
    k = tries or max(1, min(8, int(math.ceil(want / 0.6))))
    return k, min(1.0, want / k)


def feature_rule(ident: str, places: str, biome_filter: list, iterations: int, y: str | dict,
                 placement_pass: str = "before_surface_pass") -> dict:
    return {
        "format_version": "1.13.0",
        "minecraft:feature_rules": {
            "description": {"identifier": ident, "places_feature": places},
            "conditions": {"placement_pass": placement_pass, "minecraft:biome_filter": biome_filter},
            "distribution": {
                "iterations": iterations,
                "coordinate_eval_order": "zxy",
                "x": {"distribution": "uniform", "extent": [0, 16]},
                "y": y,
                "z": {"distribution": "uniform", "extent": [0, 16]},
            },
        },
    }


HEIGHTMAP = "query.heightmap(variable.worldx, variable.worldz)"
TOP_SOLID = "query.above_top_solid(variable.worldx, variable.worldz)"

# Every vanilla feature rule (1.26.70) that plants trees or huge mushrooms. Overriding a rule by its
# identifier switches it off, but only when the override runs in the same placement pass.
VANILLA_TREE_RULES = {
    "surface_pass": [
        "bamboo_jungle_surface_trees_feature", "birch_forest_mutated_surface_trees_feature",
        "birch_forest_surface_trees_feature", "extreme_hills_plus_trees_surface_trees_feature",
        "flower_forest_surface_trees_feature", "forest_surface_trees_feature", "grove_pine_tree_feature",
        "grove_spruce_tree_feature", "ice_surface_trees_feature", "jungle_edge_surface_trees_feature",
        "jungle_surface_trees_feature", "mangrove_swamp_mangrove_tree_feature",
        "mangrove_swamp_mangrove_tree_with_beenest_feature", "mangrove_swamp_tall_mangrove_tree_with_beenest_feature",
        "meadow_surface_trees_feature", "mega_taiga_surface_trees_feature",
        "mesa_plateau_stone_surface_trees_feature", "mushroom_island_surface_huge_mushroom_feature",
        "pale_garden_pale_oak_tree_feature_rules", "plains_surface_trees_feature",
        "redwood_taiga_hills_mutated_surface_trees_feature", "redwood_taiga_mutated_surface_trees_feature",
        "roofed_forest_surface_roofed_tree_feature_rules", "savanna_mutated_surface_trees_feature",
        "savanna_surface_trees_feature", "scatter_tree_dappled_forest_feature_rules",
        "swamp_surface_swamp_foliage_feature", "taiga_surface_trees_feature",
    ],
    "after_surface_pass": [
        "cherry_grove_after_surface_cherry_tree_feature_rules",
        "lush_caves_after_surface_azalea_root_system_feature",
    ],
}

# Forest-floor cover that vanilla's own trees bring along: leaf litter under oaks, dark oaks, poplars
# and badlands oaks, and the pale moss around pale oaks. With those trees gone it gets its own features.
SOIL_TOP = ["minecraft:grass_block", "minecraft:dirt", "minecraft:coarse_dirt", "minecraft:podzol",
            "minecraft:dirt_with_roots", "minecraft:moss_block", "minecraft:pale_moss_block"]


def _plant(ident: str, blocks, *, attach_bottom, replace=("minecraft:air",), rotate: bool = False,
           enforce: bool = True) -> dict:
    """A single plant block, optionally picked from weighted variants."""
    body = {
        "description": {"identifier": ident},
        "places_block": blocks,
        "enforce_survivability_rules": enforce,
        "enforce_placement_rules": enforce,
        "may_replace": list(replace),
        "may_attach_to": {"min_sides_must_attach": 1, "bottom": list(attach_bottom)},
    }
    if rotate:
        body["randomize_rotation"] = True
    return {"format_version": "1.21.40", "minecraft:single_block_feature": body}


def _patch(ident: str, plant: str, ground: str, replaceable, chance: float, radius=(2, 4)) -> dict:
    """A round patch of ground blocks with a plant on some of them."""
    return {
        "format_version": "1.13.0",
        "minecraft:vegetation_patch_feature": {
            "description": {"identifier": ident},
            "replaceable_blocks": list(replaceable),
            "ground_block": ground,
            "vegetation_feature": plant,
            "surface": "floor",
            "depth": 1,
            "vertical_range": 5,
            "vegetation_chance": chance,
            "horizontal_radius": {"range_min": radius[0], "range_max": radius[1]},
            "extra_deep_block_chance": 0.0,
            "extra_edge_column_chance": 0.35,
        },
    }


def _clumps(name: str, weights) -> list:
    """leaf_litter: 1 to 4 leaves per block (growth 0-3)."""
    return [{"block": {"name": name, "states": {"growth": g}}, "weight": w} for g, w in enumerate(weights)]


def ground_cover_files() -> dict:
    """feature/rule files keyed by path, all prefixed ground_."""
    out = {
        "features/ground_leaf_litter_feature.json": _plant(
            f"{NS}:ground_leaf_litter_feature", _clumps("minecraft:leaf_litter", (3, 3, 2, 2)),
            attach_bottom=SOIL_TOP, rotate=True),
        # (with placement rules enforced the carpet never places; may_attach_to keeps it on the moss)
        "features/ground_pale_moss_carpet_feature.json": _plant(
            f"{NS}:ground_pale_moss_carpet_feature", "minecraft:pale_moss_carpet",
            attach_bottom=["minecraft:pale_moss_block"], enforce=False),
        "features/ground_forest_leaf_litter_feature.json": _patch(
            f"{NS}:ground_forest_leaf_litter_feature", f"{NS}:ground_leaf_litter_feature", "minecraft:grass_block",
            ["minecraft:grass_block"], 0.4, (2, 3)),
        "features/ground_dappled_forest_leaf_litter_feature.json": _patch(
            f"{NS}:ground_dappled_forest_leaf_litter_feature", f"{NS}:ground_leaf_litter_feature",
            "minecraft:grass_block", ["minecraft:grass_block"], 0.5, (2, 4)),
        "features/ground_pale_garden_moss_feature.json": _patch(
            f"{NS}:ground_pale_garden_moss_feature", f"{NS}:ground_pale_moss_carpet_feature",
            "minecraft:pale_moss_block", ["minecraft:grass_block", "minecraft:dirt", "minecraft:coarse_dirt",
                                          "minecraft:podzol", "minecraft:moss_block"], 0.35, (2, 5)),
    }
    # (rule suffix, forest, feature, iterations per chunk, pass); pale moss carpets go on the pale moss
    # patches, so they are scattered one pass later
    rules = [
        ("forest_leaf_litter", "forest", "ground_forest_leaf_litter_feature", 3, "surface_pass"),
        ("dark_forest_leaf_litter", "dark_forest", "ground_forest_leaf_litter_feature", 4, "surface_pass"),
        ("wooded_badlands_leaf_litter", "wooded_badlands", "ground_forest_leaf_litter_feature", 2, "surface_pass"),
        ("dappled_forest_leaf_litter", "dappled_forest", "ground_dappled_forest_leaf_litter_feature", 3,
         "surface_pass"),
        ("pale_garden_moss", "pale_garden", "ground_pale_garden_moss_feature", 2, "surface_pass"),
        ("pale_garden_carpets", "pale_garden", "ground_pale_moss_carpet_feature", 16, "after_surface_pass"),
    ]
    filters = {f["key"]: f["filter"] for f in FORESTS}
    for suffix, forest, feature, iters, placement_pass in rules:
        out[f"feature_rules/ground_{suffix}_rule.json"] = feature_rule(
            f"{NS}:ground_{suffix}_rule", f"{NS}:{feature}", filters[forest], iters, HEIGHTMAP,
            placement_pass=placement_pass)
    return out


def eval_filter(filt, tags: set[str]) -> bool:
    if isinstance(filt, list):
        return all(eval_filter(item, tags) for item in filt)
    if "all_of" in filt:
        return all(eval_filter(item, tags) for item in filt["all_of"])
    if "any_of" in filt:
        return any(eval_filter(item, tags) for item in filt["any_of"])
    if filt.get("test") == "has_biome_tag":
        val = filt["value"]
        return (val in tags) if filt.get("operator", "==") == "==" else (val not in tags)
    raise ValueError(f"unsupported filter {filt}")


def check_coverage() -> dict[str, list[str]]:
    """Every Overworld surface biome must fall in exactly one forest group."""
    owners: dict[str, list[str]] = {}
    for biome, tag_str in SURFACE_BIOMES.items():
        tags = set(tag_str.split())
        owners[biome] = [f["key"] for f in FORESTS if eval_filter(f["filter"], tags)]
    bad = {b: o for b, o in owners.items() if len(o) != 1}
    if bad:
        for b, o in bad.items():
            print(f"  COVERAGE PROBLEM: {b} -> {o or 'no forest'}")
        raise SystemExit(1)
    return owners


ALREADY_SNOWY = {"frostspire_pine"}


def species_id(key: str, snowy_forest: bool) -> str:
    """Snowy forests use a snow-dusted copy of any species that is not snowy already."""
    spec = SPECIES[key]
    if snowy_forest and key not in ALREADY_SNOWY and not any(d[0] == "snow" for d in spec["deco"]):
        return f"tree_{key}_snowy"
    return f"tree_{key}"


def clean_previous_outputs() -> None:
    for p in (BP / "feature_rules").glob("tree_*_rule.json"):
        p.unlink()
    for folder, patterns in ((BP / "features", ("tree_*_feature.json", "forest_*_feature.json",
                                                 "ground_*_feature.json")),
                             (BP / "feature_rules", ("forest_*_rule.json", "ground_*_rule.json")),
                             (BP / "structures" / NS, ("tree_*.mcstructure",))):
        for pat in patterns:
            for p in folder.glob(pat):
                p.unlink()


def main() -> None:
    owners = check_coverage()
    clean_previous_outputs()
    struct_dir = BP / "structures" / NS
    struct_dir.mkdir(parents=True, exist_ok=True)

    # Which structures we need: every species of every forest, snow-dusted copies for snowy forests
    # and copies carrying a bee nest for forests where bees live
    needed: dict[str, tuple[str, bool, bool]] = {}
    steepness: dict[str, int] = {}
    for f in FORESTS:
        for key, _w in f["species"]:
            sid = species_id(key, f["snowy"])
            variants = [(sid, False)] + ([(f"{sid}_bees", True)] if f["bees"] else [])
            for vid, bees in variants:
                needed[vid] = (key, sid.endswith("_snowy"), bees)
                steepness[vid] = max(steepness.get(vid, 0), f["steep"])

    report = []
    built = set()
    for sid, (key, snowy, bees) in sorted(needed.items()):
        t = grow(key, snowy)
        if bees and not t.place_bee_nest():
            print(f"  no spot for a bee nest on {key}, its forests use the plain tree")
            continue
        sb, ground = t.to_structure()
        assert sb.sx <= MAX_WIDTH and sb.sz <= MAX_WIDTH and sb.sy <= MAX_HEIGHT, (
            f"{sid} is {sb.sx}x{sb.sy}x{sb.sz}, over {MAX_WIDTH}x{MAX_HEIGHT}x{MAX_WIDTH}")
        assert not t.loose_parts(), f"{sid} has parts that hang in the air"
        issues = sb.verify_physics(sid) if hasattr(sb, "verify_physics") else []
        if issues:
            for i in issues[:5]:
                print("  physics:", i)
            raise SystemExit(1)
        sb.save(struct_dir / f"{sid}.mcstructure")
        write_json(BP / "features" / f"{sid}_feature.json", tree_feature(sid, ground, steepness[sid]))
        built.add(sid)
        st = t.stats()
        report.append((sid, st["height"] - ground, st["width"], st["leaves"] + st["wood"] + st["decor"]))

    # Shared helper: a no-op that lets a rule roll "no tree here"
    write_json(BP / "features" / "no_tree_feature.json", {
        "format_version": "1.13.0",
        "minecraft:single_block_feature": {
            "description": {"identifier": f"{NS}:no_tree_feature"},
            "places_block": "minecraft:air",
            "enforce_placement_rules": False,
            "enforce_survivability_rules": False,
            "may_replace": ["minecraft:barrier"],
        },
    })

    # One weighted forest per biome group, scattered by one rule
    for f in FORESTS:
        # (about 40% of random heights in a chunk with lush caves hit the cave biome)
        k, p = placements(f["per_chunk"], f["tries"], 0.65 * (0.4 if f["above_cave"] else 1.0))
        total = sum(w for _, w in f["species"])
        entries = []
        for key, w in f["species"]:
            sid = species_id(key, f["snowy"])
            weight = w * 100
            if f["bees"] and f"{sid}_bees" in built:
                entries.append([f"{NS}:{sid}_feature", round(weight * (1 - f["bees"]))])
                entries.append([f"{NS}:{sid}_bees_feature", max(1, round(weight * f["bees"]))])
            else:
                entries.append([f"{NS}:{sid}_feature", weight])
        if p < 1.0:
            entries.append([f"{NS}:no_tree_feature", max(1, round(total * 100 * (1 - p) / p))])
        write_json(BP / "features" / f"forest_{f['key']}_feature.json", {
            "format_version": "1.13.0",
            "minecraft:weighted_random_feature": {
                "description": {"identifier": f"{NS}:forest_{f['key']}_feature"},
                "features": entries,
            },
        })
        places, y = f"{NS}:forest_{f['key']}_feature", TOP_SOLID if f["wet"] else HEIGHTMAP
        if f["above_cave"]:
            # The rule probes the cave biome at a random depth, then this feature climbs to the surface
            surface = f"forest_{f['key']}_surface"
            write_json(BP / "features" / f"{surface}_feature.json", {
                "format_version": "1.13.0",
                "minecraft:scatter_feature": {
                    "description": {"identifier": f"{NS}:{surface}_feature"},
                    "iterations": 1,
                    "coordinate_eval_order": "zxy",
                    "x": 0,
                    "y": f"{HEIGHTMAP} - variable.originy",
                    "z": 0,
                    "places_feature": places,
                },
            })
            places, y = f"{NS}:{surface}_feature", {"distribution": "uniform", "extent": [-64, 256]}
        write_json(BP / "feature_rules" / f"forest_{f['key']}_rule.json",
                   feature_rule(f"{NS}:forest_{f['key']}_rule", places, f["filter"], k, y))
    # Ground cover that would vanish together with vanilla's trees
    for rel, data in ground_cover_files().items():
        write_json(BP / rel, data)

    # Switch off every vanilla tree
    never = [{"test": "has_biome_tag", "operator": "==", "value": f"{NS}_no_vanilla_trees"}]
    for placement_pass, rules in VANILLA_TREE_RULES.items():
        for rule in rules:
            write_json(BP / "feature_rules" / f"{rule}.json", {
                "format_version": "1.13.0",
                "minecraft:feature_rules": {
                    "description": {"identifier": f"minecraft:{rule}", "places_feature": f"{NS}:no_tree_feature"},
                    "conditions": {"placement_pass": placement_pass, "minecraft:biome_filter": never},
                    "distribution": {"iterations": 1, "x": 0, "y": 0, "z": 0},
                },
            })

    species_used = {k for f in FORESTS for k, _ in f["species"]}
    surface_forests = [f for f in FORESTS if not f["above_cave"]]
    print(f"Generated {len(needed)} tree templates for {len(species_used)} species in {len(surface_forests)} forests "
          f"covering {len(owners)} Overworld surface biomes, plus azaleas above lush caves (tallest "
          f"{max(r[1] for r in report)} blocks, widest {max(r[2] for r in report)}).")
    print(f"Switched off {sum(map(len, VANILLA_TREE_RULES.values()))} vanilla tree rules.")
    if "-v" in sys.argv:
        for sid, h, w, n in report:
            print(f"  {sid:38s} h={h:3d} w={w:3d} blocks={n}")


if __name__ == "__main__":
    main()
