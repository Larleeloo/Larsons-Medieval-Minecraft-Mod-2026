"""Town buildings: homes, workshops and civic landmarks for every regional style.

Each builder returns a Piece whose street door sits on the north edge with a
``lm:building`` connector at (door_x, 0, 0).  Story k has its floor at y = 4k.
"""
from __future__ import annotations

import math

from .core import MC, NS, Piece
from .parts import (AIR, CARPET, beam_ring, bench, flower_bed, frame_ring, furnish, interior_stairs, lamp_post,
                    pick, roof, tree, woodpile)
from .styles import m

B_NAME = "lm:building"


def door_jig(p, S, x, name=B_NAME):
    p.jig(x, 0, 0, "north", name, final=S["step"])


def body(p: Piece, S, x1, x2, z1, z2, stories, *, jetty=False, stone_ground=True, tall_windows=False,
         door_x=None, door_side="north", post_every=3, upper_stone=False):
    """Floors, walls, beams and corbels of a rectangular body.  Returns the upper front z."""
    zf_up = z1 - 1 if jetty else z1
    # ground floor
    p.box(x1, 0, z1, x2, 0, z2, S["plinth"])
    p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, S["floor"])
    frame_ring(p, S, x1, x2, z1, z2, 1, 3, stone=stone_ground, tall_windows=tall_windows, post_every=post_every)
    for k in range(1, stories + 1):
        zf = zf_up if k >= 1 else z1
        beam_ring(p, S, x1, x2, zf, z2, 4 * k)
        p.box(x1 + 1, 4 * k, zf + 1, x2 - 1, 4 * k, z2 - 1, S["floor"])
        if k < stories:
            frame_ring(p, S, x1, x2, zf, z2, 4 * k + 1, 4 * k + 3, stone=upper_stone, tall_windows=True,
                       post_every=post_every)
    if jetty and z1 >= 1:
        x = x1
        while x <= x2:
            p.stairs(x, 3, z1 - 1, S["trim"], "south", top=True)
            x += post_every if x + post_every <= x2 or x == x2 else (x2 - x)
            if x == x2:
                p.stairs(x, 3, z1 - 1, S["trim"], "south", top=True)
                break
    if door_x is not None:
        dz = z1 if door_side == "north" else z2
        p.door(door_x, 1, dz, S["door"], door_side)
        p.set(door_x, 3, dz, S["trim_block"])
        p.set(door_x, 0, dz, S["step"])
    return zf_up


def chimney(p: Piece, S, x, z, y_top, y_from=0):
    for y in range(y_from, y_top + 1):
        p.set(x, y, z, S["chimney"])
    p.campfire(x, y_top + 1, z)


def hearth(p: Piece, S, x, z, facing="south"):
    """Fireplace built into a wall cell column: brick, furnace mouth, smoke via chimney."""
    p.set(x, 0, z, S["chimney"])
    p.facing_block(x, 1, z, MC + "furnace", facing)
    p.set(x, 2, z, S["chimney"])


def front_garden(p: Piece, S, x1, x2, z1, z2, door_x):
    for x in range(x1, x2 + 1):
        p.set(x, 1, z1, S["fence"]) if x != door_x else p.gate(x, 1, z1, S["gate"], "north")
    for z in range(z1, z2 + 1):
        p.set(x1, 1, z, S["fence"])
        p.set(x2, 1, z, S["fence"])
    for x in range(x1 + 1, x2):
        for z in range(z1 + 1, z2 + 1):
            if x == door_x:
                p.set(x, 0, z, S["step"] if S["path"] == MC + "grass_path" else S["path"])
            else:
                p.set(x, 0, z, MC + "grass_block")
                p.set(x, 1, z, MC + p.rng.choice(["poppy", "dandelion", "cornflower", "oxeye_daisy", "allium",
                                                    "azure_bluet", "short_grass", "short_grass"]))
    for z in range(z1, 1):
        pass


def step_path(p, S, x, z_from, z_to):
    for z in range(z_from, z_to + 1):
        p.set(x, 0, z, S["step"])


# ---------------------------------------------------------------------------
# Homes
# ---------------------------------------------------------------------------
def cottage(S, variant=0):
    """Single-storey cottage with steep roof, side shed, woodpile and flower garden."""
    w, d = (7, 6) if variant == 0 else (6, 7)
    p = Piece(f"towns/{S['name']}/cottage_{variant}", w + 6, 14, d + 5)
    x1, x2, z1, z2 = 1, w, 3, 3 + d - 1
    dx = x1 + 2 if variant == 0 else x2 - 2
    body(p, S, x1, x2, z1, z2, 1, door_x=dx)
    top = roof(p, S, x1, x2, z1, z2, 4, ridge="x" if variant == 0 else "z")
    chimney(p, S, x2 - 1 if variant == 0 else x1 + 1, z2, top + 1, 1)
    front_garden(p, S, x1, x2, 1, 2, dx)
    step_path(p, S, dx, 0, 2)
    door_jig(p, S, dx)
    # lean-to shed on the east side
    sx1, sx2 = x2 + 1, x2 + 4
    p.box(sx1, 0, z1 + 1, sx2, 0, z2 - 1, S["plinth"])
    for z in range(z1 + 1, z2):
        p.set(sx2, 1, z, S["fence"])
        p.set(sx2, 2, z, S["fence"])
        for x in range(sx1, sx2 + 1):
            p.slab(x, 3, z, S["trim_slab"])
    woodpile(p, S, sx1, 0, z1 + 1, length=d - 2, axis="z")
    p.barrel(sx1 + 1, 1, z2 - 1, "town_house")
    p.set(sx1 + 1, 1, z1 + 1, MC + "composter", {"composter_fill_level": 4})
    S2 = dict(S, _loot="town_house")
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 1, 0, ["bed", "crafting", "chest", "table", "furnace", "barrel"],
            reserved={(dx, z1 + 1)}, villagers=1, ceiling=4)
    return p


def townhouse(S, variant=0):
    """Tall jettied townhouse.  Variant 0: gable to the street; 1: eaves to the street."""
    w = 7 if variant == 0 else 9
    d = 9 if variant == 0 else 7
    stories = 3 if variant == 0 else 2
    p = Piece(f"towns/{S['name']}/townhouse_{variant}", w + 2, 4 * stories + 9, d + 3)
    x1, x2, z1, z2 = 1, w, 1, d
    dx = x1 + 2
    zf = body(p, S, x1, x2, z1, z2, stories, jetty=True, door_x=dx)
    top = roof(p, S, x1, x2, zf, z2, 4 * stories, ridge="z" if variant == 0 else "x",
               overhang=(0, 1, 1, 1))
    chimney(p, S, x2, z2 - 2, top + 1, 4)
    door_jig(p, S, dx)
    # shop sign banner and lanterns under the jetty
    p.banner(dx + 2, 3, 0, "north", S["banner"], [("bo", "black")]) if p.name_at(dx + 2, 4, 0) else None
    p.lantern(dx - 1, 3, 0, hanging=True) if p.name_at(dx - 1, 4, 0) not in (AIR, None) else None
    S2 = dict(S, _loot="town_house")
    stair_cells = interior_stairs(p, S, x1 + 1, 0, z2 - 1, "east")
    for k in range(1, stories - 1):
        interior_stairs(p, S, x2 - 1, 4 * k, z2 - 1, "west")
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 2, 0, ["furnace", "crafting", "table", "barrel", "barrel"],
            reserved={(dx, z1 + 1)} | set(stair_cells), villagers=1, ceiling=4)
    for k in range(1, stories):
        res = {(x, z2 - 1) for x in range(x1 + 1, x2)}
        furnish(p, S2, x1 + 1, x2 - 1, zf + 1, z2 - 1, 4 * k, ["bed", "chest", "bookshelf", "bed", "plant"],
                reserved=res, villagers=0, ceiling=4 * k + 4)
    return p


def hall_house(S):
    """L-shaped hall house: two-storey street range with a rear kitchen wing and yard."""
    p = Piece(f"towns/{S['name']}/hall_house", 15, 15, 16)
    x1, x2, z1, z2 = 1, 11, 1, 7
    dx = 4
    body(p, S, x1, x2, z1, z2, 2, jetty=False, door_x=dx)
    # rear wing (kitchen)
    wx1, wx2, wz1, wz2 = 7, 11, 7, 13
    p.box(wx1, 0, wz1, wx2, 0, wz2, S["plinth"])
    p.box(wx1 + 1, 0, wz1 + 1, wx2 - 1, 0, wz2 - 1, S["floor2"])
    frame_ring(p, S, wx1, wx2, wz1, wz2, 1, 3, stone=True)
    beam_ring(p, S, wx1, wx2, wz1, wz2, 4)
    p.box(wx1 + 1, 1, wz1, wx2 - 1, 2, wz1, AIR)  # opening into the hall
    roof(p, S, wx1, wx2, wz1 + 1, wz2, 4, ridge="z", overhang=(0, 1, 1, 1))
    top = roof(p, S, x1, x2, z1, z2, 8, ridge="x")
    chimney(p, S, wx2 - 1, wz2, 10, 1)
    # yard with well bucket, hay and a small vegetable patch
    for z in range(z2 + 1, 15):
        p.set(1, 1, z, S["fence"])
    for x in range(1, wx1):
        p.set(x, 1, 14, S["fence"])
    for x in range(2, 6):
        for z in range(9, 13):
            p.farmland(x, 0, z)
            crop = m(S["crops"][(x + z) % len(S["crops"])])
            p.crop(x, 1, z, crop, 5 + (x % 3))
    p.water(6, 0, 11)
    p.hay(2, 1, 13)
    door_jig(p, S, dx)
    S2 = dict(S, _loot="town_house")
    st = interior_stairs(p, S, x2 - 1, 0, z1 + 1, "west")
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 1, 0, ["table", "table", "crafting", "barrel", "chest",
                                                        "lantern_post"],
            reserved={(dx, z1 + 1)} | set(st) | {(x, z2 - 1) for x in range(wx1 + 1, wx2)}, villagers=1, ceiling=4)
    furnish(p, S2, wx1 + 1, wx2 - 1, wz1 + 1, wz2 - 1, 0, ["smoker", "furnace", "barrel", "cauldron"],
            villagers=0, ceiling=4, rug=False)
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 1, 4, ["bed", "bed", "chest", "bookshelf", "bookshelf"],
            reserved={(x, z1 + 1) for x in range(x2 - 4, x2)}, villagers=0, ceiling=8)
    return p


def tower_house(S):
    """Stone tower house: a round fortified tower joined to a timber hall."""
    p = Piece(f"towns/{S['name']}/tower_house", 16, 26, 13)
    x1, x2, z1, z2 = 1, 8, 1, 9
    dx = 4
    body(p, S, x1, x2, z1, z2, 2, jetty=False, door_x=dx)
    roof(p, S, x1, x2, z1, z2, 8, ridge="z")
    # round tower on the east
    cx, cz, r = 12, 5, 3
    top_y = 15
    for y in range(0, top_y + 1):
        for x in range(cx - r, cx + r + 1):
            for z in range(cz - r, cz + r + 1):
                dd = math.hypot(x - cx, z - cz)
                if dd <= r + 0.3:
                    if dd >= r - 0.7 or y == 0 or y % 5 == 0:
                        p.set(x, y, z, pick(p, S["ground"]) if y % 5 else S["stone"])
                    else:
                        p.set(x, y, z, AIR)
    # spiral of solid stairs inside the tower
    ring = [(cx, cz - 1, "east"), (cx + 1, cz - 1, "south"), (cx + 1, cz, "south"), (cx + 1, cz + 1, "west"),
            (cx, cz + 1, "west"), (cx - 1, cz + 1, "north"), (cx - 1, cz, "north"), (cx - 1, cz - 1, "east")]
    for i in range(top_y - 1):
        x, z, f = ring[i % len(ring)]
        y = 1 + i
        p.stairs(x, y, z, S["stone_stairs"], f)
        p.set(x, y + 1, z, AIR)
        p.set(x, y + 2, z, AIR)
    p.box(cx, 1, cz, cx, top_y, cz, S["pillar"] if "log" not in S["pillar"] else S["pillar"],
          {"pillar_axis": "y"} if "log" in S["pillar"] else None)
    # arrow slits
    for y in (3, 7, 12):
        for x, z in ((cx + r, cz), (cx, cz + r), (cx, cz - r)):
            p.set(x, y, z, AIR)
    # crenellations + conical cap
    for x in range(cx - r - 1, cx + r + 2):
        for z in range(cz - r - 1, cz + r + 2):
            dd = math.hypot(x - cx, z - cz)
            if r - 0.5 <= dd <= r + 1.3:
                p.set(x, top_y + 1, z, S["stone"])
                if (x + z) % 2 == 0:
                    p.set(x, top_y + 2, z, S["stone"])
    for dy in range(7):
        rr = (r + 0.4) * (1 - dy / 7)
        for x in range(cx - r, cx + r + 1):
            for z in range(cz - r, cz + r + 1):
                if math.hypot(x - cx, z - cz) <= rr + 0.2:
                    p.set(x, top_y + 2 + dy, z, S["roof_block"] if S["roof_kind"] != "thatch" else MC + "hay_block",
                          {"pillar_axis": "y", "deprecated": 0} if S["roof_kind"] == "thatch" else None)
    p.set(cx, top_y + 9, cz, S["fence"])
    p.banner(cx, top_y - 1, cz - r - 1, "north", S["banner"], [("cr", S["wool2"])]) if cz - r - 1 >= 0 else None
    p.box(x2, 1, cz, x2 + 1, 2, cz, AIR)  # passage hall -> tower
    door_jig(p, S, dx)
    S2 = dict(S, _loot="town_house")
    st = interior_stairs(p, S, x1 + 1, 0, z2 - 1, "east")
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 2, 0, ["table", "furnace", "barrel", "crafting"],
            reserved={(dx, z1 + 1)} | set(st) | {(x2 - 1, cz)}, villagers=1, ceiling=4)
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 1, 4, ["bed", "bookshelf", "chest", "bed"],
            reserved={(x, z2 - 1) for x in range(x1 + 1, x1 + 5)}, villagers=0, ceiling=8)
    return p


# ---------------------------------------------------------------------------
# Workshops (each with the job block that gives its villager a trade)
# ---------------------------------------------------------------------------
JOBS = {
    "smithy": dict(label="Smithy", items=["blast_furnace", "smithing_table", "grindstone", "anvil", "lava_cauldron",
                                          "barrel"], loot="blacksmith_loot", open_front=True),
    "bakery": dict(label="Bakery", items=["smoker", "furnace", "barrel", "barrel", "hay", "table"], loot="town_house"),
    "tannery": dict(label="Tannery", items=["cauldron", "cauldron", "barrel", "hay", "table"], loot="town_house",
                    yard="racks"),
    "fletcher": dict(label="Bowyer", items=["fletching_table", "barrel", "table", "chest"], loot="town_house",
                     yard="targets"),
    "scriptorium": dict(label="Scriptorium", items=["lectern", "bookshelf", "bookshelf", "bookshelf", "table",
                                                    "chest"], loot="town_house"),
    "mason": dict(label="Stonemason", items=["stonecutter_block", "block:stone_bricks", "block:polished_andesite",
                                             "barrel", "chest"], loot="town_house", yard="stone"),
    "weaver": dict(label="Weaver", items=["loom", "block:white_wool", "block:red_wool", "block:yellow_wool",
                                          "barrel", "bed"], loot="town_house"),
    "cartographer": dict(label="Map Maker", items=["cartography_table", "bookshelf", "table", "chest"],
                         loot="town_house", tower=True),
    "apothecary": dict(label="Apothecary", items=["brewing_stand", "cauldron", "bookshelf", "barrel", "plant"],
                       loot="town_house", yard="herbs"),
    "fishmonger": dict(label="Fishmonger", items=["barrel", "barrel", "barrel", "table", "cauldron"],
                       loot="town_house", yard="nets"),
    "granary": dict(label="Granary", items=["composter", "hay", "hay", "hay", "barrel", "chest"], loot="village_loot",
                    yard="hay"),
}


def workshop(S, job):
    """Two-storey workshop with an open timber front, themed yard and living loft."""
    J = JOBS[job]
    p = Piece(f"towns/{S['name']}/shop_{job}", 14, 17, 13)
    x1, x2, z1, z2 = 1, 9, 2, 9
    dx = 5
    zf = body(p, S, x1, x2, z1, z2, 2, jetty=True, door_x=None)
    if J.get("open_front"):
        # open forge front: posts only, wide opening and stone forge
        for x in range(x1 + 1, x2):
            p.box(x, 1, z1, x, 3, z1, AIR)
        p.box(x1 + 3, 1, z1, x1 + 3, 3, z1, S["frame"], {"pillar_axis": "y"})
        p.box(x1 + 6, 1, z1, x1 + 6, 3, z1, S["frame"], {"pillar_axis": "y"})
        p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, S["plinth"])
        # forge: brick hearth with lava behind bars
        fx, fz = x1 + 1, z2 - 1
        p.box(fx, 0, fz - 1, fx + 2, 3, fz, S["chimney"])
        p.set(fx + 1, 1, fz - 1, MC + "lava")
        p.set(fx + 1, 1, fz - 2, MC + "iron_bars")
        p.box(fx + 1, 2, fz - 1, fx + 1, 3, fz - 1, S["chimney"])
        for y in range(4, 13):
            p.set(fx + 1, y, fz, S["chimney"])
        p.campfire(fx + 1, 13, fz)
        p.water(x2 - 2, 0, z1 + 1)
    else:
        p.door(dx, 1, z1, S["door"], "north")
        p.set(dx, 0, z1, S["step"])
        # display window either side of the door
        for x in (dx - 2, dx + 2):
            p.set(x, 1, z1, S["trim_block"])
            p.box(x, 2, z1, x, 2, z1, m(S["window"]))
    top = roof(p, S, x1, x2, zf, z2, 8, ridge="x", overhang=(0, 1, 1, 1))
    if not J.get("open_front"):
        chimney(p, S, x1, z2 + 1, top, 1)
    step_path(p, S, dx, 0, z1 - 1)
    door_jig(p, S, dx)
    # hanging trade sign: banner on a bracket under the jetty
    p.banner(x2 - 1, 3, 0, "north", S["banner"], [("mc", S["wool2"]), ("bo", "black")])
    S2 = dict(S, _loot=J["loot"])
    st = interior_stairs(p, S, x2 - 1, 0, z2 - 1, "west")
    res = {(dx, z1 + 1)} | set(st)
    if J.get("open_front"):
        res |= {(x1 + 1, z2 - 1), (x1 + 2, z2 - 1), (x1 + 3, z2 - 1), (x1 + 1, z2 - 2), (x1 + 2, z2 - 2),
                (x1 + 3, z2 - 2), (x2 - 2, z1 + 1)}
    furnish(p, S2, x1 + 1, x2 - 1, z1 + 1, z2 - 1, 0, J["items"], reserved=res, villagers=1, ceiling=4,
            rug=not J.get("open_front"))
    furnish(p, dict(S2, _loot="town_house"), x1 + 1, x2 - 1, zf + 1, z2 - 1, 4, ["bed", "chest", "bookshelf"],
            reserved={(x, z2 - 1) for x in range(x2 - 4, x2)}, villagers=0, ceiling=8)
    # themed yard on the east side
    yx1, yx2 = x2 + 1, 12
    yard = J.get("yard")
    if yard == "racks":
        for z in range(z1, z2 + 1, 2):
            p.set(yx1 + 1, 1, z, S["fence"])
            p.set(yx2 - 1, 1, z, S["fence"])
            for x in range(yx1 + 1, yx2):
                p.set(x, 2, z, S["fence"])
    elif yard == "targets":
        for z in (z1 + 1, z1 + 4, z1 + 7):
            p.hay(yx2 - 1, 1, z)
            p.set(yx2 - 1, 2, z, MC + "target")
    elif yard == "stone":
        for x, z in ((yx1 + 1, z1 + 1), (yx1 + 2, z1 + 1), (yx1 + 1, z1 + 2), (yx1 + 2, z1 + 5), (yx1 + 1, z1 + 6)):
            p.set(x, 1, z, pick(p, [(MC + "stone", 2), (MC + "andesite", 1), (MC + "cobblestone", 2)]))
        p.set(yx1 + 1, 2, z1 + 1, MC + "stone")
    elif yard == "herbs":
        for x in range(yx1, yx2):
            for z in range(z1 + 1, z2):
                p.set(x, 0, z, MC + "grass_block")
                p.set(x, 1, z, MC + p.rng.choice(["fern", "allium", "azure_bluet", "lily_of_the_valley",
                                                    "sweet_berry_bush", "short_grass"]))
    elif yard == "nets":
        for z in range(z1, z2 + 1, 3):
            p.box(yx1 + 1, 1, z, yx1 + 1, 2, z, S["fence"])
            p.barrel(yx1 + 2, 1, z, None)
        p.set(yx1 + 1, 3, z1, MC + "lantern", {"hanging": False})
    elif yard == "hay":
        for x in range(yx1, yx2):
            for z in range(z1, z2 - 2):
                if (x + z) % 3:
                    p.hay(x, 1, z, "x")
                    if (x + z) % 2:
                        p.hay(x, 2, z, "z")
    if J.get("tower"):
        # little observatory turret on the roof ridge
        tx, tz = x1 + 2, (zf + z2) // 2
        p.box(tx - 1, top - 1, tz - 1, tx + 1, top + 2, tz + 1, S["trim_block"])
        p.box(tx, top - 1, tz, tx, top + 2, tz, AIR)
        p.set(tx, top + 1, tz - 1, m(S["window"]) if "pane" in S["window"] else AIR)
        p.set(tx, top + 1, tz + 1, m(S["window"]) if "pane" in S["window"] else AIR)
        for xx in range(tx - 1, tx + 2):
            for zz in range(tz - 1, tz + 2):
                p.slab(xx, top + 3, zz, S["roof_slab"]) if S["roof_kind"] != "thatch" else p.hay(xx, top + 3, zz)
        p.set(tx, top + 4, tz, MC + "lightning_rod", {"facing_direction": 1, "powered_bit": False})
    return p


# ---------------------------------------------------------------------------
# Farms, pens and yards
# ---------------------------------------------------------------------------
def farm(S, variant=0):
    """Fenced crop field with irrigation channels, a scarecrow and a tool shed."""
    w, d = (13, 12) if variant == 0 else (11, 14)
    p = Piece(f"towns/{S['name']}/farm_{variant}", w, 7, d)
    cx = w // 2
    p.box(0, 0, 0, w - 1, 0, d - 1, MC + "grass_block")
    for x in range(w):
        for z in range(d):
            if x in (0, w - 1) or z in (1, d - 1):
                p.set(x, 1, z, S["fence"])
    p.gate(cx, 1, 1, S["gate"], "north")
    p.box(cx, 0, 0, cx, 0, d - 2, S["path"])
    crops = [m(c) for c in S["crops"]]
    for x in range(1, w - 1):
        if x == cx:
            continue
        crop = crops[(x // 3 + variant) % len(crops)]
        for z in range(2, d - 1):
            if x % 4 == 2 and x != cx:
                p.water(x, 0, z)
                continue
            p.farmland(x, 0, z)
            p.crop(x, 1, z, crop, 3 + (x * 7 + z * 3) % 5)
    # scarecrow + composter + shed corner
    sx = 2 if variant == 0 else w - 3
    p.set(sx, 0, d // 2, MC + "grass_block")
    p.set(sx, 1, d // 2, AIR)
    from .parts import scarecrow
    scarecrow(p, sx, 0, d // 2, S["fence"])
    p.set(cx + 1, 1, 2, MC + "composter", {"composter_fill_level": 5})
    p.hay(cx - 1, 1, 2)
    p.barrel(cx - 1, 2, 2, "village_loot")
    p.jig(cx, 0, 0, "north", B_NAME, final=S["path"])
    p.ent("villager_v2", cx, 1, d // 2)
    return p


def pen(S, variant=0):
    """Animal paddock with a hay shelter, water trough and farm animals."""
    w, d = 11, 11
    p = Piece(f"towns/{S['name']}/pen_{variant}", w, 8, d)
    cx = w // 2
    p.box(0, 0, 0, w - 1, 0, d - 1, MC + "grass_block")
    for x in range(w):
        for z in range(1, d):
            if x in (0, w - 1) or z in (1, d - 1):
                p.set(x, 1, z, S["fence"])
    p.gate(cx, 1, 1, S["gate"], "north")
    p.set(cx, 0, 0, S["path"])
    # shelter at the back
    for x in (1, 4, 6, 9):
        p.box(x, 1, d - 4, x, 3, d - 4, S["fence"])
    for x in range(1, w - 1):
        for z in range(d - 4, d - 1):
            p.slab(x, 4, z, S["trim_slab"])
    for x in range(2, w - 2, 2):
        p.hay(x, 1, d - 2, "x")
    # trough
    p.box(2, 0, 3, 4, 0, 3, S["trim_block"])
    p.set(2, 1, 3, MC + "cauldron", {"cauldron_liquid": "water", "fill_level": 6})
    p.set(3, 1, 3, MC + "cauldron", {"cauldron_liquid": "water", "fill_level": 6})
    p.set(w - 2, 1, 2, S["fence"])
    p.lantern(w - 2, 2, 2)
    p.jig(cx, 0, 0, "north", B_NAME, final=S["path"])
    animals = S["animals"]
    kinds = [animals[variant % len(animals)], animals[(variant + 1) % len(animals)]]
    for i in range(5):
        p.ent(kinds[i % 2], 2 + (i * 2) % 7, 1, 4 + i % 3)
    return p


def garden_square(S, variant=0):
    """Small green with a tree, benches, flower beds and a lamp - fills gaps between houses."""
    p = Piece(f"towns/{S['name']}/green_{variant}", 9, 12, 9)
    p.box(0, 0, 0, 8, 0, 8, MC + "grass_block")
    p.box(4, 0, 0, 4, 0, 4, S["path"])
    p.box(1, 0, 4, 7, 0, 4, S["path"])
    tree(p, S, 4, 0, 6, h=5, r=2) if variant == 0 else None
    if variant == 1:
        from .parts import well
        well(p, S, 4, 0, 6)
    flower_bed(p, 1, 1, 2, 2, 0)
    flower_bed(p, 6, 1, 7, 2, 0)
    bench(p, S, 1, 0, 5, "south", 2)
    bench(p, S, 6, 0, 5, "south", 2)
    lamp_post(p, S, 3, 0, 1)
    p.jig(4, 0, 0, "north", B_NAME, final=S["path"])
    return p


# ---------------------------------------------------------------------------
# Landmark outskirts: windmill and seasonal greenhouse
# ---------------------------------------------------------------------------
def windmill(S):
    """Round tower mill: tapering stone base, timbered cap, cone roof and four cloth sails over the door."""
    w, h, d = 15, 27, 15
    cx, cz = 7, 8
    p = Piece(f"towns/{S['name']}/windmill", w, h, d)
    p.box(0, 0, 0, w - 1, 0, d - 1, MC + "grass_block")
    stones = [(S["stone"], 4), (S["plinth"], 2)] + ([(MC + "mossy_cobblestone", 1)] if S["name"] != "sandstone" else [])
    infill = S["infill"] if isinstance(S["infill"], list) else [(S["infill"], 1)]
    for y in range(0, 20):
        rad = 4.6 if y <= 7 else (4.1 if y <= 13 else 3.6)
        for x in range(w):
            for z in range(d):
                dist = math.hypot(x - cx, z - cz)
                if y == 0:
                    if dist <= 5.2:
                        p.set(x, 0, z, S["plinth"])
                elif rad - 1.05 <= dist <= rad:
                    if y <= 7:
                        p.mix(x, y, z, x, y, z, stones)
                    elif y in (8, 13, 18):
                        p.log(x, y, z, S["frame"])
                    else:
                        p.mix(x, y, z, x, y, z, infill)
                elif dist < rad - 1.05 and y < 19:
                    p.set(x, y, z, AIR)
    # cone roof with a finial
    for dy in range(6):
        r = 4.5 - dy * 0.8
        for x in range(w):
            for z in range(d):
                if math.hypot(x - cx, z - cz) <= max(r, 0.5):
                    p.set(x, 19 + dy, z, S["roof_block"])
    p.set(cx, 25, cz, S["fence"])
    p.lantern(cx, 26, cz)
    # floors, axle and a spiral stair around it
    for fy in (6, 12):
        for x in range(w):
            for z in range(d):
                if math.hypot(x - cx, z - cz) < 3.4:
                    p.set(x, fy, z, S["floor"])
    ring = ([(cx - 2 + i, cz - 2) for i in range(4)] + [(cx + 2, cz - 2 + i) for i in range(4)] +
            [(cx + 2 - i, cz + 2) for i in range(4)] + [(cx - 2, cz + 2 - i) for i in range(4)])
    dirs = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}
    for i, y in enumerate(range(1, 13)):
        (px, pz), (nx, nz) = ring[(i + 6) % 16], ring[(i + 7) % 16]
        p.stairs(px, y, pz, S["trim"], dirs[(nx - px, nz - pz)])
        for hy in (y + 1, y + 2, y + 3):
            if hy <= 12:
                p.set(px, hy, pz, AIR)
    p.logs(cx, 1, cz, cx, 18, cz, S["frame"])
    # door, path and lamp posts
    p.box(cx, 0, 0, cx, 0, 4, S["path"])
    p.door(cx, 1, 4, S["door"], "north")
    for x in (cx - 2, cx + 2):
        p.set(x, 1, 3, S["fence"])
        p.lantern(x, 2, 3)
    # windows in the timber cap
    for (x, z) in ((cx - 4, cz), (cx + 4, cz), (cx, cz + 4)):
        p.set(x, 10, z, S["window"])
    for (x, z) in ((cx - 3, cz), (cx + 3, cz), (cx, cz + 3)):
        p.set(x, 16, z, S["window"])
    # sails: axle through the front wall, four cloth blades in the plane z = 2 (pinwheel offsets)
    for z in range(2, cz):
        p.log(cx, 15, z, S["frame"], "z")
    for k in range(1, 8):
        p.set(cx, 15 + k, 2, S["fence"])
        p.set(cx, 15 - k, 2, S["fence"])
        p.set(cx - k, 15, 2, S["fence"])
        p.set(cx + k, 15, 2, S["fence"])
        if k >= 2:
            for o in (1, 2):
                p.set(cx + o, 15 + k, 2, MC + "white_wool")
                p.set(cx - o, 15 - k, 2, MC + "white_wool")
                p.set(cx - k, 15 + o, 2, MC + "white_wool")
                p.set(cx + k, 15 - o, 2, MC + "white_wool")
    # mill floors: grain store, millstones, miller's chest
    p.hay(cx - 2, 1, cz - 1)
    p.hay(cx - 2, 2, cz - 1)
    p.hay(cx + 2, 1, cz + 1)
    p.barrel(cx + 1, 1, cz - 2, "village_loot")
    p.set(cx - 1, 1, cz + 2, MC + "composter", {"composter_fill_level": 6})
    p.set(cx + 1, 7, cz + 1, MC + "grindstone", {"attachment": "standing", "direction": 0})
    p.set(cx - 1, 7, cz - 1, MC + "stonecutter_block", {"minecraft:cardinal_direction": "north"})
    p.chest(cx + 1, 13, cz - 1, "west", "village_loot")
    p.barrel(cx - 1, 13, cz + 1)
    p.lantern(cx + 1, 7, cz - 1)
    p.lantern(cx - 1, 13, cz - 1)
    p.jig(cx, 0, 0, "north", B_NAME, final=S["path"])
    p.ent("villager_v2", cx + 2, 1, cz)
    return p


def greenhouse(S):
    """Walled seasonal garden: open beds in front, a timber-framed glass house behind for off-season crops."""
    w, d = 15, 15
    cx = 7
    p = Piece(f"towns/{S['name']}/greenhouse", w, 10, d)
    p.box(0, 0, 0, w - 1, 0, d - 1, MC + "dirt")
    walls = [(S["stone"], 3), (S["plinth"], 1)]
    for x in range(w):
        for z in range(d):
            if x in (0, w - 1) or z in (0, d - 1):
                p.mix(x, 0, z, x, 1, z, walls)
    p.box(cx - 1, 1, 0, cx + 1, 1, 0, AIR)
    p.box(cx - 1, 0, 0, cx + 1, 0, 1, S["path"])
    for x in (0, w - 1, cx - 2, cx + 2):
        p.box(x, 2, 0, x, 2, 0, S["fence"])
        p.lantern(x, 3, 0)
    # irrigation channel down the middle, cross walk at z = 7
    for z in range(2, d - 1):
        p.water(cx, 0, z)
    p.box(1, 0, 7, w - 2, 0, 7, S["path"])
    p.set(cx, 0, 7, S["stone"])
    quads = [(1, cx - 1, 1, 6, f"{NS}:strawberry_crop"), (cx + 1, w - 2, 1, 6, f"{NS}:corn_crop"),
             (1, cx - 1, 8, 13, f"{NS}:turnip_crop"), (cx + 1, w - 2, 8, 13, f"{NS}:frostberry_crop")]
    for x1, x2, z1, z2, crop in quads:
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                if z == 1 and x in (cx - 1, cx + 1):
                    continue
                p.farmland(x, 0, z)
                p.crop(x, 1, z, crop, 3 + (x * 5 + z * 3) % 3)
    # glass house over the rear half (z 7..14): log frame, glass walls, pitched glass roof, ridge beam
    for x in (0, cx, w - 1):
        for z in (7, d - 1):
            p.logs(x, 1, z, x, 5, z, S["frame"])
    for z in range(8, d - 1):
        p.box(0, 2, z, 0, 5, z, MC + "glass")
        p.box(w - 1, 2, z, w - 1, 5, z, MC + "glass")
    for x in range(1, w - 1):
        if x != cx:
            p.box(x, 2, d - 1, x, 5, d - 1, MC + "glass")
            p.box(x, 2, 7, x, 5, 7, MC + "glass")
    p.box(cx - 1, 1, 7, cx + 1, 3, 7, AIR)
    for z in range(7, d):
        p.log(0, 6, z, S["frame"], "z")
        p.log(w - 1, 6, z, S["frame"], "z")
        p.box(1, 6, z, 2, 6, z, MC + "glass")
        p.box(w - 3, 6, z, w - 2, 6, z, MC + "glass")
        p.box(3, 7, z, w - 4, 7, z, MC + "glass")
        p.log(cx, 8, z, S["frame"], "z")
    p.box(3, 6, 7, w - 4, 6, 7, MC + "glass")
    p.box(3, 6, d - 1, w - 4, 6, d - 1, MC + "glass")
    p.chandelier(cx, 8, 11, drop=3)
    # gardener's corner
    p.set(cx - 2, 1, 1, MC + "composter", {"composter_fill_level": 4})
    p.chest(cx + 2, 1, 1, "south", "village_loot")
    p.jig(cx, 0, 0, "north", B_NAME, final=S["path"])
    p.ent("villager_v2", cx, 1, 7)
    return p
