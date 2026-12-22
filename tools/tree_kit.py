#!/usr/bin/env python3
"""Voxel toolkit for Larson's tall custom biome trees.

Every tree is drawn in tree-local block coordinates:

* ``(0, 0, 0)`` is the first air block above the ground, at the centre of the trunk.
* ``y < 0`` is underground. Trunks and roots are sunk a few blocks into the soil there so a
  tree never hovers on uneven ground. The exported ``.mcstructure`` uses those underground
  layers as its ``ground_level``.
* Cells carry a priority so trunks win over branches, branches over leaves and leaves over
  decorations, whatever order the shapes are drawn in.

Nothing here knows about species: see ``tree_species.py`` for the architects and the catalog.
"""

from __future__ import annotations

import math
import random

from gen_structures import NBTByte, NBTInt, StructureBuilder

NS = "larsons_medieval"

# Cell priorities
DECOR, LEAF, BRANCH, TRUNK = 1, 2, 3, 4

# wood key -> (log, bark-on-all-sides wood)
WOODS = {
    "oak": ("minecraft:oak_log", "minecraft:oak_wood"),
    "spruce": ("minecraft:spruce_log", "minecraft:spruce_wood"),
    "birch": ("minecraft:birch_log", "minecraft:birch_wood"),
    "jungle": ("minecraft:jungle_log", "minecraft:jungle_wood"),
    "acacia": ("minecraft:acacia_log", "minecraft:acacia_wood"),
    "dark_oak": ("minecraft:dark_oak_log", "minecraft:dark_oak_wood"),
    "mangrove": ("minecraft:mangrove_log", "minecraft:mangrove_wood"),
    "cherry": ("minecraft:cherry_log", "minecraft:cherry_wood"),
    "pale_oak": ("minecraft:pale_oak_log", "minecraft:pale_oak_wood"),
    "poplar": ("minecraft:poplar_log", "minecraft:poplar_wood"),
    "stripped_oak": ("minecraft:stripped_oak_log", "minecraft:stripped_oak_wood"),
    "stripped_spruce": ("minecraft:stripped_spruce_log", "minecraft:stripped_spruce_wood"),
    "stripped_birch": ("minecraft:stripped_birch_log", "minecraft:stripped_birch_wood"),
    "stripped_jungle": ("minecraft:stripped_jungle_log", "minecraft:stripped_jungle_wood"),
    "stripped_acacia": ("minecraft:stripped_acacia_log", "minecraft:stripped_acacia_wood"),
    "stripped_dark_oak": ("minecraft:stripped_dark_oak_log", "minecraft:stripped_dark_oak_wood"),
    "stripped_mangrove": ("minecraft:stripped_mangrove_log", "minecraft:stripped_mangrove_wood"),
    "stripped_cherry": ("minecraft:stripped_cherry_log", "minecraft:stripped_cherry_wood"),
    "stripped_pale_oak": ("minecraft:stripped_pale_oak_log", "minecraft:stripped_pale_oak_wood"),
    "stripped_poplar": ("minecraft:stripped_poplar_log", "minecraft:stripped_poplar_wood"),
}
MUSHROOM_STEM = "mushroom_stem"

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
    "minecraft:orange_poplar_leaves",
    "minecraft:red_poplar_leaves",
    "minecraft:yellow_poplar_leaves",
}

# Side name, offset, vine bit pointing back at the block on that side, cocoa direction
# (vine bits: 1 = south/+z, 2 = west/-x, 4 = north/-z, 8 = east/+x; cocoa direction names
# the side of the log the pod hangs on: 0 north, 1 east, 2 south, 3 west).
SIDES = [
    ("north", (0, -1), 1, 0),
    ("east", (1, 0), 2, 1),
    ("south", (0, 1), 4, 2),
    ("west", (-1, 0), 8, 3),
]

SOLID_PRIO = (LEAF, BRANCH, TRUNK)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def bezier(p0, p1, p2, t: float):
    """Quadratic Bezier point."""
    u = 1 - t
    return tuple(u * u * a + 2 * u * t * b + t * t * c for a, b, c in zip(p0, p1, p2))


def cubic(p0, p1, p2, p3, t: float):
    u = 1 - t
    return tuple(u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


def polar(angle: float, dist: float) -> tuple[float, float]:
    return math.cos(angle) * dist, math.sin(angle) * dist


class Tree:
    """Sparse voxel canvas for one tree species."""

    def __init__(self, sid: str, seed: int, ground: int = 2):
        self.sid = sid
        self.rng = random.Random(seed)
        self.ground = ground
        self.cells: dict[tuple[int, int, int], tuple[str, dict, int]] = {}
        self.wood = "oak"  # default wood for anchoring
        self.notes: list[str] = []
        # Horizontal reach multiplier. Architects scale crowns, limbs and roots by it, and
        # gen_trees retries a species with a smaller fit until it fits the 31-block footprint.
        self.fit = 1.0
        # block entity NBT by cell (bee nests that fill themselves with bees when generated)
        self.block_entities: dict[tuple[int, int, int], dict] = {}

    # ------------------------------------------------------------------ basics
    def put(self, x: int, y: int, z: int, block: str, states: dict | None = None,
            prio: int = LEAF, force: bool = False) -> bool:
        key = (int(x), int(y), int(z))
        if key[1] < -self.ground:
            return False
        cur = self.cells.get(key)
        if cur is not None and not force and cur[2] >= prio:
            return False
        self.cells[key] = (block, states or {}, prio)
        return True

    def drop(self, x: int, y: int, z: int) -> None:
        self.cells.pop((x, y, z), None)

    def prio(self, x: int, y: int, z: int) -> int:
        c = self.cells.get((x, y, z))
        return c[2] if c else 0

    def name(self, x: int, y: int, z: int) -> str | None:
        c = self.cells.get((x, y, z))
        return c[0] if c else None

    def solid(self, x: int, y: int, z: int) -> bool:
        return self.prio(x, y, z) in SOLID_PRIO

    def empty(self, x: int, y: int, z: int) -> bool:
        return (x, y, z) not in self.cells

    def is_wood(self, x: int, y: int, z: int) -> bool:
        return self.prio(x, y, z) in (BRANCH, TRUNK)

    def log(self, x, y, z, wood: str, axis: str = "y", prio: int = BRANCH) -> bool:
        if wood == MUSHROOM_STEM:
            return self.put(x, y, z, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(15)}, prio)
        return self.put(x, y, z, WOODS[wood][0], {"pillar_axis": axis}, prio)

    def bark(self, x, y, z, wood: str, prio: int = BRANCH) -> bool:
        if wood == MUSHROOM_STEM:
            return self.put(x, y, z, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(15)}, prio)
        return self.put(x, y, z, WOODS[wood][1], {"pillar_axis": "y"}, prio)

    def leaf(self, x, y, z, block: str, prio: int = LEAF, force: bool = False) -> bool:
        if force and self.prio(int(x), int(y), int(z)) > prio:
            return False  # never punch leaves through wood
        if block in VANILLA_LEAVES:
            return self.put(x, y, z, block, {"persistent_bit": NBTByte(1), "update_bit": NBTByte(0)}, prio, force)
        return self.put(x, y, z, block, None, prio, force)

    def retint(self, old_wood: str, new_wood: str, y_min: int = -999) -> None:
        """Swap one wood for another above y_min (orange upper bark on Scots pines etc.)."""
        swap = {WOODS[old_wood][0]: WOODS[new_wood][0], WOODS[old_wood][1]: WOODS[new_wood][1]}
        for (x, y, z), (b, s, p) in list(self.cells.items()):
            if y >= y_min and b in swap:
                self.cells[(x, y, z)] = (swap[b], s, p)

    def pick(self, leaves, accent=None, accent_p: float = 0.0) -> str:
        if accent and self.rng.random() < accent_p:
            if isinstance(accent, (list, tuple)):
                return self.rng.choice(accent)
            return accent
        if isinstance(leaves, (list, tuple)):
            return self.rng.choice(leaves)
        return leaves

    # ------------------------------------------------------------------ wood shapes
    def disc(self, cx: float, y: int, cz: float, r: float, wood: str, prio: int = TRUNK,
             as_bark: bool = False) -> None:
        if r < 0.55:
            x, z = int(round(cx)), int(round(cz))
            if as_bark:
                self.bark(x, y, z, wood, prio)
            else:
                self.log(x, y, z, wood, "y", prio)
            return
        rr = r * r + 0.3
        for x in range(int(math.floor(cx - r - 1)), int(math.ceil(cx + r + 1)) + 1):
            for z in range(int(math.floor(cz - r - 1)), int(math.ceil(cz + r + 1)) + 1):
                if (x - cx) ** 2 + (z - cz) ** 2 <= rr:
                    if as_bark:
                        self.bark(x, y, z, wood, prio)
                    else:
                        self.log(x, y, z, wood, "y", prio)

    def trunk(self, height: int, r0: float, r1: float, wood: str, *, base=(0.0, 0.0),
              lean=(0.0, 0.0), lean_pow: float = 1.6, wiggle: float = 0.0, wiggle_freq: float = 0.35,
              flare: float = 0.0, flare_h: float = 2.5, taper_pow: float = 1.0, y0: int = 0,
              prio: int = TRUNK, phase: float | None = None) -> list[tuple[int, float, float, float]]:
        """Vertical trunk from y0 to height. Returns the spine [(y, cx, cz, r)].

        Underground cells (down to -ground) copy the base disc so the tree is anchored."""
        phase = self.rng.random() * 6.28 if phase is None else phase
        spine = []
        span = max(1, height - y0)
        for y in range(y0, height + 1):
            t = (y - y0) / span
            cx = base[0] + lean[0] * (t ** lean_pow) + wiggle * math.sin(phase + y * wiggle_freq)
            cz = base[1] + lean[1] * (t ** lean_pow) + wiggle * math.cos(phase * 1.3 + y * wiggle_freq)
            r = lerp(r0, r1, t ** taper_pow) + flare * math.exp(-max(0, y - y0) / flare_h)
            self.disc(cx, y, cz, r, wood, prio)
            spine.append((y, cx, cz, r))
        if y0 == 0:
            _, bx, bz, br = spine[0]
            for y in range(-self.ground, 0):
                self.disc(bx, y, bz, max(0.5, br - 0.3 * (-y)), wood, prio)
        self.wood = wood if wood != MUSHROOM_STEM else self.wood
        return spine

    def limb(self, p0, p1, r0: float, r1: float, wood: str, ctrl=None, ctrl2=None,
             prio: int = BRANCH) -> list[tuple[float, float, float]]:
        """Curved branch from p0 to p1 (optionally via Bezier control points). Returns samples."""
        if ctrl is None:
            pts = lambda t: tuple(lerp(a, b, t) for a, b in zip(p0, p1))  # noqa: E731
        elif ctrl2 is None:
            pts = lambda t: bezier(p0, ctrl, p1, t)  # noqa: E731
        else:
            pts = lambda t: cubic(p0, ctrl, ctrl2, p1, t)  # noqa: E731
        length = math.dist(p0, p1) + (math.dist(p0, ctrl) if ctrl else 0.0) * 0.3
        n = max(2, int(length * 2.6))
        samples = []
        prev = pts(0.0)
        for i in range(n + 1):
            t = i / n
            p = pts(t)
            r = lerp(r0, r1, t)
            d = (p[0] - prev[0], p[1] - prev[1], p[2] - prev[2]) if i else (
                pts(min(1.0, 0.05))[0] - p[0], pts(min(1.0, 0.05))[1] - p[1], pts(min(1.0, 0.05))[2] - p[2])
            prev = p
            ax = "y"
            adx, ady, adz = abs(d[0]), abs(d[1]), abs(d[2])
            if adx > ady and adx >= adz:
                ax = "x"
            elif adz > ady and adz > adx:
                ax = "z"
            samples.append(p)
            if r < 0.62:
                self.log(int(round(p[0])), int(round(p[1])), int(round(p[2])), wood, ax, prio)
            else:
                rr = r * r + 0.2
                for x in range(int(math.floor(p[0] - r)), int(math.ceil(p[0] + r)) + 1):
                    for y in range(int(math.floor(p[1] - r)), int(math.ceil(p[1] + r)) + 1):
                        for z in range(int(math.floor(p[2] - r)), int(math.ceil(p[2] + r)) + 1):
                            if (x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2 <= rr:
                                self.bark(x, y, z, wood, prio)
        return samples

    def path(self, p0, p1, block: str, states=None, *, ctrl=None, prio: int = BRANCH,
             axis_state: str | None = None) -> list[tuple[int, int, int]]:
        """1-block-thick Bezier path of any block (mangrove roots, chains of stems...)."""
        n = max(2, int((math.dist(p0, p1) + (math.dist(p0, ctrl) if ctrl else 0)) * 2.6))
        out = []
        for i in range(n + 1):
            u = i / n
            p = bezier(p0, ctrl, p1, u) if ctrl else tuple(lerp(a, b, u) for a, b in zip(p0, p1))
            c = (int(round(p[0])), int(round(p[1])), int(round(p[2])))
            if out and out[-1] == c:
                continue
            st = dict(states or {})
            if axis_state:
                st[axis_state] = "y"
            self.put(c[0], c[1], c[2], block, st, prio)
            out.append(c)
        return out

    def roots(self, count: int, reach: float, height: float, wood: str, *, base_r: float = 1.0,
              angle0: float | None = None, thick: float = 0.0, droop: float = 1.0, prio: int = TRUNK,
              center=(0.0, 0.0)) -> None:
        """Buttress roots: ridges that leave the trunk at `height` and dive into the soil."""
        a0 = self.rng.random() * 6.28 if angle0 is None else angle0
        for i in range(count):
            a = a0 + i * 2 * math.pi / count + self.rng.uniform(-0.35, 0.35)
            L = reach * self.fit * self.rng.uniform(0.75, 1.15)
            h = height * self.rng.uniform(0.7, 1.15)
            steps = max(2, int(L * 2.5))
            for s in range(steps + 1):
                t = s / steps
                d = base_r * 0.6 + L * t
                x = center[0] + math.cos(a) * d
                z = center[1] + math.sin(a) * d
                top = h * (1 - t) ** 1.5 - droop * t
                for y in range(-self.ground, int(round(top)) + 1):
                    self.bark(int(round(x)), y, int(round(z)), wood, prio)
                    if thick > 0 and t < 0.6:
                        ox, oz = int(round(x - math.sin(a) * thick)), int(round(z + math.cos(a) * thick))
                        self.bark(ox, y, oz, wood, prio)

    # ------------------------------------------------------------------ leaf shapes
    def ellipsoid(self, c, rx: float, ry: float, rz: float, leaves, accent=None, accent_p: float = 0.0,
                  edge: float = 0.25, hollow: float = 0.0, prio: int = LEAF, cut_below: float | None = None) -> int:
        """Leaf ellipsoid with a ragged outer shell. Returns the number of leaves placed."""
        cx, cy, cz = c
        placed = 0
        rng = self.rng
        for x in range(int(math.floor(cx - rx)), int(math.ceil(cx + rx)) + 1):
            dx = (x - cx) / max(0.3, rx)
            for y in range(int(math.floor(cy - ry)), int(math.ceil(cy + ry)) + 1):
                if cut_below is not None and y < cut_below:
                    continue
                dy = (y - cy) / max(0.3, ry)
                for z in range(int(math.floor(cz - rz)), int(math.ceil(cz + rz)) + 1):
                    dz = (z - cz) / max(0.3, rz)
                    d = dx * dx + dy * dy + dz * dz
                    if d > 1.0:
                        continue
                    if hollow and d < hollow * hollow:
                        continue
                    if d > 0.62 and rng.random() < edge * (d - 0.62) / 0.38:
                        continue
                    if self.leaf(x, y, z, self.pick(leaves, accent, accent_p), prio):
                        placed += 1
        return placed

    def cloud(self, c, r: float, leaves, accent=None, accent_p: float = 0.0, *, squash: float = 0.72,
              puffs: int | None = None, edge: float = 0.3, patchy: float = 0.5) -> None:
        """Lumpy leaf cluster: a core ellipsoid plus overlapping puffs (natural, not a ball)."""
        rng = self.rng
        cx, cy, cz = c
        core = max(1.0, r * 0.72)
        hollow = 0.55 if r > 4.5 else 0.0
        self.ellipsoid(c, core, core * squash, core, leaves, accent, accent_p * (1 - patchy), edge, hollow)
        n = puffs if puffs is not None else max(3, int(r * 1.6))
        for _ in range(n):
            a = rng.random() * 6.283
            el = rng.uniform(-0.45, 0.85)
            d = r * rng.uniform(0.45, 0.78)
            px = cx + math.cos(a) * math.cos(el) * d
            pz = cz + math.sin(a) * math.cos(el) * d
            py = cy + math.sin(el) * d * squash
            pr = max(1.0, r * rng.uniform(0.32, 0.48))
            use_accent = accent is not None and rng.random() < accent_p * patchy * 2.2
            lv = accent if use_accent else leaves
            self.ellipsoid((px, py, pz), pr, pr * max(0.55, squash), pr, lv, accent, accent_p * 0.3, edge)

    def pad(self, c, r: float, thick: int, leaves, accent=None, accent_p: float = 0.0, *,
            dome: float = 0.6, edge: float = 0.3, droop: float = 0.0) -> None:
        """Flat foliage pad (acacia parasols, pine tufts, cedar layers)."""
        cx, cy, cz = c
        rng = self.rng
        R = int(math.ceil(r))
        for x in range(int(cx) - R - 1, int(cx) + R + 2):
            for z in range(int(cz) - R - 1, int(cz) + R + 2):
                d = math.hypot(x - cx, z - cz) / max(0.5, r)
                if d > 1.0:
                    continue
                if d > 0.7 and rng.random() < edge * (d - 0.7) / 0.3:
                    continue
                top = int(round(cy + dome * thick * (1 - d * d)))
                bot = int(round(cy - droop * d * d * thick))
                for y in range(bot, top + 1):
                    self.leaf(x, y, z, self.pick(leaves, accent, accent_p))

    def strand(self, x: int, y: int, z: int, length: int, block: str, *, leafy: bool = True,
               min_y: int = 1) -> int:
        """Hang a vertical strand downward from (x, y, z) inclusive while the cells are free."""
        n = 0
        for k in range(length):
            yy = y - k
            if yy < min_y or not self.empty(x, yy, z):
                break
            if leafy:
                self.leaf(x, yy, z, block, DECOR + 1)
            else:
                self.put(x, yy, z, block, None, DECOR)
            n += 1
        return n

    # ------------------------------------------------------------------ queries
    def bounds(self):
        xs = [k[0] for k in self.cells]
        ys = [k[1] for k in self.cells]
        zs = [k[2] for k in self.cells]
        return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)

    def leaf_cells(self, block_filter=None):
        for k, (b, _s, p) in list(self.cells.items()):
            if p == LEAF and (block_filter is None or b in block_filter or
                              (callable(block_filter) and block_filter(b))):
                yield k

    def wood_cells(self, prio_filter=(BRANCH, TRUNK)):
        for k, (b, _s, p) in list(self.cells.items()):
            if p in prio_filter and "mushroom" not in b:
                yield k

    # ------------------------------------------------------------------ decorations
    def deco_curtains(self, block: str, chance: float, length: tuple[int, int], *,
                      only=None, min_y: int = 2, leafy: bool = True) -> int:
        """Weeping curtains hanging from the underside of the crown."""
        n = 0
        for (x, y, z) in list(self.leaf_cells(only)):
            if not self.empty(x, y - 1, z) or self.rng.random() > chance:
                continue
            ln = self.rng.randint(*length)
            if leafy:
                n += self.strand(x, y - 1, z, ln, block, leafy=True, min_y=min_y)
            else:
                n += self.hang_column(x, y - 1, z, ln, block, min_y=min_y)
        return n

    def hang_column(self, x: int, y: int, z: int, length: int, block: str, min_y: int = 2) -> int:
        """Pale hanging moss / weeping vines / glow berries columns with valid tip states."""
        cells = []
        for k in range(length):
            yy = y - k
            if yy < min_y or not self.empty(x, yy, z) or not self.empty(x, yy - 1, z):
                break
            cells.append(yy)
        if not cells:
            return 0
        for i, yy in enumerate(cells):
            last = i == len(cells) - 1
            if block == "minecraft:pale_hanging_moss":
                self.put(x, yy, z, block, {"tip": NBTByte(1 if last else 0)}, DECOR)
            elif block == "glow_berries":
                if last:
                    self.put(x, yy, z, "minecraft:cave_vines_head_with_berries",
                             {"growing_plant_age": NBTInt(25)}, DECOR)
                else:
                    name = "minecraft:cave_vines_body_with_berries" if self.rng.random() < 0.45 else "minecraft:cave_vines"
                    self.put(x, yy, z, name, {"growing_plant_age": NBTInt(24)}, DECOR)
            elif block == "minecraft:weeping_vines":
                self.put(x, yy, z, block, {"weeping_vines_age": NBTInt(25)}, DECOR)
            else:
                self.put(x, yy, z, block, None, DECOR)
        return len(cells)

    def deco_vines_from_leaves(self, chance: float, length: tuple[int, int], only=None, min_y: int = 2) -> int:
        """Vines hanging off the sides of the crown (attached to the leaf beside them)."""
        n = 0
        for (x, y, z) in list(self.leaf_cells(only)):
            if self.rng.random() > chance:
                continue
            name, (ox, oz), bit, _ = self.rng.choice(SIDES)
            vx, vz = x + ox, z + oz
            if not self.empty(vx, y, vz) or not self.empty(vx, y - 1, vz):
                continue
            ln = self.rng.randint(*length)
            for k in range(ln):
                yy = y - k
                if yy < min_y or not self.empty(vx, yy, vz):
                    break
                self.put(vx, yy, vz, "minecraft:vine", {"vine_direction_bits": NBTInt(bit)}, DECOR)
                n += 1
        return n

    def deco_vines_on_wood(self, chance: float, length: tuple[int, int], min_y: int = 0, max_y: int = 999) -> int:
        """Vines climbing down the trunk and big limbs."""
        n = 0
        for (x, y, z) in list(self.wood_cells()):
            if y < min_y or y > max_y or self.rng.random() > chance:
                continue
            name, (ox, oz), bit, _ = self.rng.choice(SIDES)
            vx, vz = x + ox, z + oz  # vine sits beside the wood, its bit pointing back at it
            if not self.empty(vx, y, vz):
                continue
            ln = self.rng.randint(*length)
            for k in range(ln):
                yy = y - k
                if yy < max(0, min_y) or not self.empty(vx, yy, vz):
                    break
                self.put(vx, yy, vz, "minecraft:vine", {"vine_direction_bits": NBTInt(bit)}, DECOR)
                n += 1
        return n

    def deco_on_top(self, block: str, chance: float, states=None, *, of=("wood",), min_y: int = 1,
                    flat_only: bool = False) -> int:
        """Moss carpets / snow layers / mushrooms on exposed tops of wood or leaves."""
        n = 0
        cands = []
        if "wood" in of:
            cands += list(self.wood_cells())
        if "leaf" in of:
            cands += list(self.leaf_cells())
        for (x, y, z) in cands:
            if y < min_y or not self.empty(x, y + 1, z) or self.rng.random() > chance:
                continue
            if flat_only and not (self.solid(x + 1, y, z) or self.solid(x - 1, y, z)
                                  or self.solid(x, y, z + 1) or self.solid(x, y, z - 1)):
                continue
            st = states() if callable(states) else states
            self.put(x, y + 1, z, block, st, DECOR)
            n += 1
        return n

    def deco_snow(self, chance: float = 0.7) -> int:
        """Snow on every exposed top surface (only the highest block of each column)."""
        n = 0
        cols: dict[tuple[int, int], int] = {}
        for (x, y, z), (_b, _s, p) in self.cells.items():
            if p >= LEAF and y > cols.get((x, z), -999):
                cols[(x, z)] = y
        for (x, z), y in cols.items():
            if y < 2 or self.rng.random() > chance:
                continue
            h = 0 if self.rng.random() < 0.7 else 1
            self.put(x, y + 1, z, "minecraft:snow_layer", {"covered_bit": NBTByte(0), "height": NBTInt(h)}, DECOR)
            n += 1
        # a little snow caught on lower, wider tiers too
        for (x, y, z) in list(self.leaf_cells()):
            if self.empty(x, y + 1, z) and self.rng.random() < chance * 0.25 and y >= 2:
                self.put(x, y + 1, z, "minecraft:snow_layer", {"covered_bit": NBTByte(0), "height": NBTInt(0)}, DECOR)
                n += 1
        return n

    def deco_side(self, kind: str, chance: float, *, min_y: int = 1, max_y: int = 999, woods=None) -> int:
        """Things stuck on the sides of the trunk: cocoa, shelf mushrooms, glow lichen, bee-free nests."""
        n = 0
        for (x, y, z) in list(self.wood_cells()):
            if y < min_y or y > max_y or self.rng.random() > chance:
                continue
            if woods and self.name(x, y, z) not in woods:
                continue
            name, (ox, oz), bit, cocoa_dir = self.rng.choice(SIDES)
            px, pz = x + ox, z + oz
            if not self.empty(px, y, pz):
                continue
            if kind == "cocoa":
                if self.name(x, y, z) not in ("minecraft:jungle_log", "minecraft:jungle_wood"):
                    continue
                self.put(px, y, pz, "minecraft:cocoa", {"direction": NBTInt(cocoa_dir),
                                                         "age": NBTInt(self.rng.randint(0, 2))}, DECOR)
            elif kind == "shelf":
                self.put(px, y, pz, "minecraft:shelf_mushroom",
                         {"minecraft:cardinal_direction": name, "growth": NBTInt(self.rng.randint(0, 3))}, DECOR)
            elif kind == "lichen":
                self.put(px, y, pz, "minecraft:glow_lichen", {"multi_face_direction_bits": NBTInt(_lichen_bit(name))}, DECOR)
            n += 1
        return n

    def deco_under(self, block: str, chance: float, *, of="wood", min_y: int = 3, max_n: int = 999,
                   length: tuple[int, int] = (1, 1), only=None) -> int:
        """Things hanging under limbs or leaves: lanterns, spore blossoms, glow berries, propagules..."""
        cands = list(self.wood_cells((BRANCH,))) if of == "wood" else list(self.leaf_cells(only))
        self.rng.shuffle(cands)
        n = 0
        for (x, y, z) in cands:
            if n >= max_n:
                break
            if y < min_y or self.rng.random() > chance:
                continue
            if not (self.empty(x, y - 1, z) and self.empty(x, y - 2, z)):
                continue
            if block == "lantern":
                chain = self.rng.randint(0, 2) if length[1] > 1 else 0
                ok = True
                for k in range(1, chain + 2):
                    if not self.empty(x, y - k, z) or not self.empty(x, y - k - 1, z):
                        ok = False
                if not ok:
                    continue
                for k in range(1, chain + 1):
                    self.put(x, y - k, z, "minecraft:iron_chain", {"pillar_axis": "y"}, DECOR)
                self.put(x, y - chain - 1, z, "minecraft:lantern", {"hanging": NBTByte(1)}, DECOR)
            elif block == "propagule":
                self.put(x, y - 1, z, "minecraft:mangrove_propagule",
                         {"propagule_stage": NBTInt(self.rng.randint(1, 4)), "hanging": NBTByte(1)}, DECOR)
            elif block in ("minecraft:pale_hanging_moss", "glow_berries", "minecraft:weeping_vines"):
                if not self.hang_column(x, y - 1, z, self.rng.randint(*length), block, min_y=2):
                    continue
            else:
                self.put(x, y - 1, z, block, None, DECOR)
            n += 1
        return n

    # ------------------------------------------------------------------ finishing
    def loose_parts(self) -> list[list[tuple[int, int, int]]]:
        """Clumps that hang in the air without touching the tree that stands on the ground."""
        left = set(self.cells)

        def flood(front: list) -> list:
            left.difference_update(front)
            for (x, y, z) in front:  # grows while it is read
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            c = (x + dx, y + dy, z + dz)
                            if c in left:
                                left.remove(c)
                                front.append(c)
            return front

        flood([c for c in sorted(left) if c[1] <= 0 and self.is_wood(*c)])
        return [flood([c]) for c in sorted(left) if c in left]

    def tether(self, crumbs: int = 6) -> None:
        """Reach out to every loose clump with a thin bough. Crumbs of a few blocks are dropped."""
        while parts := self.loose_parts():
            loose = {c for part in parts for c in part}
            held = sorted(c for c in self.cells if c not in loose and self.is_wood(*c))
            for part in parts:
                if len(part) <= crumbs:
                    for c in part:
                        self.drop(*c)
                    continue
                start, end = min(((h, c) for h in held for c in part), key=lambda pair: math.dist(*pair))
                block = self.name(*start)
                wood = next((w for w, names in WOODS.items() if block in names), MUSHROOM_STEM)
                if wood != MUSHROOM_STEM:  # hide the tip of the bough inside the foliage
                    middle = tuple(sum(c[k] for c in part) / len(part) for k in range(3))
                    end = min(part, key=lambda c: math.dist(c, middle))
                self.limb(start, end, 0.5, 0.5, wood)

    def anchor(self) -> None:
        """Sink every low log column into the soil so nothing floats on uneven ground."""
        cols: dict[tuple[int, int], int] = {}
        kinds: dict[tuple[int, int], tuple[str, dict]] = {}
        for (x, y, z), (b, s, p) in self.cells.items():
            if p in (BRANCH, TRUNK) and y <= 3:
                if y < cols.get((x, z), 999):
                    cols[(x, z)] = y
                    kinds[(x, z)] = (b, s)
        for (x, z), ylow in cols.items():
            if ylow < -self.ground + 1 and ylow <= -1:
                continue
            # only anchor columns that start near the ground (roots, flares, the trunk itself)
            b, s = kinds[(x, z)]
            if ylow > 0:
                # gap below a flare or root? fill it down to the ground
                if any(not self.empty(x, yy, z) for yy in range(0, ylow)):
                    continue
            for yy in range(-self.ground, ylow):
                if self.empty(x, yy, z):
                    if "mushroom" in b:
                        self.put(x, yy, z, b, s, TRUNK)
                    else:
                        self.put(x, yy, z, _bark_for(b), {"pillar_axis": "y"}, TRUNK)

    def tidy(self) -> None:
        """Bark-wrap log tops that would show end grain and drop unsupported decorations."""
        for (x, y, z), (b, s, p) in list(self.cells.items()):
            if p == TRUNK and b.endswith("_log") and s.get("pillar_axis") == "y":
                above = self.cells.get((x, y + 1, z))
                if above is None or above[2] < BRANCH:
                    self.cells[(x, y, z)] = (_bark_for(b), {"pillar_axis": "y"}, p)
        # snow / carpets need a solid block below; hanging things need something above
        for (x, y, z), (b, s, p) in list(self.cells.items()):
            if p != DECOR:
                continue
            below = self.cells.get((x, y - 1, z))
            above = self.cells.get((x, y + 1, z))
            if b in ("minecraft:snow_layer", "minecraft:moss_carpet", "minecraft:pale_moss_carpet"):
                if below is None or below[2] < LEAF or below[0] == "minecraft:snow_layer":
                    del self.cells[(x, y, z)]
            elif b in ("minecraft:brown_mushroom", "minecraft:red_mushroom"):
                # small mushrooms only survive on wood, never on leaves
                if below is None or below[2] < BRANCH:
                    del self.cells[(x, y, z)]
            elif b in ("minecraft:lantern",) and s.get("hanging"):
                if above is None:
                    del self.cells[(x, y, z)]

    def place_bee_nest(self) -> bool:
        """Hang one bee nest on the side of a trunk or bough, facing away from it, ideally under
        the canopy. Worldgen fills it with bees (ShouldSpawnBees), as vanilla does with its nests."""
        rng = self.rng
        # bee_nest "direction": 0 south, 1 west, 2 north, 3 east (the open face)
        facing = {"south": 0, "west": 1, "north": 2, "east": 3}
        best = []
        for (x, y, z), (_b, _s, p) in self.cells.items():
            if p not in (TRUNK, BRANCH) or not 3 <= y <= 16:
                continue
            for side, (ox, oz), _bit, _cocoa in SIDES:
                nx, nz = x + ox, z + oz
                if not (self.empty(nx, y, nz) and self.empty(nx + ox, y, nz + oz) and self.empty(nx, y - 1, nz)):
                    continue
                cover = sum(1 for yy in range(y + 1, y + 10) if self.prio(nx, yy, nz) >= LEAF)
                score = (min(cover, 3), -abs(y - 7))
                best.append((score, rng.random(), (nx, y, nz), facing[side]))
        if not best:
            return False
        best.sort(reverse=True)
        _, _, (x, y, z), d = best[min(len(best) - 1, rng.randrange(3))]
        self.put(x, y, z, "minecraft:bee_nest", {"direction": NBTInt(d), "honey_level": NBTInt(0)}, DECOR + 1,
                 force=True)
        self.block_entities[(x, y, z)] = {"id": "Beehive", "ShouldSpawnBees": NBTByte(1), "isMovable": NBTByte(1)}
        return True

    def crop(self, half_width: int) -> int:
        """Drop every cell further than half_width from the trunk axis. Returns how many."""
        out = [k for k in self.cells if abs(k[0]) > half_width or abs(k[2]) > half_width]
        for k in out:
            del self.cells[k]
        if out:
            self.notes.append(f"cropped {len(out)} cells outside +-{half_width}")
        return len(out)

    def to_structure(self) -> tuple[StructureBuilder, int]:
        self.anchor()
        self.tidy()
        x0, x1, y0, y1, z0, z1 = self.bounds()
        hx = max(-x0, x1)
        hz = max(-z0, z1)
        sx, sz = 2 * hx + 1, 2 * hz + 1
        y0 = min(y0, -self.ground)
        sy = y1 - y0 + 1
        sb = StructureBuilder(sx, sy, sz, fill_void=True)
        for (x, y, z), (b, s, _p) in self.cells.items():
            sb.set(x + hx, y - y0, z + hz, b, s)
        for (x, y, z), data in self.block_entities.items():
            if (x, y, z) in self.cells:
                sb.block_entities[sb._idx(x + hx, y - y0, z + hz)] = {"block_entity_data": data}
        return sb, -y0

    def stats(self) -> dict:
        x0, x1, y0, y1, z0, z1 = self.bounds()
        counts = {"leaves": 0, "wood": 0, "decor": 0}
        for (_b, _s, p) in self.cells.values():
            counts["leaves" if p == LEAF else ("decor" if p == DECOR else "wood")] += 1
        counts.update({"height": y1 + 1, "width": max(x1 - x0, z1 - z0) + 1})
        return counts


def _lichen_bit(side: str) -> int:
    # glow_lichen multi_face_direction_bits: 1 down, 2 up, 4 south, 8 west, 16 north, 32 east
    # (the face of the neighbouring block it clings to, seen from the lichen)
    return {"north": 4, "east": 8, "south": 16, "west": 32}[side]


def _bark_for(log_block: str) -> str:
    if log_block.endswith("_log"):
        return log_block[: -len("_log")] + "_wood"
    return log_block


def from_legacy(sb: StructureBuilder, sid: str, ground: int = 2, center=None) -> Tree:
    """Wrap one of the original 16 hand-built trees so it gets anchored roots like the rest."""
    t = Tree(sid, 7, ground)
    cx = center[0] if center else sb.sx // 2
    cz = center[1] if center else sb.sz // 2
    for x in range(sb.sx):
        for y in range(sb.sy):
            for z in range(sb.sz):
                idx = sb.grid[sb._idx(x, y, z)]
                if idx == -1:
                    continue
                name, st = sb.palette[idx]
                if name.endswith("_log") or name.endswith("_wood") or name == "minecraft:mushroom_stem":
                    p = TRUNK if y <= 6 else BRANCH
                elif name.endswith("leaves") or name.endswith("leaves_flowered") or "mushroom_block" in name \
                        or name == "minecraft:shroomlight":
                    p = LEAF
                else:
                    p = DECOR
                t.cells[(x - cx, y, z - cz)] = (name, dict(st), p)
    return t
