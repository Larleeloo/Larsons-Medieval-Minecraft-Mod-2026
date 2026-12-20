#!/usr/bin/env python3
"""Generate 11 authentic medieval .mcstructure binary NBT files (Bedrock little-endian NBT v1)
and 6 structure chest loot tables for Larson's Medieval Mod (Bedrock 1.26.70).

Structures:
  - castle (27x22x27)
  - keep (17x20x17)
  - wizard_tower (13x26x13)
  - dungeon_entrance (9x8x9)
  - dungeon (21x10x21)
  - dragon_hoard (17x12x17)
  - village_square (13x9x13)
  - village_house (11x11x11)
  - village_tavern (15x12x13)
  - village_blacksmith (13x10x11)
  - village_farm (11x5x11)
"""

import json
import random
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
NS = "larsons_medieval"
BLOCK_VERSION = 18168865  # Bedrock 1.21.60+/1.26.x block compatibility version

# --- Minimal Little-Endian Bedrock NBT Writer ---
TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11


class NBTByte(int):
    pass


class NBTShort(int):
    pass


class NBTInt(int):
    pass


class NBTList(list):
    def __init__(self, elem_type: int, items=()):
        super().__init__(items)
        self.elem_type = elem_type


def _encode_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<H", len(b)) + b


def _tag_type(val) -> int:
    if isinstance(val, NBTByte):
        return TAG_BYTE
    if isinstance(val, bool):
        return TAG_BYTE
    if isinstance(val, NBTShort):
        return TAG_SHORT
    if isinstance(val, (NBTInt, int)):
        return TAG_INT
    if isinstance(val, float):
        return TAG_FLOAT
    if isinstance(val, str):
        return TAG_STRING
    if isinstance(val, NBTList):
        return TAG_LIST
    if isinstance(val, dict):
        return TAG_COMPOUND
    raise TypeError(f"Unsupported NBT value type: {type(val)}")


def _encode_payload(val, ttype: int) -> bytes:
    if ttype == TAG_BYTE:
        return struct.pack("<b", int(val))
    if ttype == TAG_SHORT:
        return struct.pack("<h", int(val))
    if ttype == TAG_INT:
        return struct.pack("<i", int(val))
    if ttype == TAG_FLOAT:
        return struct.pack("<f", float(val))
    if ttype == TAG_STRING:
        return _encode_str(val)
    if ttype == TAG_LIST:
        et = val.elem_type
        out = bytearray(struct.pack("<Bi", et, len(val)))
        for item in val:
            out.extend(_encode_payload(item, et))
        return bytes(out)
    if ttype == TAG_COMPOUND:
        out = bytearray()
        for k, v in val.items():
            vt = _tag_type(v)
            out.append(vt)
            out.extend(_encode_str(k))
            out.extend(_encode_payload(v, vt))
        out.append(TAG_END)
        return bytes(out)
    raise ValueError(f"Unsupported tag type {ttype}")


def encode_nbt_root(root_compound: dict) -> bytes:
    out = bytearray()
    out.append(TAG_COMPOUND)
    out.extend(_encode_str(""))
    out.extend(_encode_payload(root_compound, TAG_COMPOUND))
    return bytes(out)


# --- 3D Structure Builder ---
class StructureBuilder:
    """Voxel builder that exports valid Bedrock format_version 1 .mcstructure files."""

    def __init__(self, sx: int, sy: int, sz: int, fill_void: bool = True):
        self.sx = sx
        self.sy = sy
        self.sz = sz
        self.palette: list[tuple[str, tuple]] = []
        self.palette_map: dict[tuple[str, tuple], int] = {}
        # -1 means structure void (leave existing world terrain untouched)
        default_idx = -1 if fill_void else self._pal("minecraft:air")
        self.grid = [default_idx] * (sx * sy * sz)
        self.block_entities: dict[int, dict] = {}

    def _idx(self, x: int, y: int, z: int) -> int:
        return x * (self.sy * self.sz) + y * self.sz + z

    def _pal(self, name: str, states: dict | None = None) -> int:
        st = states or {}
        # Canonical hashable key preserving type (bool vs int vs str)
        key_items = tuple(sorted((k, (type(v).__name__, v)) for k, v in st.items()))
        key = (name, key_items)
        if key not in self.palette_map:
            self.palette_map[key] = len(self.palette)
            self.palette.append((name, st))
        return self.palette_map[key]

    def set(self, x: int, y: int, z: int, block: str | None, states: dict | None = None) -> None:
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            i = self._idx(x, y, z)
            if block is None:
                self.grid[i] = -1
            else:
                self.grid[i] = self._pal(block, states)

    def fill(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int,
             block: str | None, states: dict | None = None) -> None:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    self.set(x, y, z, block, states)

    def fill_weighted(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int,
                      choices: list[tuple[str, float]], rng: random.Random) -> None:
        blocks, weights = zip(*choices)
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    b = rng.choices(blocks, weights=weights, k=1)[0]
                    self.set(x, y, z, b)

    def hollow_box(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int,
                   wall_choices: list[tuple[str, float]], rng: random.Random,
                   fill_air: bool = True) -> None:
        blocks, weights = zip(*wall_choices)
        xa, xb = min(x1, x2), max(x1, x2)
        ya, yb = min(y1, y2), max(y1, y2)
        za, zb = min(z1, z2), max(z1, z2)
        for x in range(xa, xb + 1):
            for y in range(ya, yb + 1):
                for z in range(za, zb + 1):
                    if x in (xa, xb) or z in (za, zb):
                        self.set(x, y, z, rng.choices(blocks, weights=weights, k=1)[0])
                    elif fill_air:
                        self.set(x, y, z, "minecraft:air")

    def set_chest(self, x: int, y: int, z: int, facing: str, loot_table: str) -> None:
        self.set(x, y, z, "minecraft:chest", {"minecraft:cardinal_direction": facing})
        idx = self._idx(x, y, z)
        self.block_entities[idx] = {
            "block_entity_data": {
                "id": "Chest",
                "x": NBTInt(x),
                "y": NBTInt(y),
                "z": NBTInt(z),
                "LootTable": loot_table,
                "LootTableSeed": NBTInt(0),
            }
        }

    def set_spawner(self, x: int, y: int, z: int, entity_id: str) -> None:
        self.set(x, y, z, "minecraft:mob_spawner")
        idx = self._idx(x, y, z)
        self.block_entities[idx] = {
            "block_entity_data": {
                "id": "MobSpawner",
                "x": NBTInt(x),
                "y": NBTInt(y),
                "z": NBTInt(z),
                "EntityIdentifier": entity_id,
                "Delay": NBTShort(20),
                "MinSpawnDelay": NBTShort(200),
                "MaxSpawnDelay": NBTShort(600),
                "SpawnCount": NBTShort(2),
                "MaxNearbyEntities": NBTShort(6),
                "RequiredPlayerRange": NBTShort(16),
                "SpawnRange": NBTShort(4),
            }
        }

    def set_stairs(self, x: int, y: int, z: int, block: str, direction: int, upside_down: bool = False) -> None:
        # weirdo_direction: 0=east, 1=west, 2=south, 3=north
        self.set(x, y, z, block, {
            "upside_down_bit": NBTByte(1 if upside_down else 0),
            "weirdo_direction": NBTInt(direction),
        })

    def set_slab(self, x: int, y: int, z: int, block: str, top: bool = False) -> None:
        self.set(x, y, z, block, {"minecraft:vertical_half": "top" if top else "bottom"})

    def set_log(self, x: int, y: int, z: int, block: str, axis: str = "y") -> None:
        self.set(x, y, z, block, {"pillar_axis": axis})

    def set_lantern(self, x: int, y: int, z: int, hanging: bool = False, soul: bool = False) -> None:
        b = "minecraft:soul_lantern" if soul else "minecraft:lantern"
        self.set(x, y, z, b, {"hanging": NBTByte(1 if hanging else 0)})

    def save(self, path: Path) -> None:
        pal_nbt = NBTList(TAG_COMPOUND)
        for name, st in self.palette:
            st_nbt = {}
            for k, v in st.items():
                if isinstance(v, bool):
                    st_nbt[k] = NBTByte(1 if v else 0)
                else:
                    st_nbt[k] = v
            pal_nbt.append({
                "name": name,
                "states": st_nbt,
                "version": NBTInt(BLOCK_VERSION),
            })

        pos_data = {}
        for idx, data in self.block_entities.items():
            pos_data[str(idx)] = data

        layer0 = NBTList(TAG_INT, [NBTInt(v) for v in self.grid])
        layer1 = NBTList(TAG_INT, [NBTInt(-1)] * len(self.grid))

        root = {
            "format_version": NBTInt(1),
            "size": NBTList(TAG_INT, [NBTInt(self.sx), NBTInt(self.sy), NBTInt(self.sz)]),
            "structure_world_origin": NBTList(TAG_INT, [NBTInt(0), NBTInt(0), NBTInt(0)]),
            "structure": {
                "block_indices": NBTList(TAG_LIST, [layer0, layer1]),
                "entities": NBTList(TAG_COMPOUND),
                "palette": {
                    "default": {
                        "block_palette": pal_nbt,
                        "block_position_data": pos_data,
                    }
                },
            },
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode_nbt_root(root))


# Stone wall blends for weathered medieval authenticity
STONE_WALL = [
    ("minecraft:stone_bricks", 0.65),
    ("minecraft:cracked_stone_bricks", 0.16),
    ("minecraft:mossy_stone_bricks", 0.12),
    ("minecraft:cobblestone", 0.07),
]
DARK_STONE = [
    ("minecraft:deepslate_bricks", 0.65),
    ("minecraft:cracked_deepslate_bricks", 0.2),
    ("minecraft:deepslate_tiles", 0.15),
]
COB_WALL = [
    ("minecraft:cobblestone", 0.72),
    ("minecraft:mossy_cobblestone", 0.18),
    ("minecraft:stone_bricks", 0.10),
]
SCORCH_STONE = [
    ("minecraft:blackstone", 0.45),
    ("minecraft:polished_blackstone_bricks", 0.35),
    ("minecraft:cobbled_deepslate", 0.15),
    ("minecraft:obsidian", 0.05),
]


def build_castle() -> StructureBuilder:
    rng = random.Random(1001)
    sb = StructureBuilder(27, 22, 27, fill_void=True)
    loot = f"loot_tables/{NS}/chests/castle_loot.json"

    # Base foundation & cobbled courtyard
    sb.fill_weighted(0, 0, 0, 26, 0, 26, COB_WALL, rng)
    sb.fill(1, 1, 1, 25, 21, 25, "minecraft:air")

    # Outer Curtain Walls (height y=1..9, battlements y=10)
    sb.hollow_box(1, 1, 1, 25, 9, 25, STONE_WALL, rng, fill_air=False)
    # Parapet walkway at y=8 around inside of outer wall
    sb.fill(2, 8, 2, 24, 8, 3, "minecraft:oak_planks")
    sb.fill(2, 8, 23, 24, 8, 24, "minecraft:oak_planks")
    sb.fill(2, 8, 2, 3, 8, 24, "minecraft:oak_planks")
    sb.fill(23, 8, 2, 24, 8, 24, "minecraft:oak_planks")
    # Crenellations (merlons every 2 blocks)
    for i in range(1, 26, 2):
        sb.set(i, 10, 1, "minecraft:stone_bricks")
        sb.set(i, 10, 25, "minecraft:stone_bricks")
        sb.set(1, 10, i, "minecraft:stone_bricks")
        sb.set(25, 10, i, "minecraft:stone_bricks")

    # 4 Grand Corner Watchtowers (6x6 footprint, y=0..18)
    corners = [(0, 0), (21, 0), (0, 21), (21, 21)]
    for cx, cz in corners:
        sb.fill_weighted(cx, 0, cz, cx + 5, 0, cz + 5, COB_WALL, rng)
        sb.hollow_box(cx, 1, cz, cx + 5, 16, cz + 5, STONE_WALL, rng, fill_air=True)
        # Floors at y=5, 10, 15
        for fy in (5, 10, 15):
            sb.fill(cx + 1, fy, cz + 1, cx + 4, fy, cz + 4, "minecraft:spruce_planks")
        # Battlements top ring (y=17..18)
        for dx in range(6):
            for dz in range(6):
                if dx in (0, 5) or dz in (0, 5):
                    sb.set(cx + dx, 17, cz + dz, "minecraft:stone_bricks")
                    if (dx + dz) % 2 == 0:
                        sb.set(cx + dx, 18, cz + dz, "minecraft:stone_bricks")
        # Arrow slits on outer faces
        for ay in (3, 7, 12):
            sb.set(cx + 2, ay, cz, "minecraft:air")
            sb.set(cx + 3, ay, cz + 5, "minecraft:air")
            sb.set(cx, ay, cz + 2, "minecraft:air")
            sb.set(cx + 5, ay, cz + 3, "minecraft:air")
        # Interior access doors facing courtyard
        door_x = cx + 5 if cx == 0 else cx
        door_z = cz + 2
        sb.fill(door_x, 1, door_z, door_x, 3, door_z + 1, "minecraft:air")
        sb.set_lantern(cx + 2, 14, cz + 2, hanging=True)
        sb.set_lantern(cx + 2, 4, cz + 2, hanging=True)

    # Front Gatehouse (South face z=25, x=11..15)
    sb.fill(11, 1, 25, 15, 5, 25, "minecraft:air")
    sb.fill(11, 5, 25, 15, 5, 25, "minecraft:iron_bars")
    sb.fill(11, 4, 25, 15, 4, 25, "minecraft:iron_bars")
    sb.fill(10, 1, 24, 10, 11, 26, "minecraft:deepslate_bricks")
    sb.fill(16, 1, 24, 16, 11, 26, "minecraft:deepslate_bricks")
    sb.fill(10, 11, 24, 16, 12, 26, "minecraft:stone_bricks")
    sb.set_lantern(11, 4, 26, hanging=True)
    sb.set_lantern(15, 4, 26, hanging=True)
    # Red banners / wool accents flanking gate
    sb.fill(10, 6, 26, 10, 9, 26, "minecraft:red_wool")
    sb.fill(16, 6, 26, 16, 9, 26, "minecraft:red_wool")

    # Courtyard Well (west side x=6..8, z=17..19)
    sb.fill(6, 1, 17, 8, 1, 19, "minecraft:cobblestone")
    sb.set(7, 1, 18, "minecraft:water", {"liquid_depth": 0})
    sb.set(6, 2, 17, "minecraft:oak_fence")
    sb.set(8, 2, 17, "minecraft:oak_fence")
    sb.set(6, 2, 19, "minecraft:oak_fence")
    sb.set(8, 2, 19, "minecraft:oak_fence")
    sb.fill(6, 3, 17, 8, 3, 19, "minecraft:spruce_slab", {"minecraft:vertical_half": "bottom"})

    # Central Great Hall & Throne Keep (x=8..18, z=6..15, y=1..14)
    sb.hollow_box(8, 1, 6, 18, 13, 15, STONE_WALL, rng, fill_air=True)
    sb.fill(9, 0, 7, 17, 0, 14, "minecraft:polished_deepslate")
    # Grand arched doorway into Great Hall
    sb.fill(12, 1, 15, 14, 4, 15, "minecraft:air")
    sb.set(11, 1, 16, "minecraft:chiseled_stone_bricks")
    sb.set(15, 1, 16, "minecraft:chiseled_stone_bricks")
    sb.set_lantern(11, 2, 16)
    sb.set_lantern(15, 2, 16)
    # Red carpet runner to Throne Dais
    sb.fill(12, 1, 9, 14, 1, 14, "minecraft:red_carpet")
    sb.fill(11, 1, 7, 15, 1, 8, "minecraft:stone_bricks")
    sb.set_stairs(13, 2, 7, "minecraft:dark_oak_stairs", 2)  # Throne facing south
    sb.set(12, 2, 7, f"{NS}:bronze_block")
    sb.set(14, 2, 7, f"{NS}:bronze_block")
    # Chandelier with Citrine Lantern
    sb.set(13, 7, 11, "minecraft:oak_fence")
    sb.set(13, 6, 11, f"{NS}:citrine_lantern")
    # Second Floor Armory (y=8)
    sb.fill(9, 8, 7, 17, 8, 14, "minecraft:spruce_planks")
    # Wooden stairs up to second floor along east inner wall
    for step in range(7):
        sb.set_stairs(17, 1 + step, 14 - step, "minecraft:spruce_stairs", 3)
        sb.set(17, 8, 14 - step, "minecraft:air")
    # Roof & battlements of Great Hall (y=13..15)
    sb.fill(8, 13, 6, 18, 13, 15, "minecraft:deepslate_tiles")
    for x in range(8, 19, 2):
        sb.set(x, 14, 6, "minecraft:stone_bricks")
        sb.set(x, 14, 15, "minecraft:stone_bricks")
    for z in range(6, 16, 2):
        sb.set(8, 14, z, "minecraft:stone_bricks")
        sb.set(18, 14, z, "minecraft:stone_bricks")
    # Stained/glass slit windows
    for wx in (10, 16):
        sb.fill(wx, 3, 15, wx, 5, 15, "minecraft:glass_pane")
        sb.fill(wx, 10, 15, wx, 11, 15, "minecraft:glass_pane")
    sb.set(13, 10, 6, "minecraft:smithing_table")
    sb.set(11, 10, 7, "minecraft:bookshelf")
    sb.set(15, 10, 7, "minecraft:bookshelf")

    # 4 Castle Loot Chests (2 in Throne/Armory, 2 in Watchtowers)
    sb.set_chest(9, 1, 7, "east", loot)
    sb.set_chest(17, 1, 7, "west", loot)
    sb.set_chest(10, 9, 7, "south", loot)
    sb.set_chest(2, 11, 2, "south", loot)
    return sb


def build_keep() -> StructureBuilder:
    rng = random.Random(1002)
    sb = StructureBuilder(17, 20, 17, fill_void=True)
    loot = f"loot_tables/{NS}/chests/keep_loot.json"

    # Battered stone foundation (y=0..2)
    sb.fill_weighted(0, 0, 0, 16, 0, 16, COB_WALL, rng)
    sb.fill(1, 1, 1, 15, 19, 15, "minecraft:air")
    # Thick main Norman keep walls (x=1..15, z=1..15, y=1..16)
    sb.hollow_box(1, 1, 1, 15, 16, 15, STONE_WALL, rng, fill_air=True)

    # Corner Buttress Pillars (full height)
    for bx in (0, 16):
        for bz in (1, 2, 14, 15):
            sb.fill_weighted(bx, 1, bz, bx, 15, bz, DARK_STONE, rng)
    for bz in (0, 16):
        for bx in (1, 2, 14, 15):
            sb.fill_weighted(bx, 1, bz, bx, 15, bz, DARK_STONE, rng)

    # Floors: Ground (y=0), Barracks (y=6), War Room (y=11), Roof Deck (y=16)
    sb.fill(2, 0, 2, 14, 0, 14, "minecraft:cobblestone")
    sb.fill(2, 6, 2, 14, 6, 14, "minecraft:spruce_planks")
    sb.fill(2, 11, 2, 14, 11, 14, "minecraft:spruce_planks")
    sb.fill(2, 16, 2, 14, 16, 14, "minecraft:stone_bricks")

    # Fortified Entryway (south z=15, x=7..9)
    sb.fill(7, 1, 15, 9, 4, 15, "minecraft:air")
    sb.fill(7, 4, 15, 9, 4, 15, "minecraft:iron_bars")
    sb.set_lantern(6, 3, 16)
    sb.set_lantern(10, 3, 16)

    # Interior Stairwell connecting all floors cleanly along north/east edges
    for s in range(5):
        sb.set_stairs(3 + s, 1 + s, 2, "minecraft:spruce_stairs", 0)
        sb.set(3 + s, 6, 2, "minecraft:air")
    sb.set(8, 6, 2, "minecraft:air")
    for s in range(5):
        sb.set_stairs(14, 7 + s, 3 + s, "minecraft:spruce_stairs", 2)
        sb.set(14, 11, 3 + s, "minecraft:air")
    sb.set(14, 11, 8, "minecraft:air")
    for s in range(5):
        sb.set_stairs(13 - s, 12 + s, 14, "minecraft:spruce_stairs", 1)
        sb.set(13 - s, 16, 14, "minecraft:air")
    sb.set(8, 16, 14, "minecraft:air")

    # Arrow slits & windows
    for y in (3, 8, 13):
        for p in (5, 11):
            sb.set(p, y, 1, "minecraft:iron_bars")
            sb.set(p, y, 15, "minecraft:iron_bars")
            sb.set(1, y, p, "minecraft:iron_bars")
            sb.set(15, y, p, "minecraft:iron_bars")

    # Interior details
    sb.set(8, 1, 8, "minecraft:crafting_table")
    sb.set(7, 1, 8, "minecraft:smithing_table")
    sb.fill(6, 7, 7, 10, 7, 9, "minecraft:oak_planks")  # Barracks table
    sb.fill(6, 12, 6, 10, 12, 10, "minecraft:blue_carpet")  # War room map carpet
    sb.set(8, 12, 8, "minecraft:cartography_table")
    sb.set_lantern(8, 5, 8, hanging=True)
    sb.set_lantern(8, 10, 8, hanging=True)
    sb.set(8, 15, 8, f"{NS}:citrine_lantern")

    # Roof Battlements & Beacon Brazier (y=17..19)
    for i in range(1, 16):
        sb.set(i, 17, 1, "minecraft:stone_bricks")
        sb.set(i, 17, 15, "minecraft:stone_bricks")
        sb.set(1, 17, i, "minecraft:stone_bricks")
        sb.set(15, 17, i, "minecraft:stone_bricks")
        if i % 2 == 1:
            sb.set(i, 18, 1, "minecraft:stone_bricks")
            sb.set(i, 18, 15, "minecraft:stone_bricks")
            sb.set(1, 18, i, "minecraft:stone_bricks")
            sb.set(15, 18, i, "minecraft:stone_bricks")
    sb.fill(7, 17, 7, 9, 17, 9, "minecraft:deepslate_bricks")
    sb.set(8, 18, 8, "minecraft:magma")
    sb.set_lantern(7, 18, 7)
    sb.set_lantern(9, 18, 9)

    # 3 Keep Loot Chests
    sb.set_chest(2, 1, 14, "north", loot)
    sb.set_chest(14, 7, 14, "west", loot)
    sb.set_chest(3, 12, 3, "east", loot)
    return sb


def build_wizard_tower() -> StructureBuilder:
    rng = random.Random(1003)
    sb = StructureBuilder(13, 26, 13, fill_void=True)
    loot = f"loot_tables/{NS}/chests/wizard_tower_loot.json"
    cx, cz = 6, 6

    # Circular tower shaft (radius 4.6) from y=0..15
    for y in range(0, 16):
        for x in range(13):
            for z in range(13):
                dist2 = (x - cx) ** 2 + (z - cz) ** 2
                if y == 0 and dist2 <= 22:
                    sb.set(x, y, z, "minecraft:deepslate_bricks")
                elif 14 <= dist2 <= 22:
                    b = rng.choices(["minecraft:deepslate_bricks", "minecraft:stone_bricks", "minecraft:mossy_stone_bricks"],
                                    weights=[0.5, 0.35, 0.15])[0]
                    sb.set(x, y, z, b)
                elif dist2 < 14:
                    sb.set(x, y, z, "minecraft:air")

    # Overhanging Arcane Observatory (radius 5.5) y=16..20
    for y in range(16, 21):
        for x in range(13):
            for z in range(13):
                dist2 = (x - cx) ** 2 + (z - cz) ** 2
                if y == 16 and dist2 <= 30:
                    sb.set(x, y, z, "minecraft:dark_oak_planks")
                elif 22 <= dist2 <= 30:
                    if y in (17, 18) and (x == cx or z == cz):
                        sb.set(x, y, z, "minecraft:glass_pane")
                    elif (x + z) % 3 == 0:
                        sb.set_log(x, y, z, "minecraft:dark_oak_log", "y")
                    else:
                        sb.set(x, y, z, "minecraft:white_terracotta")
                elif dist2 < 22:
                    sb.set(x, y, z, "minecraft:air")

    # Soaring Pointed Wizard Spire Roof (y=21..25)
    roof_radii = [(21, 32), (22, 22), (23, 13), (24, 5), (25, 1)]
    for ry, r2 in roof_radii:
        for x in range(13):
            for z in range(13):
                if (x - cx) ** 2 + (z - cz) ** 2 <= r2:
                    b = "minecraft:purple_wool" if ry in (22, 24) else "minecraft:deepslate_tiles"
                    sb.set(x, ry, z, b)
    sb.set(cx, 25, cz, f"{NS}:citrine_lantern")

    # Interior floors at y=5, 10, 15
    for fy in (5, 10, 15):
        for x in range(13):
            for z in range(13):
                if (x - cx) ** 2 + (z - cz) ** 2 < 14:
                    sb.set(x, fy, z, "minecraft:dark_oak_planks")

    # Entrance archway (south)
    sb.fill(cx - 1, 1, cz + 4, cx + 1, 3, cz + 5, "minecraft:air")
    sb.set_lantern(cx - 2, 3, cz + 5, soul=True)
    sb.set_lantern(cx + 2, 3, cz + 5, soul=True)

    # Central spiral pillar + climbable steps up all 4 floors
    sb.fill(cx, 1, cz, cx, 19, cz, "minecraft:stripped_dark_oak_log", {"pillar_axis": "y"})
    spiral = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
    for y in range(1, 17):
        dx, dz = spiral[y % 8]
        sb.set_slab(cx + dx, y, cz + dz, "minecraft:spruce_slab", top=(y % 2 == 1))
        sb.set(cx + dx, y + 1, cz + dz, "minecraft:air")
        sb.set(cx + dx, y + 2, cz + dz, "minecraft:air")

    # Floor 1: Alchemy room
    sb.set(cx - 2, 1, cz - 2, "minecraft:cauldron")
    sb.set(cx + 2, 1, cz - 2, "minecraft:brewing_stand")
    sb.set(cx - 3, 1, cz, "minecraft:bookshelf")
    sb.set(cx + 3, 1, cz, "minecraft:bookshelf")

    # Floor 2: Arcane Library
    for ox, oz in [(-3, -1), (-3, 0), (-3, 1), (3, -1), (3, 0), (3, 1), (-1, -3), (0, -3), (1, -3)]:
        sb.fill(cx + ox, 6, cz + oz, cx + ox, 8, cz + oz, "minecraft:bookshelf")
    sb.set(cx, 9, cz - 2, f"{NS}:citrine_lantern")

    # Floor 3: Crystal Sanctum
    sb.set(cx - 2, 11, cz - 2, f"{NS}:quartz_crystal_block")
    sb.set(cx - 2, 12, cz - 2, f"{NS}:quartz_cluster", {"minecraft:block_face": "up"})
    sb.set(cx + 2, 11, cz - 2, f"{NS}:citrine_block")
    sb.set(cx + 2, 12, cz - 2, f"{NS}:citrine_cluster", {"minecraft:block_face": "up"})

    # Floor 4: Enchanting Observatory
    sb.fill(cx - 2, 17, cz - 2, cx + 2, 17, cz + 2, "minecraft:purple_carpet")
    sb.set(cx, 17, cz + 2, "minecraft:enchanting_table")
    sb.set(cx - 3, 17, cz - 2, "minecraft:bookshelf")
    sb.set(cx + 3, 17, cz - 2, "minecraft:bookshelf")
    sb.set(cx - 3, 18, cz - 2, "minecraft:bookshelf")
    sb.set(cx + 3, 18, cz - 2, "minecraft:bookshelf")

    # 2 Wizard Tower Loot Chests
    sb.set_chest(cx + 2, 6, cz + 2, "west", loot)
    sb.set_chest(cx - 2, 17, cz - 3, "south", loot)
    return sb


def build_dungeon_entrance() -> StructureBuilder:
    rng = random.Random(1004)
    sb = StructureBuilder(9, 8, 9, fill_void=True)
    # Surface ruined stone crypt entrance leading downward
    sb.fill_weighted(0, 0, 0, 8, 0, 8, COB_WALL, rng)
    sb.hollow_box(1, 1, 1, 7, 5, 7, STONE_WALL, rng, fill_air=True)
    # Crumbled roof
    sb.fill_weighted(1, 6, 1, 7, 6, 7, STONE_WALL, rng)
    sb.fill(3, 6, 3, 5, 6, 5, "minecraft:air")
    sb.set(1, 7, 1, "minecraft:mossy_stone_bricks")
    sb.set(7, 7, 1, "minecraft:mossy_stone_bricks")
    sb.set(1, 7, 7, "minecraft:mossy_stone_bricks")
    sb.set(7, 7, 7, "minecraft:mossy_stone_bricks")
    # Entrance archway on south
    sb.fill(3, 1, 7, 5, 3, 7, "minecraft:air")
    sb.set_lantern(2, 3, 8, soul=True)
    sb.set_lantern(6, 3, 8, soul=True)
    # Central shaft opening going down to underground dungeon
    sb.fill(3, 0, 2, 5, 0, 5, "minecraft:air")
    sb.set_stairs(4, 0, 5, "minecraft:stone_brick_stairs", 3)
    return sb


def build_dungeon() -> StructureBuilder:
    rng = random.Random(1005)
    sb = StructureBuilder(21, 10, 21, fill_void=False)
    loot = f"loot_tables/{NS}/chests/dungeon_loot.json"

    # Outer underground crypt shell (stone & deepslate bricks)
    sb.fill_weighted(0, 0, 0, 20, 9, 20, DARK_STONE, rng)
    # Hollow main arena & corridors
    sb.fill(1, 1, 1, 19, 8, 19, "minecraft:air")
    sb.fill_weighted(1, 0, 1, 19, 0, 19, COB_WALL, rng)
    sb.fill_weighted(1, 9, 1, 19, 9, 19, DARK_STONE, rng)

    # 4 Vaulted Stone Pillars in central monster hall
    for px, pz in [(6, 6), (14, 6), (6, 14), (14, 14)]:
        sb.fill(px, 1, pz, px, 8, pz, "minecraft:deepslate_bricks")
        sb.set_lantern(px, 5, pz + (1 if pz == 6 else -1), soul=True)

    # Side Iron-Bar Prison Cells (west x=1..4 & east x=16..19)
    for cz in (4, 10, 16):
        sb.fill(1, 1, cz, 4, 5, cz, "minecraft:stone_bricks")
        sb.fill(16, 1, cz, 19, 5, cz, "minecraft:stone_bricks")
    sb.fill(4, 1, 1, 4, 5, 19, "minecraft:iron_bars")
    sb.fill(16, 1, 1, 16, 5, 19, "minecraft:iron_bars")
    # Open cell doors
    for dz in (7, 13):
        sb.fill(4, 1, dz, 4, 3, dz, "minecraft:air")
        sb.fill(16, 1, dz, 16, 3, dz, "minecraft:air")

    # North Barred Treasure Vault (z=1..4, x=7..13)
    sb.fill(7, 1, 4, 13, 6, 4, "minecraft:iron_bars")
    sb.fill(9, 1, 4, 11, 3, 4, "minecraft:air")
    sb.fill(7, 1, 1, 13, 1, 3, "minecraft:red_carpet")
    sb.set(10, 1, 2, f"{NS}:bronze_block")
    sb.set(10, 2, 2, f"{NS}:citrine_lantern")

    # 2 Monster Spawners in the arena! (Armored castle/dungeon skeletons & zombies!)
    sb.set_spawner(10, 1, 10, "minecraft:skeleton")
    sb.set_spawner(10, 1, 15, "minecraft:zombie")

    # 3 High-Value Dungeon Chests
    sb.set_chest(8, 1, 2, "south", loot)
    sb.set_chest(12, 1, 2, "south", loot)
    sb.set_chest(2, 1, 7, "east", loot)
    return sb


def build_dragon_hoard() -> StructureBuilder:
    rng = random.Random(1006)
    sb = StructureBuilder(17, 12, 17, fill_void=True)
    loot = f"loot_tables/{NS}/chests/dragon_hoard_loot.json"
    cx, cz = 8, 8
    sc_blocks, sc_weights = zip(*SCORCH_STONE)

    # Scorched obsidian/blackstone circular crater & vaulted treasure chamber
    for x in range(17):
        for z in range(17):
            d2 = (x - cx) ** 2 + (z - cz) ** 2
            if d2 <= 64:
                sb.set(x, 0, z, rng.choices(
                    ["minecraft:blackstone", "minecraft:cobbled_deepslate", "minecraft:obsidian", "minecraft:magma"],
                    weights=[0.48, 0.32, 0.14, 0.06],
                )[0])
                sb.fill(x, 1, z, x, 11, z, "minecraft:air")

    # Broken vaulted rib arches sheltering the treasure vault!
    for x in range(17):
        for z in range(17):
            d2 = (x - cx) ** 2 + (z - cz) ** 2
            if 44 <= d2 <= 62:
                wall_h = rng.randint(4, 8)
                # Leave wide dramatic cavern opening facing south
                if z > cx + 3 and abs(x - cx) <= 4:
                    continue
                for y in range(1, wall_h):
                    sb.set(x, y, z, rng.choices(sc_blocks, weights=sc_weights)[0])

    # Vaulted stone ribs curving overhead
    for rx in (4, 8, 12):
        for y in range(1, 10):
            sb.set(rx, y, 2, "minecraft:polished_blackstone_bricks")
        for z in range(2, 14):
            arch_y = 10 - abs(z - 8) // 2
            if z < 11:
                sb.set(rx, arch_y, z, "minecraft:polished_blackstone_bricks")

    # Glittering Dragon Treasure Piles (Gold, Emerald, Ruby, Sapphire, Citrine!)
    hoard_blocks = [
        ("minecraft:gold_block", 0.36),
        ("minecraft:emerald_block", 0.22),
        (f"{NS}:ruby_block", 0.16),
        (f"{NS}:sapphire_block", 0.16),
        (f"{NS}:citrine_block", 0.10),
    ]
    hb, hw = zip(*hoard_blocks)
    for x in range(4, 13):
        for z in range(4, 11):
            d = ((x - cx) ** 2 + (z - 7) ** 2) ** 0.5
            if d <= 4.0:
                h = max(1, int(3.8 - d * 0.7) + rng.randint(0, 1))
                for y in range(1, h + 1):
                    sb.set(x, y, z, rng.choices(hb, weights=hw, k=1)[0])

    # Glowing Citrine accents & Obsidian throne pillars
    sb.set(cx, 4, 7, f"{NS}:citrine_cluster", {"minecraft:block_face": "up"})
    sb.set(5, 1, 12, "minecraft:crying_obsidian")
    sb.set(11, 1, 12, "minecraft:crying_obsidian")
    sb.set_lantern(5, 2, 12, soul=True)
    sb.set_lantern(11, 2, 12, soul=True)

    # 4 Royal Dragon Hoard Chests embedded around the treasure mound!
    sb.set_chest(6, 1, 10, "south", loot)
    sb.set_chest(10, 1, 10, "south", loot)
    sb.set_chest(4, 1, 7, "east", loot)
    sb.set_chest(12, 1, 7, "west", loot)
    return sb


def build_village_square() -> StructureBuilder:
    rng = random.Random(2001)
    sb = StructureBuilder(13, 9, 13, fill_void=True)
    # Cobblestone medieval market square
    sb.fill_weighted(0, 0, 0, 12, 0, 12, [
        ("minecraft:cobblestone", 0.55),
        ("minecraft:stone_bricks", 0.25),
        ("minecraft:gravel", 0.20),
    ], rng)
    sb.fill(0, 1, 0, 12, 8, 12, "minecraft:air")

    # Central Arched Medieval Stone Well (x=5..7, z=5..7)
    sb.fill(5, 1, 5, 7, 1, 7, "minecraft:stone_bricks")
    sb.set(6, 1, 6, "minecraft:water", {"liquid_depth": 0})
    sb.set(6, 0, 6, "minecraft:water", {"liquid_depth": 0})
    for wx, wz in [(5, 5), (7, 5), (5, 7), (7, 7)]:
        sb.set(wx, 2, wz, "minecraft:oak_fence")
        sb.set(wx, 3, wz, "minecraft:oak_fence")
    sb.fill(5, 4, 5, 7, 4, 7, "minecraft:spruce_planks")
    sb.set(6, 5, 6, "minecraft:spruce_slab", {"minecraft:vertical_half": "bottom"})
    sb.set_lantern(6, 3, 6, hanging=True)

    # Two Medieval Market Stalls (North-West & North-East)
    for sx, awning1, awning2 in [(1, "minecraft:red_wool", "minecraft:white_wool"),
                                 (9, "minecraft:blue_wool", "minecraft:yellow_wool")]:
        sb.fill(sx, 1, 1, sx + 2, 1, 2, "minecraft:oak_planks")
        sb.set(sx, 2, 1, "minecraft:oak_fence")
        sb.set(sx + 2, 2, 1, "minecraft:oak_fence")
        sb.set(sx, 2, 2, "minecraft:oak_fence")
        sb.set(sx + 2, 2, 2, "minecraft:oak_fence")
        for dx in range(3):
            col = awning1 if dx % 2 == 0 else awning2
            sb.set(sx + dx, 3, 1, col)
            sb.set(sx + dx, 3, 2, col)

    # Corner Medieval Lamp Posts
    for lx, lz in [(1, 11), (11, 11)]:
        sb.set(lx, 1, lz, "minecraft:stone_bricks")
        sb.fill(lx, 2, lz, lx, 4, lz, "minecraft:dark_oak_fence")
        sb.set(lx, 5, lz, f"{NS}:citrine_lantern")
    return sb


def build_village_house() -> StructureBuilder:
    """Authentic European Half-Timbered Tudor Medieval House."""
    rng = random.Random(2002)
    sb = StructureBuilder(11, 11, 11, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    # Cobblestone ground story (x=1..9, z=1..9, y=0..4)
    sb.fill_weighted(1, 0, 1, 9, 0, 9, COB_WALL, rng)
    sb.fill(0, 1, 0, 10, 10, 10, "minecraft:air")
    sb.hollow_box(1, 1, 1, 9, 4, 9, COB_WALL, rng, fill_air=True)
    # Corner oak timber posts
    for px in (1, 9):
        for pz in (1, 9):
            sb.fill(px, 1, pz, px, 4, pz, "minecraft:dark_oak_log", {"pillar_axis": "y"})
    sb.fill(2, 0, 2, 8, 0, 8, "minecraft:oak_planks")

    # Overhanging Half-Timbered Second Story (x=0..10, z=1..9, y=5..7)
    sb.fill(1, 4, 2, 9, 4, 8, "minecraft:oak_planks")
    for y in range(5, 8):
        for x in range(11):
            for z in range(1, 10):
                if x in (0, 10) or z in (1, 9):
                    is_beam = (x in (0, 5, 10) or z in (1, 5, 9) or y == 5)
                    if is_beam:
                        sb.set_log(x, y, z, "minecraft:dark_oak_log", "y")
                    else:
                        sb.set(x, y, z, "minecraft:white_terracotta")

    # Steeply Pitched Spruce Gable Roof (y=8..10)
    for step in range(4):
        ry = 7 + step
        z_south = 10 - step
        z_north = 0 + step
        if ry <= 10:
            for x in range(0, 11):
                if z_north <= z_south:
                    sb.set_stairs(x, ry, z_north, "minecraft:spruce_stairs", 2)
                    sb.set_stairs(x, ry, z_south, "minecraft:spruce_stairs", 3)
                    # Gable end fill
                    if x in (0, 10) and step > 0:
                        for gz in range(z_north + 1, z_south):
                            sb.set(x, ry, gz, "minecraft:white_terracotta")
    sb.fill(0, 10, 4, 10, 10, 6, "minecraft:spruce_planks")

    # Stone Chimney
    sb.fill(8, 1, 2, 8, 10, 2, "minecraft:bricks")

    # Doorway & Windows
    sb.fill(5, 1, 9, 5, 2, 9, "minecraft:air")
    sb.set_lantern(4, 3, 10)
    sb.set_lantern(6, 3, 10)
    for wx in (3, 7):
        sb.set(wx, 2, 9, "minecraft:glass_pane")
        sb.set(wx, 6, 9, "minecraft:glass_pane")
        sb.set(wx, 6, 1, "minecraft:glass_pane")

    # Cozy interior
    sb.set(2, 1, 2, "minecraft:crafting_table")
    sb.set(3, 1, 2, "minecraft:bookshelf")
    sb.set(7, 1, 2, "minecraft:cauldron")
    sb.set_chest(2, 1, 7, "east", loot)
    return sb


def build_village_tavern() -> StructureBuilder:
    """Two-Story Medieval Inn & Tavern."""
    rng = random.Random(2003)
    sb = StructureBuilder(15, 12, 13, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    sb.fill_weighted(1, 0, 1, 13, 0, 11, COB_WALL, rng)
    sb.fill(0, 1, 0, 14, 11, 12, "minecraft:air")
    sb.hollow_box(1, 1, 1, 13, 4, 11, COB_WALL, rng, fill_air=True)
    sb.fill(2, 0, 2, 12, 0, 10, "minecraft:spruce_planks")

    # Half-timbered upper floor (y=5..8)
    sb.fill(2, 5, 2, 12, 5, 10, "minecraft:oak_planks")
    for y in range(5, 9):
        for x in range(0, 15):
            for z in range(1, 12):
                if x in (0, 14) or z in (1, 11):
                    if x in (0, 4, 7, 10, 14) or z in (1, 6, 11) or y == 5:
                        sb.set_log(x, y, z, "minecraft:dark_oak_log", "y")
                    else:
                        sb.set(x, y, z, "minecraft:white_terracotta")

    # Pitched roof (y=8..11)
    for step in range(4):
        ry = 8 + step
        zn = 0 + step
        zs = 12 - step
        for x in range(0, 15):
            sb.set_stairs(x, ry, zn, "minecraft:dark_oak_stairs", 2)
            sb.set_stairs(x, ry, zs, "minecraft:dark_oak_stairs", 3)
            if x in (0, 14) and step > 0:
                for gz in range(zn + 1, zs):
                    sb.set(x, ry, gz, "minecraft:white_terracotta")
    sb.fill(0, 11, 4, 14, 11, 8, "minecraft:dark_oak_planks")

    # Double Front Door + Hanging Tavern Sign!
    sb.fill(6, 1, 11, 8, 3, 11, "minecraft:air")
    sb.set(10, 3, 12, "minecraft:dark_oak_fence")
    sb.set_lantern(10, 2, 12, hanging=True)
    for wx in (3, 11):
        sb.fill(wx, 2, 11, wx + 1, 3, 11, "minecraft:glass_pane")
        sb.fill(wx, 6, 11, wx + 1, 7, 11, "minecraft:glass_pane")

    # Taproom bar counter & dining tables
    sb.fill(2, 1, 3, 6, 1, 3, "minecraft:dark_oak_planks")
    sb.set(2, 2, 2, "minecraft:cauldron")
    sb.fill(9, 1, 4, 11, 1, 5, "minecraft:oak_planks")
    sb.fill(9, 1, 7, 11, 1, 8, "minecraft:oak_planks")
    sb.set(7, 4, 6, f"{NS}:citrine_lantern")
    # Stairs to inn rooms
    for s in range(4):
        sb.set_stairs(2, 1 + s, 9 - s, "minecraft:oak_stairs", 3)
        sb.set(2, 5, 9 - s, "minecraft:air")

    # 2 Tavern Loot Chests
    sb.set_chest(4, 1, 2, "south", loot)
    sb.set_chest(12, 6, 2, "south", loot)
    return sb


def build_village_blacksmith() -> StructureBuilder:
    """Medieval Village Forge & Armorer."""
    rng = random.Random(2004)
    sb = StructureBuilder(13, 10, 11, fill_void=True)
    loot = f"loot_tables/{NS}/chests/blacksmith_loot.json"

    sb.fill_weighted(0, 0, 0, 12, 0, 10, COB_WALL, rng)
    sb.fill(0, 1, 0, 12, 9, 10, "minecraft:air")

    # Open Covered Forge Porch (west x=1..6, z=1..9) + Enclosed Workshop (east x=6..11, z=1..9)
    sb.hollow_box(6, 1, 1, 11, 5, 9, COB_WALL, rng, fill_air=True)
    sb.fill(6, 1, 5, 6, 3, 6, "minecraft:air")  # Workshop door

    # Porch timber pillars
    for pz in (1, 5, 9):
        sb.fill(1, 1, pz, 1, 5, pz, "minecraft:dark_oak_log", {"pillar_axis": "y"})

    # Sloped Forge Roof
    for step in range(4):
        ry = 5 + step
        for x in range(0, 13):
            sb.set_stairs(x, ry, step, "minecraft:deepslate_brick_stairs", 2)
            sb.set_stairs(x, ry, 10 - step, "minecraft:deepslate_brick_stairs", 3)
    sb.fill(0, 8, 4, 12, 8, 6, "minecraft:deepslate_tiles")

    # Glowing Lava Hearth & Chimney (x=2..4, z=2..3)
    sb.fill(2, 1, 1, 4, 4, 3, "minecraft:bricks")
    sb.set(3, 1, 2, "minecraft:lava", {"liquid_depth": 0})
    sb.set(3, 2, 2, "minecraft:air")
    sb.set(3, 2, 3, "minecraft:iron_bars")
    sb.fill(3, 5, 2, 3, 9, 2, "minecraft:bricks")

    # Smithing equipment & bronze ingot stacks
    sb.set(3, 1, 6, "minecraft:smithing_table")
    sb.set(4, 1, 6, "minecraft:cauldron")
    sb.set(2, 1, 8, f"{NS}:bronze_block")
    sb.set(3, 1, 8, "minecraft:iron_block")
    sb.set_lantern(1, 4, 5)
    sb.set_lantern(8, 4, 5, hanging=True)

    # 2 Blacksmith Chests
    sb.set_chest(10, 1, 2, "west", loot)
    sb.set_chest(10, 1, 8, "west", loot)
    return sb


def build_village_farm() -> StructureBuilder:
    """Walled Medieval Seasonal Crop Farm Plot."""
    rng = random.Random(2005)
    sb = StructureBuilder(11, 5, 11, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    sb.fill(0, 0, 0, 10, 0, 10, "minecraft:dirt")
    sb.fill(0, 1, 0, 10, 4, 10, "minecraft:air")

    # Stone border wall & oak corner posts
    for i in range(11):
        sb.set(i, 1, 0, "minecraft:cobblestone")
        sb.set(i, 1, 10, "minecraft:cobblestone")
        sb.set(0, 1, i, "minecraft:cobblestone")
        sb.set(10, 1, i, "minecraft:cobblestone")
    sb.set(5, 1, 10, "minecraft:air")  # Farm entrance gap
    for cx, cz in [(0, 0), (10, 0), (0, 10), (10, 10)]:
        sb.set(cx, 2, cz, "minecraft:oak_fence")
        sb.set_lantern(cx, 3, cz)

    # Central irrigation channel + 4 quadrants of custom seasonal crops!
    sb.fill(5, 0, 1, 5, 0, 9, "minecraft:water", {"liquid_depth": 0})
    quadrants = [
        (1, 4, 1, 4, f"{NS}:strawberry_crop"),
        (6, 9, 1, 4, f"{NS}:corn_crop"),
        (1, 4, 6, 9, f"{NS}:turnip_crop"),
        (6, 9, 6, 9, f"{NS}:frostberry_crop"),
    ]
    for x1, x2, z1, z2, crop_id in quadrants:
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                sb.set(x, 0, z, "minecraft:farmland", {"moisturized_amount": NBTInt(7)})
                sb.set(x, 1, z, crop_id, {f"{NS}:growth": NBTInt(rng.randint(2, 5))})

    sb.set(5, 1, 1, "minecraft:composter")
    sb.set_chest(5, 1, 2, "south", loot)
    return sb


def build_structure_loot_tables() -> None:
    def wjson(name: str, data: dict) -> None:
        p = BP / "loot_tables" / NS / "chests" / f"{name}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    # 1. Castle Loot
    wjson("castle_loot", {
        "pools": [
            {
                "rolls": {"min": 4, "max": 7},
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": "minecraft:iron_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 3, "max": 7}}]},
                    {"type": "item", "name": "minecraft:emerald", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:ruby", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    {"type": "item", "name": f"{NS}:sapphire", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    {"type": "item", "name": "minecraft:gold_ingot", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:turnip_stew", "weight": 5},
                    {"type": "item", "name": "minecraft:bread", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                ],
            },
            {
                "rolls": {"min": 1, "max": 2},
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_chestplate", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_helmet", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_halberd", "weight": 4},
                    {"type": "item", "name": f"{NS}:iron_warhammer", "weight": 4},
                    {"type": "item", "name": f"{NS}:emerald_greatsword", "weight": 3},
                    {"type": "item", "name": f"{NS}:ruby_dagger", "weight": 2},
                    {"type": "item", "name": f"{NS}:sapphire_sword", "weight": 2},
                    {"type": "item", "name": f"{NS}:wayfinder_compass", "weight": 2},
                ],
            },
        ]
    })

    # 2. Keep Loot
    wjson("keep_loot", {
        "pools": [
            {
                "rolls": {"min": 3, "max": 6},
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": "minecraft:iron_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": "minecraft:emerald", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:ruby", "weight": 3, "functions": [{"function": "set_count", "count": {"min": 1, "max": 2}}]},
                    {"type": "item", "name": "minecraft:arrow", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 8, "max": 20}}]},
                    {"type": "item", "name": f"{NS}:roasted_corn", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                ],
            },
            {
                "rolls": 1,
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_battleaxe", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_warhammer", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_leggings", "weight": 3},
                    {"type": "item", "name": f"{NS}:emerald_helmet", "weight": 3},
                    {"type": "item", "name": f"{NS}:iron_halberd", "weight": 4},
                    {"type": "item", "name": f"{NS}:season_sundial", "weight": 2},
                ],
            },
        ]
    })

    # 3. Wizard Tower Loot
    wjson("wizard_tower_loot", {
        "pools": [
            {
                "rolls": {"min": 4, "max": 7},
                "entries": [
                    {"type": "item", "name": f"{NS}:citrine_shard", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:quartz_crystal", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:sapphire", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 1, "max": 4}}]},
                    {"type": "item", "name": f"{NS}:ruby", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    {"type": "item", "name": "minecraft:lapis_lazuli", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 4, "max": 10}}]},
                    {"type": "item", "name": "minecraft:experience_bottle", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:frostberry_tart", "weight": 4},
                ],
            },
            {
                "rolls": 1,
                "entries": [
                    {"type": "item", "name": f"{NS}:citrine_staff", "weight": 4},
                    {"type": "item", "name": f"{NS}:sapphire_staff", "weight": 3},
                    {"type": "item", "name": f"{NS}:ruby_staff", "weight": 3},
                    {"type": "item", "name": f"{NS}:sapphire_helmet", "weight": 2},
                    {"type": "item", "name": f"{NS}:season_sundial", "weight": 3},
                ],
            },
        ]
    })

    # 4. Dungeon Loot
    wjson("dungeon_loot", {
        "pools": [
            {
                "rolls": {"min": 4, "max": 7},
                "entries": [
                    {"type": "item", "name": f"{NS}:ruby", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 4}}]},
                    {"type": "item", "name": f"{NS}:sapphire", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 4}}]},
                    {"type": "item", "name": "minecraft:emerald", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 3, "max": 8}}]},
                    {"type": "item", "name": f"{NS}:bronze_ingot", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 3, "max": 7}}]},
                    {"type": "item", "name": "minecraft:diamond", "weight": 3, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    {"type": "item", "name": "minecraft:golden_apple", "weight": 3},
                    {"type": "item", "name": f"{NS}:citrine_shard", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                ],
            },
            {
                "rolls": {"min": 1, "max": 2},
                "entries": [
                    {"type": "item", "name": f"{NS}:diamond_warhammer", "weight": 3},
                    {"type": "item", "name": f"{NS}:ruby_battleaxe", "weight": 3},
                    {"type": "item", "name": f"{NS}:sapphire_halberd", "weight": 3},
                    {"type": "item", "name": f"{NS}:emerald_chestplate", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_boots", "weight": 5},
                    {"type": "item", "name": f"{NS}:ruby_dagger", "weight": 3},
                ],
            },
        ]
    })

    # 5. Dragon Hoard Loot (Top-Tier Epic Treasure!)
    wjson("dragon_hoard_loot", {
        "pools": [
            {
                "rolls": {"min": 5, "max": 8},
                "entries": [
                    {"type": "item", "name": "minecraft:gold_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 6, "max": 16}}]},
                    {"type": "item", "name": "minecraft:emerald", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 4, "max": 12}}]},
                    {"type": "item", "name": f"{NS}:ruby", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": f"{NS}:sapphire", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": "minecraft:diamond", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:dragon_scale", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    {"type": "item", "name": "minecraft:golden_apple", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 2}}]},
                    {"type": "item", "name": f"{NS}:citrine_shard", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 3, "max": 8}}]},
                ],
            },
            {
                "rolls": {"min": 1, "max": 2},
                "entries": [
                    {"type": "item", "name": f"{NS}:ruby_greatsword", "weight": 4},
                    {"type": "item", "name": f"{NS}:sapphire_halberd", "weight": 4},
                    {"type": "item", "name": f"{NS}:ruby_chestplate", "weight": 3},
                    {"type": "item", "name": f"{NS}:sapphire_chestplate", "weight": 3},
                    {"type": "item", "name": f"{NS}:ruby_warhammer", "weight": 3},
                    {"type": "item", "name": f"{NS}:ruby_staff", "weight": 3},
                    {"type": "item", "name": f"{NS}:sapphire_staff", "weight": 3},
                    {"type": "item", "name": f"{NS}:dragonbane_greatsword", "weight": 1},
                ],
            },
        ]
    })

    # 6. Medieval Village & Blacksmith Loot
    wjson("village_loot", {
        "pools": [
            {
                "rolls": {"min": 3, "max": 6},
                "entries": [
                    {"type": "item", "name": f"{NS}:strawberry_seeds", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:corn_seeds", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:turnip_seeds", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:frostberry_seeds", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:strawberry_pie", "weight": 4},
                    {"type": "item", "name": f"{NS}:turnip_stew", "weight": 4},
                    {"type": "item", "name": f"{NS}:roasted_corn", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 4}}]},
                    {"type": "item", "name": "minecraft:emerald", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": "minecraft:bread", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 2, "max": 5}}]},
                    {"type": "item", "name": f"{NS}:season_sundial", "weight": 2},
                ],
            }
        ]
    })

    wjson("blacksmith_loot", {
        "pools": [
            {
                "rolls": {"min": 3, "max": 6},
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_ingot", "weight": 9, "functions": [{"function": "set_count", "count": {"min": 3, "max": 8}}]},
                    {"type": "item", "name": f"{NS}:raw_bronze_blend", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 3, "max": 6}}]},
                    {"type": "item", "name": "minecraft:iron_ingot", "weight": 8, "functions": [{"function": "set_count", "count": {"min": 2, "max": 6}}]},
                    {"type": "item", "name": "minecraft:copper_ingot", "weight": 7, "functions": [{"function": "set_count", "count": {"min": 4, "max": 10}}]},
                    {"type": "item", "name": "minecraft:coal", "weight": 6, "functions": [{"function": "set_count", "count": {"min": 6, "max": 14}}]},
                ],
            },
            {
                "rolls": 1,
                "entries": [
                    {"type": "item", "name": f"{NS}:bronze_pickaxe", "weight": 5},
                    {"type": "item", "name": f"{NS}:bronze_sword", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_helmet", "weight": 4},
                    {"type": "item", "name": f"{NS}:bronze_boots", "weight": 4},
                    {"type": "item", "name": f"{NS}:iron_battleaxe", "weight": 4},
                    {"type": "item", "name": f"{NS}:iron_dagger", "weight": 4},
                ],
            },
        ]
    })


def main() -> None:
    struct_dir = BP / "structures" / NS
    builders = {
        "castle": build_castle,
        "keep": build_keep,
        "wizard_tower": build_wizard_tower,
        "dungeon_entrance": build_dungeon_entrance,
        "dungeon": build_dungeon,
        "dragon_hoard": build_dragon_hoard,
        "village_square": build_village_square,
        "village_house": build_village_house,
        "village_tavern": build_village_tavern,
        "village_blacksmith": build_village_blacksmith,
        "village_farm": build_village_farm,
    }
    for name, fn in builders.items():
        sb = fn()
        out = struct_dir / f"{name}.mcstructure"
        sb.save(out)
        print(f"  wrote {out.name}: size={sb.sx}x{sb.sy}x{sb.sz}, palette={len(sb.palette)}, block_entities={len(sb.block_entities)}, bytes={out.stat().st_size}")

    build_structure_loot_tables()
    print(f"Generated {len(builders)} .mcstructure files and {len(list((BP / 'loot_tables' / NS / 'chests').glob('*.json')))} chest loot tables.")


if __name__ == "__main__":
    main()
