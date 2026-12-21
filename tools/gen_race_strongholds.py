#!/usr/bin/env python3
"""Generate the 17 race strongholds of Larson's Medieval Mod as native jigsaw
worldgen structures (Bedrock 1.26.70, no experiments).

Each race gets a large core piece with its own silhouette (mounds, needle
spires, a giant tree, stone circles, a manor on a crag, tent rings, a
labyrinth, a ruined cathedral, a serpent pyramid, rock pinnacles, ice spikes,
floating islands, a forge ziggurat, a horned temple, a caldera ...). Most
cores have jigsaw connectors on their sides that grow race-specific wing
pieces (watchtowers, camps, shrines), so every stronghold comes out a little
different.

Garrisons are invisible ``larsons_medieval:race_marker`` template entities
named ``lmrace:<race>:<count>`` (``lmboss:<race>`` for lair bosses, and one
``lmsite:<race>`` per core). packs/BP/scripts/races.js turns them into
persistent garrison mobs when a player comes near.

Writes:
  packs/BP/structures/larsons_medieval/races/*.mcstructure
  packs/BP/worldgen/{structures,structure_sets,template_pools}/race_*.json
  packs/BP/loot_tables/larsons_medieval/strongholds/*.json
  packs/BP/scripts/race_sites.js (stronghold names + garrison tables)

Run:  python3 tools/gen_race_strongholds.py [race ...]
Set BEDROCK_SAMPLES to a bedrock-samples clone to check every block and its
full state set against Mojang's 1.26.70 block registry while generating.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stronghold_kit import (AIR, BP, DIRV, NS, OPP, VOID, Mix, Piece, blk, log, slab,  # noqa: E402
                            stair)

WORLDGEN = BP / "worldgen"
LOOT_DIR = BP / "loot_tables" / NS / "strongholds"
FORMAT = "1.26.70"


def loot(name: str) -> str:
    return f"loot_tables/{NS}/strongholds/{name}.json"


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def site(p: Piece, cx, cz, r, ground, height=None, wobble=0.22, salt=0, clear=True):
    """Organic round clearing: a ground layer at y = 0 inside a noisy disc and
    explicit air above it (clears terrain and trees); outside stays void."""
    n2 = p.noise2(6.0, 11 + salt)
    rr = r * (1.0 - wobble / 2 + wobble * n2)
    disc2 = ((np.indices((p.sx, p.sz))[0] - cx) ** 2 + (np.indices((p.sx, p.sz))[1] - cz) ** 2) <= rr ** 2
    disc = np.broadcast_to(disc2[:, None, :], p.g.shape)
    p.put(disc & (p.Y == 0), ground)
    if clear:
        p.put(disc & (p.Y >= 1) & (p.Y <= (height if height is not None else p.sy - 1)), AIR)
    return disc2


def col_mask(p: Piece, mask2):
    return np.broadcast_to(mask2[:, None, :], p.g.shape)


def ground_cells(p: Piece, mask2=None, y=0):
    """(x, z) cells whose ground layer is a real block with air above."""
    m = (p.g[:, y, :] >= 0) & (p.g[:, y, :] != p.AIR) & (p.g[:, y + 1, :] == p.AIR)
    if mask2 is not None:
        m &= mask2
    return np.argwhere(m)


def scatter(p: Piece, mask2, blocks, density, y=1, salt=0):
    """Scatter single plants/details on free ground (y = 1 over a solid y = 0)."""
    rng = random.Random(p.seed + 101 * salt)
    for x, z in ground_cells(p, mask2, y - 1):
        if rng.random() < density:
            b = rng.choice(blocks)
            p.set(int(x), y, int(z), b if isinstance(b, tuple) else blk(b))


def palisade(p: Piece, cx, cz, r, y0, mat_post, gates=(), h=(3, 5), spike=None, salt=0, gap=0.16):
    """Ring of posts of varying height with spikes; gates are angles (rad)."""
    rng = random.Random(p.seed + salt)
    n = int(2 * math.pi * r)
    for i in range(n):
        a = 2 * math.pi * i / n
        if any(abs(math.atan2(math.sin(a - g), math.cos(a - g))) < gap for g in gates):
            continue
        rad = r + (rng.random() - 0.5) * 1.2
        x, z = int(round(cx + rad * math.cos(a))), int(round(cz + rad * math.sin(a)))
        top = y0 + rng.randint(*h)
        for y in range(y0, top):
            p.set(x, y, z, mat_post)
        if spike is not None:
            p.set(x, top, z, spike)


def cone_tent(p: Piece, cx, cz, r, y0, h, cloth, pole="spruce_fence", trim=None, door="s", stripe=None):
    """Round cone tent with a centre pole, optional stripes and trim, and a door gap."""
    outer = p.cone(cx, cz, r, y0, 0.4, y0 + h)
    inner = p.cone(cx, cz, r - 1.2, y0, 0.0, y0 + h - 1.5)
    p.put(outer, cloth)
    if stripe is not None:
        p.put(outer & ((p.Y - y0) % 3 == 1), stripe)
    if trim is not None:
        p.put(outer & (p.Y == y0 + 1), trim)
    p.carve(inner)
    dx, dz = DIRV[door]
    for k in range(int(r) + 2):
        for y in range(y0, y0 + 2):
            p.set(cx + dx * k, y, cz + dz * k, AIR)
    for y in range(y0, y0 + h):
        p.set(cx, y, cz, blk(pole))
    p.set(cx, y0 + h, cz, blk(pole))


def gable_roof(p: Piece, x0, z0, x1, z1, y0, stairs, fill, ridge="x", overhang=1, pitch=1, gable=None,
               cap=None):
    """Pitched roof over the rectangle x0..x1, z0..z1 starting at y0. pitch 2
    makes steep gothic roofs (two blocks up per step). Gable ends are filled
    with ``gable``; the ridge gets ``cap`` (slab) if the span is odd."""
    xa, xb, za, zb = x0 - overhang, x1 + overhang, z0 - overhang, z1 + overhang
    span = (zb - za) if ridge == "x" else (xb - xa)
    half = span // 2
    top = y0
    for k in range(half + (1 if span % 2 == 0 else 0)):
        y = y0 + k * pitch
        top = y
        if ridge == "x":
            rows = ((za + k, "s"), (zb - k, "n"))
            for zz, asc in rows:
                p.put(p.box(xa, y, zz, xb, y, zz), stair(stairs, asc))
                if pitch > 1:
                    p.put(p.box(xa, y - pitch + 1, zz, xb, y - 1, zz), fill)
            if gable is not None:
                p.put(p.box(x0, y - pitch + 1, za + k + 1, x0, y, zb - k - 1), gable)
                p.put(p.box(x1, y - pitch + 1, za + k + 1, x1, y, zb - k - 1), gable)
        else:
            rows = ((xa + k, "e"), (xb - k, "w"))
            for xx, asc in rows:
                p.put(p.box(xx, y, za, xx, y, zb), stair(stairs, asc))
                if pitch > 1:
                    p.put(p.box(xx, y - pitch + 1, za, xx, y - 1, zb), fill)
            if gable is not None:
                p.put(p.box(xa + k + 1, y - pitch + 1, z0, xb - k - 1, y, z0), gable)
                p.put(p.box(xa + k + 1, y - pitch + 1, z1, xb - k - 1, y, z1), gable)
    if span % 2 == 0:
        k = half
        y = y0 + k * pitch
        if ridge == "x":
            p.put(p.box(xa, y - pitch + 1, za + k, xb, y, za + k), fill)
            if cap is not None:
                p.put(p.box(xa, y + 1, za + k, xb, y + 1, za + k), cap)
        else:
            p.put(p.box(xa + k, y - pitch + 1, za, xa + k, y, zb), fill)
            if cap is not None:
                p.put(p.box(xa + k, y + 1, za, xa + k, y + 1, zb), cap)
        top = y
    return top


def lancet(p: Piece, x, y0, z, h, axis, mat, width=3):
    """Pointed window through a straight wall. axis 'x' = wall runs along x."""
    half = width // 2
    for o in range(-half, half + 1):
        for y in range(y0, y0 + h):
            if axis == "x":
                p.set(x + o, y, z, mat)
            else:
                p.set(x, y, z + o, mat)
    for k in range(1, half + 2):
        if axis == "x":
            p.set(x, y0 + h - 1 + k, z, mat)
        else:
            p.set(x, y0 + h - 1 + k, z, mat)


def ramp_path(p: Piece, pts, width, surface, support, stairs_name, clear=4):
    """Walkable path through points (x, y, z) about a block apart: stairs
    where it climbs, supports below, headroom above."""
    prev = None
    for (x, y, z) in pts:
        cx_, cz_ = iround(x), iround(z)
        yy = iround(y)
        if prev is not None and (cx_, cz_) == prev[:2]:
            continue
        climb = prev is not None and yy > prev[2]
        if prev is not None:
            dx, dz = cx_ - prev[0], cz_ - prev[1]
            asc = ("e" if dx > 0 else "w") if abs(dx) >= abs(dz) else ("s" if dz > 0 else "n")
            nx, nz = (0, 1) if asc in ("e", "w") else (1, 0)
        else:
            asc, nx, nz = "s", 1, 0
        for o in range(-(width // 2), width - width // 2):
            px, pz = cx_ + nx * o, cz_ + nz * o
            for k in range(1, clear + 1):
                if not p.empty(px, yy + k, pz) and "stairs" not in (p.name_at(px, yy + k, pz) or ""):
                    p.set(px, yy + k, pz, AIR)
            p.set(px, yy, pz, stair(stairs_name, asc) if climb else surface)
            for k in range(1, 6):
                if yy - k >= 0 and p.empty(px, yy - k, pz):
                    p.set(px, yy - k, pz, support)
        prev = (cx_, cz_, yy)


def skull_totem(p: Piece, x, z, y0, h=3, post="spruce_fence", skull="skeleton_skull", base=None):
    if base is not None:
        p.set(x, y0, z, base)
        y0 += 1
    for y in range(y0, y0 + h):
        p.set(x, y, z, blk(post))
    p.set(x, y0 + h, z, blk(skull, facing_direction=1))


def connectors(p: Piece, race: str, y=0, sides="nesw", inset=0, final=None, at=None):
    """Side jigsaw connectors (centre of each side, in the ground layer) that
    grow this race's wing pieces."""
    cx, cz = p.sx // 2, p.sz // 2
    for s in sides:
        if at and s in at:
            x, z = at[s]
        else:
            x, z = {"n": (cx, inset), "s": (cx, p.sz - 1 - inset), "w": (inset, cz), "e": (p.sx - 1 - inset, cz)}[s]
        p.jigsaw(x, y, z, s, name=f"{NS}:race_core_side", target=f"{NS}:race_{race}_wing",
                 pool=f"{NS}:race_{race}/wings", final=final)


def wing_anchor(p: Piece, race: str, final=None):
    """Wing pieces are built with their connector on the north face."""
    p.jigsaw(p.sx // 2, 0, 0, "n", name=f"{NS}:race_{race}_wing", final=final)


def round_tower(p: Piece, cx, cz, r, y0, y1, wall, floor=None, floors=(), hollow=True, thick=1):
    """Round tower walls from y0 to y1 with optional floors at given heights."""
    solid = p.cyl(cx, cz, r, y0, y1)
    p.put(solid, wall)
    if hollow:
        p.carve(p.cyl(cx, cz, r - thick, y0 + 1, y1))
        for fy in floors:
            p.put(p.cyl(cx, cz, r - thick, fy, fy), floor if floor is not None else wall)
    return solid


def windows_ring(p: Piece, cx, cz, r, y0, y1, count, mat=AIR, phase=0.0, width=1):
    """Openings (or glass) through a round wall at evenly spaced angles."""
    for i in range(count):
        a = phase + 2 * math.pi * i / count
        for w in range(width):
            aw = a + (w - (width - 1) / 2) * (1.0 / max(r, 1))
            for rr in (r - 1, r, r + 0.4):
                x, z = int(round(cx + rr * math.cos(aw))), int(round(cz + rr * math.sin(aw)))
                for y in range(y0, y1 + 1):
                    p.set(x, y, z, mat)


def cone_roof(p: Piece, cx, cz, r, y0, h, mat, stairs=None, hollow=True, tip=None):
    """Conical roof; outer steps become stairs if ``stairs`` is given."""
    m = p.cone(cx, cz, r, y0, 0.0, y0 + h)
    p.put(m, mat)
    if stairs:
        p.roof_stairs(m, stairs)
    if hollow:
        p.carve(p.cone(cx, cz, r - 1.3, y0, 0.0, y0 + h - 1.6))
    if tip is not None:
        p.set(int(round(cx)), y0 + h + 1, int(round(cz)), tip)
    return m


def dome(p: Piece, cx, cy, cz, r, mat, inner=AIR, thick=1.0):
    outer = p.sphere(cx, cy, cz, r) & (p.Y >= cy)
    p.put(outer, mat)
    if inner is not None:
        p.put(p.sphere(cx, cy, cz, r - thick) & (p.Y >= cy), inner)
    return outer


def ring_at(cx, cz, r, n, phase=0.0):
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        yield i, a, cx + r * math.cos(a), cz + r * math.sin(a)


def iround(v):
    return int(round(v))


# ---------------------------------------------------------------------------
# 1. Goblin Warren: a lumpy earthen mound full of tunnels, crooked stilt
#    lookouts, a spiked palisade, skull totems and junk heaps.
# ---------------------------------------------------------------------------
GOB_GROUND = Mix(("coarse_dirt", 4), ("podzol", 3), ("grass_path", 2), ("grass_block", 3), ("dirt_with_roots", 1),
                 scale=3.0, seed=1)
GOB_EARTH = Mix(("grass_block", 6), ("moss_block", 2), ("podzol", 2), ("coarse_dirt", 2), ("mossy_cobblestone", 1),
                scale=2.5, seed=2)


def stilt_lookout(p: Piece, cx, cz, y0, h, salt=0, roof="spruce_stairs", deck="spruce_planks"):
    """Crooked goblin lookout: leaning log stilts, a plank deck with a
    trapdoor rail, a lopsided pyramid roof and a lantern."""
    rng = random.Random(p.seed + salt)
    lean = (rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2))
    for sx_, sz_ in ((-2, -2), (2, -2), (2, 2), (-2, 2)):
        top = (cx + sx_ + lean[0], y0 + h, cz + sz_ + lean[1])
        bot = (cx + sx_ * 1.4, y0, cz + sz_ * 1.4)
        p.put(p.capsule(bot, top, 0.55), log("spruce_log"))
    yd = y0 + h
    dx, dz = int(round(cx + lean[0])), int(round(cz + lean[1]))
    p.fill(dx - 3, yd, dz - 3, dx + 3, yd, dz + 3, blk(deck))
    for x in range(dx - 3, dx + 4):
        for z in (dz - 3, dz + 3):
            p.set(x, yd + 1, z, blk("spruce_fence"))
    for z in range(dz - 2, dz + 3):
        for x in (dx - 3, dx + 3):
            p.set(x, yd + 1, z, blk("spruce_fence"))
    for x, z in ((dx - 3, dz - 3), (dx + 3, dz - 3), (dx + 3, dz + 3), (dx - 3, dz + 3)):
        for y in range(yd + 1, yd + 4):
            p.set(x, y, z, log("spruce_log"))
    roof_mask = np.zeros(p.g.shape, dtype=bool)
    for k in range(5):
        r = 4 - k
        roof_mask |= p.box(dx - r, yd + 4 + k, dz - r, dx + r, yd + 4 + k, dz + r)
    p.put(roof_mask, Mix(("spruce_planks", 3), ("dark_oak_planks", 2), ("mossy_cobblestone", 1), scale=0, seed=salt))
    p.roof_stairs(roof_mask, roof)
    p.set(dx, yd + 9, dz, blk("spruce_fence"))
    p.set(dx, yd + 10, dz, blk("skeleton_skull", facing_direction=1))
    p.set(dx, yd + 3, dz, blk("iron_chain"))
    p.set(dx, yd + 2, dz, blk("lantern", hanging=True))
    p.set(dx + 1, yd + 1, dz - 1, blk("barrel", facing_direction=1, open_bit=False))
    return dx, yd, dz


def build_goblin():
    p = Piece("races/goblin_core", 60, 36, 60)
    c = 30
    disc = site(p, c, c, 29, GOB_GROUND)
    # the mound: a lumpy heightfield
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    n = p.noise2(5.0, 1)
    hmap = 13.0 * np.clip(1 - (d / (17 + 3 * n)) ** 2, 0, 1) ** 0.75 + 2.5 * (p.noise2(3.0, 2) - 0.5)
    mound = p.heightfield(hmap) & (p.Y >= 1) & col_mask(p, d < 22)
    p.put(mound, blk("dirt"))
    p.put(p.top_of(mound), GOB_EARTH)
    # boulders poking out of the mound
    for a in range(0, 360, 51):
        r = 13 + (a % 3)
        bx, bz = c + r * math.cos(math.radians(a)), c + r * math.sin(math.radians(a))
        p.put(p.ellipsoid(bx, 2, bz, 2.2, 1.8, 2.0), Mix(("mossy_cobblestone", 2), ("cobblestone", 2), ("andesite", 1),
                                                        scale=0, seed=a))
    # warren: central hall, side dens, tunnels to four entrances
    hall = p.ellipsoid(c, 1.5, c, 8.5, 6.0, 8.5) & (p.Y >= 1)
    dens = [(c + 9, c - 7, 4.5), (c - 9, c - 6, 4.0), (c - 7, c + 9, 4.5), (c + 8, c + 9, 4.0)]
    rooms = hall.copy()
    for dx, dz, r in dens:
        rooms |= p.ellipsoid(dx, 1.0, dz, r, 3.6, r) & (p.Y >= 1)
    tunnels = np.zeros(p.g.shape, dtype=bool)
    for a in (0, 90, 180, 270):
        ex, ez = c + 26 * math.cos(math.radians(a)), c + 26 * math.sin(math.radians(a))
        tunnels |= p.curve([(c, 2.2, c), ((c + ex) / 2 + 3 * math.sin(math.radians(a)), 2.2,
                                          (c + ez) / 2 + 3 * math.cos(math.radians(a))), (ex, 2.2, ez)], 1.7)
    for dx, dz, r in dens:
        tunnels |= p.capsule((c, 2.0, c), (dx, 2.0, dz), 1.5)
    cav = (rooms | tunnels) & (p.Y >= 1)
    # line the cave with packed mud / cobble so it reads as dug out
    lining = p.dilate2d(cav, 1) & ~cav & mound
    p.put(p.shift(cav, 0, 1, 0) & ~cav & mound, Mix(("packed_mud", 2), ("dirt", 3), ("cobblestone", 1), scale=1.5, seed=7))
    p.put(lining, Mix(("packed_mud", 2), ("dirt", 3), ("dirt_with_roots", 1), ("cobblestone", 1), scale=1.5, seed=8))
    p.carve(cav)
    p.put(p.shift(cav, 0, -1, 0) & (p.Y == 0), Mix(("coarse_dirt", 3), ("grass_path", 2), ("packed_mud", 1),
                                                    scale=0, seed=9))
    # timber props along tunnels and hall (posts + beams)
    for a in range(0, 360, 30):
        r = 7.5
        x, z = int(round(c + r * math.cos(math.radians(a)))), int(round(c + r * math.sin(math.radians(a))))
        for y in range(1, 5):
            if cav[x, y, z]:
                p.set(x, y, z, log("spruce_log"))
    for k in range(-7, 8):
        for y in (5, 6):
            if cav[c + k, y, c]:
                p.set(c + k, y, c, log("spruce_log", "x"))
            if cav[c, y, c + k]:
                p.set(c, y, c + k, log("spruce_log", "z"))
    # hanging roots and lanterns from the ceilings
    ceil = p.top_of(cav) & p.shift(p.solid_mask(), 0, -1, 0)
    for i, (x, y, z) in enumerate(np.argwhere(ceil & (p.Y >= 3))):
        r = (x * 7 + z * 13 + y) % 23
        if r == 0:
            p.set(x, y, z, blk("lantern", hanging=True))
        elif r in (3, 9):
            p.set(x, y, z, blk("hanging_roots"))
        elif r == 15:
            p.set(x, y, z, blk("web"))
    # hall furniture: fire pit, crude throne, loot, junk
    p.set(c, 1, c, blk("campfire"))
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        p.set(c + dx, 1, c + dz, slab("cobblestone_slab"))
    tx, tz = c, c - 6
    p.fill(tx - 1, 1, tz - 1, tx + 1, 1, tz, blk("mossy_cobblestone"))
    p.set(tx, 2, tz, stair("cobblestone_stairs", "n"))
    p.set(tx - 1, 2, tz - 1, blk("bone_block"))
    p.set(tx + 1, 2, tz - 1, blk("bone_block"))
    p.set(tx - 1, 3, tz - 1, blk("skeleton_skull", facing_direction=1))
    p.set(tx + 1, 3, tz - 1, blk("skeleton_skull", facing_direction=1))
    p.set(tx, 2, tz - 1, blk("gold_block"))
    p.chest(tx + 2, 1, tz, "s", loot("goblin"))
    p.chest(c - 6, 1, c + 2, "e", loot("goblin"))
    for x, z in ((c + 5, c + 4), (c + 6, c + 3), (c - 5, c - 4), (c + 4, c - 5)):
        p.set(x, 1, z, blk("barrel", facing_direction=1, open_bit=False))
    p.set(c + 6, 2, c + 3, blk("hay_block"))
    for (dx, dz, r), lt in zip(dens, ("goblin", "goblin", "goblin_hoard", "goblin")):
        p.set(int(dx), 1, int(dz), blk("hay_block"))
        p.chest(int(dx) + 1, 1, int(dz), "w", loot(lt))
        p.set(int(dx) - 1, 1, int(dz) + 1, blk("web"))
        p.set(int(dx), 1, int(dz) + 1, blk("bone_block"))
        p.marker(int(dx) - 1, 1, int(dz) - 1, "lmrace:goblin:2")
    # gold glint in the hoard den
    hx, hz, _ = dens[2]
    for dx, dz in ((0, -1), (-1, -1), (1, -2)):
        p.set(int(hx) + dx, 1, int(hz) + dz, blk("gold_block") if dx == 0 else blk("raw_gold_block"))
    # lookouts on the mound and at the edge
    tops = []
    for a, rr, h, s in ((40, 9, 8, 1), (150, 16, 10, 2), (300, 12, 9, 3)):
        x = c + rr * math.cos(math.radians(a))
        z = c + rr * math.sin(math.radians(a))
        y0 = int(max(1, hmap[int(x), int(z)])) if rr < 17 else 1
        tops.append(stilt_lookout(p, x, z, y0, h, salt=s))
    # rope bridge between the two hill lookouts
    (ax, ay, az), (bx, by, bz) = tops[0], tops[2]
    steps = max(abs(bx - ax), abs(bz - az))
    for i in range(1, steps):
        t = i / steps
        x, z = int(round(ax + (bx - ax) * t)), int(round(az + (bz - az) * t))
        y = int(round(ay + (by - ay) * t - 2.0 * math.sin(math.pi * t)))
        if p.empty(x, y, z) or "fence" in (p.name_at(x, y, z) or ""):
            p.set(x, y, z, slab("spruce_slab", top=True))
        for k in (1, 2):
            if "fence" in (p.name_at(x, y + k, z) or ""):
                p.set(x, y + k, z, AIR)
    # spiked palisade with two gates, skull totems at the gates
    gates = tuple(math.radians(a) for a in (0, 90, 180, 270))
    palisade(p, c, c, 25.5, 1, log("spruce_log"), gates=gates, spike=blk("pointed_dripstone",
                                                                          dripstone_thickness="tip", hanging=False))
    for g in gates:
        for side in (-0.2, 0.2):
            x = int(round(c + 25.5 * math.cos(g + side)))
            z = int(round(c + 25.5 * math.sin(g + side)))
            skull_totem(p, x, z, 1, h=4, base=blk("bone_block"))
    # tents and junk heaps between the palisade and the mound
    for a, col in ((60, "brown_wool"), (215, "green_wool"), (325, "brown_wool")):
        x = int(round(c + 20.5 * math.cos(math.radians(a))))
        z = int(round(c + 20.5 * math.sin(math.radians(a))))
        cone_tent(p, x, z, 2.6, 1, 5, Mix((col, 4), ("brown_terracotta", 1), scale=0, seed=a),
                  door={60: "n", 215: "e", 325: "w"}[a])
        p.marker(x, 1, z, "lmrace:goblin:1")
    for a in (120, 245, 20):
        x = c + 21 * math.cos(math.radians(a))
        z = c + 21 * math.sin(math.radians(a))
        p.put(p.ellipsoid(x, 0.5, z, 2.2, 1.6, 2.2) & (p.Y >= 1), Mix(("coarse_dirt", 2), ("cobblestone", 1),
                                                                    ("bone_block", 1), scale=0, seed=a))
        p.set(int(x), 3, int(z), blk("skeleton_skull", facing_direction=1))
    scatter(p, disc, ["short_grass", "short_grass", "fern", "brown_mushroom", "dead_bush"], 0.06, salt=1)
    p.marker(c + 3, 1, c + 3, "lmrace:goblin:4")
    for (x, y, z) in tops:
        p.marker(x, y + 1, z, "lmrace:goblin:1")
    p.marker(c, 1, c, "lmsite:goblin")
    connectors(p, "goblin", final=blk("coarse_dirt"))
    return p


def build_goblin_wings():
    out = []
    # lookout + junk camp
    p = Piece("races/goblin_wing_lookout", 23, 26, 23)
    site(p, 11, 11, 11, GOB_GROUND, wobble=0.3)
    for i in range(0, 4):
        p.set(11, 0, i, blk("grass_path"))
    stilt_lookout(p, 11, 13, 1, 11, salt=5)
    p.put(p.ellipsoid(5, 0.5, 17, 2.5, 1.6, 2.0) & (p.Y >= 1), Mix(("coarse_dirt", 2), ("cobblestone", 1), ("bone_block", 1),
                                                                    scale=0, seed=3))
    p.chest(16, 1, 6, "w", loot("goblin"))
    skull_totem(p, 8, 4, 1, h=3)
    skull_totem(p, 14, 4, 1, h=3)
    scatter(p, None, ["short_grass", "fern"], 0.05, salt=2)
    p.marker(11, 13, 13, "lmrace:goblin:2")
    wing_anchor(p, "goblin", final=blk("grass_path"))
    out.append(p)
    # raider camp: tents round a fire, a cart and a wolf-pen of fences
    p = Piece("races/goblin_wing_camp", 25, 14, 25)
    site(p, 12, 12, 12, GOB_GROUND, wobble=0.3)
    for i in range(0, 6):
        p.set(12, 0, i, blk("grass_path"))
    p.set(12, 1, 12, blk("campfire"))
    for a, col in ((0, "brown_wool"), (120, "lime_wool"), (240, "brown_wool")):
        x = int(round(12 + 7 * math.cos(math.radians(a + 30))))
        z = int(round(12 + 7 * math.sin(math.radians(a + 30))))
        door = "w" if math.cos(math.radians(a + 30)) > 0.5 else ("e" if math.cos(math.radians(a + 30)) < -0.5 else
                                                                 ("n" if math.sin(math.radians(a + 30)) > 0 else "s"))
        cone_tent(p, x, z, 2.6, 1, 5, Mix((col, 5), ("green_terracotta", 1), scale=0, seed=a), door=door)
    for x in range(3, 9):
        for z in (17, 22):
            p.set(x, 1, z, blk("spruce_fence"))
    for z in range(17, 23):
        p.set(3, 1, z, blk("spruce_fence"))
        p.set(8, 1, z, blk("spruce_fence"))
    p.set(8, 1, 19, AIR)
    p.set(5, 1, 20, blk("hay_block"))
    p.set(18, 1, 18, blk("barrel", facing_direction=1, open_bit=False))
    p.set(19, 1, 18, blk("barrel", facing_direction=1, open_bit=False))
    p.chest(18, 1, 19, "w", loot("goblin"))
    skull_totem(p, 12, 6, 1, h=3, base=blk("bone_block"))
    scatter(p, None, ["short_grass", "fern", "dead_bush"], 0.05, salt=3)
    p.marker(12, 1, 14, "lmrace:goblin:3")
    wing_anchor(p, "goblin", final=blk("grass_path"))
    out.append(p)
    return out


# ---------------------------------------------------------------------------
# 2. Dark Elf Citadel: a ring of jagged rock round a court where twisting
#    obsidian-black needle spires rise, linked by thin arched bridges.
# ---------------------------------------------------------------------------
DE_ROCK = Mix(("cobbled_deepslate", 4), ("deepslate", 3), ("tuff", 2), ("blackstone", 2), ("smooth_basalt", 1),
              scale=2.2, seed=21)
DE_WALL = Mix(("polished_blackstone_bricks", 5), ("cracked_polished_blackstone_bricks", 1), ("deepslate_tiles", 3),
              ("polished_deepslate", 1), scale=2.0, seed=22)
DE_GROUND = Mix(("podzol", 3), ("coarse_dirt", 2), ("cobbled_deepslate", 2), ("moss_block", 1), ("tuff", 1),
                scale=2.5, seed=20)


def needle_path(base, h, amp, turns, phase, n=7):
    pts = []
    for k in range(n):
        t = k / (n - 1)
        off = amp * t ** 1.6
        a = phase + turns * 2 * math.pi * t
        pts.append((base[0] + off * math.cos(a), base[1] + h * t, base[2] + off * math.sin(a)))
    return pts


def path_at(pts, y):
    """x, z of a needle path at height y (linear between control points)."""
    for a, b in zip(pts, pts[1:]):
        if a[1] <= y <= b[1]:
            t = (y - a[1]) / max(1e-6, b[1] - a[1])
            return a[0] + (b[0] - a[0]) * t, a[2] + (b[2] - a[2]) * t
    return pts[-1][0], pts[-1][2]


def thorns(p: Piece, pts, r_of, every, mat, salt=0, length=3.5):
    rng = random.Random(p.seed + salt)
    y0, y1 = pts[0][1], pts[-1][1]
    y = y0 + every
    while y < y1 - 4:
        x, z = path_at(pts, y)
        r = r_of(y)
        a = rng.uniform(0, 2 * math.pi)
        sx_, sz_ = x + r * math.cos(a), z + r * math.sin(a)
        ex, ez = x + (r + length) * math.cos(a), z + (r + length) * math.sin(a)
        p.put(p.capsule((sx_, y, sz_), (ex, y + length * 0.9, ez), 0.9, 0.35), mat)
        y += every * rng.uniform(0.7, 1.3)


def arched_bridge(p: Piece, a, b, deck, rail=None, arch=2.0, width=2):
    """Thin bridge from a to b (x, y, z), rising ``arch`` blocks mid-span."""
    ax, ay, az = a
    bx, by, bz = b
    L = max(1, int(math.hypot(bx - ax, bz - az) * 1.6))
    nx, nz = -(bz - az), (bx - ax)
    nl = math.hypot(nx, nz) or 1
    nx, nz = nx / nl, nz / nl
    deck_cells = set()
    for i in range(L + 1):
        t = i / L
        x = ax + (bx - ax) * t
        z = az + (bz - az) * t
        y = iround(ay + (by - ay) * t + arch * math.sin(math.pi * t))
        for w in range(width):
            o = w - (width - 1) / 2
            cell = (iround(x + nx * o), y, iround(z + nz * o))
            deck_cells.add(cell)
    for (x, y, z) in deck_cells:
        p.set(x, y, z, deck)
        for k in (1, 2, 3):
            if (x, y + k, z) not in deck_cells and p.name_at(x, y + k, z) not in (None, "minecraft:air"):
                if "slab" in (p.name_at(x, y + k, z) or "") or "wall" in (p.name_at(x, y + k, z) or ""):
                    p.set(x, y + k, z, AIR)
    if rail is not None:
        for i in range(L + 1):
            t = i / L
            if t < 0.08 or t > 0.92:
                continue
            x = ax + (bx - ax) * t
            z = az + (bz - az) * t
            y = iround(ay + (by - ay) * t + arch * math.sin(math.pi * t))
            for o in (-(width + 1) / 2, (width + 1) / 2):
                cx_, cz_ = iround(x + nx * o), iround(z + nz * o)
                if (cx_, y, cz_) not in deck_cells and p.empty(cx_, y + 1, cz_):
                    if p.empty(cx_, y, cz_):
                        p.set(cx_, y, cz_, deck)
                    p.set(cx_, y + 1, cz_, rail)
    return deck_cells


def build_dark_elf():
    p = Piece("races/dark_elf_core", 62, 66, 62)
    c = 31
    disc = site(p, c, c, 30, DE_GROUND)
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    ang = np.degrees(np.arctan2(Z2 - c, X2 - c)) % 360
    gate = (np.abs(((ang - 90) + 180) % 360 - 180) < 9) | (np.abs(((ang - 270) + 180) % 360 - 180) < 7)
    spike = p.noise2(2.0, 4)
    bump = np.clip(1 - np.abs(d - 24.5) / 4.5, 0, 1)
    rim_h = np.where(gate, 0, 2 + bump * (4 + 11 * spike ** 2.2))
    rim = p.heightfield(rim_h) & (p.Y >= 1) & col_mask(p, (bump > 0) & ~gate)
    p.put(rim, DE_ROCK)
    p.put(p.top_of(rim) & (p.noise(3.0, 5) > 0.62), Mix(("moss_block", 2), ("podzol", 1), scale=0, seed=5))
    # rock shards leaning out of the rim
    rng = random.Random(p.seed)
    for i, a, x, z in ring_at(c, c, 25, 13, 0.3):
        if abs(math.degrees(a) % 360 - 90) < 16 or abs(math.degrees(a) % 360 - 270) < 14:
            continue
        hgt = rng.uniform(9, 19)
        p.put(p.capsule((x, 2, z), (c + 28.5 * math.cos(a), hgt, c + 28.5 * math.sin(a)), 1.6, 0.4),
              Mix(("blackstone", 3), ("obsidian", 1), ("crying_obsidian", 1), scale=0, seed=i))
    # court: tiled rings and an amethyst-lit shadow dais
    court = (d < 20.5)
    p.put(col_mask(p, court) & (p.Y == 0), Mix(("polished_blackstone", 3), ("deepslate_tiles", 3),
                                                  ("cracked_deepslate_tiles", 1), ("podzol", 2), scale=1.8, seed=6))
    p.put(col_mask(p, (np.abs(d - 13.5) < 0.6)) & (p.Y == 0), blk("crying_obsidian"))
    p.put(col_mask(p, (np.abs(d - 18.5) < 0.6)) & (p.Y == 0), blk("polished_blackstone_bricks"))
    # main spire: straight lower tower, then a twisting needle
    R = 5.6
    round_tower(p, c, c, R, 1, 23, DE_WALL, floor=blk("polished_deepslate"), floors=(8, 15))
    p.put(p.ring(c, c, R + 0.6, R - 0.4, 0, 0), blk("polished_blackstone_bricks"))
    for y in (7, 14, 21):
        p.put(p.ring(c, c, R + 0.5, R - 0.5, y, y), blk("crying_obsidian"))
    windows_ring(p, c, c, R, 3, 5, 6, blk("purple_stained_glass"), phase=0.5)
    windows_ring(p, c, c, R, 10, 12, 6, blk("purple_stained_glass"), phase=0.0)
    windows_ring(p, c, c, R, 17, 19, 6, blk("purple_stained_glass"), phase=0.5)
    pts = needle_path((c, 23, c), 41, 3.5, 0.55, 0.8)
    rofs = lambda y: max(0.5, R - (R - 0.5) * (y - 23) / 41)
    needle = p.curve(pts, R, 0.5, steps_per=5)
    p.put(needle & (p.Y >= 23), DE_WALL)
    for yb in (30, 38, 46, 54):
        p.put(needle & (p.Y == yb) & p.dilate2d(~needle, 1), blk("crying_obsidian"))
    thorns(p, pts, rofs, 6, Mix(("polished_blackstone", 2), ("blackstone", 1), scale=0, seed=9), salt=3)
    p.carve(p.curve(pts[:3], R - 1.5, R - 2.2, steps_per=5) & (p.Y >= 24) & (p.Y <= 33))
    p.put(p.cyl(c, c, R - 1, 23, 23), blk("polished_deepslate"))
    windows_ring(p, c, c, 4.6, 26, 29, 5, blk("purple_stained_glass"), phase=0.2)
    tip = pts[-1]
    p.set(iround(tip[0]), iround(tip[1]) + 1, iround(tip[2]), blk("amethyst_cluster", mc_block_face="up"))
    # balcony ring at y = 23 with gaps toward the satellites
    bal = p.ring(c, c, R + 3.2, R - 0.4, 23, 23)
    p.put(bal & p.empty_mask() if hasattr(p, "empty_mask") else bal, blk("polished_deepslate"))
    p.put(p.ring(c, c, R + 3.2, R + 2.3, 24, 24), blk("polished_blackstone_wall"))
    # satellites
    sats = []
    for i, (a, h, amp) in enumerate(((45, 44, 4.5), (135, 34, 3.5), (225, 40, 5.0), (315, 30, 3.0))):
        ar = math.radians(a)
        bx, bz = c + 12.5 * math.cos(ar), c + 12.5 * math.sin(ar)
        r0 = 3.4
        spts = needle_path((bx, 0, bz), h, amp, 0.45 + 0.1 * i, ar + 1.2)
        sn = p.curve(spts, r0, 0.5, steps_per=5)
        p.put(sn & (p.Y >= 1), DE_WALL)
        for yb in range(6, h, 7):
            p.put(sn & (p.Y == yb) & p.dilate2d(~sn, 1), blk("crying_obsidian"))
        thorns(p, spts, lambda y, h=h: max(0.5, r0 - (r0 - 0.5) * y / h), 5, blk("blackstone"), salt=10 + i)
        # shrine room at the base with a door toward the court
        p.carve(p.cyl(bx, bz, r0 - 1.2, 1, 5))
        dx, dz = c - bx, c - bz
        dl = math.hypot(dx, dz)
        for k in range(0, 5):
            for y in (1, 2, 3):
                p.set(iround(bx + dx / dl * k), y, iround(bz + dz / dl * k), AIR)
        p.set(iround(bx), 1, iround(bz), blk("enchanting_table") if i == 0 else blk("soul_campfire"))
        p.set(iround(bx), 5, iround(bz), blk("crying_obsidian"))
        p.marker(iround(bx + dx / dl * 2), 1, iround(bz + dz / dl * 2), "lmrace:dark_elf:1")
        # little balcony where the bridge lands
        sx_, sz_ = path_at(spts, 23)
        rr = max(0.5, r0 - (r0 - 0.5) * 23 / h)
        p.put(p.ring(sx_, sz_, rr + 2.6, rr - 0.3, 23, 23) & ~sn, blk("polished_deepslate"))
        p.put(p.ring(sx_, sz_, rr + 2.6, rr + 1.7, 24, 24) & ~sn, blk("polished_blackstone_wall"))
        sats.append((sx_, sz_, rr))
        p.set(iround(sx_ + (rr + 1.5)), 22, iround(sz_), blk("iron_chain"))
        p.set(iround(sx_ + (rr + 1.5)), 21, iround(sz_), blk("soul_lantern", hanging=True))
    for sx_, sz_, rr in sats:
        dx, dz = sx_ - c, sz_ - c
        dl = math.hypot(dx, dz)
        a = (c + dx / dl * (R + 2.0), 23, c + dz / dl * (R + 2.0))
        b = (sx_ - dx / dl * (rr + 1.4), 23, sz_ - dz / dl * (rr + 1.4))
        arched_bridge(p, a, b, slab("polished_blackstone_brick_slab", top=True),
                      rail=blk("polished_blackstone_wall"), arch=1.6, width=1)
        # doorway out of the spire toward this bridge
        for k in range(int(R) - 2, int(R) + 2):
            for y in (24, 25, 26):
                p.set(iround(c + dx / dl * k), y, iround(c + dz / dl * k), AIR)
    # inner spiral stair up to the balcony
    p.carve(p.cyl(c, c, R - 1, 1, 22) & ~p.solid_mask())
    p.spiral_stair(c, c, 2, 1, 23, "polished_blackstone_brick_stairs", blk("polished_blackstone_bricks"),
                   support=blk("polished_blackstone_bricks"), core=blk("polished_blackstone_bricks"))
    # door at the south
    for z in range(c + int(R) - 1, c + int(R) + 2):
        for y in (1, 2, 3):
            p.set(c, y, z, AIR)
            p.set(c + 1, y, z, AIR)
    # furniture around the spire floors
    for fy, items in ((1, ("bookshelf", "bookshelf", "lectern", "bookshelf", "enchanting_table")),
                      (9, ("brewing_stand", "cauldron", "chest", "bookshelf", "barrel")),
                      (16, ("chest", "purple_candle", "barrel", "bookshelf", "crying_obsidian"))):
        for i, a, x, z in ring_at(c, c, R - 1.6, len(items) + 3, 0.9):
            if i >= len(items):
                break
            x, z = iround(x), iround(z)
            if not p.empty(x, fy, z):
                continue
            it = items[i]
            if it == "chest":
                p.chest(x, fy, z, "s", loot("dark_elf"))
            elif it == "lectern":
                p.set(x, fy, z, blk("lectern"))
            elif it == "purple_candle":
                p.set(x, fy, z, blk("purple_candle", candles=3, lit=True))
            else:
                p.set(x, fy, z, blk(it))
        p.chandelier(c, fy + 6, c, drop=2, soul=True) if False else None
    p.marker(c + 3, 9, c, "lmrace:dark_elf:2")
    p.marker(c - 3, 16, c, "lmrace:dark_elf:2")
    p.marker(c, 24, c + 7, "lmrace:dark_elf:2")
    # court details: amethyst pillars, soul fire dais, gloom trees
    dz0 = c + 11
    p.put(p.cyl(c, dz0, 3.5, 1, 1), blk("polished_blackstone"))
    p.put(p.cyl(c, dz0, 2.2, 2, 2), blk("polished_blackstone_bricks"))
    p.set(c, 3, dz0, blk("soul_campfire"))
    for i, a, x, z in ring_at(c, dz0, 4.5, 4, math.pi / 4):
        x, z = iround(x), iround(z)
        p.fill(x, 1, z, x, 3, z, blk("amethyst_block"))
        p.set(x, 4, z, blk("amethyst_cluster", mc_block_face="up"))
    for i, a, x, z in ring_at(c, c, 16, 9, 0.2):
        x, z = iround(x), iround(z)
        if abs(x - c) <= 2 and z > c:
            continue
        p.set(x, 1, z, blk("polished_blackstone_wall"))
        p.set(x, 2, z, blk("polished_blackstone_wall"))
        p.set(x, 3, z, blk("soul_lantern"))
    for i, a, x, z in ring_at(c, c, 21.5, 7, 1.0):
        if abs(math.degrees(a) % 360 - 90) < 15 or abs(math.degrees(a) % 360 - 270) < 15:
            continue
        p.put(p.curve([(x, 0, z), (x + 1, 5, z - 1), (x - 1, 9, z + 1)], 0.8, 0.5), log("dark_oak_log"))
        p.put(p.ellipsoid(x - 1, 10, z + 1, 2.6, 1.6, 2.6), Mix(("dark_oak_leaves", 3), ("azalea_leaves", 1),
                                                                 scale=0, seed=i), only="empty")
    scatter(p, disc & (d > 6), ["fern", "short_grass", "brown_mushroom", "red_mushroom", "web"], 0.05, salt=4)
    p.chest(c - 2, 1, dz0 - 3, "n", loot("dark_elf"))
    p.marker(c, 1, dz0 - 4, "lmrace:dark_elf:3")
    p.marker(c, 1, c, "lmsite:dark_elf")
    return p


# ---------------------------------------------------------------------------
# 3. High Elf Spire: a slender white-and-gold tower with a glass dome, four
#    minarets, a colonnade ring, a reflecting pool and terrace gardens.
# ---------------------------------------------------------------------------
HE_WALL = Mix(("calcite", 5), ("smooth_quartz", 3), ("quartz_bricks", 2), scale=3.0, seed=31)


def build_high_elf():
    p = Piece("races/high_elf_core", 62, 74, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("grass_block", 7), ("moss_block", 1), scale=3.0, seed=30))
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    ang = (np.degrees(np.arctan2(Z2 - c, X2 - c)) + 360) % 360
    # terrace
    terr = col_mask(p, d < 23.5) & (p.Y == 1)
    p.put(terr, Mix(("smooth_quartz", 3), ("calcite", 2), ("quartz_bricks", 1), scale=2.0, seed=32))
    p.put(col_mask(p, (d >= 22.5) & (d < 23.5)) & (p.Y == 1), blk("chiseled_quartz_block"))
    for a in (0, 90, 180, 270):
        ar = math.radians(a)
        for k in range(22, 26):
            x, z = iround(c + k * math.cos(ar)), iround(c + k * math.sin(ar))
            for w in (-1, 0, 1):
                xx, zz = (x + w, z) if a in (90, 270) else (x, z + w)
                p.set(xx, 1, zz, stair("smooth_quartz_stairs", {0: "w", 90: "n", 180: "e", 270: "s"}[a]) if k >= 23
                      else blk("smooth_quartz"))
    # garden beds (sectors) with flowers and blossom trees
    beds = (d > 14.5) & (d < 21.5) & ((ang % 45) > 8) & ((ang % 45) < 37)
    p.put(col_mask(p, beds) & (p.Y == 1), blk("grass_block"))
    scatter(p, beds, ["allium", "azure_bluet", "lily_of_the_valley", "oxeye_daisy", "cornflower", "white_tulip",
                      "short_grass", "pink_petals"], 0.45, y=2, salt=7)
    for i, a, x, z in ring_at(c, c, 18, 4, math.radians(22.5)):
        p.put(p.curve([(x, 1, z), (x + 0.5, 4, z), (x - 0.5, 6, z + 0.5)], 0.6), log("cherry_log"))
        p.put(p.ellipsoid(x - 0.5, 7.5, z + 0.5, 3.4, 2.2, 3.4), Mix(("cherry_leaves", 4), ("azalea_leaves_flowered", 1),
                                                                     scale=0, seed=i), only="empty")
    # reflecting pool round the tower
    pool = (d > 9.5) & (d < 12.5)
    p.put(col_mask(p, pool) & (p.Y == 1), blk("water"))
    p.put(col_mask(p, pool) & (p.Y == 0), blk("smooth_quartz"))
    for a in (0, 90, 180, 270):
        ar = math.radians(a)
        for k in range(9, 14):
            x, z = iround(c + k * math.cos(ar)), iround(c + k * math.sin(ar))
            for w in (-1, 0, 1):
                xx, zz = (x + w, z) if a in (90, 270) else (x, z + w)
                p.set(xx, 1, zz, blk("smooth_quartz"))
    p.put(col_mask(p, (d > 10.4) & (d < 11.6) & ((ang % 30) < 4)) & (p.Y == 1), blk("waterlily"), only="empty")
    # colonnade ring with arches
    for i, a, x, z in ring_at(c, c, 16.5, 16, 0.0):
        x, z = iround(x), iround(z)
        p.fill(x, 2, z, x, 8, z, blk("quartz_pillar"))
        p.set(x, 9, z, blk("chiseled_quartz_block"))
    p.put(p.ring(c, c, 17.0, 16.0, 10, 10), blk("smooth_quartz"))
    p.put(p.ring(c, c, 17.0, 16.0, 11, 11), slab("smooth_quartz_slab"))
    p.put(p.ring(c, c, 17.0, 16.0, 9, 9) & ~p.solid_mask(), stair("smooth_quartz_stairs", "n", upside_down=True))
    # minarets
    for i, a, x, z in ring_at(c, c, 21.5, 4, math.pi / 4):
        round_tower(p, x, z, 2.3, 2, 27, HE_WALL, hollow=False)
        p.put(p.ring(x, z, 2.8, 1.8, 14, 14), blk("gold_block"))
        p.put(p.ring(x, z, 2.8, 1.8, 27, 27), blk("gold_block"))
        cone_roof(p, x, z, 3.0, 28, 8, blk("gold_block"), hollow=False, tip=blk("end_rod", facing_direction=1))
        windows_ring(p, x, z, 2.3, 18, 22, 4, blk("light_blue_stained_glass"))
    # the tower: flared base then a slender shaft
    p.put(p.cone(c, c, 9.0, 2, 6.0, 9), HE_WALL)
    R = 6.0
    p.put(p.cyl(c, c, R, 9, 56), HE_WALL)
    p.carve(p.cone(c, c, 7.8, 3, 5.0, 9) & (p.Y >= 3))
    p.carve(p.cyl(c, c, R - 1, 9, 56))
    floors = (12, 22, 32, 42, 52)
    for fy in (2,) + floors:
        p.put(p.cyl(c, c, R - 1, fy, fy) if fy > 2 else p.cyl(c, c, 8, 2, 2), blk("smooth_quartz"))
    for fy in floors:
        p.put(p.ring(c, c, R + 0.5, R - 0.5, fy, fy), blk("gold_block"))
    for y0 in (14, 24, 34, 44):
        windows_ring(p, c, c, R, y0, y0 + 5, 8, blk("light_blue_stained_glass"), phase=math.pi / 8)
    windows_ring(p, c, c, 7.0, 4, 7, 8, blk("light_blue_stained_glass"), phase=math.pi / 8)
    for by in (22, 42):
        p.put(p.ring(c, c, R + 2.6, R + 0.4, by, by), blk("smooth_quartz"))
        p.put(p.ring(c, c, R + 2.6, R + 1.6, by + 1, by + 1), blk("white_stained_glass_pane"))
        p.put(p.ring(c, c, R + 2.6, R + 0.4, by - 1, by - 1), stair("smooth_quartz_stairs", "n", upside_down=True),
              only="empty")
        windows_ring(p, c, c, R, by + 1, by + 3, 4, AIR, phase=0.0, width=2)
    # crown, glass dome and golden spire
    p.put(p.ring(c, c, R + 1.2, R - 0.2, 56, 57), HE_WALL)
    p.crenellate(p.ring(c, c, R + 1.2, R + 0.2, 57, 57), blk("gold_block"), cx=c, cz=c, period=2)
    dome(p, c, 57, c, R, blk("white_stained_glass"))
    p.put(p.cone(c, c, 1.6, 62, 0.2, 71), blk("gold_block"))
    p.set(c, 72, c, blk("lightning_rod", facing_direction=1))
    # entrance (south) and the inner stair
    for z in range(c + 5, c + 10):
        for x in (c - 1, c, c + 1):
            for y in (3, 4, 5):
                p.set(x, y, z, AIR)
    p.spiral_stair(c, c, 2, 3, 53, "quartz_stairs", blk("smooth_quartz"), support=blk("smooth_quartz"),
                   core=blk("quartz_pillar"))
    # furnishings per floor
    def ring_items(fy, items, phase=0.4, rr=R - 1.7):
        for i, a, x, z in ring_at(c, c, rr, len(items) + 2, phase):
            if i >= len(items):
                break
            x, z = iround(x), iround(z)
            if p.empty(x, fy + 1, z):
                it = items[i]
                if it == "chest":
                    p.chest(x, fy + 1, z, "s", loot("high_elf"))
                else:
                    p.set(x, fy + 1, z, blk(it) if isinstance(it, str) else it)
    ring_items(2, ("bookshelf", "bookshelf", "lectern", "bookshelf", "bookshelf", "flower_pot"), rr=6.6)
    ring_items(12, ("bookshelf", "bookshelf", "enchanting_table", "bookshelf", "bookshelf"))
    ring_items(22, ("chest", "barrel", "brewing_stand", "cauldron"))
    ring_items(32, ("bookshelf", "lectern", "bookshelf", "chest"))
    ring_items(42, ("smithing_table", "chest", "anvil", "barrel"))
    ring_items(52, ("chest", "white_candle", "lectern", "white_candle"))
    for fy in floors[1:]:
        p.chandelier(c + 3, fy - 1, c - 3, drop=2)
    p.marker(c + 3, 23, c, "lmrace:high_elf:2")
    p.marker(c - 3, 43, c, "lmrace:high_elf:2")
    p.marker(c, 2, c + 15, "lmrace:high_elf:3")
    p.marker(c, 2, c - 15, "lmrace:high_elf:2")
    p.marker(c, 2, c, "lmsite:high_elf")
    return p


# ---------------------------------------------------------------------------
# 4. Wood Elf Treehold: one colossal hollow tree with ring decks, braces,
#    lanterns and a vast canopy; rope bridges run out to satellite trees.
# ---------------------------------------------------------------------------
WE_BARK = Mix(("oak_wood", 4), ("spruce_wood", 2), ("dark_oak_wood", 1), scale=2.0, seed=41)
WE_LEAVES = Mix(("oak_leaves", 5), ("azalea_leaves", 2), ("azalea_leaves_flowered", 1), ("birch_leaves", 1),
                scale=2.2, seed=42)


def giant_tree(p: Piece, cx, cz, h, r0, r1, branches, canopy_r, salt=0, bark=WE_BARK, leaves=WE_LEAVES,
               lean=(1.5, -1.0), roots=7):
    rng = random.Random(p.seed + salt)
    pts = [(cx, 0, cz), (cx + lean[0] * 0.2, h * 0.33, cz + lean[1] * 0.2),
           (cx + lean[0] * 0.7, h * 0.7, cz + lean[1] * 0.7), (cx + lean[0], h, cz + lean[1])]
    trunk = p.curve(pts, r0, r1, steps_per=5)
    p.put(trunk, bark)
    for i in range(roots):
        a = 2 * math.pi * i / roots + rng.uniform(-0.2, 0.2)
        L = r0 + rng.uniform(4, 7)
        p.put(p.curve([(cx + (r0 - 1) * math.cos(a), r0 * 0.9, cz + (r0 - 1) * math.sin(a)),
                       (cx + (r0 + 1.5) * math.cos(a), 1.5, cz + (r0 + 1.5) * math.sin(a)),
                       (cx + L * math.cos(a), 0, cz + L * math.sin(a))], 2.0, 0.9), bark)
    tips = []
    for i in range(branches):
        a = 2 * math.pi * i / branches + rng.uniform(-0.3, 0.3)
        y0 = h * rng.uniform(0.62, 0.85)
        L = rng.uniform(canopy_r * 0.6, canopy_r * 0.95)
        bx, bz = path_at(pts, y0)
        mid = (bx + L * 0.5 * math.cos(a), y0 + L * 0.25, bz + L * 0.5 * math.sin(a))
        end = (bx + L * math.cos(a), y0 + L * 0.42, bz + L * math.sin(a))
        p.put(p.curve([(bx, y0, bz), mid, end], max(1.2, r1 * 0.55), 0.7), bark)
        tips.append(end)
    for (x, y, z) in tips:
        p.put(p.ellipsoid(x, y + 1, z, 5.5, 3.2, 5.5) & (p.noise(2.5, 50 + salt) > 0.28), leaves, only="empty")
    tx, tz = cx + lean[0], cz + lean[1]
    p.put(p.ellipsoid(tx, h + 2, tz, canopy_r * 0.75, 6, canopy_r * 0.75) & (p.noise(3.0, 60 + salt) > 0.25),
          leaves, only="empty")
    return pts, tips


def build_wood_elf():
    p = Piece("races/wood_elf_core", 62, 66, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("grass_block", 6), ("podzol", 2), ("moss_block", 2), ("coarse_dirt", 1),
                                 scale=2.6, seed=40))
    pts, tips = giant_tree(p, c, c, 50, 7.5, 3.6, 8, 22, salt=1)
    rofs = lambda y: 7.5 - (7.5 - 3.6) * y / 50
    # hollow trunk with a stair inside
    inner = np.zeros(p.g.shape, dtype=bool)
    for y in range(1, 37):
        x, z = path_at(pts, y)
        inner |= p.cyl(x, z, rofs(y) - 1.4, y, y)
    p.carve(inner)
    p.put(p.cyl(c, c, 6.5, 0, 0), blk("spruce_planks"))
    p.spiral_stair(c, c, 2, 1, 36, "spruce_stairs", blk("spruce_planks"), support=blk("spruce_planks"),
                   core=log("stripped_oak_log"))
    # doorway at the base (south)
    for z in range(c + 3, c + 10):
        for x in (c - 1, c, c + 1):
            for y in (1, 2, 3):
                if not (abs(x - c) == 1 and y == 3):
                    p.set(x, y, z, AIR)
    # ring decks with railings, braces and doorways
    for dy in (11, 21, 31):
        x, z = path_at(pts, dy)
        r = rofs(dy)
        deck = p.ring(x, z, r + 4.6, r - 0.6, dy, dy) & ~p.solid_mask()
        p.put(deck, Mix(("spruce_planks", 4), ("oak_planks", 1), scale=0, seed=dy))
        p.put(p.ring(x, z, r + 4.6, r + 3.7, dy + 1, dy + 1), blk("oak_fence"), only="empty")
        for i, a, bx, bz in ring_at(x, z, r + 3.8, 8, 0.4):
            p.put(p.capsule((x + (r - 0.5) * math.cos(a), dy - 5, z + (r - 0.5) * math.sin(a)), (bx, dy - 0.5, bz), 0.5),
                  log("stripped_oak_log"), only="empty")
            if i % 2 == 0:
                p.set(iround(bx), dy + 2, iround(bz), blk("lantern"))
        for i, a in enumerate((0.3, 0.3 + math.pi)):
            for k in range(int(r) - 2, int(r) + 1):
                for yy in (dy + 1, dy + 2, dy + 3):
                    p.set(iround(x + k * math.cos(a + dy)), yy, iround(z + k * math.sin(a + dy)), AIR)
        p.put(p.ring(x, z, r + 1.2, r - 0.6, dy, dy) & ~p.solid_mask(), blk("spruce_planks"))
        p.marker(iround(x + r + 2), dy + 1, iround(z), "lmrace:wood_elf:2")
    # interior landings get chests and barrels
    for dy, lt in ((11, "wood_elf"), (21, "wood_elf"), (31, "wood_elf_canopy")):
        x, z = path_at(pts, dy)
        p.chest(iround(x) + 3, dy + 1 if p.empty(iround(x) + 3, dy + 1, iround(z)) else dy + 2, iround(z), "w", loot(lt))
    # hanging lanterns under the branches
    for (x, y, z) in tips[::2]:
        for k in range(1, 4):
            if p.empty(iround(x), iround(y) - k, iround(z)):
                p.set(iround(x), iround(y) - k, iround(z), blk("iron_chain") if k < 3 else blk("lantern", hanging=True))
    # ground: archery butts, a spring pond and a fern garden
    for i, (x, z) in enumerate(((c - 16, c + 14), (c - 12, c + 18), (c - 19, c + 9))):
        p.set(x, 1, z, blk("hay_block"))
        p.set(x, 2, z, blk("target"))
    pond = p.ellipsoid(c + 15, 0, c + 13, 5.5, 1.2, 4.0) & (p.Y <= 0)
    p.put(pond, blk("water"))
    p.put(p.dilate2d(pond, 1) & ~pond & (p.Y == 0), blk("mossy_cobblestone"))
    scatter(p, disc, ["fern", "short_grass", "short_grass", "sweet_berry_bush", "lily_of_the_valley", "red_mushroom"],
            0.08, salt=5)
    # bridges out to the satellite trees (east and west) at the middle deck
    for side, sgn in (("e", 1), ("w", -1)):
        x, z = path_at(pts, 21)
        r = rofs(21)
        start = iround(x + sgn * (r + 4.6))
        end = c + sgn * 30
        for xx in range(min(start, end), max(start, end) + 1):
            p.set(xx, 21, c, blk("spruce_planks"))
            p.set(xx, 22, c - 1, blk("oak_fence"))
            p.set(xx, 22, c + 1, blk("oak_fence"))
            p.set(xx, 21, c - 1, slab("spruce_slab", top=True))
            p.set(xx, 21, c + 1, slab("spruce_slab", top=True))
        for k in range(1, 3):
            p.set(iround(x + sgn * (r + 3.7)), 22, c, AIR)
    p.marker(c + 3, 1, c + 12, "lmrace:wood_elf:3")
    p.marker(c, 1, c, "lmsite:wood_elf")
    connectors(p, "wood_elf", y=21, sides="ew", final=blk("spruce_planks"))
    return p


def build_wood_elf_wings():
    out = []
    for k, (h, lt) in enumerate(((34, "wood_elf"), (28, "wood_elf"))):
        p = Piece(f"races/wood_elf_wing_tree{k + 1}", 27, h + 12, 31)
        cx, cz = 13, 18
        site(p, cx, cz, 13, Mix(("grass_block", 5), ("podzol", 2), ("moss_block", 1), scale=2.5, seed=k))
        pts, tips = giant_tree(p, cx, cz, h, 3.6, 1.8, 6, 12, salt=10 + k, lean=(0.5, 0.8), roots=5)
        x, z = path_at(pts, 21)
        r = 3.6 - 1.8 * 21 / h
        p.put(p.ring(x, z, r + 4.2, r - 0.4, 21, 21) & ~p.solid_mask(), blk("spruce_planks"))
        p.put(p.ring(x, z, r + 4.2, r + 3.3, 22, 22), blk("oak_fence"), only="empty")
        for i, a, bx, bz in ring_at(x, z, r + 3.4, 6, 0.2):
            p.put(p.capsule((x + (r - 0.3) * math.cos(a), 16, z + (r - 0.3) * math.sin(a)), (bx, 20.5, bz), 0.5),
                  log("stripped_oak_log"), only="empty")
        # bridge from the north edge to the deck
        for zz in range(0, iround(z - r - 3.5)):
            p.set(cx, 21, zz, blk("spruce_planks"))
            p.set(cx - 1, 21, zz, slab("spruce_slab", top=True))
            p.set(cx + 1, 21, zz, slab("spruce_slab", top=True))
            p.set(cx - 1, 22, zz, blk("oak_fence"))
            p.set(cx + 1, 22, zz, blk("oak_fence"))
        p.set(cx, 22, iround(z - r - 3.6), AIR)
        p.set(cx, 22, iround(z - r - 3.5), AIR)
        # a lean-to hut on the deck
        p.chest(iround(x + r + 1), 22, iround(z), "w", loot(lt))
        p.set(iround(x - r - 1), 22, iround(z), blk("barrel", facing_direction=1, open_bit=False))
        p.set(iround(x), 22, iround(z + r + 2), blk("lantern"))
        p.marker(iround(x + 2), 22, iround(z + r + 2), "lmrace:wood_elf:2")
        scatter(p, None, ["fern", "short_grass"], 0.06, salt=k)
        p.jigsaw(cx, 21, 0, "n", name=f"{NS}:race_wood_elf_wing", final=blk("spruce_planks"))
        out.append(p)
    return out


# ---------------------------------------------------------------------------
# 5. Druid Grove: a sacred oak inside a ring of mossy trilithons, an altar,
#    a barrow mound with a burial chamber, a thatched herb hut and gardens.
# ---------------------------------------------------------------------------
DR_STONE = Mix(("mossy_stone_bricks", 2), ("andesite", 3), ("tuff", 2), ("mossy_cobblestone", 2), ("stone", 2),
               scale=1.6, seed=51)


def standing_stone(p: Piece, x, z, h, mat=DR_STONE, w=1.2, lean=(0.0, 0.0)):
    p.put(p.capsule((x, 0, z), (x + lean[0], h, z + lean[1]), w, w * 0.7), mat)


def build_druid():
    p = Piece("races/druid_core", 62, 38, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("grass_block", 6), ("moss_block", 2), ("podzol", 1), scale=2.4, seed=50))
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    ang = (np.degrees(np.arctan2(Z2 - c, X2 - c)) + 360) % 360
    # sacred oak
    pts, tips = giant_tree(p, c, c, 20, 3.4, 1.8, 7, 17, salt=3, lean=(0.6, 0.4), roots=6,
                           bark=Mix(("oak_wood", 3), ("dark_oak_wood", 1), scale=1.5, seed=52),
                           leaves=Mix(("oak_leaves", 4), ("azalea_leaves_flowered", 2), ("azalea_leaves", 1),
                                      scale=2.0, seed=53))
    for (x, y, z) in tips:
        for k in range(1, 3):
            if p.empty(iround(x), iround(y) - k - 1, iround(z)):
                p.set(iround(x), iround(y) - k - 1, iround(z), blk("iron_chain") if k < 2 else blk("lantern", hanging=True))
    # inner ring of moss and a path ring
    p.put(col_mask(p, np.abs(d - 11) < 1.0) & (p.Y == 0), blk("grass_path"))
    # trilithons
    for i, a, x, z in ring_at(c, c, 17, 10, 0.15):
        t = (-math.sin(a), math.cos(a))
        x1, z1 = x + t[0] * 1.6, z + t[1] * 1.6
        x2, z2 = x - t[0] * 1.6, z - t[1] * 1.6
        h = 6 if i % 3 else 7
        p.put(p.box(iround(x1) - 0, 1, iround(z1), iround(x1), h, iround(z1)) | p.capsule((x1, 1, z1), (x1, h, z1), 0.9),
              DR_STONE)
        p.put(p.capsule((x2, 1, z2), (x2, h, z2), 0.9), DR_STONE)
        if i % 4 != 3:
            p.put(p.capsule((x1 + t[0] * 0.8, h + 1, z1 + t[1] * 0.8), (x2 - t[0] * 0.8, h + 1, z2 - t[1] * 0.8), 0.8),
                  Mix(("mossy_stone_bricks", 2), ("stone", 2), ("andesite", 1), scale=0, seed=i))
        else:
            p.put(p.capsule((x2, 1, z2), (x2 + 1.5, 1, z2 + 1.2), 0.8), DR_STONE)
    # outer menhirs (skip the barrow sector and the avenue)
    rng = random.Random(p.seed)
    for i, a, x, z in ring_at(c, c, 24.5, 14, 0.1):
        deg = math.degrees(a) % 360
        if 110 < deg < 160 or 80 < deg < 100:
            continue
        standing_stone(p, x, z, rng.randint(3, 6), w=1.0, lean=(rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)))
    # avenue from the south
    for k in range(20, 30, 3):
        for side in (-3, 3):
            standing_stone(p, c + side, c + k, 3 + (k % 2), w=0.9)
    p.put(col_mask(p, (np.abs(X2 - c) <= 1) & (Z2 > c + 11)) & (p.Y == 0), blk("grass_path"))
    # altar before the oak
    ax, az = c, c + 7
    p.fill(ax - 2, 1, az, ax + 2, 1, az, blk("polished_andesite"))
    p.fill(ax - 2, 2, az, ax + 2, 2, az, slab("smooth_stone_slab"))
    p.set(ax - 2, 3, az, blk("candle", candles=2, lit=True))
    p.set(ax + 2, 3, az, blk("candle", candles=3, lit=True))
    p.set(ax, 3, az, blk("flower_pot"))
    p.set(ax - 1, 1, az + 1, blk("cauldron", cauldron_liquid="water", fill_level=6))
    p.set(ax + 1, 1, az + 1, blk("brewing_stand"))
    p.set(ax, 0, az + 2, blk("verdant_froglight"))
    p.set(ax - 4, 0, az, blk("ochre_froglight"))
    p.set(ax + 4, 0, az, blk("pearlescent_froglight"))
    p.chest(ax, 1, az - 1, "s", loot("druid"))
    # barrow mound with a burial chamber (south-west)
    bx, bz = c - 15, c + 16
    mound = p.ellipsoid(bx, 0, bz, 8.0, 5.5, 7.0) & (p.Y >= 1)
    p.put(mound, blk("dirt"))
    p.put(p.top_of(mound), Mix(("grass_block", 4), ("moss_block", 1), scale=0, seed=2))
    cham = p.ellipsoid(bx, 1.5, bz, 4.0, 3.0, 3.5) & (p.Y >= 1)
    p.put(p.dilate2d(cham, 1) & mound & ~cham, Mix(("mossy_cobblestone", 2), ("cobblestone", 1), ("tuff", 1),
                                                   scale=0, seed=3))
    p.carve(cham)
    dxv, dzv = c - bx, c - bz
    dl = math.hypot(dxv, dzv)
    ex, ez = bx + dxv / dl * 8.5, bz + dzv / dl * 8.5
    tunnel = p.capsule((bx, 1.6, bz), (ex, 1.6, ez), 1.3) & (p.Y >= 1)
    p.carve(tunnel)
    nx, nz = -dzv / dl, dxv / dl
    for o in (-1.8, 1.8):
        standing_stone(p, ex + nx * o, ez + nz * o, 3, w=0.8)
    p.put(p.capsule((ex + nx * 2.2, 4, ez + nz * 2.2), (ex - nx * 2.2, 4, ez - nz * 2.2), 0.9), DR_STONE)
    p.chest(iround(bx - 2), 1, iround(bz), "e", loot("druid_barrow"))
    p.set(iround(bx + 1), 1, iround(bz - 2), blk("skeleton_skull", facing_direction=1))
    p.set(iround(bx), 1, iround(bz + 2), blk("bone_block"))
    p.set(iround(bx + 2), 1, iround(bz + 1), blk("candle", candles=3, lit=True))
    p.set(iround(bx - 1), 1, iround(bz - 2), blk("candle", candles=1, lit=True))
    p.set(iround(bx), 4, iround(bz), blk("lantern", hanging=True))
    # thatched herb hut (north-east) and gardens
    hx, hz = c + 17, c - 16
    round_tower(p, hx, hz, 4.0, 1, 4, Mix(("stripped_birch_log", 3), ("mud_bricks", 1), scale=0, seed=4),
                floor=blk("spruce_planks"), floors=())
    p.put(p.cyl(hx, hz, 3.5, 0, 0), blk("spruce_planks"))
    cone_roof(p, hx, hz, 5.4, 5, 6, blk("hay_block"))
    p.set(iround(hx), 11, iround(hz), blk("campfire"))
    for y in (1, 2):
        p.set(iround(hx - 4), y, iround(hz), AIR)
        p.set(iround(hx - 4), y, iround(hz + 1), AIR)
    for (ox, oz), it in zip(((2, -2), (2, 2), (0, 3), (-2, -2), (1, -3)),
                            ("cauldron", "composter", "barrel", "brewing_stand", "flower_pot")):
        p.set(hx + ox, 1, hz + oz, blk(it, cauldron_liquid="water", fill_level=3) if it == "cauldron" else blk(it))
    p.chest(hx - 1, 1, hz + 2, "n", loot("druid"))
    p.set(hx, 4, hz, blk("lantern", hanging=True))
    for gx in range(hx - 6, hx + 1, 2):
        for gz in range(hz + 6, hz + 11):
            p.set(gx, 0, gz, blk("podzol"))
            p.set(gx, 1, gz, blk("sweet_berry_bush") if (gx + gz) % 3 else blk("fern"))
        p.set(gx + 1, 0, hz + 5, log("oak_log", "z"))
    scatter(p, disc & (d < 9.5), ["lily_of_the_valley", "allium", "fern", "red_mushroom", "brown_mushroom",
                                  "azure_bluet"], 0.25, salt=6)
    scatter(p, disc & (d > 12), ["short_grass", "fern", "dandelion", "poppy", "cornflower"], 0.08, salt=7)
    p.marker(c + 5, 1, c + 9, "lmrace:druid:2")
    p.marker(c - 9, 1, c - 5, "lmrace:druid:1")
    p.marker(hx - 6, 1, hz, "lmrace:druid:1")
    p.marker(iround(bx), 1, iround(bz), "lmrace:druid:1")
    p.marker(c + 9, 1, c - 9, "lmrace:treant:1")
    p.marker(c - 9, 1, c + 9, "lmrace:treant:1")
    p.marker(c, 1, c, "lmsite:druid")
    return p


# ---------------------------------------------------------------------------
# 6. Vampire Manor: a gothic manor on a jagged crag, reached by a winding
#    path, with two spired towers, a crypt in the rock and a graveyard below.
# ---------------------------------------------------------------------------
VA_ROCK = Mix(("stone", 3), ("andesite", 3), ("tuff", 2), ("cobbled_deepslate", 2), ("mossy_cobblestone", 1),
              scale=2.2, seed=61)
VA_WALL = Mix(("deepslate_bricks", 5), ("cracked_deepslate_bricks", 1), ("polished_deepslate", 1),
              ("deepslate_tiles", 1), scale=2.0, seed=62)


def dead_tree(p: Piece, x, z, h, salt=0, wood="dark_oak_log"):
    rng = random.Random(p.seed + salt)
    top = (x + rng.uniform(-2, 2), h, z + rng.uniform(-2, 2))
    p.put(p.curve([(x, 0, z), (x + rng.uniform(-1, 1), h * 0.5, z + rng.uniform(-1, 1)), top], 0.9, 0.5), log(wood))
    for k in range(3):
        a = rng.uniform(0, 2 * math.pi)
        y0 = h * rng.uniform(0.45, 0.85)
        bx, bz = x + (top[0] - x) * y0 / h, z + (top[2] - z) * y0 / h
        p.put(p.curve([(bx, y0, bz), (bx + 2.5 * math.cos(a), y0 + 1.5, bz + 2.5 * math.sin(a)),
                       (bx + 4 * math.cos(a), y0 + 3.5, bz + 4 * math.sin(a))], 0.6, 0.4), log(wood))
        if k == 0:
            p.set(iround(bx + 4 * math.cos(a)), iround(y0 + 2.5), iround(bz + 4 * math.sin(a)), blk("web"))


def build_vampire():
    p = Piece("races/vampire_core", 62, 62, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("podzol", 3), ("coarse_dirt", 3), ("grass_block", 2), ("gravel", 1),
                                 scale=2.4, seed=60))
    X2, Z2 = np.indices((p.sx, p.sz))
    mcx, mcz = c - 2, c - 4
    d = np.sqrt((X2 - mcx) ** 2 + (Z2 - mcz) ** 2)
    jag = p.noise2(2.5, 3)
    hmap = 15.0 * np.clip(1 - (d / (19.5 + 3 * p.noise2(6.0, 4))) ** 2, 0, 1) ** 0.55 + 4.5 * (jag - 0.5)
    crag = p.heightfield(hmap) & (p.Y >= 1) & col_mask(p, d < 23)
    p.put(crag, VA_ROCK)
    # rock fins for a jagged silhouette
    rng = random.Random(p.seed + 1)
    for i, a, x, z in ring_at(mcx, mcz, 15.5, 9, 0.5):
        if 60 < math.degrees(a) % 360 < 120:
            continue
        p.put(p.capsule((x, 2, z), (mcx + 18 * math.cos(a), rng.uniform(13, 20), mcz + 18 * math.sin(a)), 1.8, 0.5),
              VA_ROCK)
    # plateau for the manor at y = 14
    plat = ((X2 - mcx) / 12.5) ** 2 + ((Z2 - mcz) / 10.5) ** 2 <= 1
    p.put(col_mask(p, plat) & (p.Y >= 1) & (p.Y <= 13), VA_ROCK)
    p.carve(col_mask(p, plat) & (p.Y >= 14))
    p.put(p.top_of(crag) & (p.Y < 13) & (p.noise(2.5, 6) > 0.45), Mix(("moss_block", 2), ("podzol", 1),
                                                                     ("grass_block", 1), scale=0, seed=6))
    p.put(col_mask(p, plat) & (p.Y == 13), Mix(("cobbled_deepslate", 3), ("polished_deepslate", 2),
                                                 ("deepslate_tiles", 1), scale=1.5, seed=7))
    # winding path from the south gate up round the crag to the plateau
    pts = []
    n = 160
    for i in range(n + 1):
        t = i / n
        a = math.radians(90 - 300 * t)
        r = 21.5 - 8.5 * t
        pts.append((mcx + r * math.cos(a), 1 + 12.2 * t, mcz + r * math.sin(a)))
    ramp_path(p, pts, 3, Mix(("cobblestone", 2), ("gravel", 1), ("cobbled_deepslate", 1), scale=0, seed=8),
              VA_ROCK, "stone_stairs")
    # the manor: main hall (x 13..30, z 22..30) and a south wing (x 13..20, z 30..37)
    x0, x1, z0, z1 = mcx - 9, mcx + 8, mcz - 4, mcz + 4
    wx0, wx1, wz0, wz1 = mcx - 9, mcx - 2, mcz + 4, mcz + 9
    for (a0, a1, b0, b1) in ((x0, x1, z0, z1), (wx0, wx1, wz0, wz1)):
        p.put(p.box(a0, 14, b0, a1, 24, b1), VA_WALL)
        p.carve(p.box(a0 + 1, 14, b0 + 1, a1 - 1, 24, b1 - 1))
        p.put(p.box(a0 + 1, 13, b0 + 1, a1 - 1, 13, b1 - 1), blk("dark_oak_planks"))
        p.put(p.box(a0 + 1, 19, b0 + 1, a1 - 1, 19, b1 - 1), blk("dark_oak_planks"))
        for (xx, zz) in ((a0, b0), (a1, b0), (a0, b1), (a1, b1)):
            p.put(p.box(xx, 14, zz, xx, 24, zz), log("dark_oak_log"))
        p.put(p.box(a0, 19, b0, a1, 19, b0) | p.box(a0, 19, b1, a1, 19, b1), log("dark_oak_log", "x"))
        p.put(p.box(a0, 19, b0, a0, 19, b1) | p.box(a1, 19, b0, a1, 19, b1), log("dark_oak_log", "z"))
    p.carve(p.box(wx0 + 1, 14, z1, wx1 - 1, 24, z1))
    top = gable_roof(p, x0, z0, x1, z1, 25, "deepslate_tile_stairs", blk("deepslate_tiles"), ridge="x", pitch=2,
                     gable=VA_WALL, cap=slab("deepslate_tile_slab"))
    gable_roof(p, wx0, z1 + 1, wx1, wz1, 25, "deepslate_tile_stairs", blk("deepslate_tiles"), ridge="z", pitch=2,
               gable=VA_WALL, cap=slab("deepslate_tile_slab"))
    # lancet windows with red glass
    for xx in range(x0 + 3, x1 - 1, 4):
        for yy in (15, 20):
            lancet(p, xx, yy, z0, 2, "x", blk("red_stained_glass"))
            if not (wx0 < xx < wx1):
                lancet(p, xx, yy, z1, 2, "x", blk("red_stained_glass"))
    for zz in (mcz,):
        for yy in (15, 20):
            lancet(p, x1, yy, zz, 2, "z", blk("red_stained_glass"))
            lancet(p, x0, yy, zz, 2, "z", blk("red_stained_glass"))
    for zz in (wz0 + 2,):
        lancet(p, wx1, 15, zz, 2, "z", blk("red_stained_glass"))
        lancet(p, wx0, 20, zz, 2, "z", blk("red_stained_glass"))
    # door where the path arrives (east end of the hall's south face)
    for xx in (x1 - 4, x1 - 3, x1 - 2):
        for yy in (14, 15, 16):
            p.set(xx, yy, z1, AIR)
    p.set(x1 - 3, 17, z1, AIR)
    # chimneys with soul fire
    for (xx, zz) in ((x0 + 3, z0 + 1), (x1 - 2, z0 + 1)):
        p.put(p.box(xx, 20, zz, xx + 1, top + 4, zz + 1), blk("deepslate_bricks"))
        p.set(xx, top + 5, zz, blk("soul_campfire"))
    # towers with tall spires
    for (tx, tz, r, ytop, hs) in ((x1 + 1, z0 - 1, 4.2, 42, 15), (wx0 - 1, wz1 + 1, 3.2, 33, 12)):
        round_tower(p, tx, tz, r, 13, ytop, VA_WALL, floor=blk("dark_oak_planks"), floors=(19, 25, 31, 37))
        p.put(p.ring(tx, tz, r + 0.6, r - 0.4, ytop - 1, ytop), blk("polished_deepslate"))
        cone_roof(p, tx, tz, r + 1.4, ytop + 1, hs, blk("deepslate_tiles"), stairs="deepslate_tile_stairs",
                  tip=blk("lightning_rod", facing_direction=1))
        windows_ring(p, tx, tz, r, 21, 23, 4, blk("red_stained_glass"), phase=0.4)
        windows_ring(p, tx, tz, r, 33, 35, 4, blk("red_stained_glass"), phase=0.0)
        p.spiral_stair(iround(tx), iround(tz), 2 if r > 4 else 1, 14, ytop - 1, "deepslate_brick_stairs",
                       blk("deepslate_bricks"), support=blk("deepslate_bricks"))
        p.set(iround(tx), ytop - 1, iround(tz), blk("soul_lantern", hanging=True))
    # doorways from the hall into the big tower
    for yy in (14, 15, 16):
        p.set(x1, yy, z0 + 1, AIR)
        p.set(x1 + 1, yy, z0 + 1, AIR)
    # interiors: dining hall, library, coffins
    for xx in range(x0 + 3, x1 - 3):
        p.set(xx, 14, mcz, slab("dark_oak_slab", top=True))
        p.set(xx, 14, mcz - 1, stair("dark_oak_stairs", "n") if xx % 2 else AIR)
        p.set(xx, 14, mcz + 1, stair("dark_oak_stairs", "s") if xx % 2 else AIR)
        if xx % 3 == 0:
            p.set(xx, 15, mcz, blk("red_candle", candles=2, lit=True))
    p.put(p.box(x0 + 1, 14, z0 + 1, x0 + 1, 17, z1 - 1), blk("bookshelf"))
    for xx in (x0 + 4, x0 + 9, x1 - 4):
        p.chandelier(xx, 18, mcz, drop=2, soul=False)
    p.put(p.box(x0 + 2, 20, mcz - 1, x1 - 2, 20, mcz + 1), blk("red_carpet"))
    for k, xx in enumerate(range(x0 + 2, x1 - 2, 3)):
        p.set(xx, 20, z0 + 1, blk("dark_oak_planks"))
        p.set(xx, 20, z0 + 2, blk("dark_oak_planks"))
        p.set(xx, 21, z0 + 1, blk("dark_oak_trapdoor", direction=0, open_bit=False, upside_down_bit=False))
        p.set(xx, 21, z0 + 2, blk("dark_oak_trapdoor", direction=0, open_bit=False, upside_down_bit=False))
        if k % 2 == 0:
            p.chest(xx, 20, z1 - 1, "n", loot("vampire"))
    p.set(x1 - 2, 20, mcz, blk("brewing_stand"))
    p.set(x1 - 2, 20, mcz + 1, blk("cauldron"))
    # inner stair between the floors (hall interior, west end)
    for k in range(5):
        p.set(x0 + 2 + k, 14 + k, z1 - 1, stair("dark_oak_stairs", "e"))
        for yy in range(15 + k, 18 + k):
            p.set(x0 + 2 + k, yy, z1 - 1, AIR)
        p.set(x0 + 2 + k, 19, z1 - 1, AIR) if k >= 3 else None
    # crypt inside the crag with a barred gate on the east face
    cr = p.ellipsoid(mcx + 2, 4.5, mcz, 7.5, 3.6, 5.5) & (p.Y >= 1)
    p.put(p.dilate2d(cr, 1) & crag & ~cr, VA_WALL)
    p.carve(cr)
    p.put(p.shift(cr, 0, -1, 0) & (p.Y == 0), blk("polished_deepslate"))
    tun = p.capsule((mcx + 6, 2.2, mcz), (mcx + 22, 2.2, mcz), 1.4) & (p.Y >= 1)
    p.carve(tun)
    for yy in (1, 2, 3):
        for zz in (mcz - 1, mcz, mcz + 1):
            p.set(mcx + 17, yy, zz, blk("iron_bars"))
    p.set(mcx + 17, 1, mcz, AIR)
    p.set(mcx + 17, 2, mcz, AIR)
    for k, xx in enumerate((mcx - 3, mcx, mcx + 3, mcx + 6)):
        for zz in (mcz - 3, mcz + 3):
            if p.empty(xx, 1, zz):
                p.set(xx, 1, zz, blk("dark_oak_planks"))
                p.set(xx + 1, 1, zz, blk("dark_oak_planks"))
                p.set(xx, 2, zz, blk("dark_oak_trapdoor"))
                p.set(xx + 1, 2, zz, blk("skeleton_skull", facing_direction=1))
    p.chest(mcx - 4, 1, mcz, "e", loot("vampire_crypt"))
    for (xx, zz) in ((mcx - 2, mcz), (mcx + 4, mcz)):
        p.set(xx, 1, zz, blk("red_candle", candles=3, lit=True))
    p.set(mcx + 1, 7, mcz, blk("soul_lantern", hanging=True))
    # graveyard below (south-east)
    gx0, gx1, gz0, gz1 = c + 8, c + 22, c + 12, c + 24
    for xx in range(gx0, gx1 + 1):
        for zz in (gz0, gz1):
            if p.empty(xx, 1, zz):
                p.set(xx, 1, zz, blk("iron_bars"))
    for zz in range(gz0, gz1 + 1):
        for xx in (gx0, gx1):
            if p.empty(xx, 1, zz):
                p.set(xx, 1, zz, blk("iron_bars"))
    p.set(gx0, 1, (gz0 + gz1) // 2, AIR)
    for xx in range(gx0 + 2, gx1 - 1, 3):
        for zz in range(gz0 + 2, gz1 - 1, 3):
            if p.empty(xx, 1, zz) and p.empty(xx, 2, zz):
                p.set(xx, 0, zz + 1, blk("coarse_dirt"))
                p.set(xx, 1, zz, blk("mossy_stone_bricks") if (xx + zz) % 2 else blk("cracked_stone_bricks"))
                p.set(xx, 2, zz, slab("stone_brick_slab") if (xx * zz) % 3 else blk("stone_brick_wall"))
    for xx, zz in ((gx0, gz0), (gx1, gz0), (gx0, gz1), (gx1, gz1)):
        p.set(xx, 1, zz, blk("stone_bricks"))
        p.set(xx, 2, zz, blk("stone_brick_wall"))
        p.set(xx, 3, zz, blk("soul_lantern"))
    for i, (xx, zz, h) in enumerate(((c + 4, c + 25, 9), (c + 24, c + 8, 11), (c - 22, c + 16, 10),
                                     (c - 18, c + 24, 8))):
        dead_tree(p, xx, zz, h, salt=i)
    scatter(p, disc, ["deadbush", "short_grass", "fern", "web"], 0.04, salt=4)
    p.marker(mcx + 2, 14, mcz, "lmrace:vampire:2")
    p.marker(mcx - 3, 20, mcz, "lmrace:vampire:1")
    p.marker(mcx + 1, 1, mcz, "lmrace:vampire:2")
    p.marker(gx0 + 4, 1, gz0 + 5, "lmrace:vampire:1")
    p.marker(iround(x1 + 1), 38, iround(z0 - 1), "lmrace:vampire:1")
    p.marker(c, 14, c, "lmsite:vampire")
    return p


# ---------------------------------------------------------------------------
# 7. Centaur Encampment: a striped chieftain's pavilion ringed by bright cone
#    tents, fire pits, a paddock, an archery range and banners.
# ---------------------------------------------------------------------------
TENT_COLORS = [("red_wool", "yellow_wool"), ("blue_wool", "white_wool"), ("green_wool", "yellow_wool"),
               ("orange_wool", "brown_wool"), ("purple_wool", "white_wool"), ("cyan_wool", "white_wool")]
BANNER = {"black": 0, "red": 1, "green": 2, "brown": 3, "blue": 4, "purple": 5, "cyan": 6, "light_gray": 7,
          "gray": 8, "pink": 9, "lime": 10, "yellow": 11, "light_blue": 12, "magenta": 13, "orange": 14, "white": 15}


def build_centaur():
    p = Piece("races/centaur_core", 62, 22, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("grass_block", 8), ("coarse_dirt", 1), scale=3.0, seed=70), height=21)
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    p.put(col_mask(p, np.abs(d - 13.5) < 1.2) & (p.Y == 0), Mix(("grass_path", 4), ("coarse_dirt", 1), scale=0, seed=1))
    p.put(col_mask(p, (np.abs(X2 - c) <= 1) & (Z2 > c + 9)) & (p.Y == 0), blk("grass_path"))
    # chieftain's pavilion
    R = 8.5
    wall = p.ring(c, c, R, R - 1, 1, 3)
    angs = (np.degrees(np.arctan2(p.Z - c, p.X - c)) + 360) % 360
    p.put(wall & ((angs // 15) % 2 == 0), blk("red_wool"))
    p.put(wall & ((angs // 15) % 2 == 1), blk("yellow_wool"))
    roof = p.cone(c, c, R + 1.5, 4, 0.5, 13)
    p.put(roof & ((angs // 15) % 2 == 0), blk("red_wool"))
    p.put(roof & ((angs // 15) % 2 == 1), blk("yellow_wool"))
    p.put(roof & (p.Y == 4), blk("orange_wool"))
    p.carve(p.cone(c, c, R + 0.2, 4, 0.0, 11.8))
    p.put(p.cyl(c, c, R - 1, 0, 0), blk("spruce_planks"))
    p.put(p.cyl(c, c, R - 2, 1, 1), Mix(("red_carpet", 3), ("orange_carpet", 2), ("yellow_carpet", 1), scale=0, seed=3))
    p.fill(c, 1, c, c, 15, c, log("stripped_spruce_log"))
    p.banner(c, 16, c, BANNER["red"], 0)
    for zz in range(c + 6, c + 11):
        for xx in (c - 1, c, c + 1):
            for yy in (1, 2, 3):
                p.set(xx, yy, zz, AIR)
    for i, a, x, z in ring_at(c, c, 5.5, 6, 0.3):
        p.set(iround(x), 6, iround(z), blk("lantern", hanging=True)) if not p.empty(iround(x), 7, iround(z)) else None
    for (ox, oz), it in zip(((-5, -3), (5, -3), (-3, -5), (3, -5), (-6, 1), (6, 1)),
                            ("chest", "chest", "barrel", "lectern", "barrel", "smithing_table")):
        x, z = c + ox, c + oz
        if it == "chest":
            p.chest(x, 1, z, "s", loot("centaur"))
        else:
            p.set(x, 1, z, blk(it))
    p.chandelier(c + 2, 10, c, drop=3) if not p.empty(c + 2, 10, c) else None
    # ring of striped tents with banners at the doors
    for i, a, x, z in ring_at(c, c, 21.5, 6, math.radians(15)):
        cloth, band = TENT_COLORS[i % len(TENT_COLORS)]
        dx, dz = c - x, c - z
        door = ("e" if dx > 0 else "w") if abs(dx) > abs(dz) else ("s" if dz > 0 else "n")
        cone_tent(p, iround(x), iround(z), 3.8, 1, 8, blk(cloth), stripe=blk(band), door=door,
                  pole="spruce_fence")
        bx, bz = iround(x) + DIRV[door][0] * 5, iround(z) + DIRV[door][1] * 5
        col = cloth.replace("_wool", "")
        p.banner(bx + (1 if door in "ns" else 0), 1, bz + (1 if door in "ew" else 0), BANNER.get(col, 15),
                 (i * 3) % 16)
        p.set(iround(x) + 1, 1, iround(z), blk("barrel", facing_direction=1, open_bit=False))
        p.marker(iround(x), 1, iround(z), "lmrace:centaur:1")
    # fire pits with log benches on the path ring
    for i, a, x, z in ring_at(c, c, 13.5, 3, math.radians(30)):
        x, z = iround(x), iround(z)
        p.set(x, 1, z, blk("campfire"))
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p.set(x + dx, 0, z + dz, blk("cobblestone"))
        p.set(x + 3, 1, z, log("spruce_log", "z"))
        p.set(x + 3, 1, z + 1, log("spruce_log", "z"))
        p.set(x - 3, 1, z, log("spruce_log", "z"))
        p.set(x - 3, 1, z - 1, log("spruce_log", "z"))
    # paddock (west)
    px0, px1, pz0, pz1 = c - 27, c - 18, c - 6, c + 6
    for xx in range(px0, px1 + 1):
        for zz in (pz0, pz1):
            p.set(xx, 1, zz, blk("oak_fence"))
    for zz in range(pz0, pz1 + 1):
        for xx in (px0, px1):
            p.set(xx, 1, zz, blk("oak_fence"))
    p.set(px1, 1, c, blk("oak_fence_gate", mc_cardinal_direction="east"))
    for (xx, zz) in ((px0 + 2, pz0 + 2), (px0 + 2, pz0 + 3), (px0 + 3, pz0 + 2), (px1 - 2, pz1 - 2)):
        p.set(xx, 1, zz, blk("hay_block"))
    p.set(px0 + 2, 2, pz0 + 2, blk("hay_block"))
    p.set(px1 - 3, 1, pz0 + 1, blk("cauldron", cauldron_liquid="water", fill_level=6))
    # archery range (east)
    for k, zz in enumerate(range(c - 8, c + 9, 4)):
        p.set(c + 27, 1, zz, blk("hay_block"))
        p.set(c + 27, 2, zz, blk("target"))
        p.set(c + 27, 3, zz, blk("hay_block"))
    for zz in range(c - 9, c + 10):
        p.set(c + 17, 1, zz, blk("spruce_fence") if zz % 3 else blk("spruce_fence_gate", mc_cardinal_direction="east"))
    p.set(c + 18, 1, c - 9, blk("barrel", facing_direction=1, open_bit=False))
    p.chest(c + 18, 1, c + 9, "w", loot("centaur"))
    # weapon rack + grindstone by the pavilion
    p.set(c + 10, 1, c + 6, blk("grindstone", attachment="standing", direction=0))
    p.set(c + 11, 1, c + 6, blk("anvil", mc_cardinal_direction="south"))
    scatter(p, disc & (d > 15), ["short_grass", "short_grass", "dandelion", "poppy", "oxeye_daisy"], 0.1, salt=8)
    p.marker(c, 1, c + 3, "lmrace:centaur:2")
    p.marker(c - 22, 1, c, "lmrace:centaur:1")
    p.marker(c + 21, 1, c, "lmrace:centaur:1")
    p.marker(c, 1, c, "lmsite:centaur")
    return p


# ---------------------------------------------------------------------------
# 8. Minotaur Labyrinth: a round maze of sandstone walls round a columned
#    arena with a giant horned skull; chests wait in dead ends.
# ---------------------------------------------------------------------------
MI_WALL = Mix(("cut_sandstone", 4), ("sandstone", 3), ("smooth_sandstone", 2), ("chiseled_sandstone", 1),
              scale=2.0, seed=81)


def build_minotaur():
    p = Piece("races/minotaur_core", 63, 22, 63)
    c = 31
    disc = site(p, c, c, 31, Mix(("sand", 3), ("coarse_dirt", 2), ("red_sand", 1), ("grass_path", 1),
                                 scale=2.5, seed=80), height=21)
    cell = 3
    N = 21
    o = c - (N * cell) // 2
    cx_of = lambda i: o + i * cell + 1
    inside = lambda i, j: math.hypot(cx_of(i) + 0.5 - c, cx_of(j) + 0.5 - c) < 27.0
    arena = lambda i, j: math.hypot(cx_of(i) + 0.5 - c, cx_of(j) + 0.5 - c) < 8.5
    # walls everywhere inside the circle, then carve the maze
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    wh = 5
    p.put(col_mask(p, d < 28.5) & (p.Y >= 1) & (p.Y <= wh), MI_WALL)
    p.put(col_mask(p, d < 28.5) & (p.Y == 0), Mix(("smooth_sandstone", 3), ("sandstone", 2), ("sand", 1),
                                                   scale=0, seed=2))
    open_cells = set()
    rng = random.Random(p.seed)
    cells = [(i, j) for i in range(N) for j in range(N) if inside(i, j) and not arena(i, j)]
    cs = set(cells)
    start = min(cells, key=lambda ij: (-(cx_of(ij[1])), abs(cx_of(ij[0]) - c)))
    stack = [start]
    seen = {start}

    def carve_cell(i, j):
        x, z = cx_of(i), cx_of(j)
        p.carve(p.box(x, 1, z, x + 1, wh + 2, z + 1))

    def carve_link(a, b):
        (i, j), (k, l) = a, b
        x0, z0 = cx_of(i), cx_of(j)
        x1, z1 = cx_of(k), cx_of(l)
        p.carve(p.box(min(x0, x1), 1, min(z0, z1), max(x0, x1) + 1, wh + 2, max(z0, z1) + 1))

    carve_cell(*start)
    dead_ends = []
    while stack:
        cur = stack[-1]
        nbrs = [(cur[0] + di, cur[1] + dj) for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        nbrs = [n for n in nbrs if n in cs and n not in seen]
        if not nbrs:
            if len([1 for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if (cur[0] + di, cur[1] + dj) in open_cells]) <= 1:
                dead_ends.append(cur)
            stack.pop()
            continue
        nxt = rng.choice(nbrs)
        carve_link(cur, nxt)
        carve_cell(*nxt)
        open_cells.add(cur)
        open_cells.add(nxt)
        seen.add(nxt)
        stack.append(nxt)
    # a few loops so it is not a perfect tree
    for _ in range(14):
        a = rng.choice(cells)
        b = (a[0] + rng.choice((-1, 1)), a[1]) if rng.random() < 0.5 else (a[0], a[1] + rng.choice((-1, 1)))
        if b in cs:
            carve_link(a, b)
    # entrance in the south and the arena
    sx_, sz_ = cx_of(start[0]), cx_of(start[1])
    p.carve(p.box(sx_, 1, sz_, sx_ + 1, wh + 2, p.sz - 1))
    p.carve(col_mask(p, d < 9.0) & (p.Y >= 1))
    for a in (0, 90, 180, 270):
        ar = math.radians(a)
        for k in range(7, 12):
            x, z = iround(c + k * math.cos(ar)), iround(c + k * math.sin(ar))
            p.carve(p.box(x - 1, 1, z - 1, x + 1, wh + 2, z + 1))
    # ruin the wall tops a little and crown the rest
    walls = p.solid_mask() & (p.Y >= 1) & (p.Y <= wh)
    p.carve(walls & (p.Y >= 4) & (p.noise(4.0, 9) > 0.7))
    p.put(p.top_of(walls & p.solid_mask()) & (p.Y == wh), Mix(("chiseled_sandstone", 1), ("cut_sandstone", 3),
                                                              scale=0, seed=10))
    # outer ring wall, taller, with buttresses and crenels
    ring = col_mask(p, (d >= 27.5) & (d < 29.5)) & (p.Y >= 1) & (p.Y <= 8)
    p.put(ring, Mix(("sandstone", 3), ("cut_red_sandstone", 1), ("cut_sandstone", 2), scale=2.0, seed=11))
    p.put(ring & (p.Y == 4), blk("red_sandstone"))
    p.crenellate(ring & (p.Y == 8) & col_mask(p, d >= 28.5), blk("cut_sandstone"), cx=c, cz=c)
    for i, a, x, z in ring_at(c, c, 30, 16, 0.1):
        if 80 < math.degrees(a) % 360 < 100:
            continue
        p.put(p.capsule((x, 1, z), (c + 28.7 * math.cos(a), 7, c + 28.7 * math.sin(a)), 1.0), blk("sandstone"))
    p.carve(p.box(sx_, 1, c + 26, sx_ + 1, 6, p.sz - 1))
    p.put(p.box(sx_ - 1, 7, c + 27, sx_ + 2, 8, c + 29), blk("chiseled_red_sandstone"))
    for side in (sx_ - 2, sx_ + 3):
        p.put(p.capsule((side, 8, c + 28.5), (side + (side - sx_) * 0.6, 13, c + 30), 0.8, 0.4), blk("bone_block"))
    # arena: ringed floor, columns and the horned skull
    p.put(col_mask(p, d < 9.0) & (p.Y == 0), blk("smooth_sandstone"))
    p.put(col_mask(p, np.abs(d - 6.0) < 0.6) & (p.Y == 0), blk("red_sandstone"))
    p.put(col_mask(p, np.abs(d - 3.0) < 0.6) & (p.Y == 0), blk("cut_red_sandstone"))
    for i, a, x, z in ring_at(c, c, 7.5, 8, math.radians(22.5)):
        x, z = iround(x), iround(z)
        p.fill(x, 1, z, x, 6, z, blk("sandstone_wall"))
        p.set(x, 1, z, blk("chiseled_sandstone"))
        p.set(x, 7, z, blk("chiseled_sandstone"))
        p.set(x, 8, z, blk("torch"))
    sk = p.ellipsoid(c, 3.5, c - 2, 2.6, 2.6, 2.2) | p.ellipsoid(c, 2.0, c - 0.5, 1.6, 1.4, 2.6)
    p.put(sk & (p.Y >= 1), blk("bone_block"))
    p.set(c - 1, 3, c - 0 - 0, AIR)
    for side in (-1, 1):
        p.put(p.curve([(c + side * 2.2, 4.5, c - 2), (c + side * 5.0, 5.5, c - 2), (c + side * 6.0, 8.5, c - 1.5),
                       (c + side * 5.0, 11, c - 1)], 0.9, 0.35), blk("bone_block"))
        p.set(c + side, 4, c, blk("magma"))
    p.set(c, 1, c + 2, blk("gold_block"))
    p.chest(c + 2, 1, c + 2, "s", loot("minotaur_arena"))
    # dead ends get treasure, bones or traps of webs
    for k, (i, j) in enumerate(dead_ends[:10]):
        x, z = cx_of(i), cx_of(j)
        if math.hypot(x - c, z - c) < 10:
            continue
        if k % 3 == 0:
            p.chest(x, 1, z, "s", loot("minotaur"))
        elif k % 3 == 1:
            p.set(x, 1, z, blk("bone_block"))
            p.set(x + 1, 1, z, blk("skeleton_skull", facing_direction=1))
        else:
            p.set(x, 1, z, blk("web"))
            p.set(x + 1, 2, z, blk("web"))
    # torches along some corridors (on wall tops)
    tops = np.argwhere(p.top_of(p.solid_mask() & (p.Y >= 1) & (p.Y <= wh)) & col_mask(p, d < 26) & (p.Y == wh))
    for k, (x, y, z) in enumerate(tops):
        if (x * 13 + z * 7) % 41 == 0:
            p.set(x, y + 1, z, blk("torch"))
    scatter(p, disc & (d > 29), ["deadbush", "short_grass"], 0.08, salt=3)
    p.marker(c, 1, c + 4, "lmboss:minotaur")
    p.marker(cx_of(cells[len(cells) // 3][0]), 1, cx_of(cells[len(cells) // 3][1]), "lmrace:minotaur:1")
    p.marker(cx_of(cells[2 * len(cells) // 3][0]), 1, cx_of(cells[2 * len(cells) // 3][1]), "lmrace:minotaur:1")
    p.marker(c, 1, c, "lmsite:minotaur")
    return p


# ---------------------------------------------------------------------------
# 9. Gargoyle Cathedral: a ruined cruciform gothic cathedral with flying
#    buttresses, lancet windows, a rose window, a broken roof and a spired
#    crossing tower full of perches.
# ---------------------------------------------------------------------------
GA_WALL = Mix(("stone_bricks", 5), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 2), ("andesite", 1),
              scale=2.0, seed=91)
GLASS = [blk("blue_stained_glass"), blk("red_stained_glass"), blk("yellow_stained_glass"), blk("purple_stained_glass"),
         blk("light_blue_stained_glass")]


def build_gargoyle():
    p = Piece("races/gargoyle_core", 64, 64, 62)
    c = 31
    disc = site(p, 32, c, 31, Mix(("stone", 2), ("gravel", 1), ("cobblestone", 2), ("grass_block", 3), ("moss_block", 1),
                                  scale=2.2, seed=90))
    cx, cz = 37, c
    nave = (6, cx + 6, cz - 6, cz + 6)
    trans = (cx - 6, cx + 6, cz - 19, cz + 19)
    chancel = (cx + 6, cx + 14, cz - 6, cz + 6)
    H = 15
    for (a0, a1, b0, b1) in (nave, trans, chancel):
        p.put(p.box(a0, 1, b0, a1, H, b1), GA_WALL)
    apse = p.cyl(cx + 14, cz, 6.5, 1, H) & (p.X >= cx + 14)
    p.put(apse, GA_WALL)
    for (a0, a1, b0, b1) in (nave, trans, chancel):
        p.carve(p.box(a0 + 1, 1, b0 + 1, a1 - 1, H, b1 - 1))
    p.carve(p.cyl(cx + 14, cz, 5.5, 1, H) & (p.X >= cx + 13))
    p.carve(p.box(cx - 5, 1, cz - 5, cx + 13, H, cz + 5))
    floor_m = Mix(("polished_andesite", 2), ("stone_bricks", 2), ("mossy_stone_bricks", 1), ("cobblestone", 1),
                  scale=1.2, seed=92)
    for (a0, a1, b0, b1) in (nave, trans, chancel):
        p.put(p.box(a0 + 1, 0, b0 + 1, a1 - 1, 0, b1 - 1), floor_m)
    p.put(p.cyl(cx + 14, cz, 5.5, 0, 0), floor_m)
    # buttresses and flying buttresses along the nave's long walls
    for xx in range(9, cx - 6, 5):
        for side in (-1, 1):
            zw = cz + side * 6
            p.put(p.box(xx, 1, zw + side * 1, xx, 9, zw + side * 3) if side > 0 else
                  p.box(xx, 1, zw - 3, xx, 9, zw - 1), GA_WALL)
            p.put(p.curve([(xx, 9, zw + side * 3), (xx, 12.5, zw + side * 2), (xx, 14.5, zw + side * 0.6)], 0.6),
                  blk("stone_bricks"))
            p.set(xx, 10, zw + side * 3, blk("stone_brick_wall"))
            p.set(xx, 11, zw + side * 3, stair("stone_brick_stairs", "n" if side > 0 else "s"))
    # lancet windows between buttresses
    gi = 0
    for xx in range(11, cx - 6, 5):
        for zw in (cz - 6, cz + 6):
            lancet(p, xx, 4, zw, 6, "x", GLASS[gi % len(GLASS)] if gi % 4 else AIR)
            gi += 1
    for zz in range(cz - 16, cz + 17, 5):
        if abs(zz - cz) < 7:
            continue
        for xw in (cx - 6, cx + 6):
            lancet(p, xw, 4, zz, 6, "z", GLASS[gi % len(GLASS)])
            gi += 1
    for i, a, x, z in ring_at(cx + 14, cz, 6.5, 7, -math.pi / 2):
        if math.cos(a) < 0.1:
            continue
        for yy in range(4, 11):
            p.set(iround(x), yy, iround(z), GLASS[i % len(GLASS)])
    # west front: raised gable with a rose window and a great door
    p.put(p.box(6, 1, cz - 6, 6, 24, cz + 6) & (np.abs(p.Z - cz) <= 30 - p.Y), GA_WALL)
    rose = (p.X == 6) & (((p.Z - cz) ** 2 + (p.Y - 15) ** 2) <= 20)
    p.put(rose, blk("stone_bricks"))
    angr = np.degrees(np.arctan2(p.Y - 15, p.Z - cz)) % 360
    rr = np.sqrt((p.Z - cz) ** 2 + (p.Y - 15) ** 2)
    for k, g in enumerate(GLASS):
        p.put(rose & (rr > 1.2) & (rr < 4.2) & ((angr // 45) % 5 == k) & ((angr % 45) > 7), g)
    p.set(6, 15, cz, blk("gold_block"))
    for zz in (cz - 1, cz, cz + 1):
        for yy in range(1, 7):
            p.set(6, yy, zz, AIR)
    p.set(6, 7, cz, AIR)
    # roof: steep, partly collapsed, ribs left standing
    roof_n = gable_roof(p, 7, cz - 6, cx - 7, cz + 6, H + 1, "deepslate_tile_stairs", blk("deepslate_tiles"),
                        ridge="x", pitch=2, overhang=1)
    gable_roof(p, cx - 6, cz - 19, cx + 6, cz - 7, H + 1, "deepslate_tile_stairs", blk("deepslate_tiles"),
               ridge="z", pitch=2, overhang=1)
    gable_roof(p, cx - 6, cz + 7, cx + 6, cz + 19, H + 1, "deepslate_tile_stairs", blk("deepslate_tiles"),
               ridge="z", pitch=2, overhang=1)
    gable_roof(p, cx + 7, cz - 6, cx + 14, cz + 6, H + 1, "deepslate_tile_stairs", blk("deepslate_tiles"),
               ridge="x", pitch=2, overhang=1)
    holes = (p.noise(5.0, 13) > 0.62) & (p.Y > H) & ~((p.X % 5) == 1)
    tiles = p.solid_mask() & (p.Y > H)
    p.carve(tiles & holes & ~p.box(cx - 6, H, cz - 6, cx + 6, 60, cz + 6))
    # crossing tower with belfry and spire
    p.put(p.box(cx - 6, H, cz - 6, cx + 6, 36, cz + 6), GA_WALL)
    p.carve(p.box(cx - 5, H, cz - 5, cx + 5, 36, cz + 5))
    for side in range(4):
        for k in (-3, 0, 3):
            if side < 2:
                lancet(p, cx + k, 29, cz - 6 if side == 0 else cz + 6, 4, "x", AIR, width=1)
            else:
                lancet(p, cx - 6 if side == 2 else cx + 6, 29, cz + k, 4, "z", AIR, width=1)
    p.put(p.box(cx - 5, 26, cz - 5, cx + 5, 26, cz + 5), blk("spruce_planks"))
    p.put(p.box(cx - 1, 26, cz - 1, cx + 1, 26, cz + 1), AIR)
    p.set(cx, 34, cz, blk("stone_bricks"))
    p.set(cx, 33, cz, blk("bell", attachment="hanging", direction=0))
    p.put(p.box(cx - 6, 36, cz - 6, cx + 6, 37, cz + 6) & ~p.box(cx - 5, 36, cz - 5, cx + 5, 37, cz + 5), GA_WALL)
    p.put(p.box(cx - 5, 36, cz - 5, cx + 5, 36, cz + 5), GA_WALL)
    p.crenellate(p.box(cx - 6, 37, cz - 6, cx + 6, 37, cz + 6) & ~p.box(cx - 5, 37, cz - 5, cx + 5, 37, cz + 5),
                 blk("stone_bricks"))
    cone_roof(p, cx, cz, 5.2, 38, 21, blk("deepslate_tiles"), stairs="deepslate_tile_stairs",
              tip=blk("lightning_rod", facing_direction=1))
    for (px_, pz_) in ((cx - 6, cz - 6), (cx + 6, cz - 6), (cx - 6, cz + 6), (cx + 6, cz + 6)):
        p.put(p.cone(px_, pz_, 1.3, 38, 0.0, 46), blk("stone_bricks"))
        p.put(p.box(px_, 36, pz_, px_, 37, pz_), blk("chiseled_stone_bricks"))
    # gargoyle perches: stair "beasts" jutting from the tower and nave corners
    def perch(x, y, z, out):
        dx, dz = DIRV[out]
        p.set(x + dx, y, z + dz, stair("stone_brick_stairs", OPP[out], upside_down=True))
        p.set(x + 2 * dx, y, z + 2 * dz, stair("stone_brick_stairs", OPP[out]))
        p.set(x + 2 * dx, y + 1, z + 2 * dz, blk("stone_brick_wall"))
    for (x, z) in ((cx - 6, cz - 6), (cx + 6, cz - 6), (cx - 6, cz + 6), (cx + 6, cz + 6)):
        perch(x, 35, z, "n" if z < cz else "s")
        perch(x, 35, z, "w" if x < cx else "e")
    for (x, z, out) in ((6, cz - 6, "w"), (6, cz + 6, "w"), (cx - 6, cz - 19, "n"), (cx + 6, cz + 19, "s"),
                        (cx - 6, cz + 19, "s"), (cx + 6, cz - 19, "n")):
        perch(x, H, z, out)
    # interior: two arcades of columns, pews, altar and rubble
    for xx in range(9, cx - 5, 4):
        for zz in (cz - 3, cz + 3):
            p.fill(xx, 1, zz, xx, H - 1, zz, blk("stone_bricks"))
            p.set(xx, H - 2, zz - 1 if zz < cz else zz + 1, stair("stone_brick_stairs", "s" if zz < cz else "n",
                                                                     upside_down=True))
    for xx in range(9, cx - 7, 2):
        for zz in list(range(cz - 2, cz)) + list(range(cz + 1, cz + 3)):
            if (xx * 7 + zz) % 5:
                p.set(xx, 1, zz, stair("spruce_stairs", "w"))
    p.put(p.box(cx + 11, 1, cz - 2, cx + 13, 1, cz + 2), blk("polished_andesite"))
    p.put(p.box(cx + 12, 2, cz - 1, cx + 12, 2, cz + 1), blk("chiseled_stone_bricks"))
    p.set(cx + 12, 3, cz, blk("gold_block"))
    p.set(cx + 12, 3, cz - 1, blk("candle", candles=3, lit=True))
    p.set(cx + 12, 3, cz + 1, blk("candle", candles=3, lit=True))
    p.chest(cx + 11, 1, cz + 3, "w", loot("gargoyle"))
    p.chest(cx - 4, 27, cz + 4, "w", loot("gargoyle_belfry"))
    for xx in (12, 20, 28):
        p.chandelier(xx, H, cz, drop=3)
    rub = (p.noise(3.0, 14) > 0.72) & (p.Y >= 1) & (p.Y <= 2) & ~p.solid_mask() & \
        (p.box(*([7, 1, cz - 5, cx + 13, 2, cz + 5])) | p.box(cx - 5, 1, cz - 18, cx + 5, 2, cz + 18))
    p.put(rub & (p.Y == 1) | (rub & (p.Y == 2) & p.shift(rub & (p.Y == 1), 0, 1, 0) & (p.noise(2.0, 15) > 0.6)),
          Mix(("cobblestone", 2), ("mossy_cobblestone", 1), ("stone_bricks", 1), scale=0, seed=16))
    p.put((p.noise(2.0, 17) > 0.8) & ~p.solid_mask() & p.shift(p.solid_mask(), 0, -1, 0) &
          p.box(7, 8, cz - 5, cx + 13, H - 1, cz + 5), blk("web"))
    # spiral stair to the belfry inside the crossing tower corner
    p.spiral_stair(cx - 3, cz - 3, 1, 1, 26, "stone_brick_stairs", blk("stone_bricks"), support=blk("stone_bricks"))
    # graveyard crosses and broken statues outside
    for i, a, x, z in ring_at(32, c, 27, 10, 0.2):
        if p.empty(iround(x), 1, iround(z)) and p.empty(iround(x), 2, iround(z)):
            p.set(iround(x), 1, iround(z), blk("cobblestone_wall"))
            p.set(iround(x), 2, iround(z), blk("cobblestone_wall"))
    scatter(p, disc, ["short_grass", "fern", "deadbush"], 0.05, salt=6)
    p.marker(cx, 37, cz - 4, "lmrace:gargoyle:2")
    p.marker(20, 1, cz, "lmrace:gargoyle:2")
    p.marker(cx, 1, cz - 14, "lmrace:gargoyle:1")
    p.marker(cx, 1, cz + 14, "lmrace:gargoyle:1")
    p.marker(cx, 27, cz, "lmrace:gargoyle:1")
    p.marker(cx, 1, cz, "lmsite:gargoyle")
    return p


# ---------------------------------------------------------------------------
# Registry of strongholds
# ---------------------------------------------------------------------------
def biomes_any(*tags):
    return {"any_of": [{"test": "has_biome_tag", "value": t} for t in tags]}


def biomes_all(*tests):
    return {"all_of": list(tests)}


STRONGHOLDS = {
    # race: dict(core builder, wing builder, biome filter, spacing/separation in chunks, dim, title)
    "goblin": dict(core=build_goblin, wings=build_goblin_wings, wing_empty=2, depth=1,
                   biomes=biomes_any("forest", "taiga", "plains", "birch"), spacing=44, separation=14,
                   title="Goblin Warren"),
    "dark_elf": dict(core=build_dark_elf, biomes=biomes_any("roofed", "pale_garden", "taiga", "dappled_forest"),
                     spacing=48, separation=16, title="Dark Elf Citadel"),
    "high_elf": dict(core=build_high_elf, biomes=biomes_any("plains", "meadow", "cherry_grove", "birch",
                                                              "flower_forest"),
                     spacing=52, separation=18, title="High Elf Spire"),
    "wood_elf": dict(core=build_wood_elf, wings=build_wood_elf_wings, wing_empty=1, depth=1,
                     biomes=biomes_any("forest", "birch", "jungle", "taiga", "dappled_forest"),
                     spacing=46, separation=16, title="Wood Elf Treehold"),
    "vampire": dict(core=build_vampire, biomes=biomes_any("roofed", "taiga", "pale_garden", "extreme_hills", "mountains"),
                    spacing=50, separation=18, title="Vampire Manor"),
    "centaur": dict(core=build_centaur, biomes=biomes_any("plains", "savanna", "meadow"), spacing=46, separation=16,
                    title="Centaur Encampment"),
    "minotaur": dict(core=build_minotaur, biomes=biomes_any("savanna", "mesa", "desert", "extreme_hills"),
                     spacing=50, separation=18, title="Minotaur Labyrinth"),
    "gargoyle": dict(core=build_gargoyle, biomes=biomes_any("mountains", "extreme_hills", "stony_peaks", "mesa",
                                                              "meadow"),
                     spacing=50, separation=18, title="Gargoyle Cathedral"),
    "druid": dict(core=build_druid, biomes=biomes_any("forest", "flower_forest", "meadow", "taiga", "swamp",
                                                        "dappled_forest"),
                  spacing=46, separation=16, title="Druid Grove"),
}


# ---------------------------------------------------------------------------
# Worldgen + output
# ---------------------------------------------------------------------------
def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def build(race: str, spec: dict, salt: int):
    core = spec["core"]()
    wings = spec["wings"]() if spec.get("wings") else []
    for piece in [core] + wings:
        piece.save()
    pools = {}
    pools[f"{NS}:race_{race}/core"] = [(core, 1)]
    if wings:
        pools[f"{NS}:race_{race}/wings"] = [(w, 2) for w in wings] + [(None, spec.get("wing_empty", 1))]
    for pid, elems in pools.items():
        els = []
        for piece, w in elems:
            if piece is None:
                els.append({"element": {"element_type": "minecraft:empty_pool_element"}, "weight": w})
            else:
                els.append({"element": {"element_type": "minecraft:single_pool_element", "location": piece.location,
                                        "projection": "rigid"}, "weight": w})
        write_json(WORLDGEN / "template_pools" / f"race_{race}_{pid.rsplit('/', 1)[1]}.json",
                   {"format_version": FORMAT, "minecraft:template_pool": {
                       "description": {"identifier": pid}, "elements": els}})
    nether = spec.get("dim") == "nether"
    js = {
        "description": {"identifier": f"{NS}:race_{race}"},
        "step": "surface_structures",
        "terrain_adaptation": spec.get("terrain", "beard_thin"),
        "start_pool": f"{NS}:race_{race}/core",
        "max_depth": spec.get("depth", 1) if wings else 0,
        "start_height": {"type": "constant", "value": {"absolute": spec.get("start_y", 0)}},
        "max_distance_from_center": 116,
        "biome_filters": spec["biomes"],
    }
    if not nether:
        js["heightmap_projection"] = "world_surface"
    write_json(WORLDGEN / "structures" / f"race_{race}.json", {"format_version": FORMAT, "minecraft:jigsaw": js})
    write_json(WORLDGEN / "structure_sets" / f"race_{race}.json", {"format_version": FORMAT, "minecraft:structure_set": {
        "description": {"identifier": f"{NS}:race_{race}"},
        "placement": {"type": "minecraft:random_spread", "salt": salt, "spacing": spec["spacing"],
                      "separation": spec["separation"], "spread_type": "triangular"},
        "structures": [{"structure": f"{NS}:race_{race}", "weight": 1}]}})
    return core, wings


def main(argv):
    only = set(argv)
    for i, (race, spec) in enumerate(STRONGHOLDS.items()):
        if only and race not in only:
            continue
        core, wings = build(race, spec, 7100 + i)
        print(f"{race:14s} core {core.sx}x{core.sy}x{core.sz}  wings {len(wings)}  "
              f"markers {sum(len(p.entities) for p in [core] + wings)}")


if __name__ == "__main__":
    main(sys.argv[1:])
