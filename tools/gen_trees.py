#!/usr/bin/env python3
"""Generate 16 tall custom biome tree .mcstructure templates (18-31 blocks tall, <=15x32x15)
plus native Bedrock 1.26.70 minecraft:structure_template_feature and biome-filtered feature_rules
covering ALL 66 Overworld surface biomes with zero experimental toggles."""

import json
import math
import random
from pathlib import Path

from gen_structures import NBTByte, NBTInt, StructureBuilder

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
NS = "larsons_medieval"

# Blocks a tall custom tree is allowed to intersect when spawning in worldgen
TREE_INTERSECT_ALLOWLIST = [
    "minecraft:air",
    "minecraft:short_grass",
    "minecraft:tall_grass",
    "minecraft:short_dry_grass",
    "minecraft:tall_dry_grass",
    "minecraft:fern",
    "minecraft:large_fern",
    "minecraft:snow_layer",
    "minecraft:dandelion",
    "minecraft:poppy",
    "minecraft:azure_bluet",
    "minecraft:oxeye_daisy",
    "minecraft:cornflower",
    "minecraft:lily_of_the_valley",
    "minecraft:pink_petals",
    "minecraft:leaf_litter",
    "minecraft:wildflowers",
    "minecraft:oak_leaves",
    "minecraft:spruce_leaves",
    "minecraft:birch_leaves",
    "minecraft:jungle_leaves",
    "minecraft:acacia_leaves",
    "minecraft:dark_oak_leaves",
    "minecraft:cherry_leaves",
    "minecraft:mangrove_leaves",
    "minecraft:pale_oak_leaves",
    "minecraft:azalea_leaves",
    "minecraft:azalea_leaves_flowered",
]

VANILLA_LEAVES = {
    "minecraft:oak_leaves",
    "minecraft:spruce_leaves",
    "minecraft:birch_leaves",
    "minecraft:jungle_leaves",
    "minecraft:acacia_leaves",
    "minecraft:dark_oak_leaves",
    "minecraft:cherry_leaves",
    "minecraft:mangrove_leaves",
    "minecraft:pale_oak_leaves",
    "minecraft:azalea_leaves",
    "minecraft:azalea_leaves_flowered",
}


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


# ==============================================================================
# BIOME-FILTERED FEATURE RULES (Covers ALL 66 Overworld surface biomes!)
# ==============================================================================

def tag_eq(tag: str) -> dict:
    return {"test": "has_biome_tag", "operator": "==", "value": tag}


def tag_ne(tag: str) -> dict:
    return {"test": "has_biome_tag", "operator": "!=", "value": tag}


TREE_SPECS = [
    # (id, builder_fn, iterations, scatter_num, scatter_den, biome_filter)
    (
        "tree_sovereign_oak",
        build_sovereign_oak,
        1, 1, 3,
        [{"any_of": [tag_eq("plains"), tag_eq("meadow")]}],
    ),
    (
        "tree_cathedral_oak",
        build_cathedral_oak,
        2, 3, 4,
        [
            {
                "any_of": [
                    tag_eq("oak_forest"),
                    tag_eq("flower_forest"),
                    {
                        "all_of": [
                            tag_eq("forest"),
                            tag_eq("hills"),
                            tag_ne("birch"),
                            tag_ne("taiga"),
                            tag_ne("cold"),
                        ]
                    },
                ]
            }
        ],
    ),
    (
        "tree_silver_birch",
        build_silver_birch,
        2, 3, 4,
        [tag_eq("birch")],
    ),
    (
        "tree_shadowwood",
        build_shadowwood,
        2, 3, 4,
        [tag_eq("roofed")],
    ),
    (
        "tree_autumn_poplar",
        build_autumn_poplar,
        2, 3, 4,
        [tag_eq("dappled_forest")],
    ),
    (
        "tree_elder_pale",
        build_elder_pale,
        2, 3, 4,
        [tag_eq("pale_garden")],
    ),
    (
        "tree_titan_redwood",
        build_titan_redwood,
        2, 4, 5,
        [{"all_of": [tag_eq("taiga"), tag_ne("cold")]}],
    ),
    (
        "tree_frostspire_pine",
        build_frostspire_pine,
        1, 2, 3,
        [
            {
                "any_of": [
                    {"all_of": [tag_eq("taiga"), tag_eq("cold")]},
                    tag_eq("grove"),
                    tag_eq("snowy_slopes"),
                    {"all_of": [tag_eq("frozen"), tag_ne("ocean"), tag_ne("river")]},
                    {"all_of": [tag_eq("beach"), tag_eq("cold")]},
                ]
            }
        ],
    ),
    (
        "tree_jungle_titan",
        build_jungle_titan,
        2, 4, 5,
        [tag_eq("jungle")],
    ),
    (
        "tree_elder_willow",
        build_elder_willow,
        2, 3, 4,
        [{"any_of": [tag_eq("swamp"), tag_eq("mangrove_swamp")]}],
    ),
    (
        "tree_umbrella_acacia",
        build_umbrella_acacia,
        1, 1, 2,
        [tag_eq("savanna")],
    ),
    (
        "tree_oasis_palm",
        build_oasis_palm,
        1, 1, 4,
        [
            {
                "any_of": [
                    tag_eq("desert"),
                    {"all_of": [tag_eq("beach"), tag_eq("warm")]},
                ]
            }
        ],
    ),
    (
        "tree_badlands_ironwood",
        build_badlands_ironwood,
        1, 1, 3,
        [tag_eq("mesa")],
    ),
    (
        "tree_imperial_cherry",
        build_imperial_cherry,
        2, 3, 4,
        [tag_eq("cherry_grove")],
    ),
    (
        "tree_highland_pine",
        build_highland_pine,
        1, 1, 2,
        [
            {
                "any_of": [
                    tag_eq("extreme_hills"),
                    {
                        "all_of": [
                            tag_eq("mountains"),
                            tag_ne("frozen"),
                            tag_ne("cold"),
                            tag_ne("cherry_grove"),
                            tag_ne("meadow"),
                            tag_ne("snowy_slopes"),
                        ]
                    },
                    {"all_of": [tag_eq("beach"), tag_eq("stone")]},
                ]
            }
        ],
    ),
    (
        "tree_giant_mycelium",
        build_giant_mycelium,
        1, 1, 2,
        [tag_eq("mooshroom_island")],
    ),
]


def eval_filter(filt, tags: set[str]) -> bool:
    if isinstance(filt, list):
        return all(eval_filter(item, tags) for item in filt)
    if "all_of" in filt:
        return all(eval_filter(item, tags) for item in filt["all_of"])
    if "any_of" in filt:
        return any(eval_filter(item, tags) for item in filt["any_of"])
    if filt.get("test") == "has_biome_tag":
        val = filt["value"]
        op = filt.get("operator", "==")
        return (val in tags) if op == "==" else (val not in tags)
    return False


def main() -> None:
    struct_dir = BP / "structures" / NS
    struct_dir.mkdir(parents=True, exist_ok=True)

    for tree_id, builder_fn, iterations, sc_num, sc_den, biome_filter in TREE_SPECS:
        sb = builder_fn()
        assert sb.sx <= 15 and sb.sz <= 15 and sb.sy <= 32, (
            f"{tree_id} exceeds safe 15x32x15 footprint: {sb.sx}x{sb.sy}x{sb.sz}"
        )
        sb.save(struct_dir / f"{tree_id}.mcstructure")

        # 1. Native Bedrock 1.26.70 structure_template_feature
        feat = {
            "format_version": "1.20.30",
            "minecraft:structure_template_feature": {
                "description": {
                    "identifier": f"{NS}:{tree_id}_feature",
                },
                "structure_name": f"{NS}:{tree_id}",
                "adjustment_radius": 4,
                "facing_direction": "random",
                "constraints": {
                    "grounded": {},
                    "unburied": {},
                    "block_intersection": {
                        "block_allowlist": TREE_INTERSECT_ALLOWLIST,
                    },
                },
            },
        }
        write_json(BP / "features" / f"{tree_id}_feature.json", feat)

        # 2. Biome-filtered feature_rules (before_surface_pass for clean open ground placement)
        rule = {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:{tree_id}_rule",
                    "places_feature": f"{NS}:{tree_id}_feature",
                },
                "conditions": {
                    "placement_pass": "before_surface_pass",
                    "minecraft:biome_filter": biome_filter,
                },
                "distribution": {
                    "iterations": iterations,
                    "scatter_chance": {"numerator": sc_num, "denominator": sc_den},
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": "query.heightmap(variable.worldx, variable.worldz)",
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        }
        write_json(BP / "feature_rules" / f"{tree_id}_rule.json", rule)

    print(f"Generated {len(TREE_SPECS)} tall custom biome trees (.mcstructure + features + feature_rules).")

    # Verify 100% Overworld surface biome coverage if official Mojang biome files are present in scratch
    bdir = Path(
        "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
        "404a15e5-c877-422b-9433-4b802c6bd66f/scratch/bedrock-samples/behavior_pack/biomes"
    )
    if bdir.exists():
        uncovered = []
        covered = 0
        for bf in sorted(bdir.glob("*.json")):
            d = json.loads(bf.read_text(encoding="utf-8"))
            mb = d.get("minecraft:biome", {})
            bid = mb.get("description", {}).get("identifier", bf.stem)
            tags = set(mb.get("components", {}).get("minecraft:tags", {}).get("tags", []))
            if ("overworld" in tags or "overworld_generation" in tags) and not (
                tags & {"ocean", "river", "caves", "deep_dark", "lush_caves", "dripstone_caves", "the_end", "nether"}
            ):
                matched = [tid for tid, _, _, _, _, flt in TREE_SPECS if eval_filter(flt, tags)]
                if matched:
                    covered += 1
                else:
                    uncovered.append((bid, sorted(tags)))
        print(f"Verified Overworld surface biome coverage: {covered}/{covered + len(uncovered)} biomes covered!")
        if uncovered:
            for bid, t in uncovered:
                print(f"  UNCOVERED: {bid} {t}")
            raise SystemExit(1)


if __name__ == "__main__":
    main()
