"""Royal Citadels (the grand castle grown with baileys, a barbican and a castle town)
and Brigand Watchforts (which also replace vanilla pillager outposts)."""
from __future__ import annotations

import math

from .core import MC, NS, Piece, Registry, any_of, tag
from .parts import AIR, bench, flower_bed, furnish, lamp_post, pick, tree, woodpile
from .styles import STYLES

STONE = [(MC + "stone_bricks", 6), (MC + "mossy_stone_bricks", 2), (MC + "cracked_stone_bricks", 1),
         (MC + "cobblestone", 1)]
H = STYLES["heartland"]


def _roundtower(p: Piece, cx, cz, r, y0, h, roof=MC + "deepslate_tiles", wall=None, spire_h=7, hollow=True,
                stairs=True, cap=MC + "lightning_rod"):
    wall = wall or STONE
    for y in range(y0, y0 + h + 1):
        for x in range(cx - r - 1, cx + r + 2):
            for z in range(cz - r - 1, cz + r + 2):
                d = math.hypot(x - cx, z - cz)
                if d <= r + 0.3:
                    if not hollow or d >= r - 0.7 or y == y0:
                        p.set(x, y, z, pick(p, wall))
                    else:
                        p.set(x, y, z, AIR)
    if stairs and hollow and r >= 2:
        ring = [(cx, cz - 1, "east"), (cx + 1, cz - 1, "south"), (cx + 1, cz, "south"), (cx + 1, cz + 1, "west"),
                (cx, cz + 1, "west"), (cx - 1, cz + 1, "north"), (cx - 1, cz, "north"), (cx - 1, cz - 1, "east")]
        p.box(cx, y0 + 1, cz, cx, y0 + h - 1, cz, MC + "stone_bricks")
        for i in range(h - 1):
            x, z, f = ring[i % 8]
            p.stairs(x, y0 + 1 + i, z, MC + "stone_brick_stairs", f)
            for k in (1, 2):
                if y0 + 1 + i + k < y0 + h:
                    p.set(x, y0 + 1 + i + k, z, AIR)
    # crenellated crown
    for x in range(cx - r - 1, cx + r + 2):
        for z in range(cz - r - 1, cz + r + 2):
            d = math.hypot(x - cx, z - cz)
            if r - 0.4 <= d <= r + 1.2:
                p.set(x, y0 + h + 1, z, MC + "stone_bricks")
                if (x + z) % 2 == 0:
                    p.set(x, y0 + h + 2, z, MC + "stone_bricks")
            elif d < r - 0.4 and hollow:
                p.set(x, y0 + h, z, MC + "spruce_planks")
    if spire_h:
        for dy in range(spire_h):
            rr = (r + 0.5) * (1 - dy / spire_h)
            for x in range(cx - r, cx + r + 1):
                for z in range(cz - r, cz + r + 1):
                    if math.hypot(x - cx, z - cz) <= rr + 0.15:
                        p.set(x, y0 + h + 2 + dy, z, roof)
        if cap:
            p.set(cx, y0 + h + 2 + spire_h, cz, cap, {"facing_direction": 1, "powered_bit": False}
                  if "lightning_rod" in cap else None)
    # arrow slits
    for y in range(y0 + 3, y0 + h - 1, 4):
        for (x, z) in ((cx + r, cz), (cx - r, cz), (cx, cz + r), (cx, cz - r)):
            if hollow:
                p.set(x, y, z, AIR)


def _curtain(p: Piece, x1, z1, x2, z2, h=7, walk=True):
    """Straight two-thick curtain wall between (x1,z1)-(x2,z2) inclusive box, with crenellations."""
    p.mix(x1, 0, z1, x2, h, z2, STONE)
    along_x = (x2 - x1) >= (z2 - z1)
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge = (z in (z1, z2)) if along_x else (x in (x1, x2))
            if edge and ((x if along_x else z) % 2 == 0):
                p.set(x, h + 1, z, MC + "stone_bricks")
            if walk and not edge:
                p.set(x, h, z, MC + "spruce_planks")


# ---------------------------------------------------------------------------
# Royal Citadel
# ---------------------------------------------------------------------------
def citadel_core():
    from gen_structures import build_castle
    sb = build_castle()
    p = Piece("citadel/castle", sb.sx, sb.sy, sb.sz, air=False)
    for i, idx in enumerate(sb.grid):
        if idx >= 0:
            name, st = sb.palette[idx]
            p.grid[i] = p._pal(name, st)
    p.block_entities = dict(sb.block_entities)
    c = sb.sx // 2
    p.jig(c, 0, sb.sz - 1, "south", "lm:out", target="lm:barbican", pool=f"{NS}:citadel/barbican",
          final=MC + "stone_bricks")
    p.jig(c, 0, 0, "north", "lm:out", target="lm:bailey", pool=f"{NS}:citadel/baileys", final=MC + "stone_bricks")
    p.jig(0, 0, c, "west", "lm:out", target="lm:bailey", pool=f"{NS}:citadel/baileys", final=MC + "stone_bricks")
    p.jig(sb.sx - 1, 0, c, "east", "lm:out", target="lm:bailey", pool=f"{NS}:citadel/baileys",
          final=MC + "stone_bricks")
    p.marker(c, 1, 24, "royal_citadel")
    for (x, z) in ((14, 24), (26, 24), (20, 32)):
        p.ent("villager_v2", x, 1, z)
    p.ent("iron_golem", 20, 1, 34)
    return p


def barbican():
    """Twin-towered barbican with a moat, drawbridge and the road into the castle town."""
    W, D = 23, 26
    p = Piece("citadel/barbican", W, 24, D)
    c = W // 2
    p.box(0, 0, 0, W - 1, 0, D - 1, MC + "grass_block")
    # road
    p.mix(c - 2, 0, 0, c + 2, 0, D - 1, [(MC + "stone_bricks", 3), (MC + "cobblestone", 2), (MC + "gravel", 1)])
    # moat across the front
    for z in range(16, 20):
        for x in range(W):
            if abs(x - c) > 2:
                p.set(x, 0, z, MC + "water", {"liquid_depth": 0})
                p.set(x, -1 + 1, z, MC + "water", {"liquid_depth": 0})
        for x in range(c - 2, c + 3):
            p.set(x, 0, z, MC + "spruce_planks")
        for x in (c - 3, c + 3):
            p.set(x, 1, z, MC + "spruce_fence")
    # twin round towers flanking the gate
    for tx in (c - 6, c + 6):
        _roundtower(p, tx, 10, 3, 0, 13, spire_h=6)
    # gatehouse block between the towers
    p.mix(c - 4, 0, 7, c + 4, 12, 13, STONE)
    p.box(c - 2, 1, 7, c + 2, 6, 13, AIR)
    for x in range(c - 2, c + 3):
        p.set(x, 0, 7 + 0, MC + "stone_bricks")
        for z in range(7, 14):
            p.set(x, 0, z, MC + "stone_bricks")
    p.stairs(c - 2, 6, 7, MC + "stone_brick_stairs", "west", top=True)
    p.stairs(c + 2, 6, 7, MC + "stone_brick_stairs", "east", top=True)
    p.stairs(c - 2, 6, 13, MC + "stone_brick_stairs", "west", top=True)
    p.stairs(c + 2, 6, 13, MC + "stone_brick_stairs", "east", top=True)
    p.box(c - 2, 5, 12, c + 2, 6, 12, MC + "iron_bars")
    p.box(c - 1, 4, 12, c + 1, 4, 12, MC + "iron_bars")
    for x in range(c - 4, c + 5):
        if x % 2 == 0:
            p.set(x, 13, 7, MC + "stone_bricks")
            p.set(x, 13, 13, MC + "stone_bricks")
    p.box(c - 3, 12, 8, c + 3, 12, 12, MC + "spruce_planks")
    for x in (c - 1, c + 1):
        p.banner(x, 10, 13 + 1, "south", "red", [("cr", "yellow"), ("bo", "black")])
    # short curtain walls from the towers back toward the castle
    _curtain(p, 0, 3, 3, 13, h=7)
    _curtain(p, W - 4, 3, W - 1, 13, h=7)
    for z in (2, 22):
        lamp_post(p, H, c - 3, 0, z, h=3)
        lamp_post(p, H, c + 3, 0, z, h=3)
    p.jig(c, 0, 0, "north", "lm:barbican", final=MC + "stone_bricks")
    p.jig(c, 0, D - 1, "south", "lm:out", target="lm:street", pool=f"{NS}:towns/heartland/streets",
          final=MC + "grass_path")
    p.ent("iron_golem", c, 1, 3)
    p.ent("villager_v2", c - 1, 1, 21)
    return p


def _bailey_shell(name, W=33, D=26):
    p = Piece(f"citadel/bailey_{name}", W, 26, D)
    p.box(0, 0, 0, W - 1, 0, D - 1, MC + "grass_block")
    _curtain(p, 0, 0, 1, D - 1)
    _curtain(p, W - 2, 0, W - 1, D - 1)
    _curtain(p, 0, D - 2, W - 1, D - 1)
    for (tx, tz) in ((2, D - 3), (W - 3, D - 3)):
        _roundtower(p, tx, tz, 3, 0, 11, spire_h=7)
    # postern gate in the far wall
    c = W // 2
    p.box(c - 1, 1, D - 2, c + 1, 4, D - 1, AIR)
    p.box(c - 1, 0, D - 2, c + 1, 0, D - 1, MC + "stone_bricks")
    p.box(c - 1, 4, D - 2, c + 1, 4, D - 2, MC + "iron_bars")
    p.jig(c, 0, 0, "north", "lm:bailey", final=MC + "stone_bricks")
    # wall-walk stairs on the inside of the side walls
    for i in range(7):
        p.stairs(2, 1 + i, 6 + i, MC + "stone_brick_stairs", "south")
        p.stairs(W - 3, 1 + i, 6 + i, MC + "stone_brick_stairs", "south")
    return p


def bailey(kind):
    p = _bailey_shell(kind)
    W, D = p.sx, p.sz
    c = W // 2
    if kind == "garden":
        # formal hedge garden with a fountain and gazebo
        p.mix(3, 0, 1, W - 4, 0, D - 3, [(MC + "grass_block", 1)])
        for x in range(4, W - 4):
            for z in range(2, D - 4):
                if (x in (4, W - 5) or z in (2, D - 5)) and abs(x - c) > 1:
                    p.leaves(x, 1, z, MC + "oak_leaves")
        p.box(c - 1, 0, 1, c + 1, 0, D - 3, MC + "gravel")
        p.box(4, 0, 11, W - 5, 0, 12, MC + "gravel")
        for (x1, z1) in ((6, 4), (c + 3, 4), (6, 14), (c + 3, 14)):
            flower_bed(p, x1, z1, x1 + 5, z1 + 4, 0)
        # gazebo
        gx, gz = c, 12
        for (x, z) in ((gx - 2, gz - 2), (gx + 2, gz - 2), (gx - 2, gz + 2), (gx + 2, gz + 2)):
            p.box(x, 1, z, x, 3, z, MC + "stripped_birch_log", {"pillar_axis": "y"})
        for x in range(gx - 3, gx + 4):
            for z in range(gz - 3, gz + 4):
                d = max(abs(x - gx), abs(z - gz))
                if d == 3:
                    p.slab(x, 4, z, MC + "deepslate_tile_slab")
                elif d == 2:
                    p.set(x, 4, z, MC + "deepslate_tiles")
                elif d == 1:
                    p.slab(x, 5, z, MC + "deepslate_tile_slab")
        p.set(gx, 5, gz, MC + "deepslate_tiles")
        p.lantern(gx, 3, gz, hanging=True)
        p.set(gx, 4, gz, MC + "deepslate_tiles")
        p.box(gx - 1, 1, gz, gx + 1, 1, gz, MC + "smooth_stone_slab",
              {"minecraft:vertical_half": "bottom"})
        for k in range(3):
            tree(p, H, 6 + k * 10, 0, 19, h=4, r=2) if 6 + k * 10 < W - 4 else None
        p.ent("villager_v2", c + 4, 1, 10)
        p.ent("cat", c - 4, 1, 12)
    elif kind == "barracks":
        # long barracks hall, training yard and archery butts
        x1, x2, z1, z2 = 4, W - 5, 13, 21
        from .parts import beam_ring, frame_ring, roof
        p.box(x1, 0, z1, x2, 0, z2, MC + "stone_bricks")
        p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, MC + "spruce_planks")
        frame_ring(p, H, x1, x2, z1, z2, 1, 3, stone=True)
        beam_ring(p, H, x1, x2, z1, z2, 4)
        p.box(x1 + 1, 4, z1 + 1, x2 - 1, 4, z2 - 1, MC + "spruce_planks")
        roof(p, dict(H, roof=MC + "deepslate_tile_stairs", roof_block=MC + "deepslate_tiles",
                     roof_slab=MC + "deepslate_tile_slab", roof_kind="steep"), x1, x2, z1, z2, 4, ridge="x")
        p.box(c, 1, z1, c, 2, z1, AIR)
        p.door(c, 1, z1, MC + "spruce_door", "north")
        for x in range(x1 + 1, x2, 2):
            if x != c:
                p.bed(x, 1, z2 - 2, "south", "red")
        p.chest(x1 + 1, 1, z1 + 1, "east", "castle_loot")
        p.chest(x2 - 1, 1, z1 + 1, "west", "castle_loot")
        for x in (x1 + 5, x2 - 5):
            p.chandelier(x, 4, (z1 + z2) // 2, drop=1)
        # training dummies & archery
        for x in range(6, W - 6, 4):
            p.set(x, 1, 5, MC + "oak_fence")
            p.hay(x, 2, 5)
            p.set(x, 3, 5, MC + "carved_pumpkin", {"minecraft:cardinal_direction": "north"})
        for x in range(6, W - 6, 5):
            p.hay(x, 1, 9)
            p.set(x, 2, 9, MC + "target")
        p.set(c, 1, 3, MC + "grindstone", {"attachment": "standing", "direction": 0})
        p.set(c + 1, 1, 3, MC + "smithing_table")
        for i in range(2):
            p.ent("villager_v2", 8 + i * 12, 1, 7)
        p.ent("iron_golem", c, 1, 8)
    elif kind == "stables":
        # stable block along the far wall and a paddock
        x1, x2, z1, z2 = 4, W - 5, 15, 21
        from .parts import beam_ring, roof
        p.box(x1, 0, z1, x2, 0, z2, MC + "coarse_dirt")
        for x in range(x1, x2 + 1, 3):
            p.box(x, 1, z1, x, 3, z1, MC + "dark_oak_log", {"pillar_axis": "y"})
            p.box(x, 1, z1 + 1, x, 2, z2 - 1, MC + "dark_oak_fence")
        p.walls(x1, 1, z2, x2, 3, z2, MC + "cobblestone")
        beam_ring(p, H, x1, x2, z1, z2, 4)
        roof(p, H, x1, x2, z1, z2, 4, ridge="x", overhang=(1, 0, 1, 1))
        for x in range(x1 + 1, x2, 3):
            p.hay(x, 1, z2 - 1)
        for x in range(4, W - 4):
            p.set(x, 1, 11, MC + "oak_fence") if x != c else p.gate(x, 1, 11, MC + "fence_gate", "north")
        for i in range(4):
            p.ent("horse", 6 + i * 6, 1, 6)
        p.set(c + 3, 1, 12, MC + "cauldron", {"cauldron_liquid": "water", "fill_level": 6})
        p.chest(x2 - 1, 1, z1 + 1, "north", "castle_loot")
    else:  # orchard + well + beehives
        for x in range(4, W - 4):
            for z in range(2, D - 3):
                p.set(x, 0, z, MC + "grass_block")
        for x in range(6, W - 5, 5):
            for z in range(5, D - 5, 6):
                tree(p, H, x, 0, z, h=3, r=2)
                if (x + z) % 2 == 0:
                    p.set(x + 1, 1, z, MC + "beehive", {"direction": 0, "honey_level": 3})
        from .parts import well
        well(p, H, c, 0, 12)
        p.ent("villager_v2", c + 3, 1, 8)
        p.ent("sheep", c - 4, 1, 16)
        p.ent("sheep", c + 5, 1, 17)
    return p


# ---------------------------------------------------------------------------
# Brigand Watchfort
# ---------------------------------------------------------------------------
LOG = MC + "dark_oak_log"
PLANK = MC + "spruce_planks"
FENCE = MC + "dark_oak_fence"


def palisade(p: Piece, x1, z1, x2, z2, h=5):
    """Pointed log palisade along a straight line."""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            tall = h + ((x + z) % 2)
            p.box(x, 1, z, x, tall, z, MC + "spruce_log", {"pillar_axis": "y"})
            p.set(x, tall + 1, z, MC + "spruce_fence")
            p.set(x, 0, z, MC + "coarse_dirt")


def fort_keep(converted=False):
    """Tall timber watchtower on a battered stone plinth with an overhanging lookout."""
    N = 19
    p = Piece("fort/keep" + ("_converted" if converted else ""), N, 36, N)
    c = N // 2
    # stone plinth
    for y in range(0, 4):
        r = 6 - (1 if y >= 2 else 0)
        p.mix(c - r, y, c - r, c + r, y, c + r, [(MC + "cobblestone", 4), (MC + "mossy_cobblestone", 2),
                                                 (MC + "stone", 1)])
    p.box(c - 4, 1, c - 4, c + 4, 3, c + 4, AIR)
    p.box(c - 4, 0, c - 4, c + 4, 0, c + 4, MC + "spruce_planks")
    # timber tower walls y 4..23 with corner logs and cross bracing
    for y in range(4, 24):
        for x in range(c - 4, c + 5):
            for z in range(c - 4, c + 5):
                edge = x in (c - 4, c + 4) or z in (c - 4, c + 4)
                if not edge:
                    p.set(x, y, z, AIR)
                    continue
                corner = x in (c - 4, c + 4) and z in (c - 4, c + 4)
                if corner or (y % 6 == 4):
                    p.set(x, y, z, LOG, {"pillar_axis": "y" if corner else ("x" if z in (c - 4, c + 4) else "z")})
                else:
                    p.set(x, y, z, PLANK if (y + x + z) % 5 else MC + "dark_oak_planks")
    # floors and windows
    for y in (10, 16, 22):
        p.box(c - 3, y, c - 3, c + 3, y, c + 3, MC + "dark_oak_planks")
    for y in (6, 7, 12, 13, 18, 19):
        for (x, z) in ((c, c - 4), (c, c + 4), (c - 4, c), (c + 4, c)):
            p.set(x, y, z, MC + "iron_bars" if y % 2 else AIR)
    # entrance
    p.box(c, 1, c - 6, c, 3, c - 4, AIR)
    p.box(c, 0, c - 6, c, 0, c - 4, MC + "spruce_planks")
    p.door(c, 1, c - 4, MC + "dark_oak_door", "north")
    # stairs: solid switchback flights along the inner walls
    flights = [(c - 3, c + 3, "east"), (c + 3, c + 3, "north"), (c + 3, c - 3, "west"), (c - 3, c - 3, "south")]
    y = 1
    k = 0
    while y < 22:
        x, z, f = flights[k % 4]
        dx, dz = {"east": (1, 0), "west": (-1, 0), "north": (0, -1), "south": (0, 1)}[f]
        for i in range(6):
            sx, sz = x + dx * i, z + dz * i
            if y + i >= 23 or not (c - 3 <= sx <= c + 3 and c - 3 <= sz <= c + 3):
                break
            p.stairs(sx, y + i, sz, MC + "spruce_stairs", f)
            for k2 in (1, 2, 3):
                if y + i + k2 < 23 and p.name_at(sx, y + i + k2, sz) == MC + "dark_oak_planks":
                    p.set(sx, y + i + k2, sz, AIR)
        y += 6
        k += 1
    # overhanging lookout gallery with palisade rail and pyramid roof
    for x in range(c - 7, c + 8):
        for z in range(c - 7, c + 8):
            d = max(abs(x - c), abs(z - c))
            if d <= 7:
                p.set(x, 24, z, MC + "dark_oak_planks" if d < 7 else LOG, {"pillar_axis": "x"} if d == 7 else None)
            if d == 7:
                p.set(x, 25, z, FENCE)
            if d == 6 and (x + z) % 3 == 0:
                pass
            if d == 5:
                p.stairs(x, 23, z, MC + "dark_oak_stairs", "south" if z < c else "north" if z > c else
                         ("east" if x < c else "west"), top=True) if abs(x - c) != abs(z - c) else None
    for (x, z) in ((c - 7, c - 7), (c + 7, c - 7), (c - 7, c + 7), (c + 7, c + 7), (c, c - 7), (c, c + 7),
                   (c - 7, c), (c + 7, c)):
        p.box(x, 25, z, x, 27, z, LOG, {"pillar_axis": "y"})
    for dy in range(7):
        r = 8 - dy
        for x in range(c - r, c + r + 1):
            for z in range(c - r, c + r + 1):
                if max(abs(x - c), abs(z - c)) == r:
                    side = "south" if z == c - r else "north" if z == c + r else "east" if x == c - r else "west"
                    p.stairs(x, 28 + dy, z, MC + "dark_oak_stairs", side)
    p.set(c, 35, c, MC + "dark_oak_planks")
    p.box(c, 24, c, c, 24, c, AIR)
    # banners of the brigand band
    for (x, z, f) in ((c, c - 5, "north"), (c, c + 5, "south")):
        p.banner(x, 21, z, f, "black", [("cr", "red"), ("bo", "gray")])
    # loot + brazier
    p.chest(c + 2, 25, c + 2, "west", "brigand_loot")
    p.barrel(c - 2, 25, c + 2, "brigand_loot")
    p.campfire(c - 2, 25, c - 2)
    p.chest(c - 3, 1, c + 3, "east", "brigand_loot")
    p.barrel(c + 3, 1, c + 3, None)
    p.barrel(c + 3, 2, c + 3, None)
    if not converted:
        p.marker(c, 1, c, "brigand_watchfort")
        for (x, y, z) in ((c, 25, c - 4), (c - 1, 11, c + 1), (c + 1, 17, c - 1), (c + 2, 1, c)):
            p.ent("pillager", x, y, z)
    else:
        p.marker(c, 1, c, "brigand_watchfort")
    for (x, z, f) in ((c, 0, "north"), (c, N - 1, "south"), (0, c, "west"), (N - 1, c, "east")):
        p.jig(x, 0, z, f, "lm:out", target="lm:camp", pool=f"{NS}:fort/camp", final=MC + "coarse_dirt")
    return p


def _tent(p: Piece, x, z, color, length=5, along="z"):
    """A-frame canvas tent, 5 wide, open at the front."""
    for i in range(length):
        for dx, h in ((0, 1), (1, 2), (2, 3), (3, 2), (4, 1)):
            xx, zz = (x + dx, z + i) if along == "z" else (x + i, z + dx)
            for y in range(1, h + 1):
                if dx in (0, 4) or y == h:
                    p.set(xx, y, zz, f"{MC}{color}_wool")
    mid = (x + 2, z) if along == "z" else (x, z + 2)
    p.box(mid[0], 1, mid[1], mid[0], 2, mid[1], AIR)
    inside = (x + 2, z + length - 2) if along == "z" else (x + length - 2, z + 2)
    p.set(inside[0], 1, inside[1], f"{MC}{'brown'}_carpet")


def camp(kind):
    W, D = 19, 15
    p = Piece(f"fort/camp_{kind}", W, 14, D)
    c = W // 2
    p.mix(0, 0, 0, W - 1, 0, D - 1, [(MC + "coarse_dirt", 3), (MC + "grass_block", 2), (MC + "podzol", 1)])
    palisade(p, 0, D - 1, W - 1, D - 1)
    palisade(p, 0, 3, 0, D - 2)
    palisade(p, W - 1, 3, W - 1, D - 2)
    p.box(c - 1, 0, 0, c + 1, 0, 3, MC + "coarse_dirt")
    if kind == "tents":
        _tent(p, 2, 4, "black")
        _tent(p, W - 7, 4, "gray")
        _tent(p, 7, 9, "red", length=4, along="x")
        p.campfire(c, 1, 7)
        for (x, z, f) in ((c - 1, 7, "east"), (c + 1, 7, "west")):
            p.log(x, 1, z, MC + "spruce_log", "z")
        p.barrel(2, 1, 12, "brigand_loot")
        p.barrel(3, 1, 12, None)
        p.ent("pillager", c, 1, 5)
        p.ent("vindicator", c + 3, 1, 9)
    elif kind == "cages":
        for (x0, captive) in ((2, "villager_v2"), (W - 7, "iron_golem")):
            p.box(x0, 1, 5, x0 + 4, 4, 9, MC + "iron_bars")
            p.box(x0 + 1, 1, 6, x0 + 3, 3, 8, AIR)
            p.box(x0, 5, 5, x0 + 4, 5, 9, MC + "dark_oak_planks")
            p.box(x0, 0, 5, x0 + 4, 0, 9, MC + "dark_oak_planks")
            p.ent(captive, x0 + 2, 1, 7)
        p.chest(c, 1, 11, "north", "brigand_loot")
        p.set(c, 1, 12, MC + "hay_block", {"pillar_axis": "y", "deprecated": 0})
        p.ent("pillager", c, 1, 7)
        lamp_post(p, H, c, 0, 4, h=3)
    elif kind == "archery":
        for x in range(3, W - 3, 4):
            p.hay(x, 1, 11)
            p.set(x, 2, 11, MC + "target")
        for x in range(4, W - 4, 3):
            p.set(x, 1, 5, MC + "dark_oak_fence")
        p.set(c, 1, 4, MC + "fletching_table")
        p.set(c + 1, 1, 4, MC + "grindstone", {"attachment": "standing", "direction": 0})
        woodpile(p, H, 2, 0, 4, length=3, axis="x")
        p.ent("pillager", c - 3, 1, 7)
        p.ent("pillager", c + 3, 1, 7)
    else:  # gate: stockade gate with two guard platforms facing out
        for x in range(1, W - 1):
            if abs(x - c) > 1:
                p.box(x, 1, D - 1, x, 6, D - 1, MC + "spruce_log", {"pillar_axis": "y"})
        p.box(c - 1, 0, D - 1, c + 1, 0, D - 1, MC + "coarse_dirt")
        p.box(c - 1, 1, D - 1, c + 1, 5, D - 1, AIR)
        p.box(c - 1, 6, D - 1, c + 1, 6, D - 1, MC + "spruce_log", {"pillar_axis": "x"})
        for tx in (c - 4, c + 4):
            p.box(tx - 1, 1, D - 4, tx + 1, 4, D - 2, MC + "spruce_fence")
            p.box(tx - 1, 1, D - 3, tx + 1, 4, D - 3, AIR)
            p.box(tx - 1, 5, D - 4, tx + 1, 5, D - 2, MC + "spruce_planks")
            for (x, z) in ((tx - 1, D - 4), (tx + 1, D - 4), (tx - 1, D - 2), (tx + 1, D - 2)):
                p.box(x, 1, z, x, 4, z, MC + "spruce_log", {"pillar_axis": "y"})
                p.set(x, 6, z, MC + "spruce_fence")
            p.campfire(tx, 6, D - 3)
        p.ent("vindicator", c, 1, 9)
        p.ent("pillager", c - 4, 6, D - 3)
    p.jig(c, 0, 0, "north", "lm:camp", final=MC + "coarse_dirt")
    return p


def register(reg: Registry):
    core = reg.add(citadel_core())
    barb = reg.add(barbican())
    baileys = [reg.add(bailey(k)) for k in ("garden", "barracks", "stables", "orchard")]
    reg.pool(f"{NS}:citadel/castle", [(core, 1)])
    reg.pool(f"{NS}:citadel/barbican", [(barb, 1)])
    reg.pool(f"{NS}:citadel/baileys", [(b, 1) for b in baileys])
    reg.structure(f"{NS}:royal_citadel", f"{NS}:citadel/castle",
                  [any_of(tag("oak_forest"), tag("birch"), tag("flower_forest"), tag("dappled_forest"))],
                  7, max_distance=116)
    reg.structure_set(f"{NS}:royal_citadels", [(f"{NS}:royal_citadel", 1)], salt=1066, spacing=48,
                      separation=20)

    keep = reg.add(fort_keep(False))
    keep_c = reg.add(fort_keep(True))
    camps = [reg.add(camp(k)) for k in ("tents", "cages", "archery", "gate")]
    reg.pool(f"{NS}:fort/keep", [(keep, 1)])
    reg.pool(f"{NS}:fort/keep_converted", [(keep_c, 1)])
    reg.pool(f"{NS}:fort/camp", [(camps[0], 3), (camps[1], 2), (camps[2], 2), (camps[3], 2)])
    reg.structure(f"{NS}:brigand_watchfort", f"{NS}:fort/keep",
                  [any_of(tag("extreme_hills"), tag("mega"), tag("roofed"))], 2, max_distance=64)
    # script-placed over vanilla pillager outposts (never generates on its own: no biome matches)
    reg.structure(f"{NS}:brigand_watchfort_converted", f"{NS}:fort/keep_converted",
                  [tag("larsons_medieval_never")], 2, max_distance=64, terrain="none")
    reg.structure_set(f"{NS}:brigand_watchforts", [(f"{NS}:brigand_watchfort", 1)], salt=1215, spacing=30,
                      separation=12)
