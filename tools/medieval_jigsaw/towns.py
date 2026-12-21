"""Market towns: a grand square, branching streets, homes, workshops and civic
landmarks.  One town per regional style replaces the vanilla villages."""
from __future__ import annotations

import math

from . import civic
from . import town_buildings as TB
from .core import MC, NS, Piece, Registry, any_of, tag
from .parts import AIR, bench, flower_bed, hanging_lamp_post, lamp_post, market_stall, planter_tree, tree, well
from .styles import ALT, STYLES, m

STREET = "lm:street"
OUT = "lm:out"
SLOT = "lm:slot"


def _pool(s, name):
    return f"{NS}:towns/{s['name']}/{name}"


def _edge(p, S, x, z):
    p.mix(x, 0, z, x, 0, z, S["edge"])


def _street_base(p, S, w, L):
    for z in range(L):
        for x in range(w):
            if x in (0, w - 1):
                _edge(p, S, x, z)
            else:
                p.set(x, 0, z, S["path"])


def _out(p, S, x, z, facing):
    p.jig(x, 0, z, facing, OUT, target=STREET, pool=_pool(S, "streets"), final=S["path"])


def _slot(p, S, x, z, facing, pool="houses"):
    p.jig(x, 0, z, facing, SLOT, target=TB.B_NAME, pool=_pool(S, pool),
          final=S["edge"][0][0])


def street(S, kind):
    lengths = {"short": 10, "mid": 16, "long": 24}
    if kind in lengths:
        L = lengths[kind]
        p = Piece(f"towns/{S['name']}/street_{kind}", 5, 10, L)
        _street_base(p, S, 5, L)
        p.jig(2, 0, 0, "north", STREET, final=S["path"])
        slots = {"short": [5], "mid": [4, 11], "long": [4, 12, 19]}[kind]
        for z in slots:
            _slot(p, S, 0, z, "west")
            _slot(p, S, 4, z, "east")
        lamps = {"short": [], "mid": [8], "long": [8, 16]}[kind]
        for i, z in enumerate(lamps):
            x = 0 if i % 2 == 0 else 4
            hanging_lamp_post(p, S, x, 0, z, arm="east" if x == 0 else "west", h=4)
        _out(p, S, 2, L - 1, "south")
        return p
    if kind in ("cross", "t_west", "t_east", "turn_west", "turn_east"):
        p = Piece(f"towns/{S['name']}/street_{kind}", 5, 10, 5)
        _street_base(p, S, 5, 5)
        for x in range(1, 4):
            for z in range(1, 4):
                p.set(x, 0, z, S["path"])
        p.jig(2, 0, 0, "north", STREET, final=S["path"])
        if kind in ("cross", "t_west", "turn_west"):
            p.set(0, 0, 2, S["path"])
            _out(p, S, 0, 2, "west")
        if kind in ("cross", "t_east", "turn_east"):
            p.set(4, 0, 2, S["path"])
            _out(p, S, 4, 2, "east")
        if kind in ("cross", "t_west", "t_east"):
            _out(p, S, 2, 4, "south")
        else:
            lamp_post(p, S, 2, 0, 4, h=3)
        return p
    if kind == "square":
        N = 13
        p = Piece(f"towns/{S['name']}/street_square", N, 12, N)
        p.mix(0, 0, 0, N - 1, 0, N - 1, S["plaza"])
        c = N // 2
        well(p, S, c, 0, c)
        for (x, z) in ((2, 2), (N - 3, 2), (2, N - 3), (N - 3, N - 3)):
            planter_tree(p, S, x, 0, z)
        bench(p, S, c - 1, 0, c + 3, "south", 3)
        bench(p, S, c - 1, 0, c - 3, "north", 3)
        p.jig(c, 0, 0, "north", STREET, final=S["path"])
        _out(p, S, 0, c, "west")
        _out(p, S, N - 1, c, "east")
        _out(p, S, c, N - 1, "south")
        p.ent("villager_v2", c + 3, 1, c)
        return p
    raise ValueError(kind)


def street_end(S, kind):
    if kind == "lamp":
        p = Piece(f"towns/{S['name']}/end_lamp", 5, 8, 3)
        _street_base(p, S, 5, 3)
        hanging_lamp_post(p, S, 2, 0, 2, arm="north", h=4)
        bench(p, S, 0, 0, 2, "south", 1)
        bench(p, S, 4, 0, 2, "south", 1)
    elif kind == "garden":
        p = Piece(f"towns/{S['name']}/end_garden", 5, 10, 5)
        _street_base(p, S, 5, 2)
        flower_bed(p, 0, 2, 4, 4, 0)
        p.set(2, 0, 3, MC + "grass_block")
        p.set(2, 1, 3, AIR)
        tree(p, S, 2, 0, 3, h=4, r=2)
    else:
        p = Piece(f"towns/{S['name']}/end_cart", 5, 6, 4)
        _street_base(p, S, 5, 4)
        # hay cart: hay load on a plank bed with log "wheels"
        p.box(1, 1, 2, 3, 1, 3, S["trim_block"])
        p.hay(1, 2, 2, "x")
        p.hay(2, 2, 3, "x")
        p.barrel(3, 2, 2, "village_loot")
        p.set(0, 1, 2, S["fence"])
    p.jig(2, 0, 0, "north", STREET, final=S["path"])
    return p


def fountain(p: Piece, S, c, y=0):
    """Tiered fountain: stepped basin, water, central column and lantern crown."""
    for x in range(c - 4, c + 5):
        for z in range(c - 4, c + 5):
            d = math.hypot(x - c, z - c)
            if d <= 4.4:
                p.set(x, y, z, S["stone"])
            if 3.4 <= d <= 4.4:
                p.set(x, y + 1, z, S["stone_slab"], {"minecraft:vertical_half": "bottom"})
            elif d < 3.4:
                p.set(x, y, z, S["stone"])
                p.water(x, y + 1, z) if d < 3.4 else None
    for x in range(c - 4, c + 5):
        for z in range(c - 4, c + 5):
            d = math.hypot(x - c, z - c)
            if 3.4 <= d <= 4.4:
                p.set(x, y + 1, z, S["stone"])
    p.box(c, y + 1, c, c, y + 4, c, S["stone_accent"])
    for (dx, dz, f) in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
        p.stairs(c + dx, y + 3, c + dz, S["stone_stairs"], f, top=True)
        p.water(c + dx, y + 4, c + dz)
    p.set(c, y + 5, c, S["stone_accent"])
    p.lantern(c, y + 6, c)


def plaza(S, variant=0):
    N = 37
    c = N // 2
    p = Piece(f"towns/{S['name']}/plaza", N, 16, N)
    p.mix(0, 0, 0, N - 1, 0, N - 1, S["plaza"])
    # paving rings and cross roads
    for x in range(N):
        for z in range(N):
            d = math.hypot(x - c, z - c)
            if 6.5 <= d <= 7.4:
                p.set(x, 0, z, S["stone_accent"])
            elif abs(x - c) <= 1 or abs(z - c) <= 1:
                if d > 7.4:
                    p.set(x, 0, z, S["path"] if S["name"] != "sandstone" else S["stone"])
    fountain(p, S, c)
    # market stalls in the four quadrants
    cols = [S["wool"], S["wool2"], "green", "blue", "purple", "orange", "red", "yellow"]
    spots = [(5, 11), (11, 5), (25, 5), (31, 11), (5, 25), (11, 31), (25, 31), (31, 25)]
    for i, (x, z) in enumerate(spots):
        market_stall(p, S, x - 1, 0, z - 1, cols[i % len(cols)], facing="north" if z < c else "south")
    # corner planter trees, lamp posts, benches
    for (x, z) in ((3, 3), (N - 4, 3), (3, N - 4), (N - 4, N - 4)):
        planter_tree(p, S, x, 0, z)
    for (x, z) in ((c - 6, c - 6), (c + 6, c - 6), (c - 6, c + 6), (c + 6, c + 6)):
        lamp_post(p, S, x, 0, z, h=3)
    for (x, z, f) in ((c - 9, c - 2, "west"), (c + 9, c - 2, "east")):
        for k in range(5):
            p.stairs(x, 1, z + k, S["trim"], f)
    # bell frame (village meeting point) and a pillory for the town crier
    bx, bz = c + 3, c - 9
    p.box(bx - 1, 1, bz, bx - 1, 3, bz, S["frame"], {"pillar_axis": "y"})
    p.box(bx + 1, 1, bz, bx + 1, 3, bz, S["frame"], {"pillar_axis": "y"})
    p.log(bx, 4, bz, S["beam"], "x")
    p.log(bx - 1, 4, bz, S["beam"], "x")
    p.log(bx + 1, 4, bz, S["beam"], "x")
    p.bell(bx, 3, bz, "hanging", "north")
    px, pz = c - 3, c + 9
    p.box(px, 1, pz, px, 2, pz, S["fence"])
    p.slab(px, 3, pz, S["trim_slab"], top=False)
    p.box(px - 1, 2, pz, px + 1, 2, pz, S["trim_slab"], {"minecraft:vertical_half": "top"})
    p.set(px, 2, pz, S["fence"])
    # banners on tall poles at the four entrances
    for (x, z, f) in ((c - 3, 1, "north"), (c + 3, 1, "north"), (c - 3, N - 2, "south"), (c + 3, N - 2, "south")):
        p.box(x, 1, z, x, 4, z, S["fence"])
        p.box(x, 5, z, x, 6, z, S["trim_block"])
        p.banner(x, 5, z + (-1 if f == "north" else 1), f, S["banner"], [("cr", S["wool2"]), ("bo", "black")])
    # townsfolk, a guardian golem and the landmark marker
    p.marker(c, 1, c - 5, f"market_town_{S['name']}")
    for (x, z) in ((c - 5, c), (c + 5, c + 1)):
        p.ent("villager_v2", x, 1, z)
    p.ent("iron_golem", c + 6, 1, c)
    p.ent("cat", c - 7, 1, c + 7)
    # connectors: four street exits and eight civic slots (pinwheel for asymmetric shops)
    _out(p, S, c, 0, "north")
    _out(p, S, c, N - 1, "south")
    _out(p, S, 0, c, "west")
    _out(p, S, N - 1, c, "east")
    # Asymmetric buildings (long side on the template's +x) go in the pinwheel slots, where +x
    # points away from the street into a corner no neighbour uses; symmetric ones (<= 15 wide)
    # sit fully inside the square's edge.
    lo, hi = 7, N - 8
    _slot(p, S, lo, 0, "north", "civic_wing")
    _slot(p, S, hi, 0, "north", "civic_church")
    _slot(p, S, N - 1, lo, "east", "civic_smithy")
    _slot(p, S, N - 1, hi, "east", "civic_hall")
    _slot(p, S, hi, N - 1, "south", "civic_shop_a")
    _slot(p, S, lo, N - 1, "south", "civic_market")
    _slot(p, S, 0, hi, "west", "civic_shop_b")
    _slot(p, S, 0, lo, "west", "civic_guard")
    return p


TOWN_BIOMES = {
    "heartland": [any_of(tag("plains"), tag("meadow"))],
    "timber": [any_of(tag("taiga"), tag("ice_plains"))],
    "sandstone": [tag("desert")],
    "savanna": [tag("savanna")],
}


def register(reg: Registry):
    for s_name, S in STYLES.items():
        P = lambda piece: reg.add(piece)  # noqa: E731
        plaza_p = P(plaza(S))
        streets = {k: P(street(S, k)) for k in ("short", "mid", "long", "cross", "t_west", "t_east",
                                                 "turn_west", "turn_east", "square")}
        ends = [P(street_end(S, k)) for k in ("lamp", "garden", "cart")]
        SB = dict(S, **ALT[s_name], name=s_name + "_b")  # second colourway
        homes = {}
        for tag_, SS in (("", S), ("_b", SB)):
            homes.update({
                "cottage_0" + tag_: P(TB.cottage(SS, 0)), "cottage_1" + tag_: P(TB.cottage(SS, 1)),
                "townhouse_0" + tag_: P(TB.townhouse(SS, 0)), "townhouse_1" + tag_: P(TB.townhouse(SS, 1)),
                "hall_house" + tag_: P(TB.hall_house(SS)), "tower_house" + tag_: P(TB.tower_house(SS)),
            })
        shops = {j: P(TB.workshop(S, j)) for j in TB.JOBS}
        farms = [P(TB.farm(S, 0)), P(TB.farm(S, 1)), P(TB.pen(S, 0)), P(TB.pen(S, 1))]
        greens = [P(TB.garden_square(S, 0)), P(TB.garden_square(S, 1))]
        mill = P(TB.windmill(S))
        glasshouse = P(TB.greenhouse(S))
        church = P(civic.church(S))
        tavern = P(civic.tavern(S))
        hall = P(civic.town_hall(S))
        market = P(civic.market_hall(S))
        tower = P(civic.watchtower(S))
        stable = P(civic.stable(S))

        reg.pool(_pool(S, "plaza"), [(plaza_p, 1)])
        reg.pool(_pool(S, "streets"), [
            (streets["mid"], 6), (streets["long"], 4), (streets["short"], 3), (streets["cross"], 3),
            (streets["t_west"], 2), (streets["t_east"], 2), (streets["turn_west"], 1), (streets["turn_east"], 1),
            (streets["square"], 1)], fallback=_pool(S, "street_ends"))
        reg.pool(_pool(S, "street_ends"), [(e, 1) for e in ends])
        weights = {"cottage_0": 2, "cottage_1": 2, "townhouse_0": 2, "townhouse_1": 2, "hall_house": 2,
                   "tower_house": 1}
        house_elems = [(piece, weights[k.replace("_b", "")]) for k, piece in homes.items()]
        house_elems += [(sh, 1) for sh in shops.values()]
        house_elems += [(farms[0], 2), (farms[1], 2), (farms[2], 1), (farms[3], 1), (greens[0], 1), (greens[1], 1),
                        (mill, 1), (glasshouse, 1), (None, 2)]
        reg.pool(_pool(S, "houses"), house_elems)
        reg.pool(_pool(S, "civic_wing"), [(tavern, 1)])
        reg.pool(_pool(S, "civic_church"), [(church, 1)])
        reg.pool(_pool(S, "civic_smithy"), [(shops["smithy"], 1)])
        reg.pool(_pool(S, "civic_hall"), [(hall, 1)])
        reg.pool(_pool(S, "civic_shop_a"), [(shops["bakery"], 1), (shops["apothecary"], 1), (shops["weaver"], 1)])
        reg.pool(_pool(S, "civic_market"), [(market, 1)])
        reg.pool(_pool(S, "civic_shop_b"), [(shops["scriptorium"], 1), (shops["cartographer"], 1)])
        reg.pool(_pool(S, "civic_guard"), [(tower, 2), (stable, 1)])
        reg.structure(f"{NS}:market_town_{s_name}", _pool(S, "plaza"), TOWN_BIOMES[s_name], 9, max_distance=116)
        # one set per style so every grid cell in the right biome can host a town
        reg.structure_set(f"{NS}:market_towns_{s_name}", [(f"{NS}:market_town_{s_name}", 1)],
                          salt=20261221 + 7919 * list(STYLES).index(s_name), spacing=34, separation=16)
