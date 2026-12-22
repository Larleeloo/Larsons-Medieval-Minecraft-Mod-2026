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
  packs/BP/worldgen/{structures,template_pools,processors}/race_*.json
  packs/BP/worldgen/structure_sets (placement grids shared with towns and forts, tools/realm_grid.py)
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
from realm_grid import write_grids  # noqa: E402
from stronghold_kit import (AIR, BP, COVER_MARK, DIRV, NS, OPP, VOID, Mix, Piece, blk, log, slab,  # noqa: E402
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
# 1. Goblin Warren: tunnels and dens inside a colossal goblin head of mud and
#    moss (you walk in through the grin), crooked stilt lookouts, a spiked
#    palisade, patchwork tents, skull totems and junk heaps.
# ---------------------------------------------------------------------------
GOB_GROUND = Mix(("coarse_dirt", 4), ("podzol", 3), ("grass_path", 2), ("grass_block", 3), ("dirt_with_roots", 1),
                 scale=3.0, seed=1)
GOB_EARTH = Mix(("grass_block", 6), ("moss_block", 2), ("podzol", 2), ("coarse_dirt", 2), ("mossy_cobblestone", 1),
                scale=2.5, seed=2)


def stilt_lookout(p: Piece, cx, cz, y0, h, salt=0, roof="planks"):
    """Crooked goblin lookout: leaning log stilts and a railed plank deck
    under a patched plank roof, a straw hat or a striped canopy."""
    rng = random.Random(p.seed + salt)
    lean = (rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2))
    for sx_, sz_ in ((-2, -2), (2, -2), (2, 2), (-2, 2)):
        top = (cx + sx_ + lean[0], y0 + h, cz + sz_ + lean[1])
        bot = (cx + sx_ * 1.4, y0, cz + sz_ * 1.4)
        p.put(p.capsule(bot, top, 0.55), log("spruce_log"))
    yd = y0 + h
    dx, dz = int(round(cx + lean[0])), int(round(cz + lean[1]))
    p.fill(dx - 3, yd, dz - 3, dx + 3, yd, dz + 3, Mix(("spruce_planks", 4), ("dark_oak_planks", 1), scale=0, seed=salt))
    for x in range(dx - 3, dx + 4):
        for z in (dz - 3, dz + 3):
            p.set(x, yd + 1, z, blk("spruce_fence"))
    for z in range(dz - 2, dz + 3):
        for x in (dx - 3, dx + 3):
            p.set(x, yd + 1, z, blk("spruce_fence"))
    for x, z in ((dx - 3, dz - 3), (dx + 3, dz - 3), (dx + 3, dz + 3), (dx - 3, dz + 3)):
        for y in range(yd + 1, yd + 4):
            p.set(x, y, z, log("spruce_log"))
    if roof == "straw":
        cap = p.cone(dx, dz, 5.6, yd + 4, 0.5, yd + 11)
        p.put(cap, Mix(("hay_block", 5), ("brown_wool", 1), scale=0, seed=salt))
        p.carve(p.cone(dx, dz, 4.0, yd + 4, 0.0, yd + 8))
        peak = yd + 12
    elif roof == "canopy":
        cap = p.cone(dx, dz, 5.2, yd + 4, 1.0, yd + 8)
        slices = (np.floor((p.ang(dx, dz) + math.pi) / (math.pi / 6)).astype(int) % 2) == 0
        p.put(cap, blk("red_wool"))
        p.put(cap & slices, blk("yellow_wool"))
        p.carve(p.cone(dx, dz, 4.2, yd + 4, 0.0, yd + 7))
        peak = yd + 9
    else:
        cap = np.zeros(p.g.shape, dtype=bool)
        for k in range(5):
            r = 4 - k
            cap |= p.box(dx - r, yd + 4 + k, dz - r, dx + r, yd + 4 + k, dz + r)
        p.put(cap, Mix(("spruce_planks", 3), ("dark_oak_planks", 2), ("mossy_cobblestone", 1), scale=0, seed=salt))
        p.roof_stairs(cap, "spruce_stairs")
        peak = yd + 9
    p.set(dx, peak, dz, blk("spruce_fence"))
    p.set(dx, peak + 1, dz, blk("skeleton_skull", facing_direction=1))
    p.set(dx, yd + 3, dz, blk("iron_chain"))
    p.set(dx, yd + 2, dz, blk("lantern", hanging=True))
    p.set(dx + 1, yd + 1, dz - 1, blk("barrel", facing_direction=1, open_bit=False))
    return dx, yd, dz


def plank_bridge(p: Piece, a, b, sag=2.0):
    """Sagging plank bridge between two lookout decks; opens their railings."""
    (ax, ay, az), (bx, by, bz) = a, b
    steps = int(max(abs(bx - ax), abs(bz - az)))
    for i in range(3, steps - 2):
        t = i / steps
        x, z = iround(ax + (bx - ax) * t), iround(az + (bz - az) * t)
        y = iround(ay + (by - ay) * t - sag * math.sin(math.pi * t))
        for ox, oz in ((0, 0), (1, 0) if abs(bz - az) > abs(bx - ax) else (0, 1)):
            if p.empty(x + ox, y, z + oz):
                p.set(x + ox, y, z + oz, slab("spruce_slab", top=True))
            for k in (1, 2):
                if "fence" in (p.name_at(x + ox, y + k, z + oz) or ""):
                    p.set(x + ox, y + k, z + oz, AIR)


GOB_SKIN = Mix(("lime_terracotta", 4), ("moss_block", 3), ("green_terracotta", 3), ("mossy_cobblestone", 1),
               scale=2.2, seed=3)
GOB_BROW = Mix(("green_terracotta", 4), ("mossy_cobblestone", 1), ("moss_block", 1), scale=0, seed=4)
GOB_DUG = Mix(("packed_mud", 2), ("dirt", 3), ("dirt_with_roots", 1), ("cobblestone", 1), scale=1.5, seed=8)


def goblin_ear(p: Piece, base, tip, width, skin, inner):
    """Long pointed ear: a tapering blade in the x-y plane, cupped in front."""
    (bx, by, bz), (tx, ty, tz) = base, tip
    ax, ay = tx - bx, ty - by
    ll = math.hypot(ax, ay)
    t = ((p.X - bx) * ax + (p.Y - by) * ay) / (ll * ll)
    q = np.abs((p.X - bx) * ay - (p.Y - by) * ax) / ll
    w = width * np.clip(1 - np.clip(t, 0, 1), 0, 1) ** 0.75 + 0.3
    zc = bz + t * (tz - bz)
    blade = (t >= -0.15) & (t <= 1) & (q <= w) & (np.abs(p.Z - zc) <= 1.1 + 0.6 * (1 - t))
    p.put(blade, skin)
    front = blade & ~p.shift(blade, 0, 0, -1)
    p.put(front & (q <= w * 0.5) & (t > 0.08) & (t < 0.8), inner)


def build_goblin():
    p = Piece("races/goblin_core", 60, 46, 60)
    c = 30
    disc = site(p, c, c, 29, GOB_GROUND)
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    # the warren is dug into a colossal goblin head of mud and moss that glares south
    n = p.noise(3.0, 5)
    skull = p.ellipsoid(c, 7.0, c - 1, 14.5 + n, 14.5 + n, 14.0 + n)
    jaw = p.ellipsoid(c, 2.5, c + 5, 11.5, 6.5, 11.0)
    head = (skull | jaw) & (p.Y >= 1)
    p.put(head, blk("dirt"))
    skin = p.shell(head, 2)
    p.put(skin, GOB_SKIN)
    # overgrown scalp: the back of the head is a grassy hillock
    p.put(p.top_of(head) & ((p.Y >= 15) | (p.Z < c - 2)), GOB_EARTH)
    skirt = p.heightfield(5.0 * np.clip(1 - (d - 12) / 9, 0, 1) * (0.5 + p.noise2(4.0, 2))) & (p.Y >= 1)
    p.put(skirt & (p.Z < c + 4) & ~head & col_mask(p, d < 22), GOB_EARTH)

    # warren: central hall, side dens, tunnels to four entrances
    hall = p.ellipsoid(c, 1.5, c, 8.5, 7.0, 8.5) & (p.Y >= 1)
    dens = [(c + 9, c - 7, 4.5), (c - 9, c - 6, 4.0), (c - 8, c + 6, 3.6), (c + 8, c + 6, 3.6)]
    rooms = hall.copy()
    for dx, dz, r in dens:
        rooms |= p.ellipsoid(dx, 1.0, dz, r, 3.6, r) & (p.Y >= 1)
    tunnels = np.zeros(p.g.shape, dtype=bool)
    for a in (0, 180, 270):
        ex, ez = c + 26 * math.cos(math.radians(a)), c + 26 * math.sin(math.radians(a))
        tunnels |= p.curve([(c, 2.2, c), ((c + ex) / 2 + 3 * math.sin(math.radians(a)), 2.2,
                                          (c + ez) / 2 + 3 * math.cos(math.radians(a))), (ex, 2.2, ez)], 1.7)
    for dx, dz, r in dens:
        tunnels |= p.capsule((c, 2.0, c), (dx, 2.0, dz), 1.5)
    # the grin: a wide mouth that is also the front gate
    gx = np.abs(p.X - c)
    maw = (gx <= 8) & (p.Y >= 1) & (p.Y <= 5.6 - 0.02 * gx ** 2) & (p.Y >= 0.045 * gx ** 2 - 0.4) & (p.Z >= c + 6)
    # the loft behind the eyes, reached by a stair from the hall
    loft = p.ellipsoid(c - 1, 9.4, c + 4.5, 9.5, 5.2, 6.0) & (p.Y >= 10)
    cav = (rooms | tunnels | maw) & (p.Y >= 1)
    near = p.dilate2d(cav, 1) | p.shift(cav, 0, 1, 0) | p.dilate2d(loft, 1) | p.shift(loft, 0, 1, 0) | p.shift(loft, 0, -1, 0)
    p.put(near & ~cav & ~loft & head & ~skin, GOB_DUG)
    p.carve(cav | loft)
    p.put(p.shift(loft, 0, -1, 0) & (p.Y == 9), Mix(("spruce_planks", 3), ("dark_oak_planks", 1), scale=0, seed=6))
    p.put(p.shift(cav, 0, -1, 0) & (p.Y == 0) & col_mask(p, d < 24), Mix(("coarse_dirt", 3), ("grass_path", 2),
                                                                        ("packed_mud", 1), scale=0, seed=9))
    # gums, tongue and teeth
    lips = p.dilate2d(maw, 1) | p.shift(maw, 0, 1, 0)
    p.put(lips & ~maw & head & (p.Z >= c + 9), Mix(("red_terracotta", 3), ("brown_terracotta", 1), scale=0, seed=10))
    for z in range(c + 8, c + 25):
        for x in range(c - 1, c + 2):
            p.set(x, 0, z, blk("pink_terracotta") if x == c else blk("red_terracotta"))
    lip_z = {}
    for x in range(c - 8, c + 9):
        zs = np.argwhere(head[x, 5, :])
        lip_z[x] = int(zs.max()) if len(zs) else c + 13
    for x in range(c - 7, c + 8):
        off = abs(x - c)
        zf = lip_z[x] - 1
        roof_y = int(5.6 - 0.02 * off * off)
        if off % 2 == 0 and off != 0:
            for y in range(roof_y - (1 if off != 4 else 2), roof_y + 1):
                p.set(x, y, zf, blk("bone_block"))
        if off == 5:
            low = int(max(1, 0.045 * off * off - 0.4)) if off > 5 else 1
            for y in range(low, low + 3):
                p.set(x, y, zf, blk("bone_block"))
            p.set(x, low + 3, zf, blk("calcite"))
    # brow, eyes, hooked nose with a wart
    for s in (-1, 1):
        ex, ey, ez = c + s * 5.5, 11.5, c + 11.0
        socket = p.ellipsoid(ex, ey, ez + 1.0, 3.6, 2.9, 4.0) & (p.Z >= c + 8)
        p.put(socket & (head | (p.Z >= c + 9)), AIR)
        ball = p.ellipsoid(ex, ey, ez - 0.4, 3.4, 2.7, 2.2)
        p.put(ball, blk("ochre_froglight"))
        pupil = p.ellipsoid(ex - s * 0.6, ey, ez + 1.4, 0.9, 1.6, 1.2)
        p.put(pupil & ball, blk("black_concrete"))
        p.put(p.curve([(c + s * 11.5, 16.0, c + 7.5), (c + s * 6, 14.8, c + 12.5), (c + s * 0.8, 12.6, c + 14.2)], 1.9, 1.5),
              GOB_BROW)
        # cheeks push the grin up
        p.put(p.ellipsoid(c + s * 9.5, 6.5, c + 9.5, 3.2, 2.4, 3.0) & ~maw, GOB_SKIN)
        goblin_ear(p, (c + s * 12.5, 9.5, c + 2), (c + s * 27.5, 18.0, c - 3), 4.4, GOB_SKIN,
                   Mix(("pink_terracotta", 2), ("brown_terracotta", 1), scale=0, seed=11))
    nose = p.curve([(c, 12.0, c + 12), (c, 10.6, c + 17), (c, 8.6, c + 20), (c, 6.9, c + 19.6)], 2.3, 1.3)
    p.put(nose, Mix(("lime_terracotta", 5), ("lime_wool", 1), scale=0, seed=12))
    p.put(p.bottom_of(nose), blk("green_terracotta"))
    p.put(p.sphere(c + 2, 10.6, c + 17.6, 1.0), blk("red_terracotta"))
    # gold rings through the left ear
    for (x, yy) in ((c - 19, 9), (c - 22, 12)):
        for y in range(yy, yy + 4):
            if p.empty(x, y, c - 1):
                p.set(x, y, c - 1, blk("iron_chain"))
        p.set(x, yy - 1, c - 1, blk("gold_block"))
    # ragged red mohawk along the crown
    for z in range(c - 13, c + 8):
        t = (z - (c - 13)) / 20
        hgt = 2.2 + 3.4 * math.sin(math.pi * t) + 1.4 * ((z * 7) % 3)
        base = max([y for y in range(1, 28) if head[c, y, z]] or [0])
        if not base:
            continue
        for x in (c - 1, c):
            for y in range(base, int(base + hgt) + 1):
                p.set(x, y, z, blk(("red_wool", "red_wool", "orange_wool", "red_terracotta")[(x + y * 3 + z * 5) % 4]))

    # timber props along the hall (posts + beams)
    for a in range(0, 360, 30):
        x, z = iround(c + 7.5 * math.cos(math.radians(a))), iround(c + 7.5 * math.sin(math.radians(a)))
        if abs(x - c) < 2 and z > c:
            continue  # keep the way in from the mouth open
        for y in range(1, 6):
            if cav[x, y, z]:
                p.set(x, y, z, log("spruce_log"))
    for k in range(-7, 8):
        for y in (6, 7):
            if cav[c + k, y, c]:
                p.set(c + k, y, c, log("spruce_log", "x"))
            if cav[c, y, c + k]:
                p.set(c, y, c + k, log("spruce_log", "z"))
    # hanging roots and lanterns from the ceilings
    ceil = p.top_of(cav | loft) & p.shift(p.solid_mask(), 0, -1, 0) & col_mask(p, d < 13)
    for x, y, z in np.argwhere(ceil & (p.Y >= 3)):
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
    for s in (-1, 1):
        p.set(tx + s, 2, tz - 1, blk("bone_block"))
        p.set(tx + s, 3, tz - 1, blk("skeleton_skull", facing_direction=1))
    p.set(tx, 2, tz - 1, blk("gold_block"))
    p.chest(tx + 2, 1, tz, "s", loot("goblin"))
    p.chest(c - 6, 1, c - 3, "e", loot("goblin"))
    for x, z in ((c + 6, c + 3), (c - 5, c - 4), (c + 4, c - 5)):
        p.set(x, 1, z, blk("barrel", facing_direction=1, open_bit=False))
    p.set(c + 6, 2, c + 3, blk("hay_block"))
    for dx, dz, r in dens:
        p.set(int(dx), 1, int(dz), blk("hay_block"))
        p.chest(int(dx) + 1, 1, int(dz), "w", loot("goblin"))
        p.set(int(dx) - 1, 1, int(dz) + 1, blk("web"))
        p.set(int(dx), 1, int(dz) + 1, blk("bone_block"))
        p.marker(int(dx) - 1, 1, int(dz) - 1, "lmrace:goblin:2")
    # the chief's loft behind the eyes: the hoard, a rug and a look out over the yard
    p.spiral_stair(c - 5, c + 2, 1, 1, 10, "spruce_stairs", blk("spruce_planks"), support=blk("spruce_planks"),
                   core=log("spruce_log"))
    p.chest(c + 4, 10, c + 3, "w", loot("goblin_hoard"))
    for dx, dz, b in ((5, 2, "gold_block"), (5, 3, "raw_gold_block"), (4, 1, "raw_gold_block"), (4, 2, "gold_block")):
        p.set(c + dx, 10, c + dz, blk(b))
    p.set(c + 5, 11, c + 2, blk("raw_gold_block"))
    for x in range(c, c + 3):
        for z in range(c + 4, c + 7):
            p.set(x, 10, z, blk("purple_carpet") if (x + z) % 2 else blk("yellow_carpet"))
    p.marker(c + 1, 10, c + 5, "lmrace:goblin:2")

    # lookouts behind the ears, with a plank bridge round the back of the head
    tops = []
    for (x, z, h, s, roof) in ((c - 17, c - 13, 13, 2, "straw"), (c + 1, c - 20, 10, 1, "planks"),
                               (c + 18, c - 12, 16, 3, "canopy")):
        tops.append(stilt_lookout(p, x, z, 1, h, salt=s, roof=roof))
    plank_bridge(p, tops[0], tops[1])
    plank_bridge(p, tops[1], tops[2])
    # spiked palisade with four gates, skull totems at the gates
    gates = tuple(math.radians(a) for a in (0, 90, 180, 270))
    palisade(p, c, c, 25.5, 1, log("spruce_log"), gates=gates, spike=blk("pointed_dripstone",
                                                                          dripstone_thickness="tip", hanging=False))
    for g in gates:
        for side in (-0.2, 0.2):
            x, z = iround(c + 25.5 * math.cos(g + side)), iround(c + 25.5 * math.sin(g + side))
            skull_totem(p, x, z, 1, h=4, base=blk("bone_block"))
    # patchwork tents and junk heaps between the palisade and the head
    for a, cols in ((118, ("purple_wool", "yellow_wool")), (152, ("orange_wool", "lime_wool")),
                    (205, ("red_wool", "brown_wool")), (20, ("lime_wool", "purple_wool"))):
        x, z = iround(c + 20.5 * math.cos(math.radians(a))), iround(c + 20.5 * math.sin(math.radians(a)))
        cone_tent(p, x, z, 2.7, 1, 5, Mix((cols[0], 3), (cols[1], 2), scale=0, seed=a), trim=blk("brown_wool"),
                  door={118: "n", 152: "e", 205: "e", 20: "w"}[a])
        p.marker(x, 1, z, "lmrace:goblin:1")
    for a in (38, 245, 345):
        x, z = c + 21 * math.cos(math.radians(a)), c + 21 * math.sin(math.radians(a))
        p.put(p.ellipsoid(x, 0.5, z, 2.2, 1.6, 2.2) & (p.Y >= 1), Mix(("coarse_dirt", 2), ("cobblestone", 1),
                                                                    ("bone_block", 1), scale=0, seed=a))
        p.set(int(x), 3, int(z), blk("skeleton_skull", facing_direction=1))
    # the stew pot: a tub of something green over the fire
    kx, kz = c + 9, c + 18
    p.put(p.cyl(kx, kz, 2.4, 1, 3), blk("polished_blackstone"))
    p.put(p.cyl(kx, kz, 1.5, 2, 3), blk("verdant_froglight"))
    for ox, oz in ((3, 0), (-3, 0), (0, 3), (0, -3)):
        p.set(kx + ox, 1, kz + oz, blk("campfire"))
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
    stilt_lookout(p, 11, 13, 1, 11, salt=5, roof="canopy")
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
    for a, cols in ((0, ("orange_wool", "yellow_wool")), (120, ("lime_wool", "purple_wool")),
                    (240, ("red_wool", "brown_wool"))):
        x = int(round(12 + 7 * math.cos(math.radians(a + 30))))
        z = int(round(12 + 7 * math.sin(math.radians(a + 30))))
        door = "w" if math.cos(math.radians(a + 30)) > 0.5 else ("e" if math.cos(math.radians(a + 30)) < -0.5 else
                                                                 ("n" if math.sin(math.radians(a + 30)) > 0 else "s"))
        cone_tent(p, x, z, 2.6, 1, 5, Mix((cols[0], 3), (cols[1], 2), scale=0, seed=a), trim=blk("brown_wool"), door=door)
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
# 10. Serpent Temple: a mossy stepped pyramid in a moat, its great stair
#     flanked by scaled serpent balustrades ending in fanged heads, with a
#     coiled serpent on the summit shrine and an idol chamber inside.
# ---------------------------------------------------------------------------
SE_STONE = Mix(("mossy_stone_bricks", 4), ("stone_bricks", 2), ("cracked_stone_bricks", 1), ("mossy_cobblestone", 2),
               scale=2.0, seed=101)
SE_SCALE = Mix(("green_terracotta", 3), ("lime_terracotta", 2), ("moss_block", 1), ("green_concrete", 1),
               scale=1.2, seed=102)
VINE_BITS = {"s": 1, "w": 2, "n": 4, "e": 8}


def add_vines(p: Piece, mask_surface, chance, salt=0, max_len=4):
    """Hang vines down air cells beside solid walls in mask_surface."""
    rng = random.Random(p.seed + salt)
    solid = p.solid_mask()
    for x, y, z in np.argwhere(mask_surface):
        if rng.random() > chance:
            continue
        for d, (dx, dz) in DIRV.items():
            nx, nz = x + dx, z + dz
            if not (0 <= nx < p.sx and 0 <= nz < p.sz) or not p.empty(nx, y, nz):
                continue
            # vine at (nx, y, nz) attached to the wall on side OPP[d]
            L = rng.randint(1, max_len)
            for k in range(L):
                if y - k < 1 or not p.empty(nx, y - k, nz) or not solid[x, y - k, z]:
                    break
                p.set(nx, y - k, nz, blk("vine", vine_direction_bits=VINE_BITS[OPP[d]]))
            break


def build_giant_snake():
    p = Piece("races/giant_snake_core", 64, 40, 64)
    c = 32
    disc = site(p, c, c, 31, Mix(("grass_block", 4), ("moss_block", 2), ("podzol", 2), ("mud", 1), ("coarse_dirt", 1),
                                 scale=2.4, seed=100))
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    # moat with a stone rim and a causeway in the south
    moat = (d > 24.0) & (d < 27.5) & ~((np.abs(X2 - c) <= 3) & (Z2 > c))
    p.put(col_mask(p, moat) & (p.Y == 0), blk("water"))
    p.put(col_mask(p, (d > 23.0) & (d <= 24.0)) & (p.Y == 1), Mix(("mossy_stone_bricks", 2), ("mossy_cobblestone", 1),
                                                                   scale=0, seed=3))
    p.put(col_mask(p, (np.abs(X2 - c) <= 3) & (Z2 > c + 22)) & (p.Y == 0), Mix(("mossy_stone_bricks", 2),
                                                                                  ("stone_bricks", 1), scale=0, seed=4))
    p.put(col_mask(p, moat & (p.noise2(3.0, 5) > 0.7)) & (p.Y == 1), blk("waterlily"), only="empty")
    # pyramid: six tiers, three high, three set back
    tiers = 6
    for t in range(tiers):
        hs = 18 - 3 * t
        y0, y1 = 1 + 3 * t, 3 + 3 * t
        p.put(p.box(c - hs, y0, c - hs, c + hs, y1, c + hs), SE_STONE)
        p.put(p.box(c - hs, y1, c - hs, c + hs, y1, c + hs) & ~p.box(c - hs + 1, y1, c - hs + 1, c + hs - 1, y1, c + hs - 1),
              Mix(("chiseled_stone_bricks", 1), ("mossy_stone_bricks", 2), scale=0, seed=t))
        for (xx, zz) in ((c - hs, c - hs), (c + hs, c - hs), (c - hs, c + hs), (c + hs, c + hs)):
            if t % 2 == 0:
                p.set(xx, y1 + 1, zz, blk("campfire"))
    top_y = 3 * tiers
    # summit shrine
    p.put(p.box(c - 3, top_y + 1, c - 3, c + 3, top_y + 5, c + 3), SE_STONE)
    p.carve(p.box(c - 2, top_y + 1, c - 2, c + 2, top_y + 4, c + 2))
    for xx in (c - 1, c, c + 1):
        for yy in range(top_y + 1, top_y + 4):
            p.set(xx, yy, c + 3, AIR)
    for k in range(3):
        p.put(p.box(c - 3 + k, top_y + 6 + k, c - 3 + k, c + 3 - k, top_y + 6 + k, c + 3 - k), SE_STONE)
    p.set(c, top_y + 1, c, blk("gold_block"))
    p.set(c, top_y + 2, c, blk("emerald_block"))
    p.chest(c - 2, top_y + 1, c - 2, "s", loot("serpent_shrine"))
    # coiled serpent on the roof
    coil = []
    for i in range(36):
        t = i / 35
        a = t * 2.6 * 2 * math.pi
        r = 3.2 - 1.6 * t
        coil.append((c + r * math.cos(a), top_y + 9 + 7 * t, c + r * math.sin(a)))
    p.put(p.curve(coil[::3], 1.1, 0.8, steps_per=4), SE_SCALE)
    hx, hy, hz = coil[-1]
    p.put(p.ellipsoid(hx, hy + 1, hz + 1.2, 1.4, 1.2, 2.0), SE_SCALE)
    p.set(iround(hx - 1), iround(hy + 1), iround(hz + 2), blk("gold_block"))
    p.set(iround(hx + 1), iround(hy + 1), iround(hz + 2), blk("gold_block"))
    # the great stair on the south face
    for k in range(top_y + 1):
        z = c + 18 + 1 - k
        y = k
        if y < 1:
            continue
        p.put(p.box(c - 2, y, z, c + 2, y, z), stair("stone_brick_stairs", "n"))
        p.put(p.box(c - 2, 1, z, c + 2, y - 1, z), SE_STONE)
        p.carve(p.box(c - 2, y + 1, z, c + 2, y + 4, z) & ~p.box(c - 3, top_y + 1, c - 3, c + 3, top_y + 9, c + 3))
    # serpent balustrades down both sides, ending in fanged heads
    for side in (-1, 1):
        xs = c + side * 3.5
        body = [(xs, top_y + 1.5, c + 3), (xs, top_y * 0.66 + 1, c + 9.5), (xs, top_y * 0.33 + 1, c + 15.5),
                (xs, 2.0, c + 20.5), (xs + side * 0.5, 2.2, c + 23.5)]
        p.put(p.curve(body, 1.3, 1.1, steps_per=5), SE_SCALE)
        p.put(p.curve(body, 0.6, 0.5, steps_per=5) & (p.Y >= 1), Mix(("lime_terracotta", 1), ("yellow_terracotta", 1),
                                                                    scale=0, seed=side + 7), only="solid")
        hx, hz = xs + side * 0.5, c + 26
        head = p.ellipsoid(hx, 3.0, hz, 2.4, 2.0, 3.2) & (p.Y >= 1)
        p.put(head, SE_SCALE)
        jaw = p.box(iround(hx) - 2, 2, iround(hz) + 1, iround(hx) + 2, 3, iround(hz) + 4)
        p.carve(jaw & head)
        p.put(p.ellipsoid(hx, 1.6, hz + 0.6, 2.2, 0.8, 3.0) & (p.Y >= 1), SE_SCALE)
        for fx in (-1, 1):
            p.set(iround(hx) + fx, 3, iround(hz) + 3, blk("pointed_dripstone", dripstone_thickness="tip", hanging=True))
        p.set(iround(hx) - 1, 4, iround(hz) + 2, blk("gold_block"))
        p.set(iround(hx) + 1, 4, iround(hz) + 2, blk("gold_block"))
        p.set(iround(hx), 2, iround(hz) + 3, blk("red_carpet"))
    # idol chamber inside, entered from the stair's third landing
    p.carve(p.box(c - 5, 4, c - 4, c + 5, 9, c + 6))
    p.put(p.box(c - 5, 3, c - 4, c + 5, 3, c + 6), Mix(("polished_andesite", 1), ("mossy_stone_bricks", 2),
                                                       scale=0, seed=9))
    for zz in range(c + 6, c + 13):
        for xx in (c - 1, c, c + 1):
            for yy in (4, 5, 6):
                if p.name_at(xx, yy, zz) and "stairs" not in p.name_at(xx, yy, zz):
                    p.set(xx, yy, zz, AIR)
    idol = p.curve([(c, 4, c - 2), (c + 1.5, 6, c - 2.5), (c - 1.2, 7.5, c - 2), (c, 9, c - 2.5)], 0.9, 0.6)
    p.put(idol, SE_SCALE)
    p.set(c, 9, c - 3, blk("emerald_block"))
    for (xx, zz) in ((c - 4, c - 3), (c + 4, c - 3), (c - 4, c + 5), (c + 4, c + 5)):
        p.fill(xx, 4, zz, xx, 9, zz, blk("chiseled_stone_bricks"))
        p.set(xx + (1 if xx < c else -1), 8, zz, blk("lantern", hanging=False) if False else AIR)
    p.chest(c - 3, 4, c - 3, "e", loot("serpent"))
    p.chest(c + 3, 4, c - 3, "w", loot("serpent"))
    p.set(c - 2, 4, c + 4, blk("gold_block"))
    p.set(c + 2, 4, c + 4, blk("raw_gold_block"))
    for xx in range(c - 4, c + 5, 2):
        p.set(xx, 9, c + 1, blk("lantern", hanging=True))
    # jungle growth: vines down the tiers, bushes and ferns
    add_vines(p, p.solid_mask() & (p.Y >= 3) & col_mask(p, d < 26), 0.08, salt=1, max_len=3)
    for i, a, x, z in ring_at(c, c, 21.5, 9, 0.4):
        if math.sin(a) > 0.8:
            continue
        p.put(p.ellipsoid(x, 1.5, z, 1.8, 1.4, 1.8) & (p.Y >= 1), Mix(("jungle_leaves", 3), ("oak_leaves", 1),
                                                                    scale=0, seed=i), only="empty")
    for i, a, x, z in ring_at(c, c, 29.5, 6, 0.9):
        if math.sin(a) > 0.85:
            continue
        p.put(p.curve([(x, 0, z), (x + 0.5, 7, z), (x - 0.5, 12, z + 0.5)], 0.8, 0.6), log("jungle_log"))
        p.put(p.ellipsoid(x - 0.5, 12.5, z + 0.5, 3.6, 2.2, 3.6), Mix(("jungle_leaves", 3), ("oak_leaves", 1), scale=0,
                                                                      seed=i + 20), only="empty")
    scatter(p, disc & (d > 19) & (d < 23.5), ["fern", "short_grass", "fern", "red_mushroom"], 0.2, salt=2)
    p.marker(c, 4, c + 1, "lmrace:giant_snake:2")
    p.marker(c, top_y + 1, c + 1, "lmrace:giant_snake:1")
    p.marker(c + 8, 1, c + 21, "lmrace:giant_snake:1")
    p.marker(c - 8, 1, c + 21, "lmrace:giant_snake:1")
    p.marker(c, 1, c, "lmsite:giant_snake")
    return p


# ---------------------------------------------------------------------------
# 11. Harpy Aerie: four jagged rock pinnacles of different heights crowned
#     with giant twig nests and eggs, linked by sagging rope bridges.
# ---------------------------------------------------------------------------
HA_ROCK = Mix(("stone", 4), ("andesite", 3), ("tuff", 2), ("diorite", 1), ("calcite", 1), ("cobblestone", 1),
              scale=2.0, seed=111)


def pinnacle(p: Piece, x, z, h, r0, salt=0):
    """Jagged rock pinnacle: a noisy tapered column with ledges."""
    rng = random.Random(p.seed + salt)
    lean = (rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5))
    pts = [(x, 0, z), (x + lean[0] * 0.3, h * 0.4, z + lean[1] * 0.3), (x + lean[0], h, z + lean[1])]
    col = p.curve(pts, r0, r0 * 0.55, steps_per=6)
    rough = p.dilate2d(col, 1) & (p.noise(2.0, 30 + salt) > 0.55) & (p.Y <= h)
    p.put(col | rough, HA_ROCK)
    p.carve(col & (p.noise(2.5, 40 + salt) > 0.82) & (p.Y > 2) & (p.Y < h - 3) & ~p.hshell(col, 2))
    for k in range(3):
        ly = rng.uniform(h * 0.3, h * 0.8)
        a = rng.uniform(0, 2 * math.pi)
        cx_, cz_ = path_at(pts, ly)
        p.put(p.ellipsoid(cx_ + r0 * 0.8 * math.cos(a), ly, cz_ + r0 * 0.8 * math.sin(a), 2.2, 0.9, 2.2), HA_ROCK)
    # calcite streaks
    p.put((col | rough) & (np.abs(((p.Y + (p.X * 0.3)) % 7) - 3) < 0.5) & (p.noise(3.0, 50 + salt) > 0.5),
          blk("calcite"), only="solid")
    return pts[-1]


def nest(p: Piece, x, y, z, r, salt=0, eggs=2):
    ring = p.ring(x, z, r, r - 2.2, y, y + 1) | p.ring(x, z, r - 0.6, r - 2.6, y - 1, y - 1)
    p.put(ring, Mix(("spruce_fence", 3), ("oak_log", 2), ("dark_oak_fence", 2), ("hay_block", 2), ("spruce_log", 1),
                    scale=0, seed=salt))
    p.put(p.cyl(x, z, r - 1.5, y - 1, y - 1), Mix(("hay_block", 3), ("spruce_planks", 1), ("coarse_dirt", 1),
                                                  scale=0, seed=salt + 1))
    p.put(p.cyl(x, z, r - 2.0, y, y), Mix(("white_carpet", 2), ("light_gray_carpet", 1), ("brown_carpet", 1),
                                         scale=0, seed=salt + 2))
    rng = random.Random(p.seed + salt)
    for k in range(eggs):
        a = rng.uniform(0, 2 * math.pi)
        ex, ez = x + 1.2 * math.cos(a), z + 1.2 * math.sin(a)
        p.put(p.ellipsoid(ex, y + 1.2, ez, 0.9, 1.4, 0.9), Mix(("white_terracotta", 2), ("bone_block", 1), scale=0,
                                                                 seed=k))
    # stray feathers and bones round the rim
    for i, a, fx, fz in ring_at(x, z, r + 0.4, 6, salt):
        if p.empty(iround(fx), y + 2, iround(fz)) and not p.empty(iround(fx), y + 1, iround(fz)):
            p.set(iround(fx), y + 2, iround(fz), blk("white_wool") if i % 2 else blk("bone_block"))


def rope_bridge(p: Piece, a, b, sag=3.0):
    ax, ay, az = a
    bx, by, bz = b
    L = int(max(abs(bx - ax), abs(bz - az)) * 1.3) + 1
    nx, nz = -(bz - az), (bx - ax)
    nl = math.hypot(nx, nz) or 1
    nx, nz = nx / nl, nz / nl
    for i in range(L + 1):
        t = i / L
        x = ax + (bx - ax) * t
        z = az + (bz - az) * t
        y = iround(ay + (by - ay) * t - sag * math.sin(math.pi * t))
        p.set(iround(x), y, iround(z), slab("spruce_slab", top=True))
        for o in (-1, 1):
            rx, rz = iround(x + nx * o), iround(z + nz * o)
            if p.empty(rx, y + 1, rz):
                p.set(rx, y + 1, rz, blk("spruce_fence"))
        for k in (1, 2):
            if "fence" in (p.name_at(iround(x), y + k, iround(z)) or "") or "hay" in (p.name_at(iround(x), y + k,
                                                                                               iround(z)) or ""):
                p.set(iround(x), y + k, iround(z), AIR)


def build_harpy():
    p = Piece("races/harpy_core", 60, 60, 60)
    c = 30
    disc = site(p, c, c, 29, Mix(("stone", 3), ("gravel", 2), ("andesite", 2), ("grass_block", 2), ("coarse_dirt", 1),
                                 scale=2.0, seed=110))
    peaks = []
    for i, (a, r, h, r0) in enumerate(((30, 11, 52, 6.0), (150, 13, 42, 5.0), (260, 12, 34, 5.5), (0, 0, 26, 4.2))):
        x = c + r * math.cos(math.radians(a))
        z = c + r * math.sin(math.radians(a))
        tx, ty, tz = pinnacle(p, x, z, h, r0, salt=i)
        peaks.append((tx, ty, tz))
        # flatten the crown and set the nest
        p.carve(p.cyl(tx, tz, r0 * 0.55 + 3.5, iround(ty) + 1, iround(ty) + 8))
        p.put(p.cyl(tx, tz, r0 * 0.55 + 1.5, iround(ty) - 1, iround(ty)), HA_ROCK)
        nest(p, tx, iround(ty) + 1, tz, r0 * 0.55 + 3.2, salt=i * 5, eggs=2 if i < 3 else 1)
        p.marker(iround(tx), iround(ty) + 2, iround(tz), "lmrace:harpy:2")
    # bridges between the nests
    for (i, j) in ((0, 1), (1, 2), (2, 3), (3, 0)):
        a, b = peaks[i], peaks[j]
        ya, yb = iround(a[1]) + 1, iround(b[1]) + 1
        dx, dz = b[0] - a[0], b[2] - a[2]
        dl = math.hypot(dx, dz)
        ra, rb = 4.2, 4.2
        rope_bridge(p, (a[0] + dx / dl * ra, ya, a[2] + dz / dl * ra), (b[0] - dx / dl * rb, yb, b[2] - dz / dl * rb),
                    sag=2.0 + abs(ya - yb) * 0.1)
    # a winding stair cut into the smallest pinnacle so the climb starts somewhere
    tx, ty, tz = peaks[3]
    pts = []
    for i in range(int(ty) * 4 + 1):
        t = i / (int(ty) * 4)
        a = math.radians(200 + 520 * t)
        r = 5.4 - 0.8 * t
        bx, bz = path_at([(c, 0, c), (tx, ty, tz)], ty * t)
        pts.append((bx + r * math.cos(a), 1 + (ty - 1) * t, bz + r * math.sin(a)))
    ramp_path(p, pts, 2, HA_ROCK, HA_ROCK, "stone_stairs", clear=3)
    # scattered bones and boulders below
    rng = random.Random(p.seed)
    for k in range(14):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(8, 26)
        x, z = iround(c + r * math.cos(a)), iround(c + r * math.sin(a))
        if p.empty(x, 1, z):
            p.set(x, 1, z, blk("bone_block") if k % 3 else blk("skeleton_skull", facing_direction=1))
    for k in range(6):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(17, 26)
        p.put(p.ellipsoid(c + r * math.cos(a), 0.6, c + r * math.sin(a), 1.8, 1.4, 1.6) & (p.Y >= 1), HA_ROCK)
    p.chest(iround(peaks[0][0]) + 1, iround(peaks[0][1]) + 1, iround(peaks[0][2]), "s", loot("harpy"))
    p.chest(iround(peaks[1][0]) - 1, iround(peaks[1][1]) + 1, iround(peaks[1][2]), "n", loot("harpy"))
    scatter(p, disc, ["short_grass", "fern"], 0.04, salt=3)
    p.marker(c, 1, c + 8, "lmrace:harpy:1")
    p.marker(c, 1, c, "lmsite:harpy")
    return p


# ---------------------------------------------------------------------------
# 12. Treant Heartgrove: a colossal gnarled world-tree whose roots arch over
#     the ground, a glowing heartwood hall in its hollow trunk, and rings of
#     giant mushrooms in the gloom beneath its canopy.
# ---------------------------------------------------------------------------
TR_BARK = Mix(("dark_oak_wood", 4), ("mangrove_wood", 2), ("spruce_wood", 1), ("dark_oak_log", 1), scale=1.8, seed=121)
TR_LEAVES = Mix(("dark_oak_leaves", 5), ("azalea_leaves", 2), ("mangrove_leaves", 1), ("azalea_leaves_flowered", 1),
                scale=2.0, seed=122)


def giant_mushroom(p: Piece, x, z, h, r, red=True):
    p.fill(x, 1, z, x, h, z, blk("mushroom_stem"))
    cap = p.ellipsoid(x, h + 0.5, z, r, 1.8, r) & (p.Y >= h)
    p.put(cap, blk("red_mushroom_block") if red else blk("brown_mushroom_block"))
    p.carve(p.ellipsoid(x, h - 0.6, z, r - 0.8, 1.6, r - 0.8) & (p.Y >= h - 1) & ~p.box(x, 0, z, x, h, z))


def build_treant():
    p = Piece("races/treant_core", 64, 64, 64)
    c = 32
    disc = site(p, c, c, 31, Mix(("moss_block", 3), ("podzol", 3), ("grass_block", 2), ("dirt_with_roots", 1),
                                 ("coarse_dirt", 1), scale=2.2, seed=120))
    rng = random.Random(p.seed)
    # gnarled trunk: two intertwined curves
    pts1 = [(c - 1, 0, c), (c + 1.5, 12, c - 1), (c - 1, 26, c + 1), (c + 1, 40, c - 0.5)]
    pts2 = [(c + 1, 0, c + 1), (c - 1.5, 12, c + 1.5), (c + 1.5, 26, c - 1), (c, 40, c + 0.5)]
    trunk = p.curve(pts1, 7.0, 3.6, steps_per=5) | p.curve(pts2, 6.2, 3.2, steps_per=5)
    p.put(trunk, TR_BARK)
    # root arches: rising from the trunk and plunging into the ground far out
    for i in range(7):
        a = 2 * math.pi * i / 7 + rng.uniform(-0.2, 0.2)
        L = rng.uniform(19, 26)
        peak = rng.uniform(6, 10)
        root = [(c + 5.5 * math.cos(a), 6, c + 5.5 * math.sin(a)),
                (c + L * 0.45 * math.cos(a), peak, c + L * 0.45 * math.sin(a)),
                (c + L * 0.8 * math.cos(a + 0.1), peak * 0.6, c + L * 0.8 * math.sin(a + 0.1)),
                (c + L * math.cos(a + 0.15), -1, c + L * math.sin(a + 0.15))]
        rm = p.curve(root, 2.4, 1.1, steps_per=5)
        p.put(rm, TR_BARK)
        # glowing knots along the roots
        for k in (0.35, 0.6):
            gx = c + L * k * math.cos(a)
            gz = c + L * k * math.sin(a)
            gy = int(peak * (1.0 if k < 0.5 else 0.85)) + 1
            p.put(p.sphere(gx, gy, gz, 1.1) & rm, Mix(("verdant_froglight", 1), ("shroomlight", 1), scale=0, seed=i))
    # branches and the wide, low canopy
    tips = []
    for i in range(9):
        a = 2 * math.pi * i / 9 + rng.uniform(-0.25, 0.25)
        y0 = rng.uniform(26, 36)
        L = rng.uniform(15, 22)
        bx, bz = path_at(pts1, y0)
        end = (bx + L * math.cos(a), y0 + rng.uniform(4, 9), bz + L * math.sin(a))
        p.put(p.curve([(bx, y0, bz), (bx + L * 0.5 * math.cos(a), y0 + 1.5, bz + L * 0.5 * math.sin(a)), end],
                      2.0, 0.8), TR_BARK)
        tips.append(end)
    for (x, y, z) in tips:
        p.put(p.ellipsoid(x, y + 1, z, 7, 3.5, 7) & (p.noise(2.6, 70) > 0.27), TR_LEAVES, only="empty")
    p.put(p.ellipsoid(c, 44, c, 17, 7, 17) & (p.noise(3.0, 71) > 0.25), TR_LEAVES, only="empty")
    # hanging roots and lanterns under the canopy
    under = p.bottom_of(p.solid_mask() & (p.Y >= 24))
    for x, y, z in np.argwhere(under):
        r = (x * 31 + z * 17 + y * 7) % 29
        if r < 3 and p.empty(x, y - 1, z):
            p.set(x, y - 1, z, blk("hanging_roots"))
        elif r == 7 and p.empty(x, y - 1, z) and p.empty(x, y - 2, z):
            p.set(x, y - 1, z, blk("iron_chain"))
            p.set(x, y - 2, z, blk("lantern", hanging=True))
    # heartwood hall inside the trunk, entered through a root-framed arch
    hall = p.ellipsoid(c, 5, c, 4.6, 5.5, 4.6) & (p.Y >= 1)
    p.carve(hall)
    p.put(p.shift(hall, 0, -1, 0) & (p.Y == 0), Mix(("moss_block", 2), ("dirt_with_roots", 1), scale=0, seed=5))
    p.carve(p.capsule((c, 2.4, c), (c, 2.4, c + 10), 1.6) & (p.Y >= 1))
    p.put(p.sphere(c, 6, c - 3, 1.6), Mix(("verdant_froglight", 2), ("ochre_froglight", 1), scale=0, seed=6))
    p.set(c, 1, c - 2, blk("moss_block"))
    p.chest(c - 2, 1, c - 2, "e", loot("treant"))
    p.chest(c + 2, 1, c - 2, "w", loot("treant"))
    p.set(c, 9, c, blk("shroomlight"))
    p.set(c - 3, 1, c + 1, blk("glow_lichen", multi_face_direction_bits=1))
    p.set(c + 3, 1, c + 1, blk("glow_lichen", multi_face_direction_bits=1))
    # mushroom rings in the shade
    for i, a, x, z in ring_at(c, c, 20, 5, 0.6):
        giant_mushroom(p, iround(x), iround(z), rng.randint(5, 8), rng.uniform(3.0, 4.2), red=i % 2 == 0)
    for i, a, x, z in ring_at(c - 14, c + 14, 3.5, 9, 0.0):
        if p.empty(iround(x), 1, iround(z)):
            p.set(iround(x), 1, iround(z), blk("red_mushroom") if i % 2 else blk("brown_mushroom"))
    scatter(p, disc, ["fern", "short_grass", "brown_mushroom", "moss_carpet", "fern"], 0.12, salt=4)
    p.marker(c, 1, c, "lmboss:treant")
    for i, a, x, z in ring_at(c, c, 14, 3, 0.2):
        p.marker(iround(x), 1, iround(z), "lmrace:treant:1")
    p.marker(c, 1, c + 12, "lmsite:treant")
    return p


# ---------------------------------------------------------------------------
# 13. Frost Wyrm Lair: a crown of leaning ice spikes round a snow-capped
#     crag, its cavern hung with icicles over a frozen hoard.
# ---------------------------------------------------------------------------
FR_ROCK = Mix(("stone", 3), ("packed_ice", 3), ("snow", 2), ("andesite", 1), ("blue_ice", 1), scale=2.2, seed=131)


def ice_spike(p: Piece, x, z, h, r, lean=(0.0, 0.0), y0=0):
    p.put(p.curve([(x, y0, z), (x + lean[0] * 0.5, y0 + h * 0.5, z + lean[1] * 0.5), (x + lean[0], y0 + h, z + lean[1])],
                  r, 0.3, steps_per=6),
          Mix(("packed_ice", 4), ("blue_ice", 2), ("snow", 1), scale=1.5, seed=iround(x * 7 + z)))


def build_frost_wyrm():
    p = Piece("races/frost_wyrm_core", 62, 56, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("snow", 4), ("packed_ice", 2), ("stone", 1), ("powder_snow", 0.01), scale=2.4,
                                 seed=130))
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    hmap = 24.0 * np.clip(1 - (d / (17 + 3 * p.noise2(5.0, 2))) ** 2, 0, 1) ** 0.65 + 5 * (p.noise2(2.5, 3) - 0.5)
    crag = p.heightfield(hmap) & (p.Y >= 1) & col_mask(p, d < 21)
    p.put(crag, FR_ROCK)
    p.put(p.top_of(crag), Mix(("snow", 3), ("powder_snow", 0.001), ("packed_ice", 1), scale=0, seed=4))
    # the cavern and its mouth (south)
    cav = p.ellipsoid(c, 6, c - 1, 10.5, 7.5, 9.5) & (p.Y >= 1)
    mouth = p.curve([(c, 4.5, c + 4), (c + 0.5, 4.5, c + 13), (c + 1.5, 4.0, c + 22)], 4.2, 3.4) & (p.Y >= 1)
    p.put(p.dilate2d(cav | mouth, 1) & crag & ~(cav | mouth), Mix(("blue_ice", 2), ("packed_ice", 3), ("stone", 1),
                                                                 scale=1.5, seed=5))
    p.carve(cav | mouth)
    p.put(p.shift(cav | mouth, 0, -1, 0) & (p.Y == 0), Mix(("packed_ice", 3), ("snow", 2), ("blue_ice", 1),
                                                           scale=0, seed=6))
    # icicles from the ceiling
    ceil = p.top_of(cav) & p.shift(p.solid_mask(), 0, -1, 0)
    for x, y, z in np.argwhere(ceil):
        r = (x * 13 + z * 29 + y * 3) % 11
        if r == 0:
            L = 2 + (x + z) % 4
            for k in range(L):
                if p.empty(x, y - k, z):
                    p.set(x, y - k, z, blk("packed_ice") if k < L - 1 else blk("ice"))
        elif r == 5 and p.empty(x, y, z):
            p.set(x, y, z, blk("pointed_dripstone", dripstone_thickness="tip", hanging=True))
    # frozen pillars and the hoard
    for i, a, x, z in ring_at(c, c - 1, 7.0, 5, 0.3):
        p.put(p.cone(x, z, 1.6, 1, 1.0, 12), Mix(("blue_ice", 2), ("packed_ice", 1), scale=0, seed=i))
    hoard = p.ellipsoid(c, 0.5, c - 4, 4.5, 2.2, 3.5) & (p.Y >= 1)
    p.put(hoard, Mix(("gold_block", 3), ("raw_gold_block", 2), ("packed_ice", 2), ("lapis_block", 1), ("diamond_block", 0.15),
                     scale=0, seed=7))
    p.put(p.top_of(hoard), Mix(("gold_block", 2), ("snow", 2), scale=0, seed=8))
    p.chest(c - 3, 1, c - 1, "s", loot("frost_wyrm_hoard"))
    p.chest(c + 3, 1, c - 1, "s", loot("frost_wyrm_hoard"))
    for (x, z) in ((c - 5, c + 2), (c + 6, c + 1), (c + 1, c + 5)):
        p.set(x, 1, z, blk("bone_block"))
        p.set(x, 2, z, blk("skeleton_skull", facing_direction=1))
    p.set(c, 1, c + 3, blk("soul_lantern"))
    # a crown of leaning ice spikes round the crag
    rng = random.Random(p.seed)
    for i, a, x, z in ring_at(c, c, 22, 15, 0.2):
        if 75 < math.degrees(a) % 360 < 105:
            continue
        h = rng.uniform(14, 40)
        ice_spike(p, x, z, h, rng.uniform(1.6, 2.8), lean=(3.5 * math.cos(a), 3.5 * math.sin(a)))
    for i, a, x, z in ring_at(c, c, 12.5, 6, 1.0):
        y0 = int(max(1, hmap[iround(x), iround(z)] - 2))
        ice_spike(p, x, z, rng.uniform(10, 20), 1.8, lean=(1.5 * math.cos(a), 1.5 * math.sin(a)), y0=y0)
    # bones of earlier challengers at the mouth
    for (x, z) in ((c - 3, c + 19), (c + 4, c + 21), (c - 6, c + 24)):
        p.set(x, 1, z, blk("bone_block"))
    p.put(p.curve([(c + 9, 1, c + 25), (c + 12, 4, c + 24), (c + 15, 3, c + 21)], 0.7) & (p.Y >= 1), blk("bone_block"))
    scatter(p, disc & (d > 21), ["snow_layer"], 0.3, salt=5)
    p.marker(c, 1, c - 1, "lmboss:frost_wyrm")
    p.marker(c, 1, c, "lmsite:frost_wyrm")
    return p


# ---------------------------------------------------------------------------
# Nether helper: a ground disc and an organic cavern of explicit air, so a
# nether stronghold stands in a carved hall while terrain outside remains.
# ---------------------------------------------------------------------------
def nether_site(p: Piece, cx, cz, r, ground, height, salt=0):
    disc = site(p, cx, cz, r, ground, clear=False, salt=salt)
    n = p.noise(7.0, 90 + salt)
    cav = (((p.X - cx) / (r + 1.5)) ** 2 + (p.Y / height) ** 2 + ((p.Z - cz) / (r + 1.5)) ** 2) <= (0.72 + 0.4 * n)
    p.put(cav & (p.Y >= 1), AIR)
    return disc


def octagon(p: Piece, cx, cz, half, y0, y1, cut=None):
    cut = half * 0.42 if cut is None else cut
    ax, az = np.abs(p.X - cx), np.abs(p.Z - cz)
    return (ax <= half) & (az <= half) & (ax + az <= 2 * half - cut) & (p.Y >= y0) & (p.Y <= y1)


# ---------------------------------------------------------------------------
# 14. Void Drake Sanctum: a scorched crater ringed by obsidian shards and
#     obelisks, under a floating end-stone island with a ruined purpur shrine
#     and a void portal, circled by drifting shards and hanging chains.
# ---------------------------------------------------------------------------
VD_SHARD = Mix(("obsidian", 4), ("crying_obsidian", 1), ("blackstone", 2), scale=1.5, seed=141)
VD_END = Mix(("end_stone", 5), ("end_bricks", 2), ("obsidian", 0.4), scale=1.8, seed=142)


def floating_rock(p: Piece, x, y, z, r, mat, salt=0):
    body = p.ellipsoid(x, y, z, r, r * 0.55, r) & (p.Y >= y - r * 0.2)
    under = p.cone(x, z, r * 0.95, y - r * 1.9, 0.0, y) if False else None
    t = np.clip((y - p.Y) / max(1.0, r * 2.2), 0, 1)
    rr = r * (1 - t) ** 1.2
    drip = (((p.X - x) ** 2 + (p.Z - z) ** 2) <= rr ** 2 + 0.3) & (p.Y <= y) & (p.Y >= y - r * 2.2)
    m = (body | drip) & (p.noise(1.8, 150 + salt) > 0.18)
    p.put(m, mat)
    return m


def build_void_drake():
    p = Piece("races/void_drake_core", 62, 60, 62)
    c = 31
    disc = site(p, c, c, 30, Mix(("coarse_dirt", 3), ("tuff", 2), ("blackstone", 1), ("gravel", 1), ("obsidian", 0.5),
                                 scale=2.0, seed=140))
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    ang = np.degrees(np.arctan2(Z2 - c, X2 - c)) % 360
    # scorched veins radiating from the centre
    veins = (np.abs(((ang + 6 * p.noise2(4.0, 2)) % 45) - 22.5) < 1.2) & (d > 4) & (d < 26)
    p.put(col_mask(p, veins) & (p.Y == 0), Mix(("crying_obsidian", 1), ("obsidian", 2), scale=0, seed=3))
    p.put(col_mask(p, d < 7) & (p.Y == 0), Mix(("end_stone", 2), ("obsidian", 1), scale=0, seed=4))
    # crater rim of leaning obsidian shards
    rng = random.Random(p.seed)
    for i, a, x, z in ring_at(c, c, 25, 18, 0.15):
        if 80 < math.degrees(a) % 360 < 100:
            continue
        h = rng.uniform(5, 15)
        p.put(p.capsule((x, 0, z), (c + 28 * math.cos(a), h, c + 28 * math.sin(a)), rng.uniform(1.2, 2.2), 0.4), VD_SHARD)
    # obelisks with crying-obsidian veins and end-rod tips
    for i, a, x, z in ring_at(c, c, 17, 4, math.pi / 4):
        x, z = iround(x), iround(z)
        h = 18 + 3 * (i % 2)
        p.put(p.box(x - 1, 1, z - 1, x + 1, 2, z + 1), blk("polished_blackstone_bricks"))
        p.put(p.box(x - 1, 3, z - 1, x, h, z), Mix(("obsidian", 5), ("crying_obsidian", 1), scale=1.0, seed=i))
        p.put(p.box(x - 1, h + 1, z - 1, x, h + 2, z) & ((p.X + p.Z + p.Y) % 2 == 0), blk("obsidian"))
        p.set(x, h + 1, z, blk("end_rod", facing_direction=1))
        p.set(x - 1, h + 3, z - 1, blk("end_rod", facing_direction=1))
    # the floating island
    iy = 26
    island_top = p.cyl(c, c, 9.5, iy - 1, iy) & (p.noise(2.0, 5) > 0.1)
    t = np.clip((iy - 1 - p.Y) / 13.0, 0, 1)
    rr = 9.5 * (1 - t) ** 1.4 + p.noise(2.0, 6) * 1.2
    under = (((p.X - c) ** 2 + (p.Z - c) ** 2) <= rr ** 2) & (p.Y < iy - 1) & (p.Y >= iy - 14)
    p.put(island_top | under, VD_END)
    p.put(p.cyl(c, c, 9.5, iy, iy) & p.solid_mask(), Mix(("end_stone", 3), ("end_bricks", 2), ("purpur_block", 0.6),
                                                          scale=1.5, seed=7))
    # ruined purpur colonnade and the void portal
    for i, a, x, z in ring_at(c, c, 6.5, 8, 0.2):
        h = rng.randint(2, 6)
        p.fill(iround(x), iy + 1, iround(z), iround(x), iy + h, iround(z), blk("purpur_pillar"))
        if h > 4:
            p.set(iround(x), iy + h + 1, iround(z), slab("purpur_slab"))
    ring_v = (p.Z == c) & (np.abs(np.sqrt((p.X - c) ** 2 + (p.Y - (iy + 6)) ** 2) - 4.5) < 0.75)
    p.put(ring_v, Mix(("obsidian", 3), ("crying_obsidian", 2), scale=0, seed=8))
    p.put((p.Z == c) & (np.sqrt((p.X - c) ** 2 + (p.Y - (iy + 6)) ** 2) < 3.9), blk("purple_stained_glass"))
    p.set(c, iy + 1, c + 3, blk("end_rod", facing_direction=1))
    p.set(c, iy + 1, c - 3, blk("end_rod", facing_direction=1))
    p.chest(c + 3, iy + 1, c + 2, "s", loot("void_drake_hoard"))
    p.chest(c - 3, iy + 1, c - 2, "n", loot("void_drake_hoard"))
    # chains tethering the island to the obelisks
    for i, a, x, z in ring_at(c, c, 9.0, 4, math.pi / 4):
        for yy in range(iy - 9, iy - 1):
            p.set(iround(x), yy, iround(z), blk("iron_chain"))
    # drifting shards on a spiral round the island
    for i in range(9):
        a = i * 2.4
        r = 13 + 3 * (i % 3)
        y = 8 + i * 4.5
        x, z = c + r * math.cos(a), c + r * math.sin(a)
        if y > 52:
            break
        m = floating_rock(p, x, y, z, 1.6 + (i % 3) * 0.8, VD_END if i % 2 else VD_SHARD, salt=i)
        if i % 3 == 0:
            p.set(iround(x), iround(y) + 1, iround(z), blk("end_rod", facing_direction=1))
    # a floating stair of stepping stones up to the island
    pts = []
    for i in range(int(iy * 2.2) + 1):
        tt = i / (iy * 2.2)
        a = math.radians(90 + 330 * tt)
        r = 16 - 5.5 * tt
        pts.append((c + r * math.cos(a), 1 + (iy - 1) * tt, c + r * math.sin(a)))
    prev = None
    for k, (x, y, z) in enumerate(pts):
        cell = (iround(x), iround(y), iround(z))
        if prev and cell[:2] == prev[:2] and cell[2] == prev[2]:
            continue
        if p.empty(*cell):
            p.set(cell[0], cell[1], cell[2], blk("purpur_block") if k % 4 else blk("end_bricks"))
            for h in (1, 2, 3):
                if p.name_at(cell[0], cell[1] + h, cell[2]) not in (None, "minecraft:air") and cell[1] + h < iy - 1:
                    p.set(cell[0], cell[1] + h, cell[2], AIR)
        prev = cell
    scatter(p, disc & (d > 8) & (d < 24), ["deadbush"], 0.03, salt=2)
    p.marker(c, iy + 1, c + 4, "lmboss:void_drake")
    p.marker(c, 1, c, "lmsite:void_drake")
    return p


# ---------------------------------------------------------------------------
# 15. Dartatzal Forge-Citadel (Nether): an octagonal blackstone ziggurat with
#     a dragon-head gate, a great forge hall of lava troughs and anvils,
#     smoking chimneys, horned corners and an ember throne on the summit.
# ---------------------------------------------------------------------------
DA_WALL = Mix(("polished_blackstone_bricks", 5), ("cracked_polished_blackstone_bricks", 1), ("blackstone", 2),
              ("gilded_blackstone", 0.4), scale=2.0, seed=151)


def build_dartatzal():
    p = Piece("races/dartatzal_core", 62, 58, 62)
    c = 31
    disc = nether_site(p, c, c, 30, Mix(("blackstone", 3), ("basalt", 2), ("netherrack", 2), ("magma", 0.4),
                                       scale=2.0, seed=150), 54)
    tiers = ((21, 1, 9), (16, 10, 17), (11, 18, 25), (7, 26, 32))
    for k, (half, y0, y1) in enumerate(tiers):
        body = octagon(p, c, c, half, y0, y1)
        p.put(body, DA_WALL)
        p.put(octagon(p, c, c, half, y1, y1) & ~octagon(p, c, c, half - 1, y1, y1), blk("polished_blackstone"))
        p.put(octagon(p, c, c, half, y0 + 3, y0 + 3) & ~octagon(p, c, c, half - 1, y0 + 3, y0 + 3), blk("gilded_blackstone"))
        par = octagon(p, c, c, half, y1 + 1, y1 + 1) & ~octagon(p, c, c, half - 1, y1 + 1, y1 + 1)
        p.put(par, blk("polished_blackstone_wall"))
        # basalt corner pillars and horns
        for sx_, sz_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            px_ = c + sx_ * (half - half * 0.21)
            pz_ = c + sz_ * (half - half * 0.21)
            p.put(p.cyl(px_, pz_, 1.3, y0, y1 + 2), blk("polished_basalt"))
            if k < 3:
                p.put(p.curve([(px_, y1 + 2, pz_), (px_ + sx_ * 2.5, y1 + 4, pz_ + sz_ * 2.5),
                               (px_ + sx_ * 3.5, y1 + 7, pz_ + sz_ * 3.5), (px_ + sx_ * 2.5, y1 + 9.5, pz_ + sz_ * 2.5)],
                              1.0, 0.3), Mix(("bone_block", 2), ("basalt", 1), scale=0, seed=k))
    # magma falls down the faces
    for k, (half, y0, y1) in enumerate(tiers[:3]):
        for o in (-half // 2, half // 2):
            for yy in range(y0 + 1, y1):
                p.set(c + o, yy, c - half, blk("magma"))
                p.set(c - half, yy, c + o, blk("magma"))
                p.set(c + half, yy, c + o, blk("magma"))
    # the great forge hall inside the first tier
    p.carve(octagon(p, c, c, 19, 1, 7))
    p.put(octagon(p, c, c, 19, 0, 0), Mix(("polished_blackstone", 3), ("blackstone", 1), scale=0, seed=2))
    for gx in range(c - 12, c + 13, 6):
        for gz in range(c - 12, c + 13, 6):
            if abs(gx - c) + abs(gz - c) < 4:
                continue
            p.fill(gx, 1, gz, gx, 7, gz, blk("polished_basalt"))
    for k, gz in enumerate((c - 9, c + 3)):
        for gx in range(c - 9, c + 10):
            if gx % 6 == (c % 6):
                continue
            p.set(gx, 0, gz, blk("lava"))
            p.set(gx, 1, gz - 1, slab("polished_blackstone_brick_slab"))
            p.set(gx, 1, gz + 1, slab("polished_blackstone_brick_slab"))
    for (x, z), it in zip(((c - 6, c - 6), (c + 5, c - 6), (c - 6, c + 6), (c + 6, c + 6), (c - 2, c + 8), (c + 2, c - 12),
                           (c - 10, c), (c + 10, c), (c, c - 14)),
                          ("anvil", "blast_furnace", "smithing_table", "anvil", "blast_furnace", "grindstone",
                           "blast_furnace", "smithing_table", "anvil")):
        if p.empty(x, 1, z):
            p.set(x, 1, z, blk(it, mc_cardinal_direction="south") if it in ("anvil", "blast_furnace") else
                  blk(it, attachment="standing", direction=0) if it == "grindstone" else blk(it))
    p.chest(c - 14, 1, c - 4, "e", loot("dartatzal_forge"))
    p.chest(c + 14, 1, c + 4, "w", loot("dartatzal_forge"))
    p.chest(c, 1, c - 16, "s", loot("dartatzal"))
    for (x, z) in ((c - 9, c - 9), (c + 9, c - 9), (c - 9, c + 9), (c + 9, c + 9), (c, c)):
        p.chandelier(x, 8, z, drop=3, soul=True)
    # dragon-head gate on the south face
    gz = c + 21
    p.carve(p.box(c - 2, 1, gz - 3, c + 2, 6, gz + 1))
    p.set(c, 7, gz, AIR)
    head = p.ellipsoid(c, 9.5, gz + 1.5, 5.0, 3.0, 2.6) & (p.Z >= gz)
    p.put(head, Mix(("blackstone", 3), ("polished_blackstone", 1), scale=0, seed=5))
    for sx_ in (-1, 1):
        p.set(c + sx_ * 2, 10, gz + 3, blk("magma"))
        p.set(c + sx_ * 2, 10, gz + 4, blk("shroomlight"))
        p.put(p.curve([(c + sx_ * 3.5, 11, gz + 1), (c + sx_ * 6.5, 13, gz + 1), (c + sx_ * 7.5, 16.5, gz),
                       (c + sx_ * 6.0, 19, gz - 1)], 1.1, 0.3), blk("bone_block"))
        for k in range(3):
            p.set(c + sx_ * (k - 1 if sx_ > 0 else 1 - k), 7, gz + 2, blk("pointed_dripstone", hanging=True,
                                                                          dripstone_thickness="tip"))
    # outer stair up the south faces to the summit
    for k in range(32):
        y = 1 + k
        z = gz + 10 - k
        if y > 32:
            break
        for x in (c - 8, c - 7, c - 6):
            p.set(x, y, z, stair("polished_blackstone_brick_stairs", "n"))
            for h in range(1, 4):
                if not p.empty(x, y + h, z) and y + h <= 33:
                    p.set(x, y + h, z, AIR)
            for yy in range(1, y):
                if p.empty(x, yy, z):
                    p.set(x, yy, z, DA_WALL)
    # chimneys
    for (x, z) in ((c - 6, c + 4), (c + 6, c - 4), (c + 4, c + 6)):
        p.put(p.box(x - 1, 18, z - 1, x + 1, 48, z + 1), Mix(("red_nether_brick", 2), ("nether_brick", 2), scale=0, seed=x))
        p.carve(p.box(x, 26, z, x, 48, z))
        p.set(x, 48, z, blk("campfire"))
        p.set(x, 47, z, blk("netherrack"))
    # ember throne on the summit
    p.put(p.box(c - 2, 33, c - 3, c + 2, 33, c - 2), blk("gilded_blackstone"))
    p.set(c, 34, c - 3, blk("respawn_anchor"))
    p.set(c, 34, c - 2, stair("polished_blackstone_stairs", "n"))
    p.set(c - 1, 34, c - 2, blk("polished_blackstone_wall"))
    p.set(c + 1, 34, c - 2, blk("polished_blackstone_wall"))
    p.chest(c + 3, 33, c, "w", loot("dartatzal_throne"))
    for (x, z) in ((c - 4, c - 4), (c + 4, c - 4), (c - 4, c + 4), (c + 4, c + 4)):
        p.set(x, 33, z, blk("soul_campfire"))
    scatter(p, disc, ["crimson_roots", "warped_roots", "nether_sprouts"], 0.03, salt=3)
    p.marker(c - 4, 1, c, "lmrace:dartatzal:3")
    p.marker(c + 4, 1, c + 6, "lmrace:dartatzal:2")
    p.marker(c, 18, c + 12, "lmrace:dartatzal:2")
    p.marker(c, 33, c + 2, "lmrace:dartatzal:2")
    p.marker(c, 1, c, "lmsite:dartatzal")
    return p


# ---------------------------------------------------------------------------
# 16. Neanae Horned Temple (Nether): a crimson-and-warped temple with
#     patchwork glazed walls under two colossal ridged horns, a market of
#     bright stalls, wart gardens, shroomlight lamps and huge fungi.
# ---------------------------------------------------------------------------
NE_PANELS = [blk("red_glazed_terracotta"), blk("cyan_glazed_terracotta"), blk("purple_glazed_terracotta"),
             blk("orange_glazed_terracotta"), blk("lime_glazed_terracotta"), blk("magenta_glazed_terracotta")]


def huge_fungus(p: Piece, x, z, h, crimson=True, salt=0):
    stem = log("crimson_stem" if crimson else "warped_stem")
    wart = blk("nether_wart_block" if crimson else "warped_wart_block")
    p.put(p.curve([(x, 0, z), (x + 0.6, h * 0.6, z - 0.4), (x, h, z)], 1.0, 0.7), stem)
    cap = p.ellipsoid(x, h + 0.5, z, 4.5, 2.8, 4.5) & (p.Y >= h - 1)
    p.put(cap, wart, only="empty")
    p.carve(p.ellipsoid(x, h - 1.5, z, 3.6, 2.2, 3.6) & (p.Y >= h - 2) & ~p.box(x - 1, 0, z - 1, x + 1, h, z + 1))
    for i, a, sx_, sz_ in ring_at(x, z, 3.6, 5, salt):
        sx_, sz_ = iround(sx_), iround(sz_)
        for yy in range(h + 2, h - 3, -1):
            if not p.empty(sx_, yy, sz_) and p.empty(sx_, yy - 1, sz_):
                p.set(sx_, yy - 1, sz_, blk("shroomlight") if i % 2 == 0 else
                      blk("weeping_vines" if crimson else "warped_wart_block", **({"weeping_vines_age": 0}
                                                                                  if crimson else {})))
                break


def build_neanae():
    p = Piece("races/neanae_core", 64, 56, 64)
    c = 32
    disc = nether_site(p, c, c, 31, Mix(("crimson_nylium", 3), ("warped_nylium", 2), ("netherrack", 2), ("soul_soil", 1),
                                       scale=2.4, seed=160), 52)
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    # round terrace
    p.put(p.cyl(c, c - 3, 19, 1, 1), Mix(("polished_blackstone", 3), ("polished_blackstone_bricks", 2), scale=0, seed=1))
    p.put(p.ring(c, c - 3, 19, 18, 1, 1), blk("crimson_planks"))
    for i, a, x, z in ring_at(c, c - 3, 18.5, 16, 0.0):
        p.set(iround(x), 2, iround(z), blk("crimson_fence"))
        if i % 2 == 0:
            p.set(iround(x), 3, iround(z), blk("crimson_fence"))
            p.set(iround(x), 4, iround(z), blk("shroomlight"))
    # temple hall
    x0, x1, z0, z1 = c - 8, c + 8, c - 15, c + 5
    p.put(p.box(x0, 2, z0, x1, 13, z1), blk("crimson_planks"))
    p.carve(p.box(x0 + 1, 2, z0 + 1, x1 - 1, 13, z1 - 1))
    p.put(p.box(x0 + 1, 1, z0 + 1, x1 - 1, 1, z1 - 1), Mix(("warped_planks", 2), ("crimson_planks", 1), scale=0, seed=2))
    for zz in range(z0, z1 + 1):
        for xx in (x0, x1):
            for yy in range(3, 12):
                if (zz - z0) % 4 != 0:
                    p.set(xx, yy, zz, NE_PANELS[((yy - 3) // 3 + zz) % len(NE_PANELS)])
    for xx in range(x0, x1 + 1):
        for zz in (z0,):
            for yy in range(3, 12):
                if (xx - x0) % 4 != 0:
                    p.set(xx, yy, zz, NE_PANELS[((yy - 3) // 3 + xx) % len(NE_PANELS)])
    for (xx, zz) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        p.fill(xx, 2, zz, xx, 13, zz, log("crimson_hyphae"))
    for zz in range(z0 + 4, z1, 4):
        p.fill(x0, 2, zz, x0, 13, zz, log("warped_hyphae"))
        p.fill(x1, 2, zz, x1, 13, zz, log("warped_hyphae"))
    # front: open portico with pillars
    p.carve(p.box(x0 + 1, 2, z1, x1 - 1, 11, z1))
    for xx in (x0 + 3, x0 + 7, x1 - 7, x1 - 3):
        p.fill(xx, 2, z1 + 1, xx, 12, z1 + 1, log("warped_stem"))
    p.put(p.box(x0, 13, z1, x1, 13, z1 + 2), blk("crimson_planks"))
    roof_top = gable_roof(p, x0, z0, x1, z1 + 2, 14, "warped_stairs", blk("warped_planks"), ridge="z", pitch=2,
                          overhang=1, gable=blk("crimson_planks"))
    p.put(p.box(x0 - 1, 14, z0 - 1, x1 + 1, 30, z1 + 3) & ((p.Y - 14) % 4 == 1) & p.solid_mask() &
          np.isin(p.g, [p.pid(stair("warped_stairs", "e")), p.pid(stair("warped_stairs", "w"))]),
          blk("crimson_stairs"), only="solid") if False else None
    # the two colossal ridged horns
    for side in (-1, 1):
        base = (c + side * 5.5, roof_top - 2, z1 - 1)
        pts = [base, (c + side * 10, roof_top + 6, z1 - 3), (c + side * 14, roof_top + 15, z1 - 8),
               (c + side * 13, roof_top + 22, z1 - 14), (c + side * 9.5, roof_top + 25, z1 - 18)]
        horn = p.curve(pts, 3.0, 0.6, steps_per=6)
        p.put(horn, blk("bone_block"))
        bands = horn & (((p.Y + p.Z * 0.5).astype(int) % 4) == 0)
        p.put(bands, blk("quartz_block"))
    # shrine inside
    p.set(c, 2, z0 + 3, blk("soul_campfire"))
    for (xx, zz) in ((c - 2, z0 + 3), (c + 2, z0 + 3)):
        p.fill(xx, 2, zz, xx, 4, zz, blk("polished_blackstone_wall"))
        p.set(xx, 5, zz, blk("shroomlight"))
    p.chest(c - 5, 2, z0 + 2, "s", loot("neanae"))
    p.chest(c + 5, 2, z0 + 2, "s", loot("neanae"))
    for zz in range(z0 + 6, z1 - 1, 4):
        p.chandelier(c, 13, zz, drop=3) if not p.empty(c, 13, zz) else p.set(c, 12, zz, blk("shroomlight"))
    for zz in range(z0 + 5, z1 - 1, 3):
        for xx in (x0 + 2, x1 - 2):
            p.set(xx, 2, zz, stair("crimson_stairs", "e" if xx < c else "w"))
    for xx in range(x0 + 2, x1 - 1):
        p.set(xx, 2, z1 - 2, blk("red_carpet") if xx % 2 else blk("cyan_carpet"))
    # market plaza with bright stalls (south)
    colors = ["red", "cyan", "purple", "orange", "lime", "magenta", "yellow", "light_blue"]
    for i, a, x, z in ring_at(c, c + 17, 9.5, 8, math.radians(200)):
        if math.sin(a) < -0.6:
            continue
        x, z = iround(x), iround(z)
        for (ox, oz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            p.fill(x + ox, 1, z + oz, x + ox, 3, z + oz, blk("crimson_fence") if i % 2 else blk("warped_fence"))
        p.put(p.box(x - 2, 4, z - 2, x + 2, 4, z + 2), blk(colors[i % len(colors)] + "_wool"))
        p.put(p.box(x - 1, 5, z - 1, x + 1, 5, z + 1), blk(colors[(i + 3) % len(colors)] + "_wool"))
        p.set(x, 1, z, blk("barrel", facing_direction=1, open_bit=False))
        p.set(x + 1, 1, z, blk("crimson_planks") if i % 2 else blk("warped_planks"))
        p.set(x - 1, 1, z, blk("chest", mc_cardinal_direction="south") if i % 3 == 0 else blk("barrel"))
    # wart gardens on soul sand
    for (gx, gz) in ((c - 22, c - 6), (c + 18, c - 6)):
        p.put(p.box(gx, 0, gz, gx + 4, 0, gz + 8), blk("soul_sand"))
        p.put(p.box(gx, 1, gz, gx + 4, 1, gz + 8), blk("nether_wart", age=3))
        p.put(p.box(gx - 1, 1, gz - 1, gx + 5, 1, gz + 9) & ~p.box(gx, 1, gz, gx + 4, 1, gz + 8),
              blk("polished_blackstone_wall"))
    # huge fungi
    for i, (x, z, h, cr) in enumerate(((c - 22, c + 14, 14, True), (c + 22, c + 16, 12, False),
                                       (c - 20, c - 20, 13, False), (c + 21, c - 21, 15, True))):
        huge_fungus(p, x, z, h, crimson=cr, salt=i)
    # weeping vines from the roof eaves
    eave = p.bottom_of(p.solid_mask() & (p.Y >= 14) & p.box(x0 - 1, 14, z0 - 1, x1 + 1, 40, z1 + 3))
    for x, y, z in np.argwhere(eave):
        if (x * 7 + z * 3) % 6 == 0 and p.empty(x, y - 1, z):
            for k in range(1, 1 + (x + z) % 3 + 1):
                if p.empty(x, y - k, z):
                    p.set(x, y - k, z, blk("weeping_vines"))
    scatter(p, disc & (d > 20), ["crimson_roots", "warped_roots", "crimson_fungus", "warped_fungus"], 0.08, salt=4)
    p.marker(c, 2, z0 + 6, "lmrace:neanae:2")
    p.marker(c, 1, c + 17, "lmrace:neanae:3")
    p.marker(c - 12, 1, c, "lmrace:neanae:1")
    p.marker(c, 1, c, "lmsite:neanae")
    return p


# ---------------------------------------------------------------------------
# 17. Infernal Wyrm Caldera (Nether): a basalt volcano with magma rivers down
#     its flanks, a lava lake and obsidian nest in the crater, a hoard cave
#     beneath, and the ribcage of some older beast at its foot.
# ---------------------------------------------------------------------------
IW_ROCK = Mix(("basalt", 4), ("blackstone", 3), ("smooth_basalt", 2), ("magma", 0.6), scale=2.0, seed=171)


def build_infernal_wyrm():
    p = Piece("races/infernal_wyrm_core", 64, 50, 64)
    c = 32
    disc = nether_site(p, c, c, 31, Mix(("basalt", 3), ("blackstone", 3), ("netherrack", 2), ("magma", 0.6),
                                       scale=2.0, seed=170), 50)
    X2, Z2 = np.indices((p.sx, p.sz))
    d = np.sqrt((X2 - c) ** 2 + (Z2 - c) ** 2)
    ang = np.degrees(np.arctan2(Z2 - c, X2 - c)) % 360
    hmap = 30.0 * np.clip(1 - d / (27 + 3 * p.noise2(5.0, 2)), 0, 1) ** 0.9 + 3 * (p.noise2(2.5, 3) - 0.5)
    cone = p.heightfield(hmap) & (p.Y >= 1) & col_mask(p, d < 30)
    p.put(cone, IW_ROCK)
    crater_floor = 16
    bowl = col_mask(p, d < 11.5) & (p.Y > crater_floor) & (p.Y <= p.Y.max())
    bowl |= col_mask(p, d < 9) & (p.Y > crater_floor - 1)
    p.carve(bowl & cone | (bowl & (p.Y > crater_floor)))
    # magma rivers spiralling down the flanks
    for k in range(4):
        riv = np.abs(((ang - k * 90 - d * 4.0) + 180) % 360 - 180) < (5.0 + 0 * d)
        p.put(p.top_of(cone) & col_mask(p, riv & (d > 11) & (d < 28)), blk("magma"), only="solid")
    # lava lake and the obsidian nest in the crater
    lake = col_mask(p, d < 5.5) & (p.Y == crater_floor - 1)
    p.put(col_mask(p, d < 6.5) & (p.Y == crater_floor - 2), blk("obsidian"))
    p.put(col_mask(p, (d >= 5.5) & (d < 6.5)) & (p.Y == crater_floor - 1), blk("obsidian"))
    p.put(lake, blk("lava"))
    nest = col_mask(p, (d > 6.5) & (d < 9.0)) & (p.Y >= crater_floor) & (p.Y <= crater_floor + 1)
    p.put(nest, Mix(("obsidian", 3), ("crying_obsidian", 1), ("bone_block", 2), ("gold_block", 0.4), scale=0, seed=4))
    p.put(col_mask(p, (d >= 9.0) & (d < 11.5)) & (p.Y == crater_floor), Mix(("blackstone", 2), ("magma", 1),
                                                                              ("gilded_blackstone", 0.6), scale=0, seed=5))
    p.chest(c + 8, crater_floor + 2, c, "w", loot("infernal_wyrm_hoard"))
    # hoard cave under the crater, reached by a tunnel from the south foot
    cave = p.ellipsoid(c, 4.5, c, 8.0, 4.0, 7.0) & (p.Y >= 1)
    p.put(p.dilate2d(cave, 1) & cone & ~cave, Mix(("blackstone", 2), ("basalt", 1), scale=0, seed=6))
    p.carve(cave)
    p.put(p.shift(cave, 0, -1, 0) & (p.Y == 0), blk("polished_blackstone"))
    p.carve(p.curve([(c, 2.2, c + 5), (c + 2, 2.2, c + 15), (c - 1, 2.2, c + 30)], 1.6) & (p.Y >= 1))
    hoard = p.ellipsoid(c - 2, 0.5, c - 2, 3.5, 2.2, 3.0) & (p.Y >= 1)
    p.put(hoard, Mix(("gold_block", 3), ("raw_gold_block", 2), ("gilded_blackstone", 2), ("emerald_block", 0.4),
                     scale=0, seed=7))
    p.chest(c + 3, 1, c - 2, "w", loot("infernal_wyrm_hoard"))
    p.chest(c + 3, 1, c + 2, "w", loot("dartatzal"))
    p.set(c, 8, c, blk("shroomlight"))
    # a stair cut up the flank to the rim
    pts = []
    for i in range(200):
        t = i / 199
        a = math.radians(100 + 320 * t)
        r = 26 - 13.5 * t
        pts.append((c + r * math.cos(a), 1 + (crater_floor + 2) * t, c + r * math.sin(a)))
    ramp_path(p, pts, 2, Mix(("polished_blackstone", 2), ("blackstone", 1), scale=0, seed=8), IW_ROCK,
              "polished_blackstone_stairs", clear=3)
    # ribcage of an older beast (east foot)
    sx_, sz_ = c + 22, c - 8
    spine = [(sx_ - 2, 2, sz_ - 9), (sx_, 3, sz_ - 3), (sx_ + 1, 3, sz_ + 3), (sx_, 2, sz_ + 9)]
    p.put(p.curve(spine, 0.9), blk("bone_block"))
    for k in range(-2, 3):
        zz = sz_ + k * 3.2
        for side in (-1, 1):
            p.put(p.curve([(sx_, 3, zz), (sx_ + side * 3.5, 6, zz), (sx_ + side * 4.5, 2.5, zz + 0.5),
                           (sx_ + side * 4.0, 0, zz + 1)], 0.6) & (p.Y >= 1), blk("bone_block"))
    p.put(p.ellipsoid(sx_ - 2, 2, sz_ - 11.5, 1.8, 1.6, 2.4) & (p.Y >= 1), blk("bone_block"))
    # basalt columns round the foot
    rng = random.Random(p.seed)
    for i, a, x, z in ring_at(c, c, 28, 11, 0.3):
        if abs(math.degrees(a) % 360 - 90) < 12:
            continue
        h = rng.randint(4, 12)
        p.put(p.cyl(x, z, 1.2, 1, h), blk("basalt"))
    p.marker(c, crater_floor + 1, c - 7, "lmboss:infernal_wyrm")
    p.marker(c, 1, c + 12, "lmrace:dartatzal:2")
    p.marker(c, 1, c, "lmsite:infernal_wyrm")
    return p


# ---------------------------------------------------------------------------
# Registry of strongholds
# ---------------------------------------------------------------------------
def biomes_any(*tags):
    return {"any_of": [{"test": "has_biome_tag", "value": t} for t in tags]}


def biomes_all(*tests):
    return {"all_of": list(tests)}


HILL_DEFAULTS = dict(pad=7, depth=14, steep=1.0)
GOBLIN_TRAIL = Mix(("grass_path", 4), ("coarse_dirt", 2), scale=0, seed=9)

# race: title, core builder, hillside, biomes, and optionally wing builder and dimension.
# tools/realm_grid.py decides how often each one appears.
STRONGHOLDS = {
    "goblin": dict(title="Goblin Warren", core=build_goblin, wings=build_goblin_wings, wing_empty=2,
                   hill=dict(style="warren", path=GOBLIN_TRAIL),
                   biomes=biomes_any("forest", "taiga", "plains", "birch")),
    "dark_elf": dict(title="Dark Elf Citadel", core=build_dark_elf, hill=dict(style="gloom", depth=18),
                     biomes=biomes_any("roofed", "pale_garden", "taiga", "dappled_forest")),
    "high_elf": dict(title="High Elf Spire", core=build_high_elf, hill=dict(style="chalk", depth=18),
                     biomes=biomes_any("plains", "meadow", "cherry_grove", "birch", "flower_forest")),
    "wood_elf": dict(title="Wood Elf Treehold", core=build_wood_elf, wings=build_wood_elf_wings, wing_empty=0,
                     hill=dict(style="grove"),
                     biomes=biomes_any("forest", "birch", "jungle", "taiga", "dappled_forest")),
    "vampire": dict(title="Vampire Manor", core=build_vampire, hill=dict(style="barrow", depth=22),
                    biomes=biomes_any("roofed", "taiga", "pale_garden", "extreme_hills", "mountains")),
    "centaur": dict(title="Centaur Encampment", core=build_centaur, hill=dict(style="meadow"),
                    biomes=biomes_any("plains", "savanna", "meadow")),
    "minotaur": dict(title="Minotaur Labyrinth", core=build_minotaur, hill=dict(style="dust", depth=18),
                     biomes=biomes_any("savanna", "mesa", "desert", "extreme_hills")),
    "gargoyle": dict(title="Gargoyle Cathedral", core=build_gargoyle, hill=dict(style="crag", depth=26, steep=1.3),
                     biomes=biomes_any("mountains", "extreme_hills", "stony_peaks", "mesa", "meadow", "roofed",
                                       "pale_garden")),
    "giant_snake": dict(title="Serpent Temple", core=build_giant_snake, hill=dict(style="grove"),
                        biomes=biomes_any("jungle", "swamp", "mangrove_swamp", "savanna")),
    "harpy": dict(title="Harpy Aerie", core=build_harpy, hill=dict(style="crag", depth=28, steep=1.3),
                  biomes=biomes_any("mountains", "extreme_hills", "stony_peaks", "meadow", "mesa")),
    "treant": dict(title="Treant Heartgrove", core=build_treant, hill=dict(style="grove"),
                   biomes=biomes_any("forest", "roofed", "taiga", "dappled_forest")),
    "frost_wyrm": dict(title="Frost Wyrm Lair", core=build_frost_wyrm, hill=dict(style="glacier", depth=28, steep=1.3),
                       biomes=biomes_any("frozen_peaks", "jagged_peaks", "snowy_slopes", "ice_plains", "grove")),
    "void_drake": dict(title="Void Drake Sanctum", core=build_void_drake,
                       hill=dict(style="scorched", depth=26, steep=1.3),
                       biomes=biomes_any("stony_peaks", "extreme_hills", "mesa", "jagged_peaks", "desert", "savanna",
                                         "ice_plains", "taiga")),
    "dartatzal": dict(title="Dartatzal Forge-Citadel", core=build_dartatzal, dim="nether", start_y=33,
                      hill=dict(style="slag", depth=16, lens=10),
                      biomes=biomes_any("nether_wastes", "basalt_deltas", "soulsand_valley", "crimson_forest")),
    "neanae": dict(title="Neanae Horned Temple", core=build_neanae, dim="nether", start_y=33,
                   hill=dict(style="fungal", depth=16, lens=10),
                   biomes=biomes_any("crimson_forest", "warped_forest", "nether_wastes")),
    "infernal_wyrm": dict(title="Infernal Wyrm Caldera", core=build_infernal_wyrm, dim="nether", start_y=33,
                          hill=dict(style="slag", depth=16, lens=10),
                          biomes=biomes_any("basalt_deltas", "soulsand_valley", "nether_wastes")),
    "druid": dict(title="Druid Grove", core=build_druid, hill=dict(style="grove"),
                  biomes=biomes_any("forest", "flower_forest", "meadow", "taiga", "swamp", "dappled_forest")),
}


# ---------------------------------------------------------------------------
# Stronghold loot: themed chests that also carry the road to the Ender
# Dragon (pearls, blaze rods, obsidian, flint and steel, eyes of ender).
# ---------------------------------------------------------------------------
L = f"{NS}:"


def it(name, weight, lo=1, hi=1, enchant=None):
    e = {"type": "item", "name": name if ":" in name else "minecraft:" + name, "weight": weight}
    fns = []
    if (lo, hi) != (1, 1):
        fns.append({"function": "set_count", "count": {"min": lo, "max": hi}})
    if enchant == "random":
        fns.append({"function": "enchant_randomly"})
    elif isinstance(enchant, tuple):
        fns.append({"function": "enchant_with_levels", "levels": {"min": enchant[0], "max": enchant[1]}})
    if fns:
        e["functions"] = fns
    return e


def pool(lo, hi, *entries, empty=0):
    ent = list(entries)
    if empty:
        ent.append({"type": "empty", "weight": empty})
    return {"rolls": {"min": lo, "max": hi}, "entries": ent}


STRONGHOLD_LOOT = {
    "goblin": [pool(4, 7, it("bone", 6, 2, 6), it("string", 5, 2, 5), it("arrow", 6, 4, 12), it("gunpowder", 4, 1, 4),
                        it("gold_nugget", 5, 3, 9), it("iron_nugget", 5, 3, 9), it("leather", 4, 1, 3), it("flint", 3, 1, 4),
                        it(L + "raw_bronze_blend", 4, 1, 3), it("coal", 4, 2, 6), it("bread", 3, 1, 3)),
               pool(1, 1, it(L + "bronze_dagger", 3), it(L + "bronze_sword", 2), it(L + "iron_dagger", 2),
                    it("bow", 2, enchant="random"), it("golden_apple", 1), it("ender_pearl", 1), empty=3)],
    "goblin_hoard": [pool(4, 6, it("gold_ingot", 6, 2, 7), it("gold_nugget", 5, 6, 18), it("raw_gold", 4, 2, 6),
                              it("emerald", 4, 1, 4), it("golden_carrot", 3, 2, 5), it(L + "ruby", 2, 1, 2)),
                     pool(1, 2, it("golden_helmet", 2, enchant="random"), it("golden_chestplate", 2, enchant="random"),
                          it("ender_pearl", 3, 1, 2), it("golden_apple", 2), it(L + "bronze_battleaxe", 2))],
    "dark_elf": [pool(3, 5, it("ender_pearl", 6, 1, 3), it(L + "shadow_essence", 5, 1, 3), it("obsidian", 3, 1, 4),
                          it("amethyst_shard", 4, 2, 6), it("arrow", 4, 4, 10), it("spider_eye", 3, 1, 3),
                          it(L + "sapphire", 3, 1, 2), it("experience_bottle", 3, 2, 5)),
                 pool(1, 1, it("enchanted_book", 4, enchant="random"), it("diamond", 2, 1, 2),
                      it(L + "sapphire_dagger", 2), it("bow", 2, enchant=(15, 30)), empty=1)],
    "high_elf": [pool(3, 5, it("lapis_lazuli", 5, 3, 9), it("experience_bottle", 5, 2, 6), it("emerald", 4, 2, 5),
                          it(L + "quartz_crystal", 4, 1, 3), it(L + "citrine_shard", 4, 1, 4), it("golden_apple", 2),
                          it("book", 4, 1, 3)),
                 pool(1, 2, it("enchanted_book", 5, enchant="random"), it("ender_eye", 2), it(L + "sapphire_staff", 1),
                      it(L + "ruby_staff", 1), it("ender_pearl", 3, 1, 2))],
    "wood_elf": [pool(4, 6, it("arrow", 8, 8, 20), it("apple", 5, 2, 5), it("sweet_berries", 5, 3, 8),
                          it("leather", 4, 1, 4), it("feather", 4, 2, 6), it("string", 4, 2, 5), it("oak_sapling", 2, 1, 3),
                          it("emerald", 3, 1, 3)),
                 pool(1, 1, it("bow", 4, enchant=(10, 25)), it("crossbow", 2, enchant="random"), it("ender_pearl", 2),
                      empty=2)],
    "wood_elf_canopy": [pool(3, 5, it("golden_apple", 3, 1, 2), it("emerald", 5, 2, 6), it("arrow", 4, 10, 24),
                                 it("experience_bottle", 3, 2, 4), it("ender_pearl", 3, 1, 2)),
                        pool(1, 1, it("bow", 5, enchant=(20, 30)), it("enchanted_book", 3, enchant="random"))],
    "druid": [pool(4, 7, it(L + "corn_seeds", 4, 2, 6), it(L + "strawberry_seeds", 4, 2, 6), it(L + "turnip_seeds", 4, 2, 6),
                       it(L + "frostberry_seeds", 3, 1, 4), it("bone_meal", 5, 3, 9), it("golden_carrot", 3, 1, 4),
                       it("glistering_melon_slice", 3, 1, 3), it("honey_bottle", 3, 1, 2), it("glow_berries", 3, 2, 6),
                       it("spruce_sapling", 2, 1, 3)),
              pool(1, 1, it("golden_apple", 3), it("ender_pearl", 2), it("experience_bottle", 3, 3, 6), empty=2)],
    "druid_barrow": [pool(3, 5, it("bone", 5, 2, 6), it("gold_nugget", 5, 4, 12), it("amethyst_shard", 3, 1, 4),
                              it("candle", 3, 1, 3), it("ender_pearl", 3, 1, 2)),
                     pool(1, 1, it("iron_sword", 3, enchant=(10, 20)), it("enchanted_book", 3, enchant="random"),
                          it("golden_apple", 2))],
    "vampire": [pool(4, 6, it("gold_ingot", 5, 1, 4), it("emerald", 4, 1, 4), it("glass_bottle", 3, 1, 3),
                         it("redstone", 4, 2, 8), it("book", 3, 1, 3), it("clock", 1), it("ender_pearl", 4, 1, 2),
                         it(L + "shadow_essence", 4, 1, 2), it("candle", 2, 1, 3)),
                pool(1, 1, it("enchanted_book", 3, enchant="random"), it(L + "ruby", 3, 1, 3), it("golden_apple", 1),
                     empty=2)],
    "vampire_crypt": [pool(3, 5, it("ender_pearl", 6, 2, 4), it("gold_ingot", 4, 2, 6), it("obsidian", 3, 2, 5),
                               it(L + "shadow_essence", 4, 1, 3), it("bone", 3, 2, 5)),
                      pool(1, 2, it("diamond", 3, 1, 3), it("enchanted_golden_apple", 1), it("golden_apple", 3),
                           it("enchanted_book", 3, enchant=(20, 30)))],
    "centaur": [pool(4, 6, it("arrow", 8, 8, 20), it("leather", 5, 2, 6), it("wheat", 4, 4, 10), it("carrot", 4, 2, 6),
                         it("golden_carrot", 3, 1, 4), it("emerald", 3, 1, 4), it("saddle", 2), it("lead", 2, 1, 2)),
                pool(1, 1, it("bow", 4, enchant=(10, 25)), it("iron_horse_armor", 3), it("golden_horse_armor", 2),
                     it("diamond_horse_armor", 1), it(L + "bronze_chestplate", 2), it(L + "bronze_helmet", 2))],
    "minotaur": [pool(3, 5, it("iron_ingot", 6, 2, 6), it("gold_ingot", 4, 1, 4), it("bone", 4, 2, 6),
                          it("diamond", 2, 1, 2), it("obsidian", 3, 1, 3), it(L + "bronze_ingot", 4, 2, 5)),
                 pool(1, 1, it(L + "iron_battleaxe", 3), it(L + "iron_warhammer", 3), it(L + "bronze_halberd", 2),
                      it("golden_apple", 2), empty=2)],
    "minotaur_arena": [pool(3, 5, it("diamond", 6, 2, 5), it("obsidian", 6, 4, 8), it("gold_ingot", 4, 3, 8),
                                it("flint_and_steel", 3), it("experience_bottle", 3, 3, 8)),
                       pool(1, 2, it(L + "diamond_warhammer", 2), it(L + "diamond_battleaxe", 2),
                            it("enchanted_book", 3, enchant=(20, 30)), it("golden_apple", 3, 1, 2))],
    "gargoyle": [pool(3, 5, it("obsidian", 6, 2, 6), it("flint", 3, 2, 5), it("iron_ingot", 4, 1, 4),
                          it("gold_ingot", 3, 1, 3), it("candle", 3, 1, 4), it("amethyst_shard", 3, 1, 4)),
                 pool(1, 1, it("flint_and_steel", 4), it("enchanted_book", 3, enchant="random"), it("diamond", 1),
                      empty=1)],
    "gargoyle_belfry": [pool(3, 4, it("obsidian", 6, 6, 10), it("crying_obsidian", 2, 1, 3), it("gold_ingot", 3, 2, 5),
                                 it("diamond", 2, 1, 2)),
                        pool(1, 1, it("flint_and_steel", 5), it("enchanted_book", 2, enchant=(20, 30)))],
    "serpent": [pool(4, 6, it("emerald", 6, 2, 6), it("gold_ingot", 5, 2, 6), it("slime_ball", 4, 2, 5),
                         it("spider_eye", 3, 1, 3), it(L + "ruby", 3, 1, 3), it(L + "sapphire", 3, 1, 3),
                         it("cocoa_beans", 3, 2, 6)),
                pool(1, 1, it("golden_apple", 3), it("diamond", 2, 1, 2), it("ender_pearl", 2, 1, 2), empty=2)],
    "serpent_shrine": [pool(3, 5, it("emerald", 5, 4, 10), it("gold_ingot", 4, 4, 9), it("diamond", 4, 2, 4),
                                it("golden_apple", 3, 1, 2)),
                       pool(1, 1, it("enchanted_golden_apple", 1), it("totem_of_undying", 1),
                            it("enchanted_book", 3, enchant=(25, 30)), it(L + "emerald_greatsword", 2))],
    "harpy": [pool(4, 6, it("feather", 8, 4, 12), it("phantom_membrane", 3, 1, 3), it("arrow", 4, 4, 12),
                       it("gold_nugget", 5, 4, 12), it("emerald", 3, 1, 3), it(L + "sapphire", 2, 1, 2),
                       it(L + "ruby", 2, 1, 2), it("ender_pearl", 3, 1, 2)),
              pool(1, 1, it("golden_apple", 2), it("bow", 3, enchant=(10, 25)), it("diamond", 1), empty=2)],
    "treant": [pool(4, 6, it("apple", 6, 2, 6), it("bone_meal", 5, 4, 12), it("glow_berries", 4, 2, 6),
                        it("oak_sapling", 3, 1, 4), it("dark_oak_sapling", 3, 1, 4), it("emerald", 3, 2, 5),
                        it("moss_block", 2, 2, 6)),
               pool(1, 2, it("golden_apple", 4, 1, 2), it("enchanted_book", 3, enchant="random"), it("ender_eye", 1),
                    it("ender_pearl", 3, 1, 2))],
    "frost_wyrm_hoard": [pool(4, 6, it("diamond", 6, 3, 6), it("gold_ingot", 5, 4, 10), it("ender_eye", 5, 1, 3),
                                  it(L + "frostberry", 3, 2, 6), it("blue_ice", 3, 2, 6), it(L + "sapphire", 4, 2, 4)),
                         pool(1, 2, it("enchanted_book", 3, enchant=(25, 30)), it("diamond_chestplate", 2, enchant=(20, 30)),
                              it(L + "wyrm_heart", 1), it("golden_apple", 3, 1, 2))],
    "void_drake_hoard": [pool(4, 6, it("ender_pearl", 8, 3, 8), it("ender_eye", 5, 2, 4), it("obsidian", 4, 4, 10),
                                  it("crying_obsidian", 3, 2, 5), it("diamond", 3, 2, 4), it("amethyst_shard", 3, 3, 8)),
                         pool(1, 2, it(L + "wyrm_heart", 1), it("enchanted_book", 3, enchant=(25, 30)),
                              it("golden_apple", 3, 1, 2), it(L + "shadow_essence", 3, 2, 4))],
    "dartatzal": [pool(4, 6, it("blaze_rod", 6, 1, 3), it(L + "ember_scale", 5, 1, 3), it("iron_ingot", 4, 2, 6),
                           it("gold_ingot", 4, 2, 6), it("fire_charge", 3, 1, 4), it("magma_cream", 3, 1, 3)),
                  pool(1, 1, it("netherite_scrap", 1), it(L + "ruby_greatsword", 2), it(L + "iron_battleaxe", 2),
                       it("golden_apple", 2), empty=2)],
    "dartatzal_forge": [pool(4, 6, it("blaze_rod", 6, 3, 6), it("iron_ingot", 6, 4, 10), it("gold_ingot", 4, 3, 8),
                                 it(L + "bronze_ingot", 4, 3, 8), it(L + "ember_scale", 4, 2, 4), it("coal", 3, 4, 12)),
                        pool(1, 2, it("netherite_scrap", 2, 1, 2), it(L + "ruby_warhammer", 2), it(L + "ruby_halberd", 2),
                             it("anvil", 1), it("diamond", 2, 1, 2))],
    "dartatzal_throne": [pool(3, 5, it("blaze_rod", 6, 4, 8), it(L + "ember_scale", 5, 3, 6), it("gold_block", 3, 1, 2),
                                  it("diamond", 3, 2, 4)),
                         pool(1, 2, it("netherite_ingot", 1), it("enchanted_book", 3, enchant=(25, 30)),
                              it("golden_apple", 3, 1, 2), it(L + "dragonbane_greatsword", 1))],
    "neanae": [pool(4, 6, it("gold_ingot", 6, 3, 8), it("nether_wart", 4, 3, 9), it("quartz", 4, 4, 12),
                        it("glowstone_dust", 4, 3, 9), it("blaze_powder", 3, 1, 4), it("ender_pearl", 4, 1, 2),
                        it("emerald", 3, 2, 5), it("magenta_dye", 2, 2, 6), it("cyan_dye", 2, 2, 6)),
               pool(1, 1, it("golden_apple", 2), it("enchanted_book", 2, enchant="random"), it("blaze_rod", 3, 1, 2),
                    empty=1)],
    "infernal_wyrm_hoard": [pool(4, 6, it("blaze_rod", 6, 4, 10), it("ender_eye", 5, 2, 4), it("gold_block", 3, 1, 3),
                                     it(L + "ember_scale", 5, 2, 5), it("diamond", 3, 2, 4)),
                            pool(1, 2, it("netherite_scrap", 3, 1, 3), it(L + "wyrm_heart", 2),
                                 it("enchanted_book", 3, enchant=(25, 30)), it("golden_apple", 3, 1, 2))],
}


def write_loot():
    LOOT_DIR.mkdir(parents=True, exist_ok=True)
    for name, pools in STRONGHOLD_LOOT.items():
        write_json(LOOT_DIR / f"{name}.json", {"pools": pools})


def write_sites_js():
    lines = ["// Generated by tools/gen_race_strongholds.py: do not edit by hand.",
             "// Stronghold titles, dimensions and structure ids for the race strongholds.",
             "export const RACE_STRONGHOLDS = {"]
    for race, spec in STRONGHOLDS.items():
        lines.append(f'  {race}: {{ title: "{spec["title"]}", dimension: "{spec.get("dim", "overworld")}", '
                     f'structure: "{NS}:race_{race}" }},')
    lines.append("};")
    (BP / "scripts" / "race_sites.js").write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Hillsides: what each stronghold's slopes and cliffs are made of. The first
# cover block is the usual topsoil; the others are (block, share) patches.
# ---------------------------------------------------------------------------
HILLS = {
    "meadow": dict(cover=("grass_block", ("coarse_dirt", 0.05)), soil=(("dirt", 5), ("coarse_dirt", 1)),
                   rock=(("stone", 5), ("andesite", 2), ("cobblestone", 1), ("dirt", 1))),
    "warren": dict(cover=("grass_block", ("coarse_dirt", 0.22), ("podzol", 0.12)),
                   soil=(("dirt", 3), ("coarse_dirt", 2), ("dirt_with_roots", 1)),
                   rock=(("stone", 3), ("cobblestone", 1), ("mossy_cobblestone", 1), ("coarse_dirt", 1), ("dirt", 1))),
    "grove": dict(cover=("grass_block", ("moss_block", 0.2), ("podzol", 0.15)),
                  soil=(("dirt", 3), ("dirt_with_roots", 2), ("moss_block", 1)),
                  rock=(("stone", 4), ("mossy_cobblestone", 2), ("andesite", 1), ("dirt_with_roots", 1))),
    "gloom": dict(cover=("podzol", ("coarse_dirt", 0.25), ("cobbled_deepslate", 0.15), ("moss_block", 0.1)),
                  soil=(("coarse_dirt", 2), ("dirt", 2), ("tuff", 1)),
                  rock=(("deepslate", 4), ("cobbled_deepslate", 3), ("tuff", 2), ("smooth_basalt", 1))),
    "chalk": dict(cover=("grass_block", ("moss_block", 0.06)), soil=(("dirt", 4), ("calcite", 1)),
                  rock=(("calcite", 4), ("diorite", 3), ("stone", 2), ("smooth_quartz", 0.4))),
    "barrow": dict(cover=("grass_block", ("podzol", 0.3), ("coarse_dirt", 0.15), ("gravel", 0.08)),
                   soil=(("dirt", 3), ("coarse_dirt", 2)),
                   rock=(("stone", 3), ("cobbled_deepslate", 2), ("andesite", 2), ("tuff", 1))),
    "dust": dict(cover=("coarse_dirt", ("sand", 0.3), ("red_sand", 0.15), ("grass_block", 0.08)),
                 soil=(("coarse_dirt", 2), ("sandstone", 2), ("dirt", 1)),
                 rock=(("sandstone", 3), ("stone", 2), ("hardened_clay", 2), ("orange_terracotta", 1))),
    "crag": dict(cover=("stone", ("grass_block", 0.35), ("gravel", 0.15), ("andesite", 0.15)),
                 soil=(("stone", 3), ("gravel", 1), ("andesite", 1)),
                 rock=(("stone", 5), ("andesite", 3), ("cobblestone", 1), ("tuff", 1))),
    "glacier": dict(cover=("snow", ("packed_ice", 0.12), ("stone", 0.1)), soil=(("snow", 3), ("packed_ice", 2)),
                    rock=(("packed_ice", 4), ("stone", 3), ("blue_ice", 1), ("snow", 1))),
    "scorched": dict(cover=("coarse_dirt", ("tuff", 0.25), ("gravel", 0.15), ("blackstone", 0.12)),
                     soil=(("coarse_dirt", 2), ("tuff", 2), ("blackstone", 1)),
                     rock=(("blackstone", 3), ("tuff", 2), ("stone", 2), ("obsidian", 0.6), ("crying_obsidian", 0.15))),
    "slag": dict(cover=("blackstone", ("basalt", 0.3), ("magma", 0.06), ("netherrack", 0.2)),
                 soil=(("blackstone", 3), ("netherrack", 2)),
                 rock=(("blackstone", 3), ("basalt", 3), ("smooth_basalt", 1), ("magma", 0.4))),
    "fungal": dict(cover=("crimson_nylium", ("warped_nylium", 0.4), ("netherrack", 0.15), ("soul_soil", 0.1)),
                   soil=(("netherrack", 4), ("nether_wart_block", 1)),
                   rock=(("netherrack", 5), ("blackstone", 1), ("basalt", 1))),
}


def hill_mixes(style: str, seed: int):
    h = HILLS[style]
    patches = h["cover"][1:]
    cover = [(h["cover"][0], 1.0 - sum(w for _, w in patches))] + list(patches)
    return (Mix(*cover, scale=0, seed=seed + 1), Mix(*h["soil"], scale=2.0, seed=seed + 2),
            Mix(*h["rock"], scale=3.0, seed=seed + 3))


def write_cover_processors():
    """Processor lists that dress the slopes cut into rising land: stand-in
    cells over air or liquid give way to it, the rest become topsoil."""
    def spec(b):
        name, states = blk(b) if isinstance(b, str) else b
        return {"name": name, "states": dict(states)} if states else name

    for style, h in HILLS.items():
        def rule(out, p=None, at=None):
            r = {"input_predicate": {"predicate_type": "minecraft:block_match", "block": COVER_MARK[0]}}
            if p is not None:
                r["input_predicate"] = {"predicate_type": "minecraft:random_block_match", "block": COVER_MARK[0],
                                        "probability": round(p, 3)}
            if at is not None:
                r["location_predicate"] = {"predicate_type": "minecraft:block_match", "block": at}
            r["output_state"] = spec(out)
            return r
        rules = [rule(b, at="minecraft:" + b) for b in ("air", "water", "lava", "sand", "red_sand")]
        left = 1.0
        for b, share in h["cover"][1:]:
            rules.append(rule(b, p=share / left))
            left -= share
        rules.append(rule(h["cover"][0]))
        write_json(WORLDGEN / "processors" / f"race_cover_{style}.json", {
            "format_version": FORMAT, "minecraft:processor_list": {
                "description": {"identifier": f"{NS}:race_cover_{style}"},
                "processors": [{"processor_type": "minecraft:rule", "rules": rules}]}})


# ---------------------------------------------------------------------------
# Worldgen + output
# ---------------------------------------------------------------------------
def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def build(race: str, spec: dict, salt: int):
    core = spec["core"]()
    wings = spec["wings"]() if spec.get("wings") else []
    hill = dict(HILL_DEFAULTS, **spec["hill"])
    cover, soil, rock = hill_mixes(hill["style"], seed=300)
    for piece in [core] + wings:
        piece.settle(hill["pad"], hill["depth"] if piece is core else min(hill["depth"], 14), cover, soil, rock,
                     path=hill.get("path"), steep=hill["steep"], lens=hill.get("lens"))
    if not core.jigsaws:
        # Bedrock never generates a jigsaw structure whose start piece has no jigsaw
        # block (verified on BDS 1.26.71), so a single-piece core gets one anchor
        # connector whose pool only holds an empty element.
        cx, cz = core.sx // 2, core.sz // 2
        core.jigsaw(cx, core.ground, cz, "n", name=f"{NS}:race_core_anchor", target=f"{NS}:race_{race}_wing",
                    pool=f"{NS}:race_{race}/wings")
    for piece in [core] + wings:
        piece.save()
    pools = {}
    pools[f"{NS}:race_{race}/core"] = [(core, 1)]
    if wings:
        pools[f"{NS}:race_{race}/wings"] = [(w, 2) for w in wings] + \
            ([(None, spec["wing_empty"])] if spec.get("wing_empty", 1) else [])
    else:
        pools[f"{NS}:race_{race}/wings"] = [(None, 1)]
    for pid, elems in pools.items():
        els = []
        for piece, w in elems:
            if piece is None:
                els.append({"element": {"element_type": "minecraft:empty_pool_element"}, "weight": w})
            else:
                els.append({"element": {"element_type": "minecraft:single_pool_element", "location": piece.location,
                                        "projection": "rigid", "processors": f"{NS}:race_cover_{hill['style']}"},
                            "weight": w})
        write_json(WORLDGEN / "template_pools" / f"race_{race}_{pid.rsplit('/', 1)[1]}.json",
                   {"format_version": FORMAT, "minecraft:template_pool": {
                       "description": {"identifier": pid}, "elements": els}})
    nether = spec.get("dim") == "nether"
    js = {
        "description": {"identifier": f"{NS}:race_{race}"},
        "step": "surface_structures",
        "terrain_adaptation": "none",  # settle() already shapes the land
        "start_pool": f"{NS}:race_{race}/core",
        "max_depth": 1,
        "start_height": {"type": "constant", "value": {"absolute": spec.get("start_y", 0) - core.ground}},
        "max_distance_from_center": 116,
        "biome_filters": spec["biomes"],
    }
    if not nether:
        js["heightmap_projection"] = "world_surface"
    write_json(WORLDGEN / "structures" / f"race_{race}.json", {"format_version": FORMAT, "minecraft:jigsaw": js})
    return core, wings


def main(argv):
    only = set(argv)
    write_loot()
    write_sites_js()
    write_grids()
    write_cover_processors()
    for i, (race, spec) in enumerate(STRONGHOLDS.items()):
        if only and race not in only:
            continue
        core, wings = build(race, spec, 7100 + i)
        print(f"{race:14s} core {core.sx}x{core.sy}x{core.sz}  wings {len(wings)}  "
              f"markers {sum(len(p.entities) for p in [core] + wings)}")


if __name__ == "__main__":
    main(sys.argv[1:])
