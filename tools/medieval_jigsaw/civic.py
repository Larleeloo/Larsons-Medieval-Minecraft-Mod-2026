"""Civic landmarks that ring a market town's square: church, tavern, town hall,
market hall, watchtower and stable."""
from __future__ import annotations

import math

from .core import MC, Piece
from .parts import AIR, CARPET, beam_ring, bench, frame_ring, furnish, interior_stairs, lamp_post, pick, roof
from .styles import m
from .town_buildings import B_NAME, body, chimney, door_jig, step_path

GLASS = ["red", "blue", "yellow", "purple", "lime", "orange", "light_blue", "magenta"]


def stained(color):
    return f"{MC}{color}_stained_glass_pane"


def slate(S):
    """Roof material for the big stone buildings."""
    if S["roof_kind"] in ("gable", "steep"):
        return dict(S, roof=MC + "deepslate_tile_stairs", roof_block=MC + "deepslate_tiles",
                    roof_slab=MC + "deepslate_tile_slab", roof_kind="steep")
    return S


def spire(p: Piece, S, cx, cz, y0, r, h, block=None, cap=None):
    block = block or S["roof_block"]
    for dy in range(h):
        rr = (r + 0.45) * (1 - dy / h)
        for x in range(cx - r - 1, cx + r + 2):
            for z in range(cz - r - 1, cz + r + 2):
                if abs(x - cx) <= rr and abs(z - cz) <= rr:
                    if S["roof_kind"] == "thatch" and block == S["roof_block"]:
                        p.hay(x, y0 + dy, z)
                    else:
                        p.set(x, y0 + dy, z, block)
    p.set(cx, y0 + h, cz, cap or S["fence"])


def church(S):
    """Cruciform stone church with a buttressed nave, stained glass and a belfry spire."""
    R = slate(S)
    W, D = 15, 30
    p = Piece(f"towns/{S['name']}/church", W, 40, D)
    st, st_stairs, st_slab = S["stone"], S["stone_stairs"], S["stone_slab"]
    nx1, nx2, nz1, nz2 = 2, 12, 5, 25       # nave walls
    tx1, tx2, tz1, tz2 = 5, 9, 0, 5         # front tower (overlaps the nave front)
    # transepts
    trx1, trx2, trz1, trz2 = 0, 14, 15, 20
    p.box(nx1, 0, nz1, nx2, 0, nz2, S["plinth"])
    p.box(trx1, 0, trz1, trx2, 0, trz2, S["plinth"])
    p.walls_mix(nx1, 1, nz1, nx2, 9, nz2, S["ground"] if S["name"] != "heartland" else
                [(MC + "stone_bricks", 6), (MC + "mossy_stone_bricks", 1), (MC + "cracked_stone_bricks", 1)])
    p.walls_mix(trx1, 1, trz1, trx2, 7, trz2, S["ground"])
    p.box(nx1 + 1, 1, trz1 + 1, nx2 - 1, 9, trz2 - 1, AIR)
    p.box(trx1 + 1, 1, trz1 + 1, trx2 - 1, 7, trz2 - 1, AIR)
    p.box(nx1 + 1, 0, nz1 + 1, nx2 - 1, 0, nz2 - 1, S["stone_accent"] if S["name"] == "sandstone" else MC + "polished_andesite"
          if S["name"] in ("heartland", "timber") else S["floor"])
    p.box(trx1 + 1, 0, trz1 + 1, trx2 - 1, 0, trz2 - 1, MC + "polished_andesite" if S["name"] in ("heartland", "timber")
          else S["floor"])
    # apse
    for x in range(nx1 + 2, nx2 - 1):
        p.set(x, 0, nz2 + 1, S["plinth"])
        p.box(x, 1, nz2 + 1, x, 8, nz2 + 1, st)
    # buttresses + lancet windows along the nave
    for z in range(nz1 + 2, nz2, 4):
        if trz1 <= z <= trz2:
            continue
        for x, out in ((nx1, -1), (nx2, 1)):
            p.box(x + out, 0, z, x + out, 6, z, st)
            p.stairs(x + out, 7, z, st_stairs, "east" if out < 0 else "west")
        for x in (nx1, nx2):
            for zz in (z + 2,):
                if zz < nz2 and not (trz1 <= zz <= trz2):
                    col = GLASS[(zz // 4) % len(GLASS)]
                    p.box(x, 3, zz, x, 7, zz, stained(col))
    # transept rose windows
    for x in (trx1, trx2):
        p.box(x, 3, trz1 + 2, x, 5, trz1 + 3, stained("blue"))
        p.set(x, 6, trz1 + 2, stained("red"))
        p.set(x, 6, trz1 + 3, stained("red"))
    # nave roof (steep slate) and transept roof
    roof(p, R, nx1, nx2, nz1 + 1, nz2 + 1, 10, ridge="z", overhang=(0, 0, 1, 1), gable=st, gable_window=False)
    roof(p, R, trx1 + 1, trx2 - 1, trz1, trz2, 8, ridge="x", overhang=(1, 1, 0, 0), gable=st, gable_window=False)
    # rose window on the apse gable
    p.box(7, 10, nz2 + 1, 7, 12, nz2 + 1, stained("yellow"))
    # front tower with belfry and spire
    p.walls_mix(tx1, 0, tz1, tx2, 20, tz2, [(st, 5), (S["stone_accent"], 1)])
    p.box(tx1 + 1, 0, tz1 + 1, tx2 - 1, 0, tz2 - 1, S["plinth"])
    p.box(tx1 + 1, 1, tz1 + 1, tx2 - 1, 20, tz2 - 1, AIR)
    for y in (6, 12):
        p.box(tx1 + 1, y, tz1 + 1, tx2 - 1, y, tz2 - 1, S["floor"])
    # great door + arch
    p.box(6, 1, tz1, 8, 4, tz1, AIR)
    p.box(6, 1, tz2, 8, 4, tz2, AIR)
    p.door(6, 1, tz1, S["door"], "north", hinge=False)
    p.door(8, 1, tz1, S["door"], "north", hinge=True)
    p.set(7, 1, tz1, AIR)
    p.set(7, 2, tz1, AIR)
    p.stairs(6, 4, tz1, st_stairs, "west", top=True)
    p.stairs(8, 4, tz1, st_stairs, "east", top=True)
    p.set(7, 5, tz1, S["stone_accent"])
    # belfry openings and bell
    for y in (15, 16, 17):
        p.set(7, y, tz1, AIR)
        p.set(7, y, tz2, AIR)
        p.set(tx1, y, 2, AIR)
        p.set(tx2, y, 2, AIR)
    p.box(tx1 + 1, 18, 2, tx2 - 1, 18, 2, S["beam"], {"pillar_axis": "x"})
    p.bell(7, 17, 2, "hanging", "north")
    # stairs up the tower (solid, along the inside walls)
    for i, (x, z, f) in enumerate([(6, 1, "east"), (7, 1, "east"), (8, 2, "south"), (8, 3, "south"),
                                   (7, 4, "west"), (6, 4, "west"), (6, 3, "north"), (6, 2, "north"),
                                   (7, 1, "east"), (8, 2, "south"), (8, 3, "south")]):
        y = 2 + i
        if 1 <= z <= 4:
            p.stairs(x, y + 4, z, st_stairs, f)
            p.set(x, y + 5, z, AIR)
            p.set(x, y + 6, z, AIR)
    # tower crown + spire
    for x in range(tx1 - 1, tx2 + 2):
        for z in range(tz1, tz2 + 2):
            if x in (tx1 - 1, tx2 + 1) or z in (tz1, tz2 + 1):
                if 0 <= z < D:
                    p.set(x, 21, z, st)
                    if (x + z) % 2 == 0:
                        p.set(x, 22, z, st)
    spire(p, R, 7, 2, 21, 2, 13, block=R["roof_block"], cap=MC + "lightning_rod")
    p.set(7, 34, 2, MC + "lightning_rod", {"facing_direction": 1, "powered_bit": False})
    # pews, aisle, altar
    for z in range(nz1 + 3, trz1 - 1, 2):
        for x in list(range(nx1 + 1, 6)) + list(range(9, nx2)):
            p.stairs(x, 1, z, S["trim"], "north")
    for z in range(nz1 + 1, nz2 + 1):
        p.set(7, 1, z, CARPET["red"]) if p.name_at(7, 1, z) == AIR else None
    p.box(5, 1, nz2 - 1, 9, 1, nz2, S["stone_accent"])
    p.box(6, 2, nz2, 8, 2, nz2, MC + "gold_block")
    p.set(7, 3, nz2, MC + "candle", {"candles": 3, "lit": False})
    p.set(5, 2, nz2 - 1, MC + "candle", {"candles": 2, "lit": False})
    p.set(9, 2, nz2 - 1, MC + "candle", {"candles": 2, "lit": False})
    p.set(nx1 + 1, 1, nz2 - 1, MC + "brewing_stand", {"brewing_stand_slot_a_bit": False,
                                                    "brewing_stand_slot_b_bit": False,
                                                    "brewing_stand_slot_c_bit": False})
    p.chest(nx2 - 1, 1, nz2 - 1, "west", "town_church")
    for z in (nz1 + 4, nz1 + 10, trz1 + 2, nz2 - 3):
        p.chandelier(7, 9, z, drop=3)
    for x, z in ((trx1 + 1, trz1 + 1), (trx2 - 1, trz2 - 1)):
        p.set(x, 1, z, MC + "lectern", {"minecraft:cardinal_direction": "south", "powered_bit": False})
    door_jig(p, S, 7)
    p.ent("villager_v2", 7, 1, nz2 - 3)
    return p


def tavern(S):
    """Three-storey tavern with a jettied gable front, beer garden and guest rooms."""
    p = Piece(f"towns/{S['name']}/tavern", 18, 22, 16)
    x1, x2, z1, z2 = 1, 11, 2, 13
    dx = 6
    zf = body(p, S, x1, x2, z1, z2, 3, jetty=True, door_x=dx)
    top = roof(p, S, x1, x2, zf, z2, 12, ridge="z", overhang=(0, 1, 1, 1))
    chimney(p, S, x1, 9, top + 1, 1)
    p.box(x1, 1, 8, x1, 3, 10, S["chimney"])
    p.facing_block(x1 + 1, 1, 9, MC + "furnace", "east")
    # sign: banner on a timber bracket over the street
    p.log(dx + 3, 6, 0, S["beam"], "z") if p.name_at(dx + 3, 6, 0) in (AIR, None) else None
    p.banner(dx + 3, 5, 0, "north", S["banner"], [("mc", S["wool2"]), ("bo", "black")])
    p.lantern(dx - 1, 3, 1, hanging=True)
    p.lantern(dx + 2, 3, 1, hanging=True)
    step_path(p, S, dx, 0, z1 - 1)
    door_jig(p, S, dx)
    # bar counter, barrels and tables on the ground floor
    for z in range(z1 + 3, z2 - 1):
        p.slab(x2 - 3, 1, z, S["trim_slab"], top=True)
    for z in range(z1 + 2, z2):
        p.barrel(x2 - 1, 1, z, "tavern_loot" if z % 3 == 0 else None, facing="west")
        p.barrel(x2 - 1, 2, z, None, facing="west")
    p.ent("villager_v2", x2 - 2, 1, z1 + 5)
    for tx, tz in ((3, 5), (3, 10), (6, 8)):
        p.set(tx, 1, tz, S["fence"])
        p.slab(tx, 2, tz, S["trim_slab"])
        for (ox, oz, f) in ((-1, 0, "west"), (1, 0, "east"), (0, -1, "north"), (0, 1, "south")):
            if p.name_at(tx + ox, 1, tz + oz) == AIR:
                p.stairs(tx + ox, 1, tz + oz, S["trim"], f)
    p.chandelier(5, 4, 7, drop=2)
    p.chandelier(5, 4, 11, drop=2)
    st = interior_stairs(p, S, x1 + 1, 0, z2 - 1, "east")
    interior_stairs(p, S, x2 - 1, 4, z2 - 1, "west")
    for k in (1, 2):
        S2 = dict(S, _loot="town_house")
        furnish(p, S2, x1 + 1, x2 - 1, zf + 1, z2 - 2, 4 * k, ["bed", "bed", "chest", "bed", "table", "plant"],
                villagers=1 if k == 1 else 0, ceiling=4 * k + 4)
    # beer garden
    gx1, gx2 = x2 + 1, 17
    p.box(gx1, 0, z1, gx2, 0, z2, MC + "grass_block")
    for z in range(z1, z2 + 1):
        p.set(gx2, 1, z, S["fence"])
    for x in range(gx1, gx2 + 1):
        p.set(x, 1, z2, S["fence"])
        p.set(x, 1, z1, S["fence"]) if x != gx1 + 2 else p.gate(x, 1, z1, S["gate"], "north")
    for tz in (z1 + 3, z1 + 7):
        p.barrel(gx1 + 2, 1, tz, None, facing="up")
        p.stairs(gx1 + 1, 1, tz, S["trim"], "west")
        p.stairs(gx1 + 3, 1, tz, S["trim"], "east")
    lamp_post(p, S, gx2 - 1, 0, z2 - 1)
    from .parts import tree
    tree(p, S, gx2 - 2, 0, z1 + 5, h=4, r=2)
    return p


def town_hall(S):
    """Arcaded town hall with a council chamber and a central clock and bell tower."""
    p = Piece(f"towns/{S['name']}/town_hall", 15, 30, 15)
    x1, x2, z1, z2 = 1, 13, 1, 13
    dx = 7
    p.box(x1, 0, z1, x2, 0, z2, S["plinth"])
    p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, S["stone_accent"] if S["name"] != "savanna" else S["floor"])
    # stone ground floor with arcade on the front
    p.walls_mix(x1, 1, z1 + 2, x2, 4, z2, S["ground"])
    for x in range(x1, x2 + 1, 3):
        p.box(x, 1, z1, x, 4, z1, S["pillar"], {"pillar_axis": "y"} if "log" in S["pillar"] else None)
        p.set(x, 0, z1, S["plinth"])
    for x in range(x1, x2 + 1):
        p.set(x, 5, z1, S["stone"])
        if (x - x1) % 3:
            p.stairs(x, 4, z1, S["stone_stairs"], "west" if (x - x1) % 3 == 1 else "east", top=True)
        p.box(x, 0, z1 + 1, x, 0, z1 + 1, S["plinth"])
    for z in (z1, z1 + 1):
        p.set(x1, 1, z, S["stone"])
        p.set(x2, 1, z, S["stone"])
    p.box(x1, 5, z1, x2, 5, z2, S["stone"])
    p.box(x1 + 1, 5, z1 + 3, x2 - 1, 5, z2 - 1, S["floor"])
    # ground floor windows + door
    for x in (3, 5, 9, 11):
        p.set(x, 2, z1 + 2, m(S["window"]))
        p.set(x, 3, z1 + 2, m(S["window"]))
    p.door(dx, 1, z1 + 2, S["door"], "north")
    p.box(dx - 1, 1, z1 + 2, dx + 1, 3, z1 + 2, S["stone"])
    p.door(dx, 1, z1 + 2, S["door"], "north")
    # timber upper storey (council chamber)
    frame_ring(p, S, x1, x2, z1, z2, 6, 9, stone=False, tall_windows=True)
    beam_ring(p, S, x1, x2, z1, z2, 10)
    p.box(x1 + 1, 10, z1 + 1, x2 - 1, 10, z2 - 1, S["floor"])
    roof(p, slate(S), x1, x2, z1, z2, 10, ridge="x")
    # central clock tower
    cx, cz = 7, 7
    p.walls(cx - 2, 11, cz - 2, cx + 2, 20, cz + 2, S["stone"])
    p.box(cx - 1, 11, cz - 1, cx + 1, 20, cz + 1, AIR)
    for (x, z) in ((cx, cz - 2), (cx, cz + 2), (cx - 2, cz), (cx + 2, cz)):
        p.set(x, 17, z, MC + "gold_block")  # clock face
        p.set(x, 19, z, AIR)
    p.box(cx - 1, 20, cz, cx + 1, 20, cz, S["beam"], {"pillar_axis": "x"})
    p.bell(cx, 19, cz, "hanging", "north")
    p.box(cx - 2, 21, cz - 2, cx + 2, 21, cz + 2, S["stone"])
    spire(p, slate(S), cx, cz, 22, 2, 7)
    # banners on the facade
    for x in (3, 11):
        p.banner(x, 8, z1 - 1, "north", S["banner"], [("cr", S["wool2"]), ("bo", "black")]) if z1 - 1 >= 0 else None
    # council chamber furniture
    for x in range(4, 11):
        p.slab(x, 6, 7, S["trim_slab"], top=True)
        p.stairs(x, 6, 6, S["trim"], "north")
        p.stairs(x, 6, 8, S["trim"], "south")
    p.chest(3, 6, z2 - 1, "north", "town_hall")
    p.chest(11, 6, z2 - 1, "north", "town_hall")
    p.set(7, 6, z2 - 1, MC + "lectern", {"minecraft:cardinal_direction": "north", "powered_bit": False})
    for x in (4, 10):
        p.chandelier(x, 10, 7, drop=2)
    # stairs inside: ground -> chamber along the west wall
    for i in range(5):
        p.stairs(x1 + 1, 1 + i, z2 - 1 - i, S["trim"], "north")
        p.set(x1 + 1, 6 + i, z2 - 1 - i, AIR) if i >= 3 else None
    p.box(x1 + 1, 5, z2 - 6, x1 + 1, 5, z2 - 2, AIR)
    furnish(p, dict(S, _loot="town_hall"), x1 + 3, x2 - 1, z1 + 3, z2 - 1, 0, ["table", "barrel", "chest"],
            villagers=1, ceiling=5, rug=True)
    door_jig(p, S, dx)
    p.ent("iron_golem", 3, 1, 0)
    return p


def market_hall(S):
    """Open arcaded market hall on pillars with a timber granary loft above."""
    p = Piece(f"towns/{S['name']}/market_hall", 15, 16, 13)
    x1, x2, z1, z2 = 1, 13, 1, 11
    p.box(x1, 0, z1, x2, 0, z2, S["plinth"])
    p.mix(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, S["plaza"])
    for x in range(x1, x2 + 1, 4):
        for z in range(z1, z2 + 1, 5):
            p.box(x, 1, z, x, 4, z, S["pillar"], {"pillar_axis": "y"} if "log" in S["pillar"] else None)
    beam_ring(p, S, x1, x2, z1, z2, 5)
    p.box(x1 + 1, 5, z1 + 1, x2 - 1, 5, z2 - 1, S["floor"])
    frame_ring(p, S, x1, x2, z1, z2, 6, 8, stone=False, tall_windows=False)
    beam_ring(p, S, x1, x2, z1, z2, 9)
    p.box(x1 + 1, 9, z1 + 1, x2 - 1, 9, z2 - 1, S["floor"])
    roof(p, S, x1, x2, z1, z2, 9, ridge="x")
    # stalls under the hall
    from .parts import market_stall
    cols = [S["wool"], S["wool2"], "green", "blue"]
    for i, (sx, sz) in enumerate(((2, 2), (9, 2), (2, 7), (9, 7))):
        for dx in range(3):
            p.slab(sx + dx, 1, sz, S["trim_slab"], top=True)
        p.barrel(sx, 1, sz + 1, "village_loot" if i == 0 else None)
        p.set(sx + 2, 1, sz + 1, MC + "pumpkin", {"minecraft:cardinal_direction": "north"}) if i % 2 else \
            p.hay(sx + 2, 1, sz + 1)
        p.set(sx + 1, 2, sz, CARPET.get(cols[i], CARPET["red"]))
        p.ent("villager_v2", sx + 1, 1, sz + 1)
    for x in (4, 10):
        p.chandelier(x, 5, 6, drop=1)
    # stair to the loft on the east side outside
    for i in range(4):
        p.stairs(x2 + 1, 1 + i, z2 - 1 - i, S["trim"], "north") if x2 + 1 < p.sx else None
    for x in range(x1 + 1, x2):
        for z in range(z1 + 1, z2):
            if (x + z) % 4 == 0:
                p.hay(x, 6, z)
    p.chest(x1 + 1, 6, z2 - 1, "east", "village_loot")
    p.jig(7, 0, 0, "north", B_NAME, final=S["step"])
    return p


def watchtower(S):
    """Round stone watchtower with a timber lookout, crenellations and a guard golem."""
    p = Piece(f"towns/{S['name']}/watchtower", 13, 34, 13)
    cx, cz, r = 6, 7, 4
    H = 20
    for y in range(0, H + 1):
        for x in range(p.sx):
            for z in range(p.sz):
                d = math.hypot(x - cx, z - cz)
                if d <= r + 0.3:
                    if d >= r - 0.7 or y in (0, 10):
                        p.set(x, y, z, pick(p, S["ground"]) if y not in (0, 10, H) else S["stone"])
                    else:
                        p.set(x, y, z, AIR)
    # spiral stairs around a central pillar
    p.box(cx, 1, cz, cx, H - 1, cz, S["stone"])
    ring = [(cx, cz - 1, "east"), (cx + 1, cz - 1, "south"), (cx + 1, cz, "south"), (cx + 1, cz + 1, "west"),
            (cx, cz + 1, "west"), (cx - 1, cz + 1, "north"), (cx - 1, cz, "north"), (cx - 1, cz - 1, "east")]
    for i in range(H - 1):
        x, z, f = ring[i % 8]
        p.stairs(x, 1 + i, z, S["stone_stairs"], f)
        for k in (1, 2, 3):
            if p.name_at(x, 1 + i + k, z) not in (None,) and 1 + i + k < H:
                p.set(x, 1 + i + k, z, AIR)
    # arrow slits
    for y in (4, 8, 13, 17):
        for (x, z) in ((cx + r, cz), (cx - r, cz), (cx, cz + r)):
            p.set(x, y, z, AIR)
    # door
    p.box(cx, 1, cz - r, cx, 2, cz - r, AIR)
    p.door(cx, 1, cz - r, S["door"], "north")
    for z in range(0, cz - r):
        p.set(cx, 0, z, S["step"])
    # timber lookout gallery with roof
    for x in range(p.sx):
        for z in range(p.sz):
            d = math.hypot(x - cx, z - cz)
            if d <= r + 1.6:
                p.set(x, H + 1, z, S["floor"])
            if r + 0.6 <= d <= r + 1.6:
                p.set(x, H + 2, z, S["fence"])
    for (x, z) in ((cx - r - 1, cz), (cx + r + 1, cz), (cx, cz - r - 1), (cx, cz + r + 1)):
        p.box(x, H + 2, z, x, H + 4, z, S["frame"], {"pillar_axis": "y"})
    for dy in range(6):
        rr = r + 2 - dy
        for x in range(p.sx):
            for z in range(p.sz):
                d = math.hypot(x - cx, z - cz)
                if rr - 1 < d <= rr + 0.4:
                    if S["roof_kind"] == "thatch":
                        p.hay(x, H + 5 + dy, z)
                    else:
                        p.set(x, H + 5 + dy, z, slate(S)["roof_block"])
    p.set(cx, H + 11, cz, S["fence"])
    p.lantern(cx + 1, H + 2, cz)
    p.chest(cx - 1, H + 2, cz + 1, "south", "town_tower")
    p.set(cx, H + 1, cz, AIR)
    p.set(cx, H, cz, S["stone"])
    p.jig(cx, 0, 0, "north", B_NAME, final=S["step"])
    p.ent("iron_golem", cx + 2, 1, 1)
    return p


def stable(S):
    """Horse stable with stalls, tack room and a fenced paddock."""
    p = Piece(f"towns/{S['name']}/stable", 15, 12, 15)
    x1, x2, z1, z2 = 1, 13, 1, 8
    p.box(x1, 0, z1, x2, 0, z2, S["plinth"])
    p.box(x1 + 1, 0, z1 + 1, x2 - 1, 0, z2 - 1, MC + "coarse_dirt")
    frame_ring(p, S, x1, x2, z1, z2, 1, 3, stone=True, windows=False)
    beam_ring(p, S, x1, x2, z1, z2, 4)
    roof(p, S, x1, x2, z1, z2, 4, ridge="x")
    # stalls open to the paddock behind
    for x in range(x1 + 1, x2, 3):
        p.box(x, 1, z2, x + 1, 2, z2, AIR)
        p.gate(x, 1, z2, S["gate"], "south", open_=True)
    for x in range(x1 + 3, x2, 3):
        p.box(x, 1, z1 + 3, x, 2, z2 - 1, S["fence"])
    for x in range(x1 + 1, x2, 3):
        p.hay(x, 1, z1 + 1)
        p.set(x + 1, 1, z1 + 1, MC + "cauldron", {"cauldron_liquid": "water", "fill_level": 6})
    p.box(7, 1, z1, 7, 2, z1, AIR)
    p.door(7, 1, z1, S["door"], "north")
    # paddock
    for x in range(x1, x2 + 1):
        p.set(x, 0, 14, MC + "grass_block")
        p.set(x, 1, 14, S["fence"])
    for z in range(z2 + 1, 15):
        for x in range(x1, x2 + 1):
            p.set(x, 0, z, MC + "grass_block")
        p.set(x1, 1, z, S["fence"])
        p.set(x2, 1, z, S["fence"])
    for i in range(3):
        p.ent("horse", 3 + i * 4, 1, 11)
    p.chest(x2 - 1, 1, z1 + 1, "south", "village_loot")
    p.jig(7, 0, 0, "north", B_NAME, final=S["step"])
    return p
