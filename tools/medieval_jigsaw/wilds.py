"""Landmarks for biomes that had no structures: mountain monasteries, swamp
stilt hamlets and badlands mining holds."""
from __future__ import annotations

import math

from . import civic
from .core import MC, NS, Piece, Registry, any_of, tag
from .parts import AIR, beam_ring, bench, flower_bed, frame_ring, furnish, interior_stairs, lamp_post, pick, roof, tree
from .styles import STYLES

SM = dict(STYLES["heartland"], name="monastery", label="Monastery",
          ground=[(MC + "stone_bricks", 5), (MC + "mossy_stone_bricks", 2), (MC + "cobblestone", 1)],
          infill=[(MC + "calcite", 5), (MC + "white_terracotta", 1)],
          roof=MC + "deepslate_tile_stairs", roof_block=MC + "deepslate_tiles", roof_slab=MC + "deepslate_tile_slab",
          roof_kind="steep", wool="brown", wool2="white", banner="white", bed="brown", step=MC + "stone_bricks",
          path=MC + "gravel")
MON_STONE = SM["ground"]


# ---------------------------------------------------------------------------
# Monastery
# ---------------------------------------------------------------------------
def cloister():
    N = 29
    c = N // 2
    p = Piece("monastery/cloister", N, 16, N)
    p.mix(0, 0, 0, N - 1, 0, N - 1, [(MC + "stone_bricks", 3), (MC + "polished_andesite", 2)])
    # outer wall
    for y in range(1, 9):
        for i in range(N):
            for (x, z) in ((i, 0), (i, N - 1), (0, i), (N - 1, i)):
                p.set(x, y, z, pick(p, MON_STONE) if y < 8 else MC + "calcite")
    for i in range(1, N - 1, 4):
        for (x, z) in ((i, 0), (i, N - 1), (0, i), (N - 1, i)):
            p.set(x, 5, z, MC + "brown_stained_glass_pane")
    # lean-to walk roofs sloping in from the wall to the arcade
    for k, y in ((1, 8), (2, 7), (3, 6), (4, 5)):
        for i in range(k, N - k):
            for (x, z, hi) in ((i, k, "north"), (i, N - 1 - k, "south"), (k, i, "west"), (N - 1 - k, i, "east")):
                p.stairs(x, y, z, SM["roof"], hi)
    # arcade piers with arches on the garth side
    a = 4
    for i in range(a, N - a):
        for (x, z) in ((i, a), (i, N - 1 - a), (a, i), (N - 1 - a, i)):
            if (i - a) % 3 == 0:
                p.box(x, 1, z, x, 4, z, MC + "stone_bricks")
            else:
                p.box(x, 1, z, x, 3, z, AIR)
                p.set(x, 4, z, MC + "stone_brick_slab", {"minecraft:vertical_half": "top"})
    # garth: lawn, gravel cross, herb beds and a well-fountain or great tree
    p.box(a + 1, 0, a + 1, N - 2 - a, 0, N - 2 - a, MC + "grass_block")
    p.box(c - 1, 0, a + 1, c + 1, 0, N - 2 - a, MC + "gravel")
    p.box(a + 1, 0, c - 1, N - 2 - a, 0, c + 1, MC + "gravel")
    for (x1, z1) in ((a + 2, a + 2), (c + 3, a + 2), (a + 2, c + 3), (c + 3, c + 3)):
        flower_bed(p, x1, z1, x1 + 5, z1 + 5, 0)
    from .parts import well
    well(p, SM, c, 0, c)
    # gates in each wall
    for (x, z, f) in ((c, 0, "north"), (c, N - 1, "south"), (0, c, "west"), (N - 1, c, "east")):
        if f in ("north", "south"):
            p.box(c - 1, 1, z, c + 1, 4, z, AIR)
            p.box(c - 1, 1, 1 if z == 0 else N - 2, c + 1, 3, 1 if z == 0 else N - 2, AIR)
        else:
            p.box(x, 1, c - 1, x, 4, c + 1, AIR)
            p.box(1 if x == 0 else N - 2, 1, c - 1, 1 if x == 0 else N - 2, 3, c + 1, AIR)
    for i in range(1, N - 1):
        for (x, z) in ((i, 1), (i, 2), (i, 3), (1, i), (2, i), (3, i), (i, N - 2), (i, N - 3), (i, N - 4),
                       (N - 2, i), (N - 3, i), (N - 4, i)):
            if p.name_at(x, 1, z) not in (AIR,) and p.name_at(x, 1, z) is not None:
                continue
            p.box(x, 1, z, x, 3, z, AIR) if p.name_at(x, 2, z) != MC + "stone_bricks" else None
    for (x, z) in ((2, 2), (N - 3, 2), (2, N - 3), (N - 3, N - 3)):
        p.chandelier(x, 7, z, drop=2)
    p.chest(1, 1, 1, "south", "monastery_loot")
    p.marker(c, 1, c - 4, "monastery")
    for (x, z) in ((c - 3, c + 6), (c + 6, c - 2), (2, c + 3)):
        p.ent("villager_v2", x, 1, z)
    pools = {"north": "church", "east": "east", "south": "south", "west": "west"}
    for (x, z, f) in ((c, 0, "north"), (c, N - 1, "south"), (0, c, "west"), (N - 1, c, "east")):
        p.jig(x, 0, z, f, "lm:out", target="lm:building", pool=f"{NS}:monastery/{pools[f]}",
              final=MC + "stone_bricks")
    return p


def _hall(path, w, d, stories, *, jig_back=False, height_extra=10):
    p = Piece(path, w + 2, 4 * stories + height_extra, d + 2)
    x1, x2, z1, z2 = 1, w, 1, d
    from .town_buildings import body
    body(p, SM, x1, x2, z1, z2, stories, door_x=(x1 + x2) // 2, tall_windows=True)
    top = roof(p, SM, x1, x2, z1, z2, 4 * stories, ridge="z")
    p.jig((x1 + x2) // 2, 0, 0, "north", "lm:building", final=MC + "stone_bricks")
    if jig_back:
        p.set((x1 + x2) // 2, 0, d + 1, MC + "stone_bricks")
        p.box((x1 + x2) // 2, 1, d, (x1 + x2) // 2, 2, d, AIR)
        p.door((x1 + x2) // 2, 1, d, SM["door"], "south")
        p.jig((x1 + x2) // 2, 0, d + 1, "south", "lm:out", target="lm:building", pool=f"{NS}:monastery/outer",
              final=MC + "gravel")
    return p, (x1, x2, z1, z2), top


def dormitory():
    p, (x1, x2, z1, z2), top = _hall("monastery/dormitory", 11, 21, 2, jig_back=True)
    st = interior_stairs(p, SM, x1 + 1, 0, z1 + 2, "south")
    # refectory tables below, cells above
    for z in range(z1 + 6, z2 - 2, 4):
        for x in range(x1 + 3, x2 - 1):
            p.slab(x, 1, z, SM["trim_slab"], top=True)
            p.stairs(x, 1, z - 1, SM["trim"], "north")
            p.stairs(x, 1, z + 1, SM["trim"], "south")
    for z in range(z1 + 2, z2 - 1, 3):
        p.bed(x1 + 1, 5, z, "west", "brown") if z > z1 + 5 else None
        p.bed(x2 - 1, 5, z, "east", "brown")
    for z in range(z1 + 4, z2, 6):
        p.chandelier((x1 + x2) // 2, 4, z, drop=1)
        p.chandelier((x1 + x2) // 2, 8, z, drop=2)
    p.chest(x2 - 1, 5, z1 + 1, "west", "monastery_loot")
    for (x, z) in (((x1 + x2) // 2, z1 + 8), ((x1 + x2) // 2 + 1, z2 - 4)):
        p.ent("villager_v2", x, 1, z)
    for z in range(z1 + 3, z2, 7):
        from .town_buildings import chimney
        chimney(p, SM, x2 + 1, z, top - 2, 1)
    return p


def scriptorium():
    """Tall library hall with bookshelf stacks, lecterns and a hidden enchanting nook."""
    W, D = 15, 19
    p = Piece("monastery/scriptorium", W, 24, D)
    x1, x2, z1, z2 = 1, W - 2, 1, D - 2
    p.box(x1, 0, z1, x2, 0, z2, MC + "stone_bricks")
    p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, MC + "dark_oak_planks")
    p.walls_mix(x1, 1, z1, x2, 8, z2, MON_STONE)
    for z in range(z1 + 2, z2 - 1, 3):
        for x in (x1, x2):
            p.box(x, 3, z, x, 7, z, MC + "glass_pane")
    for x in range(x1 + 2, x2 - 1, 3):
        p.box(x, 3, z2, x, 7, z2, MC + "glass_pane")
    beam_ring(p, SM, x1, x2, z1, z2, 9)
    roof(p, SM, x1, x2, z1, z2, 9, ridge="z")
    c = (x1 + x2) // 2
    p.box(c, 1, z1, c, 3, z1, AIR)
    p.door(c, 1, z1, SM["door"], "north")
    # bookshelf stacks
    for x in (x1 + 2, x2 - 2):
        for z in range(z1 + 3, z2 - 4):
            p.box(x, 1, z, x, 3, z, MC + "bookshelf")
    for z in range(z1 + 2, z2 - 1, 4):
        p.set(c - 2, 1, z, MC + "lectern", {"minecraft:cardinal_direction": "east", "powered_bit": False})
        p.set(c + 2, 1, z, MC + "lectern", {"minecraft:cardinal_direction": "west", "powered_bit": False})
    # enchanting nook at the far end, ringed by shelves
    ex, ez = c, z2 - 3
    p.set(ex, 1, ez, MC + "enchanting_table")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if max(abs(dx), abs(dz)) == 2 and not (dz == -2 and abs(dx) <= 1):
                p.box(ex + dx, 1, ez + dz, ex + dx, 2, ez + dz, MC + "bookshelf")
    p.chest(x1 + 1, 1, z2 - 1, "east", "monastery_loot")
    for z in range(z1 + 4, z2, 5):
        p.chandelier(c, 9, z, drop=3)
    p.jig(c, 0, 0, "north", "lm:building", final=MC + "stone_bricks")
    p.ent("villager_v2", c, 1, z1 + 5)
    return p


def bell_tower():
    p = Piece("monastery/bell_tower", 9, 36, 9)
    c = 4
    p.mix(0, 0, 0, 8, 0, 8, MON_STONE)
    p.walls_mix(1, 1, 1, 7, 26, 7, MON_STONE)
    p.box(2, 1, 2, 6, 26, 6, AIR)
    for y in range(1, 22):
        x, z, f = [(2, 2, "east"), (3, 2, "east"), (4, 2, "east"), (5, 2, "east"), (6, 2, "south"), (6, 3, "south"),
                   (6, 4, "south"), (6, 5, "south"), (6, 6, "west"), (5, 6, "west"), (4, 6, "west"), (3, 6, "west"),
                   (2, 6, "north"), (2, 5, "north"), (2, 4, "north"), (2, 3, "north")][(y - 1) % 16]
        p.stairs(x, y, z, MC + "stone_brick_stairs", f)
    for y in (22, 23, 24):
        for (x, z) in ((c, 1), (c, 7), (1, c), (7, c)):
            p.set(x, y, z, AIR)
    p.box(2, 21, 2, 6, 21, 6, MC + "spruce_planks")
    p.box(3, 21, 3, 5, 21, 5, AIR)
    p.box(2, 25, c, 6, 25, c, MC + "dark_oak_log", {"pillar_axis": "x"})
    p.bell(c, 24, c, "hanging", "north")
    for dy in range(8):
        r = 4 - dy * 0.5
        for x in range(9):
            for z in range(9):
                if max(abs(x - c), abs(z - c)) <= r:
                    p.set(x, 27 + dy, z, SM["roof_block"])
    p.set(c, 35, c, MC + "lightning_rod", {"facing_direction": 1, "powered_bit": False})
    p.box(c, 1, 1, c, 2, 1, AIR)
    p.door(c, 1, 1, SM["door"], "north")
    p.jig(c, 0, 0, "north", "lm:building", final=MC + "stone_bricks")
    return p


def terrace_garden():
    """Three stepped terraces of crops, berries and beehives held by stone walls."""
    W, D = 17, 16
    p = Piece("monastery/terrace_garden", W, 10, D)
    c = W // 2
    for t, (z1, z2) in enumerate(((1, 5), (6, 10), (11, 15))):
        y = t
        p.mix(0, 0, z1, W - 1, y, z2, MON_STONE)
        for x in range(1, W - 1):
            for z in range(z1, z2):
                p.set(x, y, z, MC + "farmland", {"moisturized_amount": 7}) if x != c else p.set(x, y, z, MC + "gravel")
                if x != c:
                    crop = [MC + "wheat", MC + "carrots", MC + "beetroot"][(x + t) % 3]
                    p.crop(x, y + 1, z, crop, 5 + (x % 3))
        for x in range(1, W - 1, 5):
            if x != c:
                p.water(x, y, z2 - 2)
                p.set(x, y + 1, z2 - 2, AIR)
        for x in range(0, W):
            p.set(x, y + 1, z2, MC + "stone_brick_wall") if x != c else p.stairs(x, y + 1, z2, MC + "stone_brick_stairs", "south")
        p.set(0, y + 1, z1 + 1, MC + "beehive", {"direction": 1, "honey_level": 4})
        p.set(W - 1, y + 1, z1 + 1, MC + "beehive", {"direction": 3, "honey_level": 2})
    p.set(c, 0, 0, MC + "gravel")
    p.jig(c, 0, 0, "north", "lm:building", final=MC + "gravel")
    p.ent("villager_v2", c, 1, 3)
    return p


def cemetery():
    """Walled graveyard with headstones, candles and a little ossuary chapel."""
    W, D = 17, 15
    p = Piece("monastery/cemetery", W, 12, D)
    c = W // 2
    p.box(0, 0, 0, W - 1, 0, D - 1, MC + "grass_block")
    for x in range(W):
        p.set(x, 1, 0, MC + "cobblestone_wall") if abs(x - c) > 1 else None
        p.set(x, 1, D - 1, MC + "cobblestone_wall")
    for z in range(D):
        p.set(0, 1, z, MC + "cobblestone_wall")
        p.set(W - 1, 1, z, MC + "cobblestone_wall")
    p.box(c, 0, 0, c, 0, D - 6, MC + "gravel")
    for x in range(2, W - 2, 3):
        for z in range(2, D - 6, 3):
            if abs(x - c) > 1:
                p.set(x, 1, z, MC + "mossy_stone_bricks" if (x + z) % 2 else MC + "stone_bricks")
                p.set(x, 2, z, MC + "stone_brick_slab", {"minecraft:vertical_half": "bottom"})
                p.set(x, 0, z + 1, MC + "coarse_dirt")
                if (x * z) % 4 == 0:
                    p.set(x + 1, 1, z, MC + "candle", {"candles": 1, "lit": False})
    # ossuary chapel
    x1, x2, z1, z2 = c - 3, c + 3, D - 6, D - 2
    p.box(x1, 0, z1, x2, 0, z2, MC + "stone_bricks")
    p.walls_mix(x1, 1, z1, x2, 4, z2, MON_STONE)
    p.box(x1 + 1, 1, z1 + 1, x2 - 1, 4, z2 - 1, AIR)
    roof(p, SM, x1, x2, z1, z2, 5, ridge="z", overhang=(1, 0, 1, 1))
    p.box(c, 1, z1, c, 2, z1, AIR)
    p.chest(c, 1, z2 - 1, "north", "monastery_loot")
    p.lantern(c - 1, 1, z2 - 1)
    p.set(c + 1, 1, z2 - 1, MC + "candle", {"candles": 3, "lit": False})
    for (x, z) in ((2, D - 3), (W - 3, D - 3)):
        tree(p, SM, x, 0, z, h=4, r=1)
    p.jig(c, 0, 0, "north", "lm:building", final=MC + "gravel")
    return p


# ---------------------------------------------------------------------------
# Swamp stilt hamlet (deck level y = 6; stilts reach down into the water)
# ---------------------------------------------------------------------------
DK = 6
SW = dict(STYLES["timber"], name="hamlet", infill=[(MC + "mangrove_planks", 4), (MC + "mud_bricks", 1)],
          frame=MC + "mangrove_log", beam=MC + "stripped_mangrove_log",
          floor=MC + "mangrove_planks", roof=MC + "spruce_stairs", roof_block=MC + "spruce_planks",
          roof_slab=MC + "spruce_slab", roof_kind="steep", fence=MC + "mangrove_fence",
          trim=MC + "mangrove_stairs", trim_block=MC + "mangrove_planks", trim_slab=MC + "mangrove_slab",
          door=MC + "mangrove_door", wool="green", bed="green")


def _deck(p: Piece, x1, z1, x2, z2, posts=3):
    p.box(x1, DK, z1, x2, DK, z2, MC + "mangrove_planks")
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge_x = x in (x1, x2) or (x - x1) % posts == 0
            edge_z = z in (z1, z2) or (z - z1) % posts == 0
            if edge_x and edge_z:
                p.logs(x, 0, z, x, DK - 1, z, MC + "mangrove_log")


def _rail(p: Piece, cells):
    for (x, z) in cells:
        p.set(x, DK + 1, z, MC + "mangrove_fence")


def longhouse():
    W, D = 15, 21
    p = Piece("hamlet/longhouse", W, DK + 14, D, air=False)
    _deck(p, 0, 0, W - 1, D - 1)
    x1, x2, z1, z2 = 2, W - 3, 3, D - 4
    for y in range(DK + 1, DK + 14):
        p.box(x1, y, z1, x2, y, z2, AIR)
    frame_ring(p, SW, x1, x2, z1, z2, DK + 1, DK + 3, stone=False)
    beam_ring(p, SW, x1, x2, z1, z2, DK + 4)
    roof(p, SW, x1, x2, z1, z2, DK + 4, ridge="z")
    c = W // 2
    p.box(c, DK + 1, z1, c, DK + 2, z1, AIR)
    p.door(c, DK + 1, z1, SW["door"], "north")
    p.box(c, DK + 1, z2, c, DK + 2, z2, AIR)
    p.door(c, DK + 1, z2, SW["door"], "south")
    # central hearth with a chimney through the ridge
    p.box(c, DK + 1, (z1 + z2) // 2, c, DK + 12, (z1 + z2) // 2, MC + "mud_bricks")
    p.campfire(c, DK + 13, (z1 + z2) // 2)
    furnish(p, dict(SW, _loot="hamlet_loot"), x1 + 1, x2 - 1, z1 + 1, z2 - 1, DK,
            ["bed", "bed", "chest", "barrel", "cauldron", "table", "brewing_stand", "bed"],
            reserved={(c, z1 + 1), (c, z2 - 1), (c, (z1 + z2) // 2)}, villagers=2, ceiling=None)
    _rail(p, [(x, 0) for x in range(W) if abs(x - c) > 1] + [(x, D - 1) for x in range(W) if abs(x - c) > 1] +
          [(0, z) for z in range(D) if abs(z - D // 2) > 1] + [(W - 1, z) for z in range(D) if abs(z - D // 2) > 1])
    for (x, z) in ((1, 1), (W - 2, 1), (1, D - 2), (W - 2, D - 2)):
        p.set(x, DK + 1, z, MC + "mangrove_fence")
        p.lantern(x, DK + 2, z)
    p.marker(c, DK + 1, 1, "stilt_hamlet")
    p.ent("frog", 2, DK + 1, 1)
    p.ent("frog", W - 3, DK + 1, D - 2)
    for (x, z, f) in ((c, 0, "north"), (c, D - 1, "south"), (0, D // 2, "west"), (W - 1, D // 2, "east")):
        p.jig(x, DK, z, f, "lm:out", target="lm:walk", pool=f"{NS}:hamlet/walks", final=MC + "mangrove_planks")
    return p


def walk(kind):
    L = {"long": 13, "short": 7, "cross": 5, "turn_w": 5, "turn_e": 5}[kind]
    p = Piece(f"hamlet/walk_{kind}", 3, DK + 6, L, air=False)
    _deck(p, 0, 0, 2, L - 1, posts=4)
    for y in range(DK + 1, DK + 5):
        p.box(0, y, 0, 2, y, L - 1, AIR)
    p.jig(1, DK, 0, "north", "lm:walk", final=MC + "mangrove_planks")
    slots = {"long": [4, 9], "short": [3], "cross": [], "turn_w": [], "turn_e": []}[kind]
    rails = []
    for z in range(1, L - 1):
        for x in (0, 2):
            if z in slots or (kind in ("cross", "turn_w") and x == 0 and z == 2) or \
                    (kind in ("cross", "turn_e") and x == 2 and z == 2):
                continue
            rails.append((x, z))
    _rail(p, rails)
    for z in slots:
        p.jig(0, DK, z, "west", "lm:slot", target="lm:hut", pool=f"{NS}:hamlet/huts", final=MC + "mangrove_planks")
        p.jig(2, DK, z, "east", "lm:slot", target="lm:hut", pool=f"{NS}:hamlet/huts", final=MC + "mangrove_planks")
    if kind in ("cross", "turn_w"):
        p.jig(0, DK, 2, "west", "lm:out", target="lm:walk", pool=f"{NS}:hamlet/walks", final=MC + "mangrove_planks")
    if kind in ("cross", "turn_e"):
        p.jig(2, DK, 2, "east", "lm:out", target="lm:walk", pool=f"{NS}:hamlet/walks", final=MC + "mangrove_planks")
    if kind in ("long", "short", "cross"):
        p.jig(1, DK, L - 1, "south", "lm:out", target="lm:walk", pool=f"{NS}:hamlet/walks",
              final=MC + "mangrove_planks")
    if kind == "long":
        p.set(0, DK + 1, 6, MC + "mangrove_fence")
        p.set(0, DK + 2, 6, MC + "mangrove_fence")
        p.lantern(0, DK + 3, 6)
    return p


def walk_end(kind):
    p = Piece(f"hamlet/end_{kind}", 5, DK + 6, 5, air=False)
    _deck(p, 0, 0, 4, 4, posts=4)
    for y in range(DK + 1, DK + 5):
        p.box(0, y, 0, 4, y, 4, AIR)
    _rail(p, [(0, z) for z in range(1, 5)] + [(4, z) for z in range(1, 5)] + [(x, 4) for x in range(5)])
    if kind == "fishing":
        p.barrel(1, DK + 1, 3, "hamlet_loot")
        p.barrel(3, DK + 1, 3, None)
        p.set(2, DK + 1, 3, MC + "mangrove_fence")
        p.lantern(2, DK + 2, 3)
    else:
        p.set(2, DK + 1, 3, MC + "composter", {"composter_fill_level": 5})
        p.set(1, DK + 1, 3, MC + "hay_block", {"pillar_axis": "y", "deprecated": 0})
    p.jig(2, DK, 0, "north", "lm:walk", final=MC + "mangrove_planks")
    return p


def hut(kind):
    W, D = 9, 9
    p = Piece(f"hamlet/hut_{kind}", W, DK + 12, D, air=False)
    _deck(p, 0, 0, W - 1, D - 1)
    x1, x2, z1, z2 = 1, W - 2, 2, D - 1
    for y in range(DK + 1, DK + 12):
        p.box(0, y, 0, W - 1, y, D - 1, AIR)
    frame_ring(p, SW, x1, x2, z1, z2, DK + 1, DK + 3, stone=False)
    beam_ring(p, SW, x1, x2, z1, z2, DK + 4)
    kind_roof = dict(SW, roof=MC + "dark_oak_stairs", roof_block=MC + "dark_oak_planks") if kind == "herbalist" else SW
    roof(p, kind_roof, x1, x2, z1, z2, DK + 4, ridge="x" if kind in ("fisher", "smokehouse") else "z",
         overhang=(1, 0, 1, 1))
    c = W // 2
    p.box(c, DK + 1, z1, c, DK + 2, z1, AIR)
    p.door(c, DK + 1, z1, SW["door"], "north")
    _rail(p, [(x, 0) for x in range(W) if x != c] + [(0, 1), (W - 1, 1)])
    items = {
        "fisher": ["barrel", "barrel", "bed", "chest", "table"],
        "herbalist": ["brewing_stand", "cauldron", "bed", "barrel", "chest"],
        "smokehouse": ["smoker", "hay", "barrel", "bed", "chest"],
        "dwelling": ["bed", "bed", "crafting", "chest", "furnace"],
    }[kind]
    furnish(p, dict(SW, _loot="hamlet_loot"), x1 + 1, x2 - 1, z1 + 1, z2 - 1, DK, items, reserved={(c, z1 + 1)},
            villagers=1, ceiling=DK + 4)
    if kind == "smokehouse":
        p.box(x2, DK + 1, z2, x2, DK + 9, z2, MC + "mud_bricks")
        p.campfire(x2, DK + 10, z2)
    if kind == "herbalist":
        p.ent("cat", c + 1, DK + 1, 1)
    p.jig(c, DK, 0, "north", "lm:hut", final=MC + "mangrove_planks")
    return p


# ---------------------------------------------------------------------------
# Badlands mining hold: walled pithead above a shaft into ore galleries
# ---------------------------------------------------------------------------
BAD = [(MC + "red_sandstone", 4), (MC + "cut_red_sandstone", 2), (MC + "orange_terracotta", 1),
       (MC + "hardened_clay", 1)]
ORES = [MC + "iron_ore", MC + "gold_ore", MC + "redstone_ore", MC + "coal_ore", f"{NS}:ruby_ore", f"{NS}:sapphire_ore",
        MC + "copper_ore"]


def mining_hold():
    N = 31
    c = N // 2
    p = Piece("mine/hold", N, 34, N)
    p.mix(0, 0, 0, N - 1, 0, N - 1, [(MC + "coarse_dirt", 2), (MC + "gravel", 1), (MC + "red_sandstone", 1)])
    # perimeter wall with corner bastions
    for i in range(N):
        for (x, z) in ((i, 0), (i, N - 1), (0, i), (N - 1, i)):
            p.mix(x, 1, z, x, 5, z, BAD)
            if i % 2 == 0:
                p.set(x, 6, z, MC + "cut_red_sandstone")
    for (bx, bz) in ((2, 2), (N - 3, 2), (2, N - 3), (N - 3, N - 3)):
        for y in range(0, 10):
            for x in range(bx - 2, bx + 3):
                for z in range(bz - 2, bz + 3):
                    if max(abs(x - bx), abs(z - bz)) == 2:
                        p.set(x, y, z, pick(p, BAD))
                    elif y in (0, 8):
                        p.set(x, y, z, MC + "spruce_planks")
                    else:
                        p.set(x, y, z, AIR)
            if y == 9:
                for x in range(bx - 2, bx + 3, 2):
                    for z in range(bz - 2, bz + 3, 2):
                        p.set(x, 10, z, MC + "cut_red_sandstone")
        p.box(bx - 1, 1, bz, bx + 1, 7, bz, AIR)
    # gate
    p.box(c - 2, 1, 0, c + 2, 4, 0, AIR)
    p.box(c - 2, 5, 0, c + 2, 5, 0, MC + "dark_oak_log", {"pillar_axis": "x"})
    # headframe over the shaft
    sx, sz = c, c + 2
    p.box(sx - 2, 0, sz - 2, sx + 2, 0, sz + 2, MC + "stone_bricks")
    p.box(sx - 1, 0, sz - 1, sx + 1, 0, sz + 1, AIR)
    for (x, z) in ((sx - 2, sz - 2), (sx + 2, sz - 2), (sx - 2, sz + 2), (sx + 2, sz + 2)):
        p.box(x, 1, z, x, 18, z, MC + "dark_oak_log", {"pillar_axis": "y"})
    for y in (6, 12, 18):
        for i in range(-2, 3):
            p.log(sx + i, y, sz - 2, MC + "dark_oak_log", "x")
            p.log(sx + i, y, sz + 2, MC + "dark_oak_log", "x")
            p.log(sx - 2, y, sz + i, MC + "dark_oak_log", "z")
            p.log(sx + 2, y, sz + i, MC + "dark_oak_log", "z")
    for x in range(sx - 2, sx + 3):
        for z in (sz - 2, sz + 2):
            p.set(x, 1, z, MC + "dark_oak_fence") if p.name_at(x, 1, z) == AIR else None
    for z in range(sz - 2, sz + 3):
        for x in (sx - 2, sx + 2):
            p.set(x, 1, z, MC + "dark_oak_fence") if p.name_at(x, 1, z) == AIR else None
    # winding wheel on top
    for a in range(0, 360, 20):
        r = 3
        x = sx + round(r * math.cos(math.radians(a)))
        y = 22 + round(r * math.sin(math.radians(a)))
        p.log(x, y, sz, MC + "spruce_log", "x")
    p.box(sx - 3, 19, sz, sx + 3, 19, sz, MC + "dark_oak_log", {"pillar_axis": "x"})
    p.box(sx, 20, sz, sx, 24, sz, MC + "spruce_fence")
    for y in range(1, 18):
        p.set(sx, y, sz, MC + "iron_chain", {"pillar_axis": "y"})
    p.set(sx, 18, sz, MC + "dark_oak_planks")
    # smelter row and assay office along the west wall
    from .town_buildings import chimney
    for z in range(5, 12, 3):
        p.facing_block(3, 1, z, MC + "blast_furnace", "east")
        p.set(3, 2, z, MC + "brick_block")
    chimney(p, STYLES["heartland"], 2, 8, 12, 1)
    p.set(4, 1, 8, MC + "cauldron", {"cauldron_liquid": "lava", "fill_level": 6})
    p.set(5, 1, 6, MC + "anvil", {"minecraft:cardinal_direction": "north"})
    p.chest(5, 1, 11, "east", "mining_loot")
    # ore carts on rails and ore piles
    for z in range(4, N - 4):
        p.set(c, 1, z, MC + "rail", {"rail_direction": 0}) if abs(z - sz) > 3 else None
    for (x, z) in ((c + 6, 6), (c + 7, 6), (c + 6, 7), (c + 8, 20), (c + 9, 21), (c + 8, 21)):
        p.set(x, 1, z, pick(p, [(MC + "raw_iron_block", 2), (MC + "coal_block", 2), (MC + "raw_gold_block", 1),
                                (MC + "raw_copper_block", 2)]))
    p.ent("minecart", c, 1, 6)
    # bunkhouse along the east wall
    S = STYLES["heartland"]
    x1, x2, z1, z2 = N - 9, N - 3, 12, 22
    p.box(x1, 0, z1, x2, 0, z2, MC + "red_sandstone")
    p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, MC + "spruce_planks")
    p.walls_mix(x1, 1, z1, x2, 3, z2, BAD)
    beam_ring(p, S, x1, x2, z1, z2, 4)
    roof(p, dict(S, roof=MC + "spruce_stairs", roof_block=MC + "spruce_planks"), x1, x2, z1, z2, 4, ridge="z")
    p.box(x1, 1, (z1 + z2) // 2, x1, 2, (z1 + z2) // 2, AIR)
    p.door(x1, 1, (z1 + z2) // 2, MC + "spruce_door", "west")
    for z in range(z1 + 1, z2, 2):
        if z != (z1 + z2) // 2:
            p.bed(x2 - 2, 1, z, "east", "orange")
    p.box(x1 + 1, 4, z1 + 1, x2 - 1, 4, z2 - 1, MC + "spruce_planks")
    p.chandelier((x1 + x2) // 2, 4, (z1 + z2) // 2, drop=1)
    p.marker(c, 1, 4, "mining_hold")
    for (x, z) in ((c - 3, 8), (c + 4, 12), (x1 + 2, (z1 + z2) // 2 + 2)):
        p.ent("villager_v2", x, 1, z)
    # the shaft connector points straight down
    p.jig(sx, 0, sz, "down", "lm:out", target="lm:shaft", pool=f"{NS}:mine/shaft", final=AIR)
    return p


def _shell(p: Piece, x1, y1, z1, x2, y2, z2, ore_chance=0.08):
    """Stone tube around an air passage; some wall cells are ore."""
    for x in range(x1 - 1, x2 + 2):
        for y in range(y1 - 1, y2 + 2):
            for z in range(z1 - 1, z2 + 2):
                inside = x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2
                if not (0 <= x < p.sx and 0 <= y < p.sy and 0 <= z < p.sz):
                    continue
                if inside:
                    p.set(x, y, z, AIR)
                elif p.name_at(x, y, z) is None:
                    if p.rng.random() < ore_chance:
                        p.set(x, y, z, p.rng.choice(ORES))
                    else:
                        p.set(x, y, z, pick(p, [(MC + "stone", 6), (MC + "andesite", 2), (MC + "tuff", 1)]))


def shaft():
    H = 30
    p = Piece("mine/shaft", 7, H + 1, 7, air=False)
    _shell(p, 1, 1, 1, 5, H - 1, 5, ore_chance=0.05)
    p.box(1, 0, 1, 5, 0, 5, MC + "spruce_planks")
    ring = [(1, 1, "east"), (2, 1, "east"), (3, 1, "east"), (4, 1, "east"), (5, 1, "south"), (5, 2, "south"),
            (5, 3, "south"), (5, 4, "south"), (5, 5, "west"), (4, 5, "west"), (3, 5, "west"), (2, 5, "west"),
            (1, 5, "north"), (1, 4, "north"), (1, 3, "north"), (1, 2, "north")]
    for i in range(H - 6):
        x, z, f = ring[i % 16]
        y = H - 1 - i
        # descending: stair faces the way you walk up
        up = {"east": "west", "west": "east", "north": "south", "south": "north"}[f]
        p.stairs(x, y, z, MC + "spruce_stairs", up)
    for y in range(1, H):
        p.set(3, y, 3, MC + "iron_chain", {"pillar_axis": "y"})
    p.set(3, 1, 3, MC + "barrel", {"facing_direction": 1, "open_bit": False})
    p.jig(3, H, 3, "up", "lm:shaft", final=AIR)
    p.set(3, H - 1, 3, AIR)
    for (x, z, f) in ((3, 0, "north"), (3, 6, "south"), (0, 3, "west"), (6, 3, "east")):
        p.box(x, 1, z, x, 3, z, AIR)
        p.jig(x, 0, z, f, "lm:out", target="lm:tunnel", pool=f"{NS}:mine/galleries", final=MC + "spruce_planks")
    return p


def gallery(kind):
    if kind == "straight":
        L = 14
        p = Piece("mine/gallery_straight", 5, 6, L, air=False)
        _shell(p, 1, 1, 0, 3, 3, L - 1)
        p.box(1, 0, 0, 3, 0, L - 1, MC + "gravel")
        for z in range(L):
            p.set(2, 1, z, MC + "rail", {"rail_direction": 0})
        for z in range(2, L, 4):
            for x in (1, 3):
                p.box(x, 1, z, x, 3, z, MC + "spruce_log", {"pillar_axis": "y"})
            p.box(1, 4, z, 3, 4, z, MC + "spruce_planks")
            p.set(2, 3, z, MC + "spruce_fence")
            p.lantern(2, 2, z, hanging=True)
        p.chest(1, 1, 7, "east", "mining_loot")
        p.jig(2, 0, 0, "north", "lm:tunnel", final=MC + "gravel")
        p.jig(2, 0, L - 1, "south", "lm:out", target="lm:tunnel", pool=f"{NS}:mine/galleries", final=MC + "gravel")
        for z in range(3, L, 4):
            p.lantern(1, 3, z, hanging=True) if p.name_at(1, 4, z) not in (AIR, None) else None
        return p
    if kind == "cross":
        p = Piece("mine/gallery_cross", 7, 7, 7, air=False)
        _shell(p, 1, 1, 1, 5, 4, 5)
        p.box(1, 0, 1, 5, 0, 5, MC + "gravel")
        for (x, z, f) in ((3, 6, "south"), (0, 3, "west"), (6, 3, "east")):
            p.box(x, 1, z, x, 3, z, AIR)
            p.jig(x, 0, z, f, "lm:out", target="lm:tunnel", pool=f"{NS}:mine/galleries", final=MC + "gravel")
        p.box(3, 1, 0, 3, 3, 0, AIR)
        p.jig(3, 0, 0, "north", "lm:tunnel", final=MC + "gravel")
        p.box(3, 1, 3, 3, 4, 3, MC + "spruce_log", {"pillar_axis": "y"})
        p.lantern(2, 1, 2)
        return p
    if kind == "chamber":
        N = 15
        p = Piece("mine/gallery_chamber", N, 10, N, air=False)
        _shell(p, 1, 1, 1, N - 2, 7, N - 2, ore_chance=0.18)
        p.mix(1, 0, 1, N - 2, 0, N - 2, [(MC + "gravel", 2), (MC + "stone", 3), (MC + "tuff", 1)])
        c = N // 2
        # ore pillars and a dripstone-like cluster of ore
        for (x, z) in ((4, 4), (N - 5, 4), (4, N - 5), (N - 5, N - 5)):
            for y in range(1, 8):
                p.set(x, y, z, p.rng.choice(ORES) if p.rng.random() < 0.4 else MC + "stone")
        for (x, z) in ((c, c),):
            p.box(x - 1, 1, z - 1, x + 1, 1, z + 1, MC + "spruce_planks")
            p.chest(x, 2, z, "south", "mining_loot")
            p.lantern(x - 1, 2, z - 1)
        p.spawner(2, 1, N - 3, "minecraft:cave_spider")
        for (x, z, f) in ((c, N - 1, "south"), (0, c, "west"), (N - 1, c, "east")):
            p.box(x, 1, z, x, 3, z, AIR)
            p.jig(x, 0, z, f, "lm:out", target="lm:tunnel", pool=f"{NS}:mine/galleries", final=MC + "gravel")
        p.box(c, 1, 0, c, 3, 0, AIR)
        p.jig(c, 0, 0, "north", "lm:tunnel", final=MC + "gravel")
        return p
    # dead end (fallback)
    p = Piece("mine/gallery_end", 5, 6, 5, air=False)
    _shell(p, 1, 1, 0, 3, 3, 3)
    p.box(1, 0, 0, 3, 0, 3, MC + "gravel")
    p.set(2, 1, 3, MC + "barrel", {"facing_direction": 1, "open_bit": False})
    p.set(1, 1, 3, pick(p, [(o, 1) for o in ORES]))
    p.lantern(3, 1, 3)
    p.jig(2, 0, 0, "north", "lm:tunnel", final=MC + "gravel")
    return p


def register(reg: Registry):
    # monastery
    cl = reg.add(cloister())
    church = reg.add(civic.church(SM))
    dorm = reg.add(dormitory())
    scrip = reg.add(scriptorium())
    bell = reg.add(bell_tower())
    terr = reg.add(terrace_garden())
    cem = reg.add(cemetery())
    reg.pool(f"{NS}:monastery/cloister", [(cl, 1)])
    reg.pool(f"{NS}:monastery/church", [(church, 1)])
    reg.pool(f"{NS}:monastery/east", [(dorm, 1)])
    reg.pool(f"{NS}:monastery/south", [(bell, 1), (terr, 1)])
    reg.pool(f"{NS}:monastery/west", [(scrip, 1)])
    reg.pool(f"{NS}:monastery/outer", [(terr, 2), (cem, 2), (bell, 1)])
    reg.structure(f"{NS}:mountain_monastery", f"{NS}:monastery/cloister",
                  [any_of(tag("grove"), tag("snowy_slopes"), tag("cherry_grove"), tag("jagged_peaks"))], 3,
                  max_distance=90)
    reg.structure_set(f"{NS}:mountain_monasteries", [(f"{NS}:mountain_monastery", 1)], salt=529, spacing=36,
                      separation=14)
    # stilt hamlet
    lh = reg.add(longhouse())
    walks = {k: reg.add(walk(k)) for k in ("long", "short", "cross", "turn_w", "turn_e")}
    ends = [reg.add(walk_end(k)) for k in ("fishing", "garden")]
    huts = [reg.add(hut(k)) for k in ("fisher", "herbalist", "smokehouse", "dwelling")]
    reg.pool(f"{NS}:hamlet/longhouse", [(lh, 1)])
    reg.pool(f"{NS}:hamlet/walks", [(walks["long"], 4), (walks["short"], 3), (walks["cross"], 2),
                                    (walks["turn_w"], 1), (walks["turn_e"], 1)], fallback=f"{NS}:hamlet/ends")
    reg.pool(f"{NS}:hamlet/ends", [(e, 1) for e in ends])
    reg.pool(f"{NS}:hamlet/huts", [(huts[0], 2), (huts[1], 1), (huts[2], 1), (huts[3], 3), (None, 1)])
    reg.structure(f"{NS}:stilt_hamlet", f"{NS}:hamlet/longhouse", [any_of(tag("swamp"), tag("mangrove_swamp"))], 6,
                  max_distance=72, terrain="none", start_height=-3)
    reg.structure_set(f"{NS}:stilt_hamlets", [(f"{NS}:stilt_hamlet", 1)], salt=1347, spacing=26, separation=10)
    # mining hold
    hold = reg.add(mining_hold())
    sh = reg.add(shaft())
    gal = {k: reg.add(gallery(k)) for k in ("straight", "cross", "chamber", "end")}
    reg.pool(f"{NS}:mine/hold", [(hold, 1)])
    reg.pool(f"{NS}:mine/shaft", [(sh, 1)])
    reg.pool(f"{NS}:mine/galleries", [(gal["straight"], 5), (gal["cross"], 2), (gal["chamber"], 1)],
             fallback=f"{NS}:mine/gallery_ends")
    reg.pool(f"{NS}:mine/gallery_ends", [(gal["end"], 1)])
    reg.structure(f"{NS}:mining_hold", f"{NS}:mine/hold", [tag("mesa")], 7, max_distance=80)
    reg.structure_set(f"{NS}:mining_holds", [(f"{NS}:mining_hold", 1)], salt=1849, spacing=28, separation=10)
