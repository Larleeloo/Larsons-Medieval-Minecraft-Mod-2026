#!/usr/bin/env python3
"""Voxel kit for the race strongholds built by tools/gen_race_strongholds.py.

Shapes are numpy boolean masks over a piece's grid, so round towers, domes,
curved spires, roots, mounds and caverns are cheap to describe. Materials can
be weathered mixes driven by smooth noise. The writer emits Bedrock
little-endian NBT ``.mcstructure`` files with loot chests, jigsaw connectors
and template entities.

Conventions (shared with tools/medieval_jigsaw):
  * local y = 0 is the ground layer; horizontal jigsaw connectors sit in it
    and turn into the ground block they stand in.
  * cells inside a piece's clearing are explicit air, so terrain and trees
    there are cleared; cells outside it stay structure void, so the clearing
    follows the building instead of cutting a square out of the forest.
  * settle() then puts a hillside under and around the piece, so it stands on
    natural slopes on any terrain (the game's own terrain adaptation would
    leave a square plate wherever the land falls away).
"""
from __future__ import annotations

import json
import math
import os
import random
import struct
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
NS = "larsons_medieval"
MC = "minecraft:"
BLOCK_VERSION = 18168865  # same block-compatibility version as tools/gen_structures.py

# ---------------------------------------------------------------------------
# Little-endian NBT writer
# ---------------------------------------------------------------------------
TAG_END, TAG_BYTE, TAG_SHORT, TAG_INT, TAG_LONG, TAG_FLOAT = 0, 1, 2, 3, 4, 5
TAG_STRING, TAG_LIST, TAG_COMPOUND = 8, 9, 10


class NBTByte(int):
    pass


class NBTShort(int):
    pass


class NBTInt(int):
    pass


class NBTFloat(float):
    pass


class NBTList(list):
    def __init__(self, elem_type: int, items=()):
        super().__init__(items)
        self.elem_type = elem_type


def _s(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<H", len(b)) + b


def _ttype(v) -> int:
    if isinstance(v, (NBTByte, bool)):
        return TAG_BYTE
    if isinstance(v, NBTShort):
        return TAG_SHORT
    if isinstance(v, (NBTInt, int)):
        return TAG_INT
    if isinstance(v, float):
        return TAG_FLOAT
    if isinstance(v, str):
        return TAG_STRING
    if isinstance(v, NBTList):
        return TAG_LIST
    if isinstance(v, dict):
        return TAG_COMPOUND
    raise TypeError(f"unsupported NBT value {v!r}")


def _payload(v, t: int, out: bytearray) -> None:
    if t == TAG_BYTE:
        out += struct.pack("<b", int(v))
    elif t == TAG_SHORT:
        out += struct.pack("<h", int(v))
    elif t == TAG_INT:
        out += struct.pack("<i", int(v))
    elif t == TAG_FLOAT:
        out += struct.pack("<f", float(v))
    elif t == TAG_STRING:
        out += _s(v)
    elif t == TAG_LIST:
        out += struct.pack("<Bi", v.elem_type, len(v))
        if v.elem_type == TAG_INT:
            out += np.asarray(v, dtype="<i4").tobytes()
        else:
            for item in v:
                _payload(item, v.elem_type, out)
    elif t == TAG_COMPOUND:
        for k, val in v.items():
            vt = _ttype(val)
            out.append(vt)
            out += _s(k)
            _payload(val, vt, out)
        out.append(TAG_END)


def encode_root(compound: dict) -> bytes:
    out = bytearray([TAG_COMPOUND])
    out += _s("")
    _payload(compound, TAG_COMPOUND, out)
    return bytes(out)


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------
# Full default state sets for every block family the strongholds use. A block
# is a hashable (name, ((state, value), ...)) tuple; blk() fills defaults so
# palettes always carry complete 1.26.70 state sets (checked against Mojang's
# block registry when BEDROCK_SAMPLES is set).
_STAIR = {"minecraft:corner": "none", "upside_down_bit": False, "weirdo_direction": 0}
_WALL = {"wall_connection_type_east": "none", "wall_connection_type_north": "none",
         "wall_connection_type_south": "none", "wall_connection_type_west": "none", "wall_post_bit": True}
_CONN = {"minecraft:connection_east": False, "minecraft:connection_north": False,
         "minecraft:connection_south": False, "minecraft:connection_west": False}
_PILLAR_EXACT = {"bamboo_block", "basalt", "bone_block", "calcite_pillar", "chiseled_quartz_block", "copper_chain",
                 "deepslate", "hay_block", "infested_deepslate", "iron_chain", "muddy_mangrove_roots",
                 "ochre_froglight", "pearlescent_froglight", "verdant_froglight", "polished_basalt", "purpur_block",
                 "purpur_pillar", "quartz_block", "quartz_pillar", "smooth_quartz", "stripped_bamboo_block"}
_DEPRECATED = {"hay_block", "bone_block"}


def _defaults(short: str) -> dict:
    if short.endswith("glazed_terracotta"):
        return {"facing_direction": 2}
    if short == "mushroom_stem":
        return {"huge_mushroom_bits": 15}
    if short in ("red_mushroom_block", "brown_mushroom_block"):
        return {"huge_mushroom_bits": 14}
    if short.endswith("_stairs"):
        return dict(_STAIR)
    if short.endswith("_slab") and "double" not in short:
        return {"minecraft:vertical_half": "bottom"}
    if short.endswith("_wall") and "sign" not in short and "banner" not in short and "fan" not in short:
        return dict(_WALL)
    if (short.endswith("_fence") and "gate" not in short) or short.endswith("glass_pane") \
            or short in ("iron_bars", "glass_pane"):
        return dict(_CONN)
    if short.endswith("fence_gate"):
        return {"in_wall_bit": False, "minecraft:cardinal_direction": "south", "open_bit": False}
    if short in _PILLAR_EXACT or short.endswith("_log") or short.endswith("_stem") \
            or short.endswith("_hyphae") or (short.endswith("_wood") and short != "petrified_oak_wood"):
        d = {"pillar_axis": "y"}
        if short in _DEPRECATED:
            d["deprecated"] = 0
        return d
    if short in ("lantern", "soul_lantern", "copper_lantern"):
        return {"hanging": False}
    if short in ("chest", "trapped_chest", "furnace", "lit_furnace", "blast_furnace", "smoker",
                 "anvil", "chipped_anvil", "damaged_anvil", "loom", "stonecutter_block", "lectern",
                 "carved_pumpkin", "lit_pumpkin"):
        d = {"minecraft:cardinal_direction": "south"}
        if short == "lectern":
            d["powered_bit"] = False
        return d
    if short == "barrel":
        return {"facing_direction": 1, "open_bit": False}
    if short in ("campfire", "soul_campfire"):
        return {"extinguished": False, "minecraft:cardinal_direction": "south"}
    if short in ("torch", "soul_torch", "redstone_torch", "copper_torch"):
        return {"torch_facing_direction": "top"}
    if short.endswith("_leaves") or short.endswith("_leaves_flowered") or short == "leaves":
        return {"persistent_bit": True, "update_bit": False}
    if short.endswith("candle") or short == "candle":
        return {"candles": 0, "lit": True}
    if short.endswith("_skull") or short.endswith("_head"):
        return {"facing_direction": 1}
    if short in ("end_rod", "lightning_rod"):
        d = {"facing_direction": 1}
        if short == "lightning_rod":
            d["powered_bit"] = False
        return d
    if short.endswith("amethyst_bud") or short == "amethyst_cluster":
        return {"minecraft:block_face": "up"}
    if short == "pointed_dripstone":
        return {"dripstone_thickness": "tip", "hanging": True}
    if short.endswith("_trapdoor") or short == "trapdoor":
        return {"direction": 0, "open_bit": False, "upside_down_bit": False}
    if short == "standing_banner":
        return {"ground_sign_direction": 0}
    if short == "wall_banner":
        return {"facing_direction": 2}
    if short == "vine":
        return {"vine_direction_bits": 0}
    if short in ("glow_lichen", "sculk_vein", "resin_clump"):
        return {"multi_face_direction_bits": 1}
    if short == "snow_layer":
        return {"covered_bit": False, "height": 0}
    if short in ("water", "lava", "flowing_water", "flowing_lava"):
        return {"liquid_depth": 0}
    if short in ("tall_grass", "large_fern", "sunflower", "lilac", "rose_bush", "peony", "tall_dry_grass"):
        return {"upper_block_bit": False}
    if short == "sweet_berry_bush":
        return {"growth": 3}
    if short == "nether_wart":
        return {"age": 3}
    if short == "bell":
        return {"attachment": "hanging", "direction": 0, "toggle_bit": False}
    if short == "cauldron":
        return {"cauldron_liquid": "water", "fill_level": 0}
    if short == "brewing_stand":
        return {"brewing_stand_slot_a_bit": False, "brewing_stand_slot_b_bit": False,
                "brewing_stand_slot_c_bit": False}
    if short == "jigsaw":
        return {"facing_direction": 2, "rotation": 0}
    if short in ("weeping_vines", "cave_vines"):
        return {"weeping_vines_age": 0} if short == "weeping_vines" else {"growing_plant_age": 0}
    if short == "twisting_vines":
        return {"twisting_vines_age": 0}
    if short == "respawn_anchor":
        return {"respawn_anchor_charge": 4}
    if short == "sea_pickle":
        return {"cluster_count": 3, "dead_bit": False}
    if short == "decorated_pot":
        return {"direction": 0}
    if short in ("grindstone",):
        return {"attachment": "standing", "direction": 0}
    if short in ("chiseled_bookshelf",):
        return {"books_stored": 63, "direction": 0}
    if short in ("big_dripleaf",):
        return {"big_dripleaf_head": True, "big_dripleaf_tilt": "none", "minecraft:cardinal_direction": "south"}
    if short == "flower_pot":
        return {"update_bit": False}
    if short in ("loom",):
        return {"direction": 0}
    if short in ("beehive", "bee_nest"):
        return {"direction": 0, "honey_level": 0}
    if short == "composter":
        return {"composter_fill_level": 0}
    if short == "turtle_egg":
        return {"cracked_state": "no_cracks", "turtle_egg_count": "one_egg"}
    if short == "sniffer_egg":
        return {"cracked_state": "no_cracks"}
    if short == "pale_hanging_moss":
        return {"tip": True}
    if short in ("pink_petals", "wildflowers", "leaf_litter"):
        return {"growth": 3, "minecraft:cardinal_direction": "south"}
    if short == "cactus":
        return {"age": 0}
    if short in ("hanging_roots", "spore_blossom", "shroomlight", "target"):
        return {}
    if short == "mob_spawner":
        return {}
    return {}


# Java-style names that Bedrock spells differently
ALIASES = {"cobblestone_stairs": "stone_stairs", "nether_bricks": "nether_brick", "red_nether_bricks": "red_nether_brick",
           "rooted_dirt": "dirt_with_roots", "dead_bush": "deadbush", "lily_pad": "waterlily", "cobweb": "web",
           "chain": "iron_chain", "terracotta": "hardened_clay", "end_brick_wall": "end_stone_brick_wall",
           "end_brick_slab": "end_stone_brick_slab", "stone_slab": "normal_stone_slab",
           "magma_block": "magma", "dirt_path": "grass_path", "oak_fence_gate": "fence_gate",
           "oak_trapdoor": "trapdoor", "oak_door": "wooden_door", "oak_pressure_plate": "wooden_pressure_plate",
           "oak_button": "wooden_button", "oak_sign": "standing_sign"}


def blk(name: str, **states):
    """Block key with complete default states. ``states`` override defaults."""
    short0 = name.split(":", 1)[1] if ":" in name else name
    name = ALIASES.get(short0, short0)
    full = MC + name if ":" not in name else name
    short = full.split(":", 1)[1]
    st = _defaults(short)
    for k, v in states.items():
        key = "minecraft:" + k[3:] if k.startswith("mc_") else k
        st[key] = v
    return full, tuple(sorted(st.items()))


AIR = blk("air")
VOID = None


def bname(b) -> str:
    return b[0]


def bstates(b) -> dict:
    return dict(b[1])


def with_states(b, **kw):
    st = dict(b[1])
    for k, v in kw.items():
        st["minecraft:" + k[3:] if k.startswith("mc_") else k] = v
    return b[0], tuple(sorted(st.items()))


def stair(name: str, ascend: str, upside_down: bool = False):
    """Stairs that you walk up while moving toward ``ascend`` (e/w/s/n)."""
    wd = {"e": 0, "w": 1, "s": 2, "n": 3}[ascend[0]]
    return blk(name, weirdo_direction=wd, upside_down_bit=upside_down)


def slab(name: str, top: bool = False):
    return blk(name, mc_vertical_half="top" if top else "bottom")


def log(name: str, axis: str = "y"):
    return blk(name, pillar_axis=axis)


FACE = {"down": 0, "up": 1, "n": 2, "s": 3, "w": 4, "e": 5}
DIRV = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}
OPP = {"n": "s", "s": "n", "e": "w", "w": "e"}
CARD = {"n": "north", "s": "south", "e": "east", "w": "west"}

# block-registry (optional, for strict checks)
_REGISTRY = None


def registry():
    global _REGISTRY
    if _REGISTRY is None:
        samples = os.environ.get("BEDROCK_SAMPLES")
        _REGISTRY = {}
        if samples:
            p = Path(samples) / "metadata" / "vanilladata_modules" / "mojang-blocks.json"
            if p.exists():
                d = json.loads(p.read_text())
                _REGISTRY = {b["name"]: [pp["name"] for pp in b.get("properties", [])] for b in d["data_items"]}
    return _REGISTRY


# ---------------------------------------------------------------------------
# Noise and material mixes
# ---------------------------------------------------------------------------
def _hash3(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 1442695041 + seed * 3266489917) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float32) / 65535.0


def value_noise(X, Y, Z, scale: float, seed: int):
    """Smooth 3D value noise in [0, 1] sampled at integer voxel coordinates."""
    fx, fy, fz = X / scale, Y / scale, Z / scale
    ix, iy, iz = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64), np.floor(fz).astype(np.int64)
    tx, ty, tz = fx - ix, fy - iy, fz - iz
    tx, ty, tz = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty), tz * tz * (3 - 2 * tz)
    out = 0.0
    for dx in (0, 1):
        wx = tx if dx else 1 - tx
        for dy in (0, 1):
            wy = ty if dy else 1 - ty
            for dz in (0, 1):
                wz = tz if dz else 1 - tz
                out = out + wx * wy * wz * _hash3(ix + dx, iy + dy, iz + dz, seed)
    return out


class Mix:
    """Weighted block mix. ``scale`` > 0 gives patchy weathering (smooth noise),
    0 gives per-block speckle."""

    def __init__(self, *pairs, scale: float = 2.5, seed: int = 0):
        self.blocks = [b if isinstance(b, tuple) else blk(b) for b, _ in pairs]
        w = np.array([float(x) for _, x in pairs])
        self.cum = np.cumsum(w / w.sum())
        self.scale = scale
        self.seed = seed


# ---------------------------------------------------------------------------
# Piece
# ---------------------------------------------------------------------------
PARTIAL_WORDS = ("stairs", "slab", "fence", "wall", "pane", "bars", "torch", "lantern", "carpet", "button",
                 "pressure_plate", "door", "trapdoor", "sign", "banner", "skull", "head", "candle", "chain",
                 "rod", "flower", "sapling", "grass", "fern", "bush", "vine", "roots", "lichen", "rail",
                 "campfire", "cluster", "bud", "dripstone", "pot", "bell", "air", "water", "lava", "web",
                 "snow_layer", "cauldron", "brewing", "anvil", "lectern", "enchanting", "jigsaw", "hopper",
                 "leaves", "glass", "ice", "kelp", "pickle", "mushroom", "fungus", "wart", "bamboo", "dandelion",
                 "poppy", "orchid", "allium", "bluet", "tulip", "daisy", "cornflower", "lily", "rose", "peony",
                 "lilac", "sunflower", "petals", "egg", "pumpkin_stem", "cobweb", "bed", "spore", "dripleaf",
                 "azalea", "moss_carpet", "decorated_pot", "grindstone", "stonecutter", "scaffolding", "ladder")
SOLID_EXCEPTIONS = {"minecraft:grass_block", "minecraft:mushroom_stem", "minecraft:brown_mushroom_block",
                    "minecraft:red_mushroom_block", "minecraft:packed_ice", "minecraft:blue_ice",
                    "minecraft:glass", "minecraft:tinted_glass", "minecraft:moss_block", "minecraft:nether_wart_block",
                    "minecraft:warped_wart_block", "minecraft:dirt_with_roots", "minecraft:mud_bricks"}


def is_full(name: str | None) -> bool:
    """True for blocks that walls, fences and panes connect to."""
    if not name:
        return False
    if name in SOLID_EXCEPTIONS:
        return True
    short = name.split(":", 1)[1]
    if short.endswith("_glass") or short.endswith("_ice") or short == "ice":
        return True
    return not any(w in short for w in PARTIAL_WORDS)


# Cells on the cut slope round a stronghold hold this stand-in block. The
# race_cover_* processor lists swap it while the world generates: open air stays
# air, water stays water, and exposed terrain gets fresh topsoil.
COVER_MARK = blk("lime_stained_glass")


def edge_distance(mask):
    """Signed distance in blocks from the edge of a 2D mask: positive outside
    it, negative inside."""
    def touches(m, other):
        t = np.zeros_like(m)
        t[1:, :] |= other[:-1, :]
        t[:-1, :] |= other[1:, :]
        t[:, 1:] |= other[:, :-1]
        t[:, :-1] |= other[:, 1:]
        return m & t

    out = np.zeros(mask.shape, dtype=np.float32)
    for cells, edge, sign in ((~mask, touches(mask, ~mask), 1.0), (mask, touches(~mask, mask), -1.0)):
        c, e = np.argwhere(cells).astype(np.float32), np.argwhere(edge).astype(np.float32)
        if not len(c) or not len(e):
            continue
        best = np.full(len(c), np.inf, dtype=np.float32)
        for part in np.array_split(e, max(1, len(e) // 64)):
            d2 = ((c[:, None, :] - part[None, :, :]) ** 2).sum(axis=2)
            best = np.minimum(best, d2.min(axis=1))
        out[cells] = sign * np.sqrt(best)
    return out


class Piece:
    def __init__(self, path: str, sx: int, sy: int, sz: int, seed: int | None = None):
        self.path = path  # e.g. "races/goblin_core"
        self.sx, self.sy, self.sz = sx, sy, sz
        self.g = np.full((sx, sy, sz), -1, dtype=np.int32)
        self.pal: list = []
        self.pmap: dict = {}
        self.be: dict = {}
        self.entities: list = []
        self.jigsaws: list = []
        self.ground = 0  # y index of the ground layer (settle() moves it up)
        self.X, self.Y, self.Z = np.indices((sx, sy, sz), dtype=np.int32)
        self.seed = seed if seed is not None else zlib.crc32(path.encode()) & 0x7FFFFFFF
        self.rng = random.Random(self.seed)
        self._noise_cache: dict = {}
        self.AIR = self.pid(AIR)

    # -- palette -----------------------------------------------------------
    def pid(self, b) -> int:
        if isinstance(b, str):
            b = blk(b)
        i = self.pmap.get(b)
        if i is None:
            i = len(self.pal)
            self.pmap[b] = i
            self.pal.append(b)
        return i

    @property
    def location(self) -> str:
        return f"{NS}/{self.path}"

    # -- noise ----------------------------------------------------------------
    def noise(self, scale: float, salt: int = 0):
        key = (scale, salt)
        if key not in self._noise_cache:
            self._noise_cache[key] = value_noise(self.X, self.Y, self.Z, scale, self.seed + salt * 7919)
        return self._noise_cache[key]

    def noise2(self, scale: float, salt: int = 0):
        """2D noise (x, z) as an (sx, sz) array."""
        key = ("2d", scale, salt)
        if key not in self._noise_cache:
            X2, Z2 = np.indices((self.sx, self.sz), dtype=np.int32)
            self._noise_cache[key] = value_noise(X2, np.zeros_like(X2), Z2, scale, self.seed + salt * 104729)
        return self._noise_cache[key]

    # -- masks ------------------------------------------------------------------
    def box(self, x0, y0, z0, x1, y1, z1):
        X, Y, Z = self.X, self.Y, self.Z
        return ((X >= min(x0, x1)) & (X <= max(x0, x1)) & (Y >= min(y0, y1)) & (Y <= max(y0, y1))
                & (Z >= min(z0, z1)) & (Z <= max(z0, z1)))

    def d2(self, cx, cz):
        return (self.X - cx) ** 2 + (self.Z - cz) ** 2

    def ang(self, cx, cz):
        return np.arctan2(self.Z - cz, self.X - cx)

    def cyl(self, cx, cz, r, y0, y1):
        return (self.d2(cx, cz) <= r * r + 0.25) & (self.Y >= y0) & (self.Y <= y1)

    def cone(self, cx, cz, r0, y0, r1, y1):
        """Frustum from radius r0 at y0 to r1 at y1 (r1 = 0 makes a spire)."""
        t = np.clip((self.Y - y0) / max(1e-6, (y1 - y0)), 0, 1)
        r = r0 + (r1 - r0) * t
        return (self.d2(cx, cz) <= r * r + 0.3) & (self.Y >= y0) & (self.Y <= y1)

    def ring(self, cx, cz, r_out, r_in, y0, y1):
        dd = self.d2(cx, cz)
        return (dd <= r_out * r_out + 0.25) & (dd > r_in * r_in + 0.25) & (self.Y >= y0) & (self.Y <= y1)

    def ellipsoid(self, cx, cy, cz, rx, ry, rz):
        return (((self.X - cx) / rx) ** 2 + ((self.Y - cy) / ry) ** 2 + ((self.Z - cz) / rz) ** 2) <= 1.0

    def sphere(self, cx, cy, cz, r):
        return self.ellipsoid(cx, cy, cz, r, r, r)

    def capsule(self, p0, p1, r0, r1=None):
        """Tapered capsule between points p0 and p1 (float x, y, z)."""
        r1 = r0 if r1 is None else r1
        rmax = max(r0, r1) + 1
        lo = [max(0, int(math.floor(min(p0[i], p1[i]) - rmax))) for i in range(3)]
        hi = [min(s, int(math.ceil(max(p0[i], p1[i]) + rmax)) + 1) for i, s in enumerate((self.sx, self.sy, self.sz))]
        m = np.zeros(self.g.shape, dtype=bool)
        if any(h <= l for l, h in zip(lo, hi)):
            return m
        X = self.X[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32)
        Y = self.Y[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32)
        Z = self.Z[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32)
        ax, ay, az = p0
        bx, by, bz = p1
        vx, vy, vz = bx - ax, by - ay, bz - az
        ll = vx * vx + vy * vy + vz * vz
        if ll < 1e-9:
            t = np.zeros_like(X)
        else:
            t = np.clip(((X - ax) * vx + (Y - ay) * vy + (Z - az) * vz) / ll, 0, 1)
        dx, dy, dz = X - (ax + t * vx), Y - (ay + t * vy), Z - (az + t * vz)
        r = r0 + (r1 - r0) * t
        m[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]] = (dx * dx + dy * dy + dz * dz) <= r * r + 0.2
        return m

    def curve(self, pts, r0, r1=None, steps_per=4):
        """Smooth tapered tube through control points (Catmull-Rom)."""
        r1 = r0 if r1 is None else r1
        P = [np.array(p, dtype=float) for p in pts]
        if len(P) == 2:
            return self.capsule(tuple(P[0]), tuple(P[1]), r0, r1)
        P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
        samples = []
        for i in range(1, len(P) - 2):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for s in range(steps_per):
                t = s / steps_per
                t2, t3 = t * t, t * t * t
                samples.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                                      + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
        samples.append(P[-2])
        m = np.zeros(self.g.shape, dtype=bool)
        n = len(samples) - 1
        for i in range(n):
            ra = r0 + (r1 - r0) * (i / n)
            rb = r0 + (r1 - r0) * ((i + 1) / n)
            m |= self.capsule(tuple(samples[i]), tuple(samples[i + 1]), ra, rb)
        return m

    def heightfield(self, h2d):
        """Mask of cells with y <= h2d[x, z] (h2d is an (sx, sz) float array)."""
        return self.Y <= h2d[:, None, :]

    # -- painting ---------------------------------------------------------------
    def _ids_for(self, mat, mask):
        if isinstance(mat, Mix):
            if mat.scale > 0:
                n = self.noise(mat.scale, 31 + mat.seed)[mask] * 0.8 + self._speckle(mask, mat.seed) * 0.2
            else:
                n = self._speckle(mask, mat.seed)
            idx = np.searchsorted(mat.cum, np.clip(n, 0, 0.99999))
            ids = np.array([self.pid(b) for b in mat.blocks], dtype=np.int32)
            return ids[np.clip(idx, 0, len(ids) - 1)]
        return self.pid(mat)

    def _speckle(self, mask, salt):
        return _hash3(self.X[mask], self.Y[mask], self.Z[mask], self.seed + 977 * (salt + 1))

    def put(self, mask, mat, only=None):
        """Paint ``mat`` into ``mask``. only='empty' paints void/air cells only,
        'solid' paints only cells that already hold a non-air block."""
        mask = mask.copy()
        if only == "empty":
            mask &= (self.g == -1) | (self.g == self.AIR)
        elif only == "void":
            mask &= self.g == -1
        elif only == "solid":
            mask &= (self.g != -1) & (self.g != self.AIR)
        if not mask.any():
            return
        if mat is VOID:
            self.g[mask] = -1
        else:
            self.g[mask] = self._ids_for(mat, mask)
        for key in [k for k in self.be if mask[k]]:
            if mat is VOID or self.pal[self.g[key]][0] not in ("minecraft:chest", "minecraft:barrel",
                                                               "minecraft:jigsaw", "minecraft:mob_spawner"):
                del self.be[key]

    def carve(self, mask):
        self.put(mask, AIR)

    def set(self, x, y, z, b):
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            if isinstance(b, Mix):
                h = _hash3(np.array([x]), np.array([y]), np.array([z]), self.seed + 977 * (b.seed + 1))[0]
                b = b.blocks[min(len(b.blocks) - 1, int(np.searchsorted(b.cum, min(h, 0.99999))))]
            self.g[x, y, z] = -1 if b is VOID else self.pid(b)
            self.be.pop((x, y, z), None)

    def fill(self, x0, y0, z0, x1, y1, z1, b):
        self.put(self.box(x0, y0, z0, x1, y1, z1), b)

    def get(self, x, y, z):
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            i = self.g[x, y, z]
            return None if i < 0 else self.pal[i]
        return None

    def name_at(self, x, y, z):
        b = self.get(x, y, z)
        return b[0] if b else None

    def empty(self, x, y, z):
        n = self.name_at(x, y, z)
        return n is None or n == "minecraft:air"

    def solid_mask(self):
        """Cells holding a real (non-air) block."""
        return (self.g >= 0) & (self.g != self.AIR)

    def top_of(self, mask):
        """Cells of mask whose cell above is not in mask."""
        above = np.zeros_like(mask)
        above[:, :-1, :] = mask[:, 1:, :]
        return mask & ~above

    def bottom_of(self, mask):
        below = np.zeros_like(mask)
        below[:, 1:, :] = mask[:, :-1, :]
        return mask & ~below

    def shift(self, mask, dx=0, dy=0, dz=0):
        out = np.zeros_like(mask)
        sx, sy, sz = mask.shape
        xs = slice(max(0, dx), sx + min(0, dx)); xd = slice(max(0, -dx), sx + min(0, -dx))
        ys = slice(max(0, dy), sy + min(0, dy)); yd = slice(max(0, -dy), sy + min(0, -dy))
        zs = slice(max(0, dz), sz + min(0, dz)); zd = slice(max(0, -dz), sz + min(0, -dz))
        out[xs, ys, zs] = mask[xd, yd, zd]
        return out

    def dilate2d(self, mask, r=1):
        out = mask.copy()
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + 0.5 and (dx or dz):
                    out |= self.shift(mask, dx, 0, dz)
        return out

    def shell(self, mask, thick=1):
        """Outer shell of a solid: cells of mask with a horizontal or vertical
        neighbour outside it (within ``thick`` steps)."""
        inner = mask.copy()
        for _ in range(thick):
            nxt = inner.copy()
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                nxt &= self.shift(inner, *d)
            inner = nxt
        return mask & ~inner

    def hshell(self, mask, thick=1):
        """Shell using horizontal neighbours only (walls of a vertical solid)."""
        inner = mask.copy()
        for _ in range(thick):
            nxt = inner.copy()
            for d in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                nxt &= self.shift(inner, *d)
            inner = nxt
        return mask & ~inner

    # -- architecture ---------------------------------------------------------
    def crenellate(self, top_mask, mat, cx=None, cz=None, period=2):
        """Merlons on the cells above ``top_mask``: alternating blocks, spaced
        by arc length on round walls (pass the centre) or by x + z otherwise."""
        if cx is not None:
            r = np.sqrt(np.maximum(self.d2(cx, cz), 1))
            a = (self.ang(cx, cz) + math.pi) * r
            sel = (np.floor(a / period).astype(int) % 2) == 0
        else:
            sel = ((self.X + self.Z) // period) % 2 == 0
        self.put(self.shift(top_mask & sel, 0, 1, 0), mat)

    def roof_stairs(self, roof_mask, stair_name: str, slab_name: str | None = None):
        """Turn the stepped outer surface of a roof solid into stairs that rise
        toward the roof's inside, and lone peaks into slabs."""
        top = self.top_of(roof_mask)
        cells = np.argwhere(top)
        for x, y, z in cells:
            if not self.empty(x, y + 1, z):
                continue
            outs = []
            for d, (dx, dz) in DIRV.items():
                nx, nz = x + dx, z + dz
                if not (0 <= nx < self.sx and 0 <= nz < self.sz) or (not roof_mask[nx, y, nz] and self.empty(nx, y, nz)):
                    outs.append(d)
            if not outs:
                continue
            if len(outs) == 1:
                self.set(x, y, z, stair(stair_name, OPP[outs[0]]))
            elif len(outs) == 2 and OPP[outs[0]] != outs[1]:
                self.set(x, y, z, stair(stair_name, OPP[outs[0]]))
            elif slab_name:
                self.set(x, y, z, slab(slab_name))

    def eaves(self, roof_mask, stair_name: str):
        """Upside-down stairs under roof edges that overhang air."""
        bot = self.bottom_of(roof_mask)
        for x, y, z in np.argwhere(bot):
            if y == 0 or not self.empty(x, y - 1, z):
                continue
            for d, (dx, dz) in DIRV.items():
                nx, nz = x - dx, z - dz
                if 0 <= nx < self.sx and 0 <= nz < self.sz and roof_mask[nx, y, nz]:
                    continue
                self.set(x, y, z, stair(stair_name, OPP[d], upside_down=True))
                break

    def spiral_stair(self, cx, cz, k, y0, y1, stair_name, landing, support=None, core=None):
        """Walkable square spiral stair around a newel at (cx, cz): stairs run
        along the ring of cells at Chebyshev distance k, with landings at the
        corners. Starts on floor level y0 (first stair at y0) and climbs until
        its top reaches y1. Clears headroom, which also opens stairwells
        through any floors it passes."""
        if core is not None and k > 1:
            self.put(self.box(cx - k + 1, y0, cz - k + 1, cx + k - 1, y1, cz + k - 1), core)
        corners = [(cx - k, cz - k), (cx + k, cz - k), (cx + k, cz + k), (cx - k, cz + k)]
        dirs = ["e", "s", "w", "n"]
        path = []
        for side in range(4):
            (ax, az), d = corners[side], dirs[side]
            dx, dz = DIRV[d]
            for i in range(1, 2 * k):
                path.append((ax + dx * i, az + dz * i, d, False))
            nx, nz = corners[(side + 1) % 4]
            path.append((nx, nz, dirs[(side + 1) % 4], True))
        y = y0
        last = y0 - 1
        i = 0
        while y < y1 and i < 4000:
            x, z, d, corner = path[i % len(path)]
            if corner:
                self.set(x, last, z, landing)
                for h in range(1, 4):
                    self.set(x, last + h, z, AIR)
                if support is not None and last - 1 >= 0 and self.empty(x, last - 1, z):
                    self.set(x, last - 1, z, support)
            else:
                self.set(x, y, z, stair(stair_name, d))
                for h in range(1, 4):
                    self.set(x, y + h, z, AIR)
                if support is not None and y - 1 >= 0 and self.empty(x, y - 1, z):
                    self.set(x, y - 1, z, support)
                last = y
                y += 1
            i += 1
        return last + 1

    # -- details ------------------------------------------------------------
    def chest(self, x, y, z, facing: str, loot: str, kind="chest"):
        self.set(x, y, z, blk(kind, mc_cardinal_direction=CARD[facing]) if kind == "chest"
                 else blk("barrel", facing_direction=FACE[facing], open_bit=False))
        self.be[(x, y, z)] = {"block_entity_data": {
            "id": "Chest" if kind == "chest" else "Barrel", "x": NBTInt(x), "y": NBTInt(y), "z": NBTInt(z),
            "LootTable": loot, "LootTableSeed": NBTInt(0)}}

    def lantern(self, x, y, z, soul=False, hang=None):
        """Lantern: hangs if there is a block above, else stands."""
        if hang is None:
            hang = not self.empty(x, y + 1, z)
        self.set(x, y, z, blk("soul_lantern" if soul else "lantern", hanging=bool(hang)))

    def chandelier(self, x, y_ceiling, z, drop=2, soul=False):
        for k in range(1, drop):
            self.set(x, y_ceiling - k, z, blk("iron_chain"))
        self.set(x, y_ceiling - drop, z, blk("soul_lantern" if soul else "lantern", hanging=True))

    def torch_on(self, x, y, z, wall_dir: str, soul=False):
        """Torch at (x, y, z) mounted on the block in direction wall_dir."""
        face = {"n": "south", "s": "north", "e": "west", "w": "east"}[wall_dir]
        self.set(x, y, z, blk("soul_torch" if soul else "torch", torch_facing_direction=face))

    def banner(self, x, y, z, color: int, rot: int = 0):
        """Standing banner. color: Bedrock banner Base (0 black ... 15 white)."""
        self.set(x, y, z, blk("standing_banner", ground_sign_direction=rot % 16))
        self.be[(x, y, z)] = {"block_entity_data": {"id": "Banner", "x": NBTInt(x), "y": NBTInt(y), "z": NBTInt(z),
                                                    "Base": NBTInt(color), "Type": NBTInt(0)}}

    def wall_banner(self, x, y, z, color: int, facing: str):
        self.set(x, y, z, blk("wall_banner", facing_direction=FACE[facing]))
        self.be[(x, y, z)] = {"block_entity_data": {"id": "Banner", "x": NBTInt(x), "y": NBTInt(y), "z": NBTInt(z),
                                                    "Base": NBTInt(color), "Type": NBTInt(0)}}

    def marker(self, x, y, z, tag: str):
        """Invisible race marker the races.js script turns into a garrison."""
        self.entities.append({
            "identifier": f"{NS}:race_marker",
            "Pos": NBTList(TAG_FLOAT, [float(x) + 0.5, float(y), float(z) + 0.5]),
            "Rotation": NBTList(TAG_FLOAT, [0.0, 0.0]),
            "Persistent": NBTByte(1),
            "CustomName": tag,
            "CustomNameVisible": NBTByte(0),
        })

    def jigsaw(self, x, y, z, facing: str, name: str, target: str = "minecraft:empty",
               pool: str = "minecraft:empty", final=None, priority=0, selection=0):
        fin = final if final is not None else self.get(x, y, z)
        fin_s = "minecraft:air" if fin is None else _state_str(fin)
        self.set(x, y, z, blk("jigsaw", facing_direction=FACE[facing], rotation=0))
        self.be[(x, y, z)] = {"block_entity_data": {
            "id": "JigsawBlock", "x": NBTInt(x), "y": NBTInt(y), "z": NBTInt(z),
            "final_state": fin_s, "joint": "rollable", "name": name, "target": target, "target_pool": pool,
            "placement_priority": NBTInt(priority), "selection_priority": NBTInt(selection)}}
        self.jigsaws.append({"pos": (x, y, z), "facing": facing, "name": name, "target": target, "pool": pool,
                             "final": fin if fin is not None else AIR})

    # -- terrain ------------------------------------------------------------
    def settle(self, pad: int, depth: int, cover, soil, rock, path=None, steep=1.0, lens=None):
        """Stand the piece on a hillside of its own.

        The grid grows by ``pad`` blocks on every side and ``depth`` layers
        down. Where the land falls away, the ground layer rolls off into a
        slope of ``cover`` over ``soil`` that ends in cliffs of ``rock``;
        where the land rises, the same slope is cut into it (COVER_MARK cells,
        see above). On level ground both stay hidden. ``steep`` scales the
        slope. ``lens`` limits how high the cut opens above the slope, for
        caverns; by default it is open to the sky. Side connectors move out
        to the new edge along a trail of ``path``."""
        if (COVER_MARK in self.pmap) and (self.g == self.pmap[COVER_MARK]).any():
            raise ValueError(f"{self.path} uses {COVER_MARK[0]}, which is reserved for cut slopes")
        old, (sx, sy, sz) = self.g, self.g.shape
        self.sx, self.sy, self.sz = sx + 2 * pad, sy + depth, sz + 2 * pad
        self.g = np.full((self.sx, self.sy, self.sz), -1, dtype=np.int32)
        self.g[pad:pad + sx, depth:, pad:pad + sz] = old
        self.X, self.Y, self.Z = np.indices(self.g.shape, dtype=np.int32)
        self._noise_cache = {}
        gy = self.ground = self.ground + depth
        moved = {}
        for (x, y, z), data in self.be.items():
            pos = (x + pad, y + depth, z + pad)
            data["block_entity_data"].update(zip("xyz", map(NBTInt, pos)))
            moved[pos] = data
        self.be = moved
        for e in self.entities:
            x, y, z = e["Pos"]
            e["Pos"] = NBTList(TAG_FLOAT, [x + pad, y + depth, z + pad])
        joints, self.jigsaws = self.jigsaws, []
        for j in joints:
            self._move_connector(j, pad, depth, path or cover)

        dist = edge_distance(self.g[:, gy, :] >= 0)
        out = np.maximum(0.0, dist + 1.8 * (self.noise2(5.0, 71) - 0.5))
        rim = pad - 0.8 - 2.4 * self.noise2(3.5, 72)
        ring = (dist > 0) & (dist <= rim)
        drop = np.floor(steep * (0.45 * out + 0.085 * out * out)).astype(np.int32)
        drop3, dist3, ring3 = drop[:, None, :], dist[:, None, :], ring[:, None, :]

        # the hill below: slopes, then ragged cliffs that taper to a crag
        below = gy - self.Y
        taper = max(4, int(depth * 0.55))
        shrink = (pad + 0.5 * min(sx, sz) / 2) * np.clip((below - taper) / max(1, depth - taper), 0, 1) ** 1.6
        ragged = 2.4 * (self.noise(3.0, 73) - 0.5) * np.clip(below / 6.0, 0, 1)
        hill = (dist3 + ragged <= rim[:, None, :] - shrink) & np.where(ring3, below >= drop3, (dist3 <= 0) & (below >= 1))
        hill &= self.g == -1
        under = np.where(ring3, below - drop3, below - 1)  # blocks below the hill's own surface
        self.put(hill, rock)
        self.put(hill & (under <= 1 + 2.2 * self.noise(4.0, 74)), soil)
        self.put(hill & ring3 & (under == 0), cover)

        # the cut above: the same slope mirrored upward, open to the sky
        above = self.Y - gy - drop3
        roof = np.inf if lens is None else lens * np.sqrt(np.clip(1 - (dist / np.maximum(rim, 1)) ** 2, 0, 1))[:, None, :]
        self.put(ring3 & (above >= 1) & (above <= roof), AIR, only="void")
        self.put(ring3 & (above == 0) & (drop3 >= 1) & (roof >= 1), COVER_MARK, only="void")

    def _move_connector(self, j, pad, depth, path):
        """Re-seat a side connector on the grown grid's edge and carry the
        trail (ground level) or bridge (above it) out to meet it."""
        x, y, z = j["pos"][0] + pad, j["pos"][1] + depth, j["pos"][2] + pad
        self.be.pop((x, y, z), None)
        self.set(x, y, z, j["final"])
        dx, dz = DIRV[j["facing"]]
        cells = {(o, k): self.get(x + abs(dz) * o, y + k, z + abs(dx) * o) for o in range(-2, 3) for k in range(-1, 4)}
        first = 1
        if y == self.ground:
            while first > -12 and self.get(x + dx * (first - 1), y, z + dz * (first - 1)) in (None, j["final"]):
                first -= 1
        for i in range(first, pad + 1):
            for o in range(-2, 3):
                cx, cz = x + dx * i + abs(dz) * o, z + dz * i + abs(dx) * o
                if y == self.ground:
                    if abs(o) < 2 or self.rng.random() < 0.6:
                        self.set(cx, y, cz, path)
                    for k in range(1, 6):
                        if self.get(cx, y + k, cz) is None:
                            self.set(cx, y + k, cz, AIR)
                else:
                    for k in range(-1, 4):
                        b = cells[(o, k)]
                        if b is not None or (k > 0 and abs(o) < 2):
                            self.set(cx, y + k, cz, b if b is not None else AIR)
        self.jigsaw(x + dx * pad, y, z + dz * pad, j["facing"], j["name"], j["target"], j["pool"], final=j["final"])

    # -- finishing ----------------------------------------------------------
    def connect(self):
        """Neighbour-aware states for walls, fences, panes and bars."""
        fam_cache = {}

        def fam(n):
            if n is None:
                return None
            if n in fam_cache:
                return fam_cache[n]
            s = n.split(":", 1)[1]
            f = None
            if s.endswith("_wall") and not any(w in s for w in ("sign", "banner", "fan", "torch")):
                f = "wall"
            elif s.endswith("_fence") and "gate" not in s:
                f = "nether_fence" if s == "nether_brick_fence" else "fence"
            elif s.endswith("_fence_gate"):
                f = "gate"
            elif s.endswith("glass_pane") or s == "iron_bars":
                f = "pane"
            fam_cache[n] = f
            return f

        ids = np.unique(self.g[self.g >= 0])
        targets = [i for i in ids if fam(self.pal[i][0]) in ("wall", "fence", "nether_fence", "pane")]
        if not targets:
            return
        cells = np.argwhere(np.isin(self.g, targets))
        for x, y, z in cells:
            b = self.pal[self.g[x, y, z]]
            f = fam(b[0])
            st = dict(b[1])
            conns = {}
            for d, (dx, dz) in DIRV.items():
                n = self.name_at(x + dx, y, z + dz)
                nf = fam(n)
                if f == "wall":
                    ok = nf in ("wall", "gate") or is_full(n)
                    conns[d] = ok
                elif f in ("fence", "nether_fence"):
                    ok = nf == f or nf == "gate" or (f == "fence" and nf == "fence") or is_full(n)
                    conns[d] = ok
                else:
                    conns[d] = nf == "pane" or is_full(n) or nf == "wall"
            if f == "wall":
                above = self.name_at(x, y + 1, z)
                for d in DIRV:
                    st["wall_connection_type_" + CARD[d]] = ("tall" if (above and is_full(above)) else "short") \
                        if conns[d] else "none"
                straight = (conns["n"] and conns["s"] and not conns["e"] and not conns["w"]) or \
                           (conns["e"] and conns["w"] and not conns["n"] and not conns["s"])
                st["wall_post_bit"] = (not straight) or (above is not None and above != "minecraft:air")
            else:
                for d in DIRV:
                    st["minecraft:connection_" + CARD[d]] = bool(conns[d])
            self.g[x, y, z] = self.pid((b[0], tuple(sorted(st.items()))))

    NEEDS_BELOW = ("_carpet", "short_grass", "tall_grass", "fern", "dandelion", "poppy", "_tulip", "orchid",
                   "allium", "azure_bluet", "oxeye_daisy", "cornflower", "lily_of_the_valley", "sweet_berry_bush",
                   "crimson_roots", "warped_roots", "nether_sprouts", "nether_wart", "candle", "sapling", "_petals",
                   "snow_layer", "dead_bush", "flower_pot", "crimson_fungus", "warped_fungus", "wither_rose",
                   "torchflower", "sunflower", "lilac", "rose_bush", "peony", "pink_petals", "wildflowers")
    NEEDS_ABOVE = ("hanging_roots", "weeping_vines", "spore_blossom", "cave_vines", "pale_hanging_moss")
    GRAVITY = {"minecraft:sand": "minecraft:sandstone", "minecraft:red_sand": "minecraft:red_sandstone",
               "minecraft:gravel": "minecraft:cobblestone", "minecraft:anvil": "minecraft:iron_block"}

    def _kind(self, b):
        n = b[0]
        s = n.split(":", 1)[1]
        if n in ("minecraft:lantern", "minecraft:soul_lantern"):
            return "lantern"
        if n in self.GRAVITY:
            return "gravity"
        if s in ("torch", "soul_torch"):
            return "torch"
        if s in ("red_mushroom", "brown_mushroom") or any(s.endswith(p) or s == p.strip("_") for p in self.NEEDS_BELOW):
            return "below"
        if any(s == p for p in self.NEEDS_ABOVE):
            return "above"
        return None

    def fix_supports(self):
        """Drop details that would pop off in game: unsupported lanterns,
        carpets, torches and plants; gravity blocks over air become their
        solid cousins."""
        def ok_floor(n):
            return n is not None and n != "minecraft:air" and "water" not in n and "lava" not in n and \
                (is_full(n) or "slab" in n or "farmland" in n or "soul_sand" in n or "stairs" in n)
        for _ in range(4):
            changed = False
            for i, b in enumerate(list(self.pal)):
                kind = self._kind(b)
                if kind is None:
                    continue
                for x, y, z in np.argwhere(self.g == i):
                    below = self.name_at(x, y - 1, z)
                    above = self.name_at(x, y + 1, z)
                    new = None
                    if kind == "lantern":
                        if dict(b[1]).get("hanging"):
                            if not (above and above != "minecraft:air" and "water" not in above):
                                new = with_states(b, hanging=False) if ok_floor(below) else AIR
                        elif y > 0 and not ok_floor(below) and not (below is None and y == 0):
                            new = with_states(b, hanging=True) if (above and above != "minecraft:air") else AIR
                    elif kind == "gravity":
                        if y > 0 and below in (None, "minecraft:air", "minecraft:water", "minecraft:lava"):
                            new = blk(self.GRAVITY[b[0]])
                    elif kind == "torch":
                        face = dict(b[1]).get("torch_facing_direction", "top")
                        off = {"top": (0, -1, 0), "north": (0, 0, 1), "south": (0, 0, -1),
                               "east": (-1, 0, 0), "west": (1, 0, 0)}.get(face, (0, -1, 0))
                        sup = self.name_at(x + off[0], y + off[1], z + off[2])
                        if not (is_full(sup) or (face == "top" and sup and ("slab" in sup or "wall" in sup
                                                                             or "fence" in sup))):
                            new = AIR
                    elif kind == "below":
                        if y > 0 and not ok_floor(below):
                            new = AIR
                    elif kind == "above":
                        if not (above and above != "minecraft:air"):
                            new = AIR
                    if new is not None:
                        self.g[x, y, z] = self.pid(new)
                        changed = True
            if not changed:
                break

    WALK_THROUGH = ("short_grass", "tall_grass", "fern", "_tulip", "dandelion", "poppy", "allium", "azure_bluet",
                    "oxeye_daisy", "cornflower", "_petals", "wildflowers", "leaf_litter", "_carpet", "snow_layer")

    def seat_markers(self):
        """Move every garrison and boss marker to the nearest spot where its
        race really fits: clear space for the whole body, solid ground under
        the feet, and room beside it for the rest of the group. Mobs woken
        inside a wall, a fence or a hoard would suffocate."""
        names = [b[0].split(":", 1)[1] for b in self.pal] + [""]
        solid = np.array([is_full("minecraft:" + n) or "stairs" in n or "slab" in n for n in names[:-1]] + [False])
        clear = np.array([n == "air" or n.endswith(self.WALK_THROUGH) for n in names[:-1]] + [False])
        clear_g, solid_g = clear[self.g], solid[self.g]  # structure void (-1) counts as neither
        for e in self.entities:
            tag = e.get("CustomName", "")
            if not tag.startswith(("lmrace:", "lmboss:")):
                continue
            parts = tag.split(":")
            width, height = race_box(parts[1])
            group = int(parts[2]) if len(parts) > 2 else 1
            side, tall = math.ceil(width / 2 - 0.5), math.ceil(height - 0.2)
            ox, oy, oz = (math.floor(v) for v in e["Pos"])

            def fits(x, y, z):
                if not (side <= x < self.sx - side and 1 <= y <= self.sy - tall and side <= z < self.sz - side):
                    return False
                return bool(solid_g[x, y - 1, z] and
                            clear_g[x - side:x + side + 1, y:y + tall, z - side:z + side + 1].all())

            best = None
            for dx in range(-9, 10):
                for dz in range(-9, 10):
                    for dy in range(-10, 6):
                        x, y, z = ox + dx, oy + dy, oz + dz
                        cost = dx * dx + dz * dz + 4 * dy * dy
                        if (best and cost >= best[0]) or not fits(x, y, z):
                            continue
                        room = sum(fits(x + a, y, z + b) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)) - 1
                        cost += 30 * max(0, group - 1 - room)
                        if best is None or cost < best[0]:
                            best = (cost, x, y, z)
            if best is None:
                raise ValueError(f"{self.path}: no room for {tag} near {(ox, oy, oz)}")
            e["Pos"] = NBTList(TAG_FLOAT, [best[1] + 0.5, float(best[2]), best[3] + 0.5])

    # -- saving -----------------------------------------------------------------
    def save(self, base: Path | None = None) -> Path:
        self.connect()
        self.fix_supports()
        self.seat_markers()
        reg = registry()
        if reg:
            for name, st in self.pal:
                if name not in reg:
                    raise ValueError(f"{self.path}: unknown vanilla block {name}")
                want, have = set(reg[name]), {k for k, _ in st}
                if want != have:
                    raise ValueError(f"{self.path}: {name} states {sorted(have)} != registry {sorted(want)}")
        # compact palette (drop unused entries)
        used = np.unique(self.g[self.g >= 0])
        remap = np.full(len(self.pal) + 1, -1, dtype=np.int32)
        pal = []
        for new, old in enumerate(used):
            remap[old] = new
            pal.append(self.pal[old])
        flat = self.g.reshape(-1)
        out_idx = np.where(flat >= 0, remap[np.clip(flat, 0, None)], -1).astype(np.int32)

        pal_nbt = NBTList(TAG_COMPOUND)
        for name, st in pal:
            sn = {}
            for k, v in st:
                if isinstance(v, bool):
                    sn[k] = NBTByte(1 if v else 0)
                elif isinstance(v, int):
                    sn[k] = NBTInt(v)
                else:
                    sn[k] = v
            pal_nbt.append({"name": name, "states": sn, "version": NBTInt(BLOCK_VERSION)})
        sy, sz = self.sy, self.sz
        pos_data = {}
        for (x, y, z), data in self.be.items():
            if self.g[x, y, z] < 0:
                continue
            pos_data[str((x * sy + y) * sz + z)] = data
        root = {
            "format_version": NBTInt(1),
            "size": NBTList(TAG_INT, [self.sx, self.sy, self.sz]),
            "structure": {
                "block_indices": NBTList(TAG_LIST, [NBTList(TAG_INT, out_idx.tolist()),
                                                    NBTList(TAG_INT, [-1] * out_idx.size)]),
                "entities": NBTList(TAG_COMPOUND, self.entities),
                "palette": {"default": {"block_palette": pal_nbt, "block_position_data": pos_data}},
            },
            "structure_world_origin": NBTList(TAG_INT, [0, 0, 0]),
        }
        base = base or (BP / "structures" / NS)
        path = base / f"{self.path}.mcstructure"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode_root(root))
        return path


_BOXES: dict[str, tuple[float, float]] = {}


def race_box(race: str) -> tuple[float, float]:
    """(width, height) of a race's collision box, from its entity file."""
    if race not in _BOXES:
        entity = json.loads((BP / "entities" / f"{race}.json").read_text())["minecraft:entity"]
        box = entity["components"]["minecraft:collision_box"]
        _BOXES[race] = (box["width"], box["height"])
    return _BOXES[race]


def _state_str(b) -> str:
    name, st = b
    if not st:
        return name
    parts = []
    for k, v in st:
        if isinstance(v, bool):
            parts.append(f'"{k}"={"true" if v else "false"}')
        elif isinstance(v, int):
            parts.append(f'"{k}"={v}')
        else:
            parts.append(f'"{k}"="{v}"')
    return f"{name}[{','.join(parts)}]"
