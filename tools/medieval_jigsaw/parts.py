"""Reusable medieval building parts: roofs, timber-frame walls, interiors, decor.

All buildings are authored with their street front on the north edge (z = 0)
and a door connector in the front margin; the jigsaw system rotates them.
"""
from __future__ import annotations

from .core import MC, NS, Piece, VEC
from .styles import m

AIR = MC + "air"
CARPET = {c: f"{MC}{c}_carpet" for c in ("red", "blue", "yellow", "orange", "green", "white", "brown", "cyan",
                                          "light_gray", "purple", "black", "gray", "lime", "magenta", "pink")}
FLOWERS = ["poppy", "dandelion", "cornflower", "oxeye_daisy", "azure_bluet", "allium", "lily_of_the_valley",
           "red_tulip", "orange_tulip"]


def pick(p, weighted):
    return p.rng.choices([b for b, _ in weighted], [w for _, w in weighted])[0]


# ---------------------------------------------------------------------------
# Roofs
# ---------------------------------------------------------------------------
def roof(p: Piece, S, wx1, wx2, wz1, wz2, y0, ridge="x", kind=None, overhang=(1, 1, 1, 1), gable=None,
         gable_window=True):
    """Roof over walls (wx1..wx2, wz1..wz2) whose eave row sits at y0.

    overhang = (front/north, back/south, west, east) extra cells.
    Returns the highest y used.
    """
    kind = kind or S["roof_kind"]
    if kind == "flat":
        return flat_roof(p, S, wx1, wx2, wz1, wz2, y0)
    on, os_, ow, oe = overhang
    xa, xb = max(0, wx1 - ow), min(p.sx - 1, wx2 + oe)
    za, zb = max(0, wz1 - on), min(p.sz - 1, wz2 + os_)
    gable = gable or (S["roof_block"] if kind in ("steep",) else None)
    if ridge == "x":
        ulo, uhi, vlo, vhi = xa, xb, za, zb
        planes = (wx1, wx2)
        hi_front, hi_back = "south", "north"

        def xyz(u, v):
            return u, v
    else:
        ulo, uhi, vlo, vhi = za, zb, xa, xb
        planes = (wz1, wz2)
        hi_front, hi_back = "east", "west"

        def xyz(u, v):
            return v, u
    steep = kind == "steep"
    top = y0
    s = 0
    while True:
        a, b = vlo + s, vhi - s
        if a > b:
            break
        y = y0 + (2 * s if steep else s)
        top = max(top, y)
        layers = [y] if (not steep or s == 0) else [y - 1, y]
        # gable infill between the slopes on both gable planes
        for gy in layers:
            for v in range(a + 1, b):
                for u in planes:
                    x, z = xyz(u, v)
                    if s == 0:
                        p.log(x, gy, z, S["beam"], "x" if ridge == "z" else "z")
                    else:
                        p.set(x, gy, z, gable or pick(p, S["infill"]))
        for u in range(ulo, uhi + 1):
            for v, hi in ((a, hi_front), (b, hi_back)):
                x, z = xyz(u, v)
                if a == b:
                    if kind == "thatch":
                        p.hay(x, y, z, "x" if ridge == "x" else "z")
                    else:
                        p.set(x, y, z, S["roof_block"])
                    p.slab(x, y + 1, z, S["roof_slab"]) if kind != "thatch" else p.hay(x, y + 1, z)
                    top = max(top, y + 1)
                    continue
                if kind == "thatch" and s > 0:
                    p.hay(x, y, z, "x" if ridge == "x" else "z")
                    continue
                if steep and s > 0:
                    p.set(x, y - 1, z, S["roof_block"])
                p.stairs(x, y, z, S["roof"], hi)
        s += 1
    # small attic window in each gable
    if gable_window and (vhi - vlo) >= 6:
        mid = (vlo + vhi) // 2
        for u in planes:
            x, z = xyz(u, mid)
            wy = y0 + (3 if steep else 2)
            if p.name_at(x, wy, z) not in (None, AIR) and "stairs" not in (p.name_at(x, wy, z) or ""):
                p.set(x, wy, z, m(S["window"]) if "pane" in S["window"] else S["window"])
    return top


def flat_roof(p: Piece, S, wx1, wx2, wz1, wz2, y0):
    """Desert terrace roof: solid deck, crenellated parapet and a shade awning."""
    p.box(wx1, y0, wz1, wx2, y0, wz2, S["roof_block"])
    for x in range(wx1, wx2 + 1):
        for z in (wz1, wz2):
            p.set(x, y0 + 1, z, S["stone"]) if (x + z) % 2 == 0 else p.slab(x, y0 + 1, z, S["stone_slab"])
    for z in range(wz1, wz2 + 1):
        for x in (wx1, wx2):
            p.set(x, y0 + 1, z, S["stone"]) if (x + z) % 2 == 0 else p.slab(x, y0 + 1, z, S["stone_slab"])
    for x, z in ((wx1, wz1), (wx2, wz1), (wx1, wz2), (wx2, wz2)):
        p.set(x, y0 + 1, z, S["stone_accent"])
        p.slab(x, y0 + 2, z, S["stone_slab"])
    # awning over the back half of the terrace
    if wx2 - wx1 >= 4 and wz2 - wz1 >= 4:
        ax1, ax2, az1, az2 = wx1 + 1, wx2 - 1, (wz1 + wz2) // 2, wz2 - 1
        for x, z in ((ax1, az1), (ax2, az1), (ax1, az2), (ax2, az2)):
            p.box(x, y0 + 1, z, x, y0 + 2, z, S["fence"])
        for x in range(ax1, ax2 + 1):
            for z in range(az1, az2 + 1):
                p.set(x, y0 + 3, z, f"{MC}{S['wool'] if (x - ax1) % 2 == 0 else 'white'}_wool")
        p.barrel(ax1 + 1, y0 + 1, az2, None)
        p.set(ax2 - 1, y0 + 1, az2, S["trim_block"])
        p.lantern(ax2 - 1, y0 + 2, az2)
        return y0 + 3
    return y0 + 2


# ---------------------------------------------------------------------------
# Walls
# ---------------------------------------------------------------------------
def frame_ring(p: Piece, S, x1, x2, z1, z2, y1, y2, *, stone=False, windows=True, tall_windows=False,
               post_every=3, skip=()):
    """Perimeter wall from y1..y2 with posts, infill and windows."""
    win = m(S["window"])
    perim = []
    for x in range(x1, x2 + 1):
        perim.append((x, z1, x - x1, x2 - x1))
        perim.append((x, z2, x - x1, x2 - x1))
    for z in range(z1 + 1, z2):
        perim.append((x1, z, z - z1, z2 - z1))
        perim.append((x2, z, z - z1, z2 - z1))
    for (x, z, i, n) in perim:
        corner = (x in (x1, x2)) and (z in (z1, z2))
        post = corner or (i % post_every == 0 and 0 < i < n and n - i >= 2)
        for y in range(y1, y2 + 1):
            if (x, y, z) in skip:
                continue
            if corner or (post and not stone):
                p.log(x, y, z, S["frame"])
            elif stone:
                p.set(x, y, z, pick(p, S["ground"]))
            else:
                p.set(x, y, z, pick(p, S["infill"]))
        if windows and not corner and not post and 1 <= i <= n - 1:
            bay = i % post_every
            if (post_every == 3 and bay == 2) or (post_every != 3 and i % 2 == 0):
                wy = [y1 + 1] + ([y1 + 2] if tall_windows and y2 - y1 >= 2 else [])
                for y in wy:
                    if (x, y, z) not in skip and y <= y2:
                        p.set(x, y, z, win)


def beam_ring(p: Piece, S, x1, x2, z1, z2, y):
    for x in range(x1, x2 + 1):
        p.log(x, y, z1, S["beam"], "x")
        p.log(x, y, z2, S["beam"], "x")
    for z in range(z1, z2 + 1):
        p.log(x1, y, z, S["beam"], "z")
        p.log(x2, y, z, S["beam"], "z")
    for x, z in ((x1, z1), (x1, z2), (x2, z1), (x2, z2)):
        p.log(x, y, z, S["frame"])


# ---------------------------------------------------------------------------
# Furniture
# ---------------------------------------------------------------------------
def ring_cells(x1, x2, z1, z2):
    """Interior cells touching a wall, with the direction of that wall."""
    out = []
    for x in range(x1, x2 + 1):
        out.append((x, z2, "south"))
    for z in range(z2 - 1, z1 - 1, -1):
        out.append((x2, z, "east"))
    for x in range(x2 - 1, x1 - 1, -1):
        out.append((x, z1, "north"))
    for z in range(z1 + 1, z2):
        out.append((x1, z, "west"))
    seen, res = set(), []
    for c in out:
        if (c[0], c[1]) not in seen:
            seen.add((c[0], c[1]))
            res.append(c)
    return res


def furnish(p: Piece, S, x1, x2, z1, z2, y, items, reserved=(), villagers=0, rug=True, light=True,
            ceiling=None):
    """Place props around the room (x1..x2, z1..z2) whose floor is at y."""
    used = set(reserved)
    win = m(S["window"])

    def free(x, z):
        return (x, z) not in used and x1 <= x <= x2 and z1 <= z <= z2 and \
            p.name_at(x, y + 1, z) in (AIR, None)

    def window_behind(x, z, wall):
        dx, dz = VEC[wall]
        return p.name_at(x + dx, y + 2, z + dz) == win

    cells = ring_cells(x1, x2, z1, z2)
    ci = 0
    for item in items:
        placed = False
        for k in range(len(cells)):
            x, z, wall = cells[(ci + k) % len(cells)]
            if not free(x, z):
                continue
            dx, dz = VEC[wall]
            ix, iz = x - dx, z - dz  # one step into the room
            inward = {"north": "south", "south": "north", "east": "west", "west": "east"}[wall]
            if item == "bed":
                if not free(ix, iz):
                    continue
                p.bed(ix, y + 1, iz, wall, S["bed"])
                used.update({(x, z), (ix, iz)})
            elif item == "bookshelf":
                if window_behind(x, z, wall):
                    continue
                p.box(x, y + 1, z, x, y + 2, z, MC + "bookshelf")
                used.add((x, z))
            elif item == "table":
                if not free(ix, iz):
                    continue
                p.slab(x, y + 1, z, S["trim_slab"], top=True)
                p.stairs(ix, y + 1, iz, S["trim"], inward)
                used.update({(x, z), (ix, iz)})
            elif item == "chest":
                p.chest(x, y + 1, z, inward, S.get("_loot", "town_house"))
                used.add((x, z))
            elif item == "barrel":
                p.barrel(x, y + 1, z, S.get("_barrel_loot"))
                used.add((x, z))
            elif item == "crafting":
                p.set(x, y + 1, z, MC + "crafting_table")
                used.add((x, z))
            elif item in ("furnace", "smoker", "blast_furnace", "lectern", "stonecutter_block", "anvil",
                          "chest_plain"):
                blk = MC + ("chest" if item == "chest_plain" else item)
                p.facing_block(x, y + 1, z, blk, inward)
                used.add((x, z))
            elif item == "loom":
                p.set(x, y + 1, z, MC + "loom", {"direction": 0})
                used.add((x, z))
            elif item == "grindstone":
                p.set(x, y + 1, z, MC + "grindstone", {"attachment": "standing", "direction": 0})
                used.add((x, z))
            elif item == "cauldron":
                p.set(x, y + 1, z, MC + "cauldron", {"cauldron_liquid": "water", "fill_level": 6})
                used.add((x, z))
            elif item == "lava_cauldron":
                p.set(x, y + 1, z, MC + "cauldron", {"cauldron_liquid": "lava", "fill_level": 6})
                used.add((x, z))
            elif item == "brewing_stand":
                p.set(x, y + 1, z, MC + "brewing_stand", {"brewing_stand_slot_a_bit": False,
                                                          "brewing_stand_slot_b_bit": False,
                                                          "brewing_stand_slot_c_bit": False})
                used.add((x, z))
            elif item == "composter":
                p.set(x, y + 1, z, MC + "composter", {"composter_fill_level": 3})
                used.add((x, z))
            elif item == "hay":
                p.hay(x, y + 1, z)
                used.add((x, z))
            elif item == "lantern_post":
                p.set(x, y + 1, z, S["fence"])
                p.lantern(x, y + 2, z)
                used.add((x, z))
            elif item == "plant":
                p.set(x, y + 1, z, MC + "flower_pot")
                used.add((x, z))
            elif item.startswith("block:"):
                p.set(x, y + 1, z, m(item[6:]))
                used.add((x, z))
            else:  # plain block (job sites without orientation)
                p.set(x, y + 1, z, m(item))
                used.add((x, z))
            ci = (ci + k + 2) % len(cells)
            placed = True
            break
        if not placed:
            continue
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    if rug and x2 - x1 >= 3 and z2 - z1 >= 3:
        for x in range(cx - 1, cx + 1 + ((x2 - x1) % 2 == 0)):
            for z in range(cz - 1, cz + 1):
                if free(x, z):
                    p.set(x, y + 1, z, CARPET.get(S["wool"], MC + "red_carpet"))
    if light and ceiling is not None:
        drop = 2 if ceiling - y >= 4 else 1
        if p.name_at(cx, ceiling, cz) not in (AIR, None):
            p.chandelier(cx, ceiling, cz, drop=drop)
    for i in range(villagers):
        vx, vz = cx + (i % 2), cz - (i // 2)
        p.ent("villager_v2", vx, y + 1, vz)


def interior_stairs(p: Piece, S, x, y, z, toward="east", n=3):
    """Solid stair flight climbing n steps from (x, y+1, z) toward ``toward``; opens the floor above."""
    dx, dz = VEC[toward]
    for i in range(n):
        sx, sz = x + dx * i, z + dz * i
        p.stairs(sx, y + 1 + i, sz, S["trim"], toward)
        for k in range(i):
            p.set(sx, y + 1 + k, sz, S["trim_block"])
        p.set(sx, y + n + 1, sz, AIR)
        p.set(sx, y + n + 2, sz, AIR)
    # landing support
    return [(x + dx * i, z + dz * i) for i in range(n + 1)]


# ---------------------------------------------------------------------------
# Small outdoor props
# ---------------------------------------------------------------------------
def lamp_post(p: Piece, S, x, y, z, h=3):
    p.box(x, y + 1, z, x, y + h, z, S["fence"])
    p.lantern(x, y + h + 1, z)


def hanging_lamp_post(p: Piece, S, x, y, z, arm="north", h=4):
    p.box(x, y + 1, z, x, y + h, z, S["fence"])
    dx, dz = VEC[arm]
    p.set(x + dx, y + h, z + dz, S["fence"])
    p.lantern(x + dx, y + h - 1, z + dz, hanging=True)


def tree(p: Piece, S, x, y, z, h=4, r=2):
    p.logs(x, y + 1, z, x, y + h, z, m(S["log"]))
    leaves = S["leaves"]
    for dy in range(-1, 2):
        rr = r if dy < 1 else r - 1
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                if abs(dx) + abs(dz) > rr + (1 if dy < 0 else 0):
                    continue
                if (dx, dz) == (0, 0) and dy < 1:
                    continue
                if p.name_at(x + dx, y + h + dy, z + dz) in (AIR, None):
                    p.leaves(x + dx, y + h + dy, z + dz, leaves)
    p.leaves(x, y + h + 1, z, leaves)
    p.leaves(x, y + h + 2, z, leaves) if r >= 2 else None


def planter_tree(p: Piece, S, x, y, z):
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx or dz:
                p.slab(x + dx, y + 1, z + dz, S["stone_slab"], top=False)
    p.set(x, y, z, MC + "grass_block")
    tree(p, S, x, y, z, h=4, r=2)


def flower_bed(p: Piece, x1, z1, x2, z2, y):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            p.set(x, y, z, MC + "grass_block")
            p.set(x, y + 1, z, MC + p.rng.choice(FLOWERS))


def market_stall(p: Piece, S, x, y, z, color, facing="north", goods=("pumpkin", "melon_block", "hay")):
    """3x2 stall with a wool awning; counter faces ``facing``."""
    p.box(x, y + 1, z, x, y + 3, z, S["fence"])
    p.box(x + 2, y + 1, z, x + 2, y + 3, z, S["fence"])
    p.box(x, y + 1, z + 2, x, y + 3, z + 2, S["fence"])
    p.box(x + 2, y + 1, z + 2, x + 2, y + 3, z + 2, S["fence"])
    for dx in range(3):
        for dz in range(3):
            p.set(x + dx, y + 4, z + dz, f"{MC}{color if (dx + dz) % 2 == 0 else 'white'}_wool")
    front = z if facing == "north" else z + 2
    for dx in (1,):
        p.slab(x + dx, y + 1, front, S["trim_slab"], top=True)
    g = goods[p.rng.randrange(len(goods))]
    if g == "hay":
        p.hay(x + 1, y + 1, z + 1)
    else:
        p.set(x + 1, y + 1, z + 1, m(g), {"minecraft:cardinal_direction": "north"} if "pumpkin" in g else None)
    p.barrel(x + 1, y + 1, z + 2 if facing == "north" else z, None)


def well(p: Piece, S, x, y, z):
    """5x5 roofed well centred on (x, z)."""
    p.box(x - 2, y, z - 2, x + 2, y, z + 2, S["stone"])
    p.walls(x - 1, y + 1, z - 1, x + 1, y + 1, z + 1, S["stone"])
    p.water(x, y, z)
    p.water(x, y + 1, z)
    for dx, dz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        p.box(x + dx, y + 2, z + dz, x + dx, y + 3, z + dz, S["fence"])
    for dx in (-1, 0, 1):
        p.stairs(x + dx, y + 4, z - 1, S["roof"], "south")
        p.stairs(x + dx, y + 4, z + 1, S["roof"], "north")
        p.set(x + dx, y + 4, z, S["roof_block"]) if S["roof_kind"] != "thatch" else p.hay(x + dx, y + 4, z)
    p.chandelier(x, y + 4, z, drop=1)


def bench(p: Piece, S, x, y, z, back="south", n=2):
    dx, dz = (1, 0) if back in ("north", "south") else (0, 1)
    for i in range(n):
        p.stairs(x + dx * i, y + 1, z + dz * i, S["trim"], back)


def scarecrow(p: Piece, x, y, z, fence):
    p.set(x, y + 1, z, fence)
    p.hay(x, y + 2, z)
    p.set(x, y + 3, z, MC + "carved_pumpkin", {"minecraft:cardinal_direction": "north"})
    p.set(x - 1, y + 2, z, fence)
    p.set(x + 1, y + 2, z, fence)


def woodpile(p: Piece, S, x, y, z, length=2, axis="x"):
    for i in range(length):
        xx, zz = (x + i, z) if axis == "x" else (x, z + i)
        p.log(xx, y + 1, zz, m(S["log"]), axis)
        if i % 2 == 0:
            p.log(xx, y + 2, zz, m(S["log"]), axis)
