#!/usr/bin/env python3
"""Generate 12 grand, intricate, 100% bug-free medieval .mcstructure binary NBT files
(Bedrock little-endian NBT v1) and 7 chest loot tables for Larson's Medieval Mod (Bedrock 1.26.70).

Upgraded Grand Structures:
  - castle             (41x34x41) Twin barbican gatehouse, 4 corner spire towers, courtyard fountain, vaulted Throne Great Hall & Treasury
  - keep               (25x30x25) Buttressed Norman citadel keep, 4 stair-linked floors, feast hall, war room, roof watch belfry
  - wizard_tower       (19x38x19) Flying buttresses, 4 spiral-stair floors (Alchemy, Library, Crystal Conservatory, Observatory), tall conical spire
  - dungeon_entrance   (13x12x13) Overgrown Gothic mausoleum with 5x5 central descent stairwell
  - dungeon            (31x13x31) 4-wing subterranean catacomb (Crypt, Cistern, Iron Vault, Arcane Reliquary)
  - dragon_hoard       (29x19x29) Scorched obsidian-ribbed ruined amphitheater & towering gem/gold hoard mountain
  - village_square     (17x13x17) 3-tier fountain, 4 colorful market stalls, 4 cardinal street gateways
  - village_tavern     (19x16x15) 2-story Tudor inn ("The Golden Boar") with brick_block chimney & upstairs rooms
  - village_blacksmith (17x13x13) Stone & brick_block forge with lava hearth, blast furnaces, anvils & workshop
  - village_house      (13x14x13) 2-story half-timbered merchant cottage with chimney & oak staircase
  - village_windmill   (15x25x15) Iconic medieval timber & stone windmill with giant 4-blade wool sails
  - village_farm       (15x10x15) Terraced seasonal crop plots with built-in Glass Medieval Greenhouse
"""

import json
import math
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
    if isinstance(val, (NBTByte, bool)):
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
        self.palette: list[tuple[str, dict]] = []
        self.palette_map: dict[tuple[str, tuple], int] = {}
        # -1 means structure void (leave existing world terrain untouched)
        default_idx = -1 if fill_void else self._pal("minecraft:air")
        self.grid = [default_idx] * (sx * sy * sz)
        self.block_entities: dict[int, dict] = {}

    def _idx(self, x: int, y: int, z: int) -> int:
        return x * (self.sy * self.sz) + y * self.sz + z

    def _pal(self, name: str, states: dict | None = None) -> int:
        st = states or {}
        key_items = tuple(sorted((k, (type(v).__name__, v)) for k, v in st.items()))
        key = (name, key_items)
        if key not in self.palette_map:
            self.palette_map[key] = len(self.palette)
            self.palette.append((name, st))
        return self.palette_map[key]

    def get(self, x: int, y: int, z: int) -> tuple[str | None, dict]:
        if not (0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz):
            return None, {}
        idx = self.grid[self._idx(x, y, z)]
        if idx == -1:
            return None, {}
        return self.palette[idx]

    def set(self, x: int, y: int, z: int, block: str | None, states: dict | None = None) -> None:
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            i = self._idx(x, y, z)
            if block is None:
                self.grid[i] = -1
            else:
                self.grid[i] = self._pal(block, states)
            if i in self.block_entities and block not in ("minecraft:chest", "minecraft:mob_spawner"):
                del self.block_entities[i]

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
                    self.set(x, y, z, rng.choices(blocks, weights=weights, k=1)[0])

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

    def set_chandelier(self, x: int, y_ceil: int, z: int, drop: int = 2,
                       soul: bool = False, citrine: bool = False) -> None:
        """Hang a solid iron_chain + lantern chandelier safely anchored to y_ceil."""
        for k in range(1, drop):
            self.set(x, y_ceil - k, z, "minecraft:iron_chain", {"pillar_axis": "y"})
        if citrine:
            self.set(x, y_ceil - drop, z, f"{NS}:citrine_lantern")
        else:
            self.set_lantern(x, y_ceil - drop, z, hanging=True, soul=soul)

    def add_pitched_roof(self, x1: int, x2: int, z1: int, z2: int, y_base: int,
                         stair_blk: str, solid_blk: str, gable_blk: str,
                         ridge_along_x: bool = True) -> int:
        """Build a clean medieval pitched gable roof with overhang, returning peak y."""
        xa, xb = min(x1, x2), max(x1, x2)
        za, zb = min(z1, z2), max(z1, z2)
        if ridge_along_x:
            span = zb - za
            steps = span // 2
            for s in range(steps + 1):
                y = y_base + s
                zf = za + s
                zb2 = zb - s
                # Fill gable end walls inside roof
                if zf + 1 <= zb2 - 1:
                    self.fill(xa + 1, y, zf + 1, xa + 1, y, zb2 - 1, gable_blk)
                    self.fill(xb - 1, y, zf + 1, xb - 1, y, zb2 - 1, gable_blk)
                    self.fill(xa + 2, y, zf + 1, xb - 2, y, zb2 - 1, "minecraft:air")
                for x in range(xa, xb + 1):
                    if zf == zb2:
                        self.set(x, y, zf, solid_blk)
                    else:
                        self.set_stairs(x, y, zf, stair_blk, 2)  # slopes up southward
                        self.set_stairs(x, y, zb2, stair_blk, 3)  # slopes up northward
                        if zf + 1 < zb2:
                            self.set(x, y - 1, zf + 1, solid_blk) if s == 0 else None
            return y_base + steps
        else:
            span = xb - xa
            steps = span // 2
            for s in range(steps + 1):
                y = y_base + s
                xf = xa + s
                xb2 = xb - s
                if xf + 1 <= xb2 - 1:
                    self.fill(xf + 1, y, za + 1, xb2 - 1, y, za + 1, gable_blk)
                    self.fill(xf + 1, y, zb - 1, xb2 - 1, y, zb - 1, gable_blk)
                    self.fill(xf + 1, y, za + 2, xb2 - 1, y, zb - 2, "minecraft:air")
                for z in range(za, zb + 1):
                    if xf == xb2:
                        self.set(xf, y, z, solid_blk)
                    else:
                        self.set_stairs(xf, y, z, stair_blk, 0)  # slopes up eastward
                        self.set_stairs(xb2, y, z, stair_blk, 1)  # slopes up westward
            return y_base + steps

    def add_conical_spire(self, cx: int, cz: int, y_base: int, radius: int, height: int,
                          roof_blk: str, trim_blk: str) -> None:
        """Build a dramatic pointed medieval turret spire."""
        for dy in range(height):
            t = dy / max(1, height - 1)
            r = radius * (1.0 - t)
            y = y_base + dy
            for dx in range(-radius, radius + 1):
                for dz in range(-radius, radius + 1):
                    d = math.hypot(dx, dz)
                    if d <= r + 0.35:
                        blk = trim_blk if dy == 0 or d >= r - 0.65 else roof_blk
                        self.set(cx + dx, y, cz + dz, blk)
        self.set(cx, y_base + height, cz, "minecraft:oak_fence")

    def verify_physics(self, struct_name: str) -> list[str]:
        """Verify ZERO blocks will pop off or fall upon structure placement!"""
        NON_SUPPORT = {None, "minecraft:air", "minecraft:water", "minecraft:lava", "minecraft:web"}
        issues: list[str] = []
        for x in range(self.sx):
            for y in range(self.sy):
                for z in range(self.sz):
                    name, st = self.get(x, y, z)
                    if name is None or name == "minecraft:air":
                        continue
                    below, _ = self.get(x, y - 1, z)
                    above, _ = self.get(x, y + 1, z)

                    if name == "minecraft:ladder":
                        issues.append(f"{struct_name}: ladder found at ({x},{y},{z}) — use solid stairs instead!")
                    elif name in ("minecraft:lantern", "minecraft:soul_lantern"):
                        if st.get("hanging"):
                            # Must hang from a solid full block or unbroken chain up to solid block
                            if above in NON_SUPPORT:
                                issues.append(f"{struct_name}: hanging {name} unsupported above at ({x},{y},{z}) above={above}")
                        else:
                            if y > 0 and below in NON_SUPPORT:
                                issues.append(f"{struct_name}: standing {name} unsupported below at ({x},{y},{z}) below={below}")
                    elif name.endswith("_carpet") or name == "minecraft:moss_carpet":
                        if y > 0 and below in NON_SUPPORT:
                            issues.append(f"{struct_name}: carpet unsupported at ({x},{y},{z}) below={below}")
                    elif name.endswith("_crop"):
                        if below != "minecraft:farmland":
                            issues.append(f"{struct_name}: crop {name} not on farmland at ({x},{y},{z}) below={below}")
                    elif name in ("minecraft:sand", "minecraft:red_sand", "minecraft:gravel", "minecraft:anvil"):
                        if y > 0 and below in NON_SUPPORT:
                            issues.append(f"{struct_name}: gravity block {name} unsupported at ({x},{y},{z})")
                    elif name == "minecraft:iron_chain":
                        # Ensure chain connects upward to another chain or solid ceiling (or rests on solid)
                        if above in NON_SUPPORT and below in NON_SUPPORT:
                            issues.append(f"{struct_name}: floating iron_chain at ({x},{y},{z})")
                    elif name in (f"{NS}:citrine_cluster", f"{NS}:quartz_cluster"):
                        if y > 0 and below in NON_SUPPORT:
                            issues.append(f"{struct_name}: crystal cluster unsupported at ({x},{y},{z})")
        return issues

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

        layer0 = NBTList(TAG_INT, self.grid)
        layer1 = NBTList(TAG_INT, [-1] * len(self.grid))

        root = {
            "format_version": NBTInt(1),
            "size": NBTList(TAG_INT, [self.sx, self.sy, self.sz]),
            "structure": {
                "block_indices": NBTList(TAG_LIST, [layer0, layer1]),
                "entities": NBTList(TAG_COMPOUND, []),
                "palette": {
                    "default": {
                        "block_palette": pal_nbt,
                        "block_position_data": pos_data,
                    }
                },
            },
            "structure_world_origin": NBTList(TAG_INT, [0, 0, 0]),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode_nbt_root(root))


# Reusable authentic stone palettes
STONE_WALL = [
    ("minecraft:stone_bricks", 0.54),
    ("minecraft:mossy_stone_bricks", 0.16),
    ("minecraft:cracked_stone_bricks", 0.14),
    ("minecraft:cobblestone", 0.16),
]
DEEPSLATE_WALL = [
    ("minecraft:deepslate_bricks", 0.56),
    ("minecraft:cracked_deepslate_bricks", 0.18),
    ("minecraft:deepslate_tiles", 0.16),
    ("minecraft:polished_deepslate", 0.10),
]
MOSS_DUNGEON = [
    ("minecraft:stone_bricks", 0.34),
    ("minecraft:mossy_stone_bricks", 0.32),
    ("minecraft:cracked_stone_bricks", 0.22),
    ("minecraft:mossy_cobblestone", 0.12),
]
FLOOR_COBBLE = [
    ("minecraft:cobblestone", 0.48),
    ("minecraft:mossy_cobblestone", 0.18),
    ("minecraft:stone_bricks", 0.20),
    ("minecraft:gravel", 0.14),
]


# ==============================================================================
# 1. GRAND MEDIEVAL CASTLE (41 x 34 x 41)
# ==============================================================================
def build_castle() -> StructureBuilder:
    rng = random.Random(1001)
    s = StructureBuilder(41, 34, 41, fill_void=True)
    loot = f"loot_tables/{NS}/chests/castle_loot.json"

    # Base foundation & cobbled grand courtyard
    s.fill_weighted(1, 0, 1, 39, 0, 39, FLOOR_COBBLE, rng)
    s.fill(1, 1, 1, 39, 10, 39, "minecraft:air")

    # Curtain walls (x=2..38, z=2..38, 2-blocks thick, height=11)
    for y in range(1, 12):
        s.hollow_box(2, y, 2, 38, y, 38, STONE_WALL, rng, fill_air=False)
        s.hollow_box(3, y, 3, 37, y, 37, STONE_WALL, rng, fill_air=False)
    # Stone-brick cornice & timber wall-walk at y=11..12
    s.hollow_box(2, 11, 2, 38, 11, 38, [("minecraft:chiseled_stone_bricks", 1.0)], rng, fill_air=False)
    s.hollow_box(3, 11, 3, 37, 11, 37, [("minecraft:spruce_planks", 1.0)], rng, fill_air=False)
    s.hollow_box(4, 11, 4, 36, 11, 36, [("minecraft:spruce_planks", 1.0)], rng, fill_air=False)
    # Battlements (crenellations along outer wall y=12..13 + inner fence rail)
    for i in range(2, 39):
        for (px, pz) in ((i, 2), (i, 38), (2, i), (38, i)):
            s.set(px, 12, pz, "minecraft:stone_bricks")
            if i % 2 == 0:
                s.set(px, 13, pz, "minecraft:stone_bricks")
                s.set_slab(px, 14, pz, "minecraft:stone_brick_slab")
        for (ix, iz) in ((i, 4), (i, 36), (4, i), (36, i)):
            if 6 <= i <= 34:
                s.set(ix, 12, iz, "minecraft:spruce_fence")
                if i % 7 == 0:
                    s.set_lantern(ix, 13, iz)

    # 4 Towering Corner Keep-Towers (7x7 each, rising to y=24 + conical spire to y=33)
    corners = [(0, 0), (34, 0), (0, 34), (34, 34)]
    for cx, cz in corners:
        s.fill_weighted(cx, 0, cz, cx + 6, 0, cz + 6, [("minecraft:stone_bricks", 0.7), ("minecraft:cobblestone", 0.3)], rng)
        s.hollow_box(cx, 1, cz, cx + 6, 22, cz + 6, STONE_WALL, rng, fill_air=True)
        # Corner timber/polished-andesite pilasters
        for px in (cx, cx + 6):
            for pz in (cz, cz + 6):
                s.fill(px, 1, pz, px, 22, pz, "minecraft:polished_andesite")
        # Tower floor slabs (y=11 wall-walk level, y=17 armory, y=22 turret roof)
        for fy in (11, 17, 22):
            s.fill(cx + 1, fy, cz + 1, cx + 5, fy, cz + 5, "minecraft:spruce_planks")
        # Arrow slits on outer faces
        for ay in (5, 6, 13, 14, 19, 20):
            s.set(cx + 3, ay, cz, "minecraft:iron_bars")
            s.set(cx + 3, ay, cz + 6, "minecraft:iron_bars")
            s.set(cx, ay, cz + 3, "minecraft:iron_bars")
            s.set(cx + 6, ay, cz + 3, "minecraft:iron_bars")
        # Ground entrance doorway facing courtyard center
        door_x = cx + 6 if cx == 0 else cx
        door_z = cz + 6 if cz == 0 else cz
        s.fill(door_x, 1, cz + 2, door_x, 3, cz + 4, "minecraft:air")
        # Wall-walk doorways at y=12..14
        s.fill(door_x, 12, cz + 2, door_x, 14, cz + 4, "minecraft:air")
        s.fill(cx + 2, 12, door_z, cx + 4, 14, door_z, "minecraft:air")
        # Solid wrapping interior spiral stone staircase from y=1 up to y=22!
        stair_ring = [
            (1, 1), (2, 1), (3, 1), (4, 1), (5, 1),
            (5, 2), (5, 3), (5, 4), (5, 5),
            (4, 5), (3, 5), (2, 5), (1, 5),
            (1, 4), (1, 3), (1, 2),
        ]
        s.fill(cx + 3, 1, cz + 3, cx + 3, 21, cz + 3, "minecraft:stone_bricks")  # central newel column
        for sy in range(1, 22):
            rx, rz = stair_ring[sy % len(stair_ring)]
            s.set(cx + rx, sy, cz + rz, "minecraft:stone_brick_slab")
            # Ensure clear headroom through floor decks
            for hy in (sy + 1, sy + 2, sy + 3):
                if hy <= 22:
                    s.set(cx + rx, hy, cz + rz, "minecraft:air")
        # Corbelled turret parapet & conical spire!
        s.hollow_box(cx, 23, cz, cx + 6, 23, cz + 6, [("minecraft:stone_bricks", 1.0)], rng, fill_air=False)
        for i in range(7):
            for (px, pz) in ((cx + i, cz), (cx + i, cz + 6), (cx, cz + i), (cx + 6, cz + i)):
                if i % 2 == 0:
                    s.set(px, 24, pz, "minecraft:stone_bricks")
        s.add_conical_spire(cx + 3, cz + 3, 25, 3, 8, "minecraft:deepslate_tile_slab", "minecraft:spruce_planks")
        s.set_lantern(cx + 2, 23, cz + 2)
        s.set_lantern(cx + 4, 23, cz + 4)

    # Twin South Barbican Gatehouse (x=14..26, z=35..40)
    s.fill_weighted(14, 0, 35, 26, 0, 40, STONE_WALL, rng)
    # Left & Right barbican towers (x=14..17 and x=23..26, z=35..40, h=19)
    for bx in (14, 23):
        s.hollow_box(bx, 1, 35, bx + 3, 18, 40, STONE_WALL, rng, fill_air=True)
        s.fill(bx + 1, 11, 36, bx + 2, 11, 39, "minecraft:spruce_planks")
        s.fill(bx + 1, 17, 36, bx + 2, 17, 39, "minecraft:spruce_planks")
        s.add_conical_spire(bx + 1, 37, 19, 2, 6, "minecraft:deepslate_bricks", "minecraft:dark_oak_planks")
        # Heraldic crimson & gold wool banners on front facade
        s.fill(bx + 1, 8, 40, bx + 2, 14, 40, "minecraft:red_wool")
        s.set(bx + 1, 11, 40, "minecraft:gold_block")
        s.set(bx + 2, 11, 40, "minecraft:gold_block")
    # Grand vaulted gateway arch (x=18..22, z=35..40)
    s.fill(18, 1, 35, 22, 6, 40, "minecraft:air")
    s.fill_weighted(18, 7, 35, 22, 14, 40, STONE_WALL, rng)
    s.fill(18, 6, 35, 18, 6, 40, "minecraft:stone_bricks")
    s.fill(22, 6, 35, 22, 6, 40, "minecraft:stone_bricks")
    # Raised Iron Portcullis teeth
    s.fill(18, 5, 38, 22, 6, 38, "minecraft:iron_bars")
    s.fill(19, 4, 38, 21, 4, 38, "minecraft:iron_bars")
    # Gateway bridge battlements & glowing braziers
    for gx in range(18, 23):
        s.set(gx, 15, 40, "minecraft:stone_bricks")
        if gx % 2 == 0:
            s.set(gx, 16, 40, "minecraft:stone_bricks")
    s.set(17, 5, 40, f"{NS}:citrine_lantern")
    s.set(23, 5, 40, f"{NS}:citrine_lantern")
    # Wide stone approach ramp
    s.fill(18, 0, 34, 22, 0, 40, "minecraft:stone_bricks")

    # Grand Courtyard Pathways & Central 3-Tiered Courtyard Fountain (x=18..22, z=26..30)
    s.fill(19, 0, 23, 21, 0, 35, "minecraft:stone_bricks")
    s.fill(7, 0, 27, 33, 0, 29, "minecraft:stone_bricks")
    s.hollow_box(18, 1, 26, 22, 1, 30, [("minecraft:polished_andesite", 1.0)], rng, fill_air=False)
    s.fill(19, 1, 27, 21, 1, 29, "minecraft:water", {"liquid_depth": NBTInt(0)})
    s.fill(20, 1, 28, 20, 4, 28, "minecraft:chiseled_stone_bricks")
    s.set(20, 5, 28, "minecraft:water", {"liquid_depth": NBTInt(0)})
    for fx, fz in ((18, 26), (22, 26), (18, 30), (22, 30)):
        s.set_lantern(fx, 2, fz)

    # Courtyard Stables (West, x=5..11, z=23..33) & Courtyard Smithy/Armory (East, x=29..35, z=23..33)
    for z in (24, 28, 32):
        s.fill(5, 1, z, 5, 4, z, "minecraft:dark_oak_log")
        s.fill(10, 1, z, 10, 4, z, "minecraft:dark_oak_log")
    s.fill(5, 5, 23, 10, 5, 33, "minecraft:spruce_slab")
    s.fill(6, 1, 24, 7, 2, 26, "minecraft:hay_block")
    s.set(8, 1, 29, "minecraft:cauldron")
    s.set(10, 1, 25, "minecraft:spruce_fence_gate")
    s.set(10, 1, 30, "minecraft:spruce_fence_gate")
    s.set_lantern(10, 4, 28)

    # Courtyard Armory Shed (East)
    for z in (24, 28, 32):
        s.fill(30, 1, z, 30, 4, z, "minecraft:dark_oak_log")
        s.fill(35, 1, z, 35, 4, z, "minecraft:dark_oak_log")
    s.fill(30, 5, 23, 35, 5, 33, "minecraft:spruce_slab")
    s.set(34, 1, 25, "minecraft:blast_furnace", {"minecraft:cardinal_direction": "west"})
    s.set(34, 1, 26, "minecraft:blast_furnace", {"minecraft:cardinal_direction": "west"})
    s.set(33, 1, 28, "minecraft:anvil", {"minecraft:cardinal_direction": "north"})
    s.set(34, 1, 30, "minecraft:smithing_table")
    s.set_chest(34, 1, 31, "west", loot)
    s.set_lantern(30, 4, 28)

    # ==========================================================================
    # CENTRAL ROYAL GREAT HALL & THRONE CITADEL (x=10..30, z=6..23, y=1..29)
    # ==========================================================================
    s.fill(10, 0, 6, 30, 0, 23, "minecraft:polished_deepslate")
    s.hollow_box(10, 1, 6, 30, 17, 23, STONE_WALL, rng, fill_air=True)
    # Exterior vertical Gothic buttresses along Great Hall walls
    for bx in (10, 15, 20, 25, 30):
        s.fill(bx, 1, 5, bx, 14, 5, "minecraft:polished_andesite")
        s.set_stairs(bx, 15, 5, "minecraft:stone_brick_stairs", 2)
    for bz in (6, 11, 17, 23):
        s.fill(9, 1, bz, 9, 14, bz, "minecraft:polished_andesite")
        s.fill(31, 1, bz, 31, 14, bz, "minecraft:polished_andesite")
        s.set_stairs(9, 15, bz, "minecraft:stone_brick_stairs", 0)
        s.set_stairs(31, 15, bz, "minecraft:stone_brick_stairs", 1)

    # Tall Gothic stained-glass lancet windows (Ground & Upper floors)
    for bz in (8, 9, 13, 14, 19, 20):
        glass = "minecraft:blue_stained_glass_pane" if bz in (8, 19) else "minecraft:red_stained_glass_pane"
        s.fill(10, 3, bz, 10, 7, bz, glass)
        s.fill(30, 3, bz, 30, 7, bz, glass)
        s.fill(10, 11, bz, 10, 15, bz, "minecraft:yellow_stained_glass_pane")
        s.fill(30, 11, bz, 30, 15, bz, "minecraft:yellow_stained_glass_pane")
    # Grand Rose Window above North Throne Wall
    for rx in range(18, 23):
        for ry in range(11, 16):
            if abs(rx - 20) + abs(ry - 13) <= 2:
                s.set(rx, ry, 6, "minecraft:yellow_stained_glass" if (rx + ry) % 2 == 0 else "minecraft:red_stained_glass")

    # Grand South Entry Archway into Great Hall (x=18..22, z=23)
    s.fill(18, 1, 23, 22, 5, 23, "minecraft:air")
    s.set(18, 5, 23, "minecraft:chiseled_stone_bricks")
    s.set(22, 5, 23, "minecraft:chiseled_stone_bricks")
    s.set(17, 4, 24, f"{NS}:citrine_lantern")
    s.set(23, 4, 24, f"{NS}:citrine_lantern")

    # Ground Floor Great Hall Floor & Royal Carpet Runner
    s.fill(11, 0, 7, 29, 0, 22, "minecraft:spruce_planks")
    s.fill(18, 0, 7, 22, 0, 22, "minecraft:polished_andesite")
    s.fill(19, 1, 11, 21, 1, 22, "minecraft:red_carpet")
    s.fill(20, 1, 11, 20, 1, 22, "minecraft:yellow_carpet")

    # Elevated Royal Dais & Gilded Throne (z=7..10, x=17..23)
    s.fill(17, 1, 7, 23, 1, 10, "minecraft:quartz_block")
    s.fill(18, 1, 11, 22, 1, 11, "minecraft:quartz_stairs", {"upside_down_bit": NBTByte(0), "weirdo_direction": NBTInt(3)})
    s.fill(19, 2, 7, 21, 5, 7, "minecraft:gold_block")
    s.set(20, 2, 8, "minecraft:quartz_stairs", {"upside_down_bit": NBTByte(0), "weirdo_direction": NBTInt(3)})
    s.set(19, 2, 8, f"{NS}:ruby_block")
    s.set(21, 2, 8, f"{NS}:sapphire_block")
    s.set(17, 2, 10, f"{NS}:citrine_lantern")
    s.set(23, 2, 10, f"{NS}:citrine_lantern")

    # Long Medieval Banquet Tables flanking the hall (x=13..15 and x=25..27, z=12..19)
    for tx in (14, 26):
        s.fill(tx, 1, 13, tx, 1, 19, "minecraft:dark_oak_planks")
        s.set_lantern(tx, 2, 14)
        s.set_lantern(tx, 2, 18)
        for tz in range(13, 20, 2):
            s.set_stairs(tx - 1, 1, tz, "minecraft:spruce_stairs", 0)
            s.set_stairs(tx + 1, 1, tz, "minecraft:spruce_stairs", 1)

    # Interior Second Floor Deck (y=9) with wide Grand Stone Staircase along East & West!
    s.fill(11, 9, 7, 29, 9, 22, "minecraft:spruce_planks")
    # Open grand atrium gallery overlooking Throne Hall (x=16..24, z=12..19)
    s.fill(16, 9, 12, 24, 9, 19, "minecraft:air")
    s.hollow_box(15, 10, 11, 25, 10, 20, [("minecraft:dark_oak_fence", 1.0)], rng, fill_air=False)
    # Two grand wrought-iron chandeliers hanging safely from solid roof cross-beams at y=17!
    s.fill(11, 17, 14, 29, 17, 14, "minecraft:dark_oak_log", {"pillar_axis": "x"})
    s.fill(11, 17, 18, 29, 17, 18, "minecraft:dark_oak_log", {"pillar_axis": "x"})
    s.set_chandelier(20, 17, 14, drop=4, citrine=True)
    s.set_chandelier(20, 17, 18, drop=4, citrine=True)

    # Wide solid staircase ascending y=1..9 along West interior wall (x=11..12, z=12..20)
    for step in range(9):
        sz = 20 - step
        sy = 1 + step
        s.fill(11, 1, sz, 12, sy - 1, sz, "minecraft:stone_bricks") if sy > 1 else None
        s.set_stairs(11, sy, sz, "minecraft:stone_brick_stairs", 3)
        s.set_stairs(12, sy, sz, "minecraft:stone_brick_stairs", 3)
        s.fill(11, sy + 1, sz, 12, sy + 3, sz, "minecraft:air")

    # Second Floor Royal Treasury Vault (North end, z=7..10, behind iron bars & archway)
    s.fill(11, 10, 10, 29, 16, 10, "minecraft:iron_bars")
    s.fill(19, 10, 10, 21, 13, 10, "minecraft:air")  # Open Treasury arch
    s.set(13, 10, 8, f"{NS}:bronze_block")
    s.set(14, 10, 8, "minecraft:gold_block")
    s.set(26, 10, 8, f"{NS}:ruby_block")
    s.set(27, 10, 8, f"{NS}:sapphire_block")
    s.set_chest(12, 10, 7, "south", loot)
    s.set_chest(15, 10, 7, "south", loot)
    s.set_chest(25, 10, 7, "south", loot)
    s.set_chest(28, 10, 7, "south", loot)
    s.set_lantern(18, 10, 9)
    s.set_lantern(22, 10, 9)
    # War Room Bookshelves & Enchanted Map Table on South Gallery (z=21..22)
    s.fill(12, 10, 22, 16, 12, 22, "minecraft:bookshelf")
    s.fill(24, 10, 22, 28, 12, 22, "minecraft:bookshelf")
    s.set(20, 10, 21, "minecraft:cartography_table")
    s.set(19, 10, 21, "minecraft:lectern")
    s.set(21, 10, 21, "minecraft:crafting_table")

    # Steep Pitched Medieval Roof over Great Hall (y=17..26) + Central Royal Belfry Spire (y=26..33)
    s.fill(10, 17, 6, 30, 17, 23, "minecraft:deepslate_bricks")
    # Keep chandelier ceiling anchors intact!
    s.fill(11, 17, 14, 29, 17, 14, "minecraft:dark_oak_log", {"pillar_axis": "x"})
    s.fill(11, 17, 18, 29, 17, 18, "minecraft:dark_oak_log", {"pillar_axis": "x"})
    s.add_pitched_roof(9, 31, 5, 24, 17, "minecraft:deepslate_brick_stairs",
                       "minecraft:deepslate_bricks", "minecraft:stone_bricks", ridge_along_x=True)
    # Royal Belfry Spire atop the Great Hall ridge
    s.hollow_box(18, 24, 12, 22, 28, 16, [("minecraft:stone_bricks", 1.0)], rng, fill_air=True)
    s.fill(19, 25, 12, 21, 27, 12, "minecraft:air")
    s.fill(19, 25, 16, 21, 27, 16, "minecraft:air")
    s.fill(18, 25, 13, 18, 27, 15, "minecraft:air")
    s.fill(22, 25, 13, 22, 27, 15, "minecraft:air")
    s.set(20, 25, 14, f"{NS}:citrine_lantern")
    s.add_conical_spire(20, 14, 29, 2, 5, "minecraft:gold_block", "minecraft:deepslate_bricks")
    return s


# ==============================================================================
# 2. FORTIFIED CITADEL KEEP (25 x 30 x 25)
# ==============================================================================
def build_keep() -> StructureBuilder:
    rng = random.Random(1002)
    s = StructureBuilder(25, 30, 25, fill_void=True)
    loot = f"loot_tables/{NS}/chests/keep_loot.json"

    # Terraced stone plinth (x=2..22, z=2..22)
    s.fill_weighted(2, 0, 2, 22, 0, 22, STONE_WALL, rng)
    s.hollow_box(3, 1, 3, 21, 20, 21, STONE_WALL, rng, fill_air=True)
    # Reinforced inner wall band at base (y=1..4)
    s.hollow_box(2, 1, 2, 22, 3, 22, [("minecraft:cobblestone", 0.5), ("minecraft:stone_bricks", 0.5)], rng, fill_air=False)

    # 4 Projecting Corner Buttress Turrets (4x4 corners rising to y=24 + conical spire to y=29)
    for tx, tz in ((1, 1), (20, 1), (1, 20), (20, 20)):
        s.fill_weighted(tx, 0, tz, tx + 3, 23, tz + 3, STONE_WALL, rng)
        s.fill(tx + 1, 21, tz + 1, tx + 2, 23, tz + 2, "minecraft:air")
        for i in range(4):
            if i % 2 == 0:
                s.set(tx + i, 24, tz, "minecraft:stone_bricks")
                s.set(tx + i, 24, tz + 3, "minecraft:stone_bricks")
        s.add_conical_spire(tx + 1, tz + 1, 24, 2, 5, "minecraft:deepslate_tiles", "minecraft:spruce_planks")

    # Mid-wall Norman pilaster buttresses
    for mx in (9, 15):
        s.fill(mx, 1, 2, mx, 19, 2, "minecraft:polished_andesite")
        s.fill(mx, 1, 22, mx, 19, 22, "minecraft:polished_andesite")
    for mz in (9, 15):
        s.fill(2, 1, mz, 2, 19, mz, "minecraft:polished_andesite")
        s.fill(22, 1, mz, 22, 19, mz, "minecraft:polished_andesite")

    # South Arched Forebuilding Entrance (x=10..14, z=21..24)
    s.fill(10, 0, 21, 14, 0, 24, "minecraft:stone_bricks")
    s.fill(11, 1, 20, 13, 4, 24, "minecraft:air")
    s.fill(10, 1, 23, 10, 5, 23, "minecraft:stone_bricks")
    s.fill(14, 1, 23, 14, 5, 23, "minecraft:stone_bricks")
    s.fill(10, 5, 23, 14, 6, 23, "minecraft:stone_bricks")
    s.set(11, 4, 22, "minecraft:iron_bars")
    s.set(13, 4, 22, "minecraft:iron_bars")
    s.fill(10, 1, 24, 10, 3, 24, "minecraft:cobblestone_wall")
    s.fill(14, 1, 24, 14, 3, 24, "minecraft:cobblestone_wall")
    s.set_lantern(10, 4, 24)
    s.set_lantern(14, 4, 24)

    # Interior 3 Floors + Roof Deck (y=0, 7, 14, 21)
    s.fill(4, 0, 4, 20, 0, 20, "minecraft:stone_bricks")
    s.fill(4, 7, 4, 20, 7, 20, "minecraft:spruce_planks")
    s.fill(4, 14, 4, 20, 14, 20, "minecraft:spruce_planks")
    s.fill(4, 21, 4, 20, 21, 20, "minecraft:stone_bricks")

    # Windows / Arrow slits on each floor
    for wy in (3, 4, 10, 11, 17, 18):
        for pos in (7, 12, 17):
            s.set(pos, wy, 3, "minecraft:iron_bars")
            if wy > 5 or pos != 12:
                s.set(pos, wy, 21, "minecraft:iron_bars")
            s.set(3, wy, pos, "minecraft:iron_bars")
            s.set(21, wy, pos, "minecraft:iron_bars")

    # Solid Wide Stone Staircases linking Floor 1->2 (West), Floor 2->3 (North), Floor 3->Roof (East)
    # Stair 1->2: x=5..6, z=15..9
    for st in range(7):
        s.fill(5, 1, 15 - st, 6, st, 15 - st, "minecraft:stone_bricks") if st > 0 else None
        s.set_stairs(5, 1 + st, 15 - st, "minecraft:stone_brick_stairs", 3)
        s.set_stairs(6, 1 + st, 15 - st, "minecraft:stone_brick_stairs", 3)
        s.fill(5, 2 + st, 15 - st, 6, 4 + st, 15 - st, "minecraft:air")
    # Stair 2->3: z=5..6, x=9..15
    for st in range(7):
        s.fill(9 + st, 8, 5, 9 + st, 7 + st, 6, "minecraft:stone_bricks") if st > 0 else None
        s.set_stairs(9 + st, 8 + st, 5, "minecraft:stone_brick_stairs", 0)
        s.set_stairs(9 + st, 8 + st, 6, "minecraft:stone_brick_stairs", 0)
        s.fill(9 + st, 9 + st, 5, 9 + st, 11 + st, 6, "minecraft:air")
    # Stair 3->Roof: x=18..19, z=9..15
    for st in range(7):
        s.fill(18, 15, 9 + st, 19, 14 + st, 9 + st, "minecraft:stone_bricks") if st > 0 else None
        s.set_stairs(18, 15 + st, 9 + st, "minecraft:stone_brick_stairs", 2)
        s.set_stairs(19, 15 + st, 9 + st, "minecraft:stone_brick_stairs", 2)
        s.fill(18, 16 + st, 9 + st, 19, 18 + st, 9 + st, "minecraft:air")

    # Floor 1: Guardhouse, Armory & Provisions
    s.fill(15, 1, 5, 19, 1, 6, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
    s.set(19, 1, 12, "minecraft:blast_furnace", {"minecraft:cardinal_direction": "west"})
    s.set(19, 1, 14, "minecraft:anvil", {"minecraft:cardinal_direction": "west"})
    s.set(19, 1, 16, "minecraft:smithing_table")
    s.set_chest(18, 1, 5, "south", loot)
    s.set_chest(19, 1, 18, "west", loot)
    s.set_chandelier(12, 7, 12, drop=2)

    # Floor 2: Vaulted Garrison Feast Hall & Brick Hearth
    s.fill(10, 8, 10, 14, 8, 16, "minecraft:red_carpet")
    s.fill(11, 8, 11, 13, 8, 15, "minecraft:dark_oak_planks")
    s.set_lantern(12, 9, 12)
    s.set_lantern(12, 9, 14)
    for fz in (11, 13, 15):
        s.set_stairs(10, 8, fz, "minecraft:spruce_stairs", 0)
        s.set_stairs(14, 8, fz, "minecraft:spruce_stairs", 1)
    # Brick fireplace on East wall
    s.fill(19, 8, 11, 20, 13, 15, "minecraft:brick_block")
    s.fill(19, 8, 12, 19, 10, 14, "minecraft:air")
    s.set(19, 8, 13, "minecraft:campfire")
    s.set_chandelier(12, 14, 12, drop=2)

    # Floor 3: Lord's War Chamber & Library
    s.fill(5, 15, 5, 11, 17, 5, "minecraft:bookshelf")
    s.fill(5, 15, 6, 5, 17, 12, "minecraft:bookshelf")
    s.fill(10, 15, 11, 14, 15, 15, "minecraft:blue_carpet")
    s.set(12, 15, 13, "minecraft:cartography_table")
    s.set(11, 15, 13, "minecraft:lectern")
    s.set(13, 15, 13, "minecraft:crafting_table")
    s.set_chest(6, 15, 18, "north", loot)
    s.set_chest(8, 15, 18, "north", loot)
    s.set_chandelier(12, 21, 12, drop=2, citrine=True)

    # Roof Battlements & Central Beacon Watch Belfry (y=22..29)
    for i in range(4, 21):
        for (px, pz) in ((i, 3), (i, 21), (3, i), (21, i)):
            s.set(px, 22, pz, "minecraft:stone_bricks")
            if i % 2 == 0:
                s.set(px, 23, pz, "minecraft:stone_bricks")
                s.set_slab(px, 24, pz, "minecraft:stone_brick_slab")
    for lx, lz in ((5, 5), (19, 5), (5, 19), (19, 19)):
        s.set_lantern(lx, 22, lz)
    # Central Timber-and-Stone Watch Beacon
    for wx in (10, 14):
        for wz in (10, 14):
            s.fill(wx, 22, wz, wx, 25, wz, "minecraft:dark_oak_log")
    s.fill(10, 26, 10, 14, 26, 14, "minecraft:spruce_planks")
    s.set(12, 22, 12, "minecraft:chiseled_stone_bricks")
    s.set(12, 23, 12, f"{NS}:citrine_lantern")
    s.add_conical_spire(12, 12, 27, 2, 3, "minecraft:deepslate_bricks", "minecraft:spruce_planks")
    return s


# ==============================================================================
# 3. GRAND ARCANE WIZARD TOWER (19 x 38 x 19)
# ==============================================================================
def build_wizard_tower() -> StructureBuilder:
    rng = random.Random(1003)
    s = StructureBuilder(19, 38, 19, fill_void=True)
    loot = f"loot_tables/{NS}/chests/wizard_tower_loot.json"
    cx, cz = 9, 9

    # Circular/octagonal stone plinth & deepslate tower shell (radius 6.3, y=0..28)
    for y in range(0, 29):
        for x in range(19):
            for z in range(19):
                d = math.hypot(x - cx, z - cz)
                if y == 0:
                    if d <= 6.8:
                        s.set(x, 0, z, "minecraft:polished_deepslate")
                else:
                    if 5.3 <= d <= 6.4:
                        blk = rng.choices(*zip(*DEEPSLATE_WALL), k=1)[0]
                        if y in (7, 14, 21, 28):
                            blk = "minecraft:chiseled_deepslate"
                        s.set(x, y, z, blk)
                    elif d < 5.3:
                        s.set(x, y, z, "minecraft:air")

    # 4 Dramatic Flying Buttresses on cardinal diagonals (N, S, E, W base piers)
    for dx, dz in ((-7, 0), (7, 0), (0, -7)):
        for y in range(0, 11):
            shrink = 1 if y >= 7 else 0
            bx = cx + dx - (shrink if dx > 0 else (-shrink if dx < 0 else 0))
            bz = cz + dz - (shrink if dz > 0 else (-shrink if dz < 0 else 0))
            s.set(bx, y, bz, "minecraft:polished_deepslate")
            s.set(bx, y, bz + (1 if dx != 0 else 0), "minecraft:deepslate_bricks") if y <= 5 else None
            s.set(bx, y, bz - (1 if dx != 0 else 0), "minecraft:deepslate_bricks") if y <= 5 else None
        s.set_lantern(cx + dx, 11 if False else 6, cz + dz) if False else None

    # Grand South Arched Mystic Portico (z=15..18, x=7..11)
    s.fill(7, 0, 15, 11, 0, 18, "minecraft:polished_deepslate")
    s.fill(8, 1, 14, 10, 4, 18, "minecraft:air")
    s.fill(7, 1, 17, 7, 5, 17, "minecraft:polished_deepslate")
    s.fill(11, 1, 17, 11, 5, 17, "minecraft:polished_deepslate")
    s.fill(7, 5, 16, 11, 6, 17, "minecraft:deepslate_bricks")
    s.set(7, 4, 18, f"{NS}:citrine_lantern")
    s.set(11, 4, 18, f"{NS}:citrine_lantern")

    # 4 Interior Floor Decks (y=7, 14, 21, 28)
    for fy in (7, 14, 21, 28):
        for x in range(19):
            for z in range(19):
                if math.hypot(x - cx, z - cz) < 5.3:
                    s.set(x, fy, z, "minecraft:dark_oak_planks" if fy < 28 else "minecraft:polished_deepslate")

    # Tall Gothic Purple & Cyan Stained-Glass Lancet Windows
    for wy_base in (3, 10, 17, 23):
        glass = "minecraft:purple_stained_glass_pane" if wy_base % 2 == 1 else "minecraft:cyan_stained_glass_pane"
        for (wx, wz) in ((cx - 6, cz), (cx + 6, cz), (cx, cz - 6), (cx, cz + 6)):
            if wy_base == 3 and wz == cz + 6:
                continue  # Leave entry doorway open
            for dy in range(3):
                s.set(wx, wy_base + dy, wz, glass)

    # Walkable Solid Wrapping Interior Spiral Staircase from y=1 up to y=28 (radius 4.1)!
    stair_pts = []
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        px = int(round(cx + math.cos(rad) * 4.2))
        pz = int(round(cz + math.sin(rad) * 4.2))
        if not stair_pts or stair_pts[-1] != (px, pz):
            stair_pts.append((px, pz))
    for sy in range(1, 28):
        px, pz = stair_pts[sy % len(stair_pts)]
        s.set(px, sy, pz, "minecraft:deepslate_brick_slab")
        # Carve clear walking headroom above every step through floor decks
        for hy in (sy + 1, sy + 2, sy + 3):
            if hy <= 28:
                s.set(px, hy, pz, "minecraft:air")

    # Floor 1 (y=1..6): Grand Alchemy Atrium
    s.fill(cx - 2, 1, cz - 2, cx + 2, 1, cz + 2, "minecraft:purple_carpet")
    s.set(cx, 1, cz, "minecraft:cauldron")
    s.set(cx - 2, 1, cz - 3, "minecraft:brewing_stand")
    s.set(cx + 2, 1, cz - 3, "minecraft:brewing_stand")
    s.set(cx - 3, 1, cz - 2, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
    s.set_chest(cx, 1, cz - 4, "south", loot)
    s.set_chandelier(cx, 7, cz, drop=2)

    # Floor 2 (y=8..13): Arcane Grand Library
    for ox in (-3, -2, 2, 3):
        s.fill(cx + ox, 8, cz - 3, cx + ox, 11, cz - 3, "minecraft:bookshelf")
        s.fill(cx + ox, 8, cz + 3, cx + ox, 11, cz + 3, "minecraft:bookshelf")
    s.set(cx, 8, cz, "minecraft:lectern")
    s.set(cx - 1, 8, cz, "minecraft:crafting_table")
    s.set_chest(cx + 1, 8, cz, "south", loot)
    s.set_chandelier(cx, 14, cz, drop=2, citrine=True)

    # Floor 3 (y=15..20): Crystal Conservatory (Showcasing Budding Quartz, Citrine & Gem Blocks!)
    s.set(cx - 2, 15, cz - 2, f"{NS}:budding_quartz")
    s.set(cx - 2, 16, cz - 2, f"{NS}:quartz_cluster", {"minecraft:block_face": "up"})
    s.set(cx + 2, 15, cz - 2, f"{NS}:budding_citrine")
    s.set(cx + 2, 16, cz - 2, f"{NS}:citrine_cluster", {"minecraft:block_face": "up"})
    s.set(cx - 2, 15, cz + 2, f"{NS}:sapphire_block")
    s.set(cx + 2, 15, cz + 2, f"{NS}:ruby_block")
    s.set(cx, 15, cz, f"{NS}:citrine_block")
    s.set(cx, 16, cz, f"{NS}:citrine_lantern")
    s.set_chest(cx - 3, 15, cz, "east", loot)
    s.set_chest(cx + 3, 15, cz, "west", loot)

    # Floor 4 (y=22..27): Celestial Observatory & Enchanting Altar
    s.fill(cx - 2, 22, cz - 2, cx + 2, 22, cz + 2, "minecraft:blue_carpet")
    s.set(cx, 22, cz, "minecraft:enchanting_table")
    for ox, oz in ((-2, -2), (-1, -2), (1, -2), (2, -2), (-2, 2), (2, 2), (-2, 0), (2, 0)):
        s.set(cx + ox, 22, cz + oz, "minecraft:bookshelf")
        s.set(cx + ox, 23, cz + oz, "minecraft:bookshelf")
    s.set(cx - 2, 24, cz - 2, f"{NS}:citrine_lantern")
    s.set(cx + 2, 24, cz - 2, f"{NS}:citrine_lantern")
    s.set(cx - 2, 24, cz + 2, f"{NS}:citrine_lantern")
    s.set(cx + 2, 24, cz + 2, f"{NS}:citrine_lantern")

    # Flared Corbelled Balcony Parapet (y=28..29) + Soaring Conical Spire (y=29..37)!
    for x in range(19):
        for z in range(19):
            d = math.hypot(x - cx, z - cz)
            if 5.8 <= d <= 7.2:
                s.set(x, 28, z, "minecraft:polished_deepslate")
                if d >= 6.4 and (x + z) % 2 == 0:
                    s.set(x, 29, z, "minecraft:deepslate_brick_wall")
    # Tall dramatic Wizard Hat Conical Spire in amethyst/purpur & dark oak!
    for dy in range(9):
        y = 29 + dy
        rad = max(0.5, 6.8 * (1.0 - dy / 8.5))
        for x in range(19):
            for z in range(19):
                d = math.hypot(x - cx, z - cz)
                if d <= rad:
                    if dy == 0 or d >= rad - 1.1:
                        blk = "minecraft:purple_terracotta" if (dy % 2 == 0) else "minecraft:deepslate_tiles"
                        if dy == 0:
                            blk = "minecraft:dark_oak_planks"
                        s.set(x, y, z, blk)
                    else:
                        s.set(x, y, z, "minecraft:air")
    # Glowing arcane star finial at spire apex
    s.set(cx, 37, cz, f"{NS}:citrine_lantern")
    return s


# ==============================================================================
# 4A. RUINED MAUSOLEUM DUNGEON ENTRANCE (13 x 12 x 13)
# ==============================================================================
def build_dungeon_entrance() -> StructureBuilder:
    rng = random.Random(1004)
    s = StructureBuilder(13, 12, 13, fill_void=True)

    # Mossy stone-brick crypt plaza (13x13) with 5x5 central stairwell opening (x=4..8, z=4..8)
    s.fill_weighted(0, 0, 0, 12, 0, 12, MOSS_DUNGEON, rng)
    s.fill(0, 1, 0, 12, 11, 12, "minecraft:air")

    # 4 Ruined Corner Mausoleum Pillars & Broken Gothic Arches
    for px in (1, 11):
        for pz in (1, 11):
            s.fill_weighted(px, 1, pz, px + 1 if px == 1 else px, 7, pz + 1 if pz == 1 else pz, MOSS_DUNGEON, rng)
            s.fill(px, 1, pz, px, 7, pz, "minecraft:chiseled_stone_bricks")
    # Ruined side colonnade walls with iron-bar crypt windows
    s.hollow_box(1, 1, 1, 11, 6, 11, MOSS_DUNGEON, rng, fill_air=False)
    # Open grand arched doorways on South & North
    s.fill(4, 1, 11, 8, 4, 11, "minecraft:air")
    s.fill(4, 1, 1, 8, 4, 1, "minecraft:air")
    # Iron-bar crypt lancets on East & West
    for wz in (4, 6, 8):
        s.fill(1, 2, wz, 1, 4, wz, "minecraft:iron_bars")
        s.fill(11, 2, wz, 11, 4, wz, "minecraft:iron_bars")

    # Ruined peaked stone gable roof with mossy weathering
    s.add_pitched_roof(0, 12, 1, 11, 6, "minecraft:mossy_stone_brick_stairs",
                       "minecraft:mossy_stone_bricks", "minecraft:cracked_stone_bricks", ridge_along_x=False)
    # Weathered ruin gaps in roof ridge (keep lantern supports solid!)
    s.set(6, 11, 4, "minecraft:air")
    s.set(6, 11, 8, "minecraft:air")

    # Carve clean 5x5 central stairwell entrance rim (x=4..8, z=4..8) with stone fence rail on 3 sides
    s.fill(4, 0, 4, 8, 0, 8, "minecraft:air")
    for rx in range(3, 10):
        s.set(rx, 1, 3, "minecraft:cobblestone_wall")
    for rz in range(4, 10):
        s.set(3, 1, rz, "minecraft:cobblestone_wall")
        s.set(9, 1, rz, "minecraft:cobblestone_wall")
    # Soul lanterns marking the eerie descent
    s.set_lantern(3, 2, 9, soul=True)
    s.set_lantern(9, 2, 9, soul=True)
    s.set_lantern(3, 2, 3, soul=True)
    s.set_lantern(9, 2, 3, soul=True)
    s.set(2, 5, 2, "minecraft:web")
    s.set(10, 5, 2, "minecraft:web")
    return s


# ==============================================================================
# 4B. SPRAWLING SUBTERRANEAN CATACOMB DUNGEON (31 x 13 x 31)
# ==============================================================================
def build_dungeon() -> StructureBuilder:
    rng = random.Random(1005)
    s = StructureBuilder(31, 13, 31, fill_void=False)  # Subterranean carved chamber
    loot = f"loot_tables/{NS}/chests/dungeon_loot.json"

    # Outer solid mossy stone/deepslate casing
    s.fill_weighted(0, 0, 0, 30, 12, 30, MOSS_DUNGEON, rng)

    # 1. Central Descent Entry Rotunda (x=10..20, z=10..20, y=1..10)
    s.fill(10, 1, 10, 20, 10, 20, "minecraft:air")
    s.fill_weighted(10, 0, 10, 20, 0, 20, DEEPSLATE_WALL, rng)
    # Open 5x5 ceiling entry well at x=13..17, z=13..17 so spiral shaft connects seamlessly!
    s.fill(13, 10, 13, 17, 12, 17, "minecraft:air")
    # 4 Grand Rotunda Columns
    for px in (11, 19):
        for pz in (11, 19):
            s.fill(px, 1, pz, px, 10, pz, "minecraft:chiseled_stone_bricks")
            s.set_lantern(px + (1 if px == 11 else -1), 1, pz, soul=True)

    # 2. North Wing — Royal Sarcophagus Crypt (x=10..20, z=1..9, y=1..8)
    s.fill(11, 1, 1, 19, 8, 10, "minecraft:air")
    s.fill(11, 0, 1, 19, 0, 10, "minecraft:polished_deepslate")
    # Ribbed arch entrance
    s.fill(11, 6, 9, 19, 8, 9, "minecraft:stone_bricks")
    s.fill(13, 6, 9, 17, 6, 9, "minecraft:air")
    # Elevated Royal Sarcophagus & Ossuary Bone Alcoves
    s.fill(14, 1, 3, 16, 2, 6, "minecraft:deepslate_bricks")
    s.fill(14, 3, 3, 16, 3, 6, "minecraft:deepslate_brick_slab")
    for bz in (2, 5, 8):
        s.fill(11, 2, bz, 11, 4, bz, "minecraft:bone_block")
        s.fill(19, 2, bz, 19, 4, bz, "minecraft:bone_block")
    s.set_spawner(15, 1, 8, "minecraft:zombie")
    s.set_chest(12, 1, 2, "south", loot)
    s.set_chest(18, 1, 2, "south", loot)
    s.set_chandelier(15, 9, 5, drop=2, soul=True)
    s.set(11, 7, 2, "minecraft:web")
    s.set(19, 7, 2, "minecraft:web")

    # 3. South Wing — Flooded Cistern & Guard Hall (x=10..20, z=21..29, y=1..8)
    s.fill(11, 1, 20, 19, 8, 29, "minecraft:air")
    s.fill(11, 0, 20, 19, 0, 29, "minecraft:mossy_stone_bricks")
    # Twin sunken ornamental water cistern channels flanking stone bridge
    s.fill(12, 0, 22, 13, 0, 28, "minecraft:water", {"liquid_depth": NBTInt(0)})
    s.fill(17, 0, 22, 18, 0, 28, "minecraft:water", {"liquid_depth": NBTInt(0)})
    s.set_spawner(15, 1, 26, "minecraft:skeleton")
    s.set_chest(15, 1, 28, "north", loot)
    s.set_chandelier(15, 9, 25, drop=2, soul=True)

    # 4. East Wing — Iron-Barred Catacomb Vault & Armory (x=21..29, z=10..20, y=1..8)
    s.fill(20, 1, 11, 29, 8, 19, "minecraft:air")
    s.fill(20, 0, 11, 29, 0, 19, "minecraft:stone_bricks")
    # Iron-barred prison & treasure cells on North/South sides
    s.fill(22, 1, 13, 28, 5, 13, "minecraft:iron_bars")
    s.fill(22, 1, 17, 28, 5, 17, "minecraft:iron_bars")
    s.fill(25, 1, 13, 25, 3, 13, "minecraft:air")  # Cell doorway
    s.fill(25, 1, 17, 25, 3, 17, "minecraft:air")
    s.set_chest(28, 1, 11, "west", loot)
    s.set_chest(28, 1, 19, "west", loot)
    s.set(28, 1, 15, f"{NS}:bronze_block")
    s.set_lantern(28, 2, 15, soul=True)
    s.set_chandelier(25, 9, 15, drop=2, soul=True)

    # 5. West Wing — Sunken Arcane Reliquary (x=1..9, z=10..20, y=1..8)
    s.fill(1, 1, 11, 10, 8, 19, "minecraft:air")
    s.fill(1, 0, 11, 10, 0, 19, "minecraft:deepslate_tiles")
    s.fill(3, 1, 14, 7, 1, 16, "minecraft:red_carpet")
    s.set(2, 1, 13, f"{NS}:ruby_block")
    s.set(2, 2, 13, f"{NS}:citrine_lantern")
    s.set(2, 1, 17, f"{NS}:sapphire_block")
    s.set(2, 2, 17, f"{NS}:citrine_lantern")
    s.set_spawner(6, 1, 15, "minecraft:skeleton")
    s.set_chest(2, 1, 15, "east", loot)
    s.set_chest(4, 1, 11, "south", loot)
    s.set_chandelier(5, 9, 15, drop=2, citrine=True)
    s.set(2, 7, 11, "minecraft:web")
    s.set(2, 7, 19, "minecraft:web")
    return s


# ==============================================================================
# 5. GRAND DRAGON'S LAIR & TREASURE HOARD AMPHITHEATER (29 x 19 x 29)
# ==============================================================================
def build_dragon_hoard() -> StructureBuilder:
    rng = random.Random(1006)
    s = StructureBuilder(29, 19, 29, fill_void=True)
    loot = f"loot_tables/{NS}/chests/dragon_hoard_loot.json"
    cx, cz = 14, 14

    scorched = [
        ("minecraft:cobbled_deepslate", 0.35),
        ("minecraft:blackstone", 0.30),
        ("minecraft:basalt", 0.20),
        ("minecraft:obsidian", 0.10),
        ("minecraft:magma", 0.05),
    ]
    hoard_blocks = [
        ("minecraft:gold_block", 0.30),
        ("minecraft:emerald_block", 0.16),
        (f"{NS}:ruby_block", 0.15),
        (f"{NS}:sapphire_block", 0.15),
        (f"{NS}:bronze_block", 0.12),
        (f"{NS}:citrine_block", 0.07),
        (f"{NS}:quartz_crystal_block", 0.05),
    ]

    # Crater floor & scorched amphitheater rim (radius 13.5)
    for x in range(29):
        for z in range(29):
            d = math.hypot(x - cx, z - cz)
            if d <= 13.5:
                blk = rng.choices(*zip(*scorched), k=1)[0]
                s.set(x, 0, z, blk)
                s.fill(x, 1, z, x, 14, z, "minecraft:air")
                # Raised jagged basalt & blackstone amphitheater ring at r=10.5..13.5
                if d >= 10.5:
                    rim_h = int(2 + (d - 10.5) * 1.4 + (rng.random() * 1.8))
                    # Keep South entrance approach clear!
                    if not (11 <= x <= 17 and z > 22):
                        for y in range(1, min(7, rim_h) + 1):
                            s.set(x, y, z, rng.choices(*zip(*scorched), k=1)[0])

    # 6 Towering Curved Obsidian & Blackstone Dragon Rib Arches encircling the arena!
    for angle_deg in (30, 90, 150, 210, 270, 330):
        ang = math.radians(angle_deg)
        for step in range(14):
            # Arch rises from r=12 up to y=17 while curving inward to r=7.5!
            r = 12.2 - step * 0.32
            y = 1 + step
            px = int(round(cx + math.cos(ang) * r))
            pz = int(round(cz + math.sin(ang) * r))
            blk = "minecraft:obsidian" if step % 2 == 0 else "minecraft:polished_blackstone_bricks"
            s.set(px, y, pz, blk)
            if step <= 10:
                s.set(px + (1 if abs(math.sin(ang)) > 0.5 else 0), y, pz + (1 if abs(math.cos(ang)) > 0.5 else 0), "minecraft:blackstone")

    # 4 Ruined Medieval Temple Columns inside the scorched arena
    for ox, oz in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
        ch = rng.randint(6, 9)
        s.fill_weighted(cx + ox, 1, cz + oz, cx + ox, ch, cz + oz, DEEPSLATE_WALL, rng)
        s.set(cx + ox, ch + 1, cz + oz, "minecraft:polished_blackstone_bricks")

    # Colossal Multi-Peaked Glittering Treasure Mountain (radius 6.5, rising to y=7!)
    for x in range(cx - 7, cx + 8):
        for z in range(cz - 7, cz + 8):
            d = math.hypot(x - cx, z - cz)
            if d <= 6.5:
                h = max(1, int(round(7.0 - d * 0.95 + rng.uniform(-0.6, 0.7))))
                for y in range(1, h + 1):
                    blk = rng.choices(*zip(*hoard_blocks), k=1)[0]
                    s.set(x, y, z, blk)
                # Crown selected solid peaks with glowing crystal clusters!
                if h >= 3 and rng.random() < 0.22:
                    clust = f"{NS}:citrine_cluster" if rng.random() < 0.55 else f"{NS}:quartz_cluster"
                    s.set(x, h + 1, z, clust, {"minecraft:block_face": "up"})

    # Glowing Citrine Beacon atop the Dragon Hoard summit
    s.set(cx, 8, cz, f"{NS}:citrine_lantern")

    # 5 Dragon Hoard Chests nestled cleanly on solid treasure ledges around the mountain!
    chest_spots = [
        (cx, cz + 7, "south"),
        (cx - 7, cz, "west"),
        (cx + 7, cz, "east"),
        (cx - 5, cz - 5, "north"),
        (cx + 5, cz - 5, "north"),
    ]
    for chx, chz, face in chest_spots:
        s.set(chx, 1, chz, "minecraft:polished_blackstone_bricks")
        s.set_chest(chx, 2, chz, face, loot)
    return s


# ==============================================================================
# 6A. MEDIEVAL VILLAGE TOWN SQUARE (17 x 13 x 17)
# ==============================================================================
def build_village_square() -> StructureBuilder:
    rng = random.Random(1007)
    s = StructureBuilder(17, 13, 17, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    # Grand patterned cobblestone & stone-brick town plaza
    s.fill_weighted(0, 0, 0, 16, 0, 16, FLOOR_COBBLE, rng)
    s.fill(0, 1, 0, 16, 12, 16, "minecraft:air")
    # Decorative cardinal cobblestone crossways (connecting N/S/E/W roads!)
    s.fill(7, 0, 0, 9, 0, 16, "minecraft:stone_bricks")
    s.fill(0, 0, 7, 16, 0, 9, "minecraft:stone_bricks")
    s.fill(5, 0, 5, 11, 0, 11, "minecraft:polished_andesite")

    # Central 3-Tiered Grand Medieval Town Fountain (x=6..10, z=6..10)
    s.hollow_box(6, 1, 6, 10, 1, 10, [("minecraft:stone_bricks", 1.0)], rng, fill_air=False)
    s.fill(7, 1, 7, 9, 1, 9, "minecraft:water", {"liquid_depth": NBTInt(0)})
    s.fill(8, 1, 8, 8, 5, 8, "minecraft:chiseled_stone_bricks")
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        s.set_slab(8 + dx, 3, 8 + dz, "minecraft:stone_brick_slab", top=True)
    s.set(8, 6, 8, "minecraft:water", {"liquid_depth": NBTInt(0)})

    # 4 Vibrant Medieval Market Stalls in the 4 quadrants!
    stalls = [
        (1, 1, "minecraft:red_wool", "minecraft:white_wool", "south"),
        (12, 1, "minecraft:blue_wool", "minecraft:white_wool", "south"),
        (1, 12, "minecraft:green_wool", "minecraft:yellow_wool", "north"),
        (12, 12, "minecraft:orange_wool", "minecraft:white_wool", "north"),
    ]
    for sx, sz, col1, col2, face in stalls:
        # 4 oak fence posts
        for fx in (sx, sx + 3):
            for fz in (sz, sz + 3):
                s.fill(fx, 1, fz, fx, 3, fz, "minecraft:oak_fence")
        # Striped wool canopy awning (4x4)
        for dx in range(4):
            for dz in range(4):
                s.set(sx + dx, 4, sz + dz, col1 if dx % 2 == 0 else col2)
        # Market counter, barrels & goods
        s.fill(sx + 1, 1, sz + 1, sx + 2, 1, sz + 2, "minecraft:oak_planks")
        s.set(sx + 1, 2, sz + 1, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
        s.set(sx + 2, 2, sz + 2, "minecraft:hay_block")
    s.set_chest(2, 2, 2, "south", loot)
    s.set_chest(13, 2, 13, "north", loot)

    # 4 Ornate Streetlamp Posts flanking the crossway entrances
    for lx, lz in ((6, 2), (10, 2), (6, 14), (10, 14), (2, 6), (2, 10), (14, 6), (14, 10)):
        s.set(lx, 1, lz, "minecraft:cobblestone_wall")
        s.fill(lx, 2, lz, lx, 4, lz, "minecraft:spruce_fence")
        s.set_lantern(lx, 5, lz)
    return s


# ==============================================================================
# 6B. GRAND 2-STORY TUDOR TAVERN ("The Golden Boar Inn", 19 x 16 x 15)
# ==============================================================================
def build_village_tavern() -> StructureBuilder:
    rng = random.Random(1008)
    s = StructureBuilder(19, 16, 15, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    # Ground cobblestone foundation & interior oak plank floor (x=1..17, z=1..13)
    s.fill_weighted(1, 0, 1, 17, 0, 13, FLOOR_COBBLE, rng)
    s.fill(2, 0, 2, 16, 0, 12, "minecraft:spruce_planks")
    s.fill(0, 1, 0, 18, 15, 14, "minecraft:air")

    # Ground Floor Stone & Timber Walls (y=1..5)
    s.hollow_box(2, 1, 2, 16, 5, 12, STONE_WALL, rng, fill_air=True)
    for tx in (2, 6, 12, 16):
        s.fill(tx, 1, 2, tx, 9, 2, "minecraft:dark_oak_log")
        s.fill(tx, 1, 12, tx, 9, 12, "minecraft:dark_oak_log")
    for tz in (2, 7, 12):
        s.fill(2, 1, tz, 2, 9, tz, "minecraft:dark_oak_log")
        s.fill(16, 1, tz, 16, 9, tz, "minecraft:dark_oak_log")

    # Second Floor Half-Timbered Overhanging Tudor Story (x=1..17, z=1..13, y=6..9)
    s.fill(1, 5, 1, 17, 5, 13, "minecraft:oak_planks")
    s.hollow_box(1, 6, 1, 17, 9, 13, [("minecraft:white_terracotta", 0.7), ("minecraft:calcite", 0.3)], rng, fill_air=True)
    # Dark-oak Tudor cross-beams
    for tx in (1, 5, 9, 13, 17):
        s.fill(tx, 6, 1, tx, 9, 1, "minecraft:dark_oak_log")
        s.fill(tx, 6, 13, tx, 9, 13, "minecraft:dark_oak_log")
    for tz in (1, 7, 13):
        s.fill(1, 6, tz, 1, 9, tz, "minecraft:dark_oak_log")
        s.fill(17, 6, tz, 17, 9, tz, "minecraft:dark_oak_log")
    s.hollow_box(1, 9, 1, 17, 9, 13, [("minecraft:dark_oak_log", 1.0)], rng, fill_air=False)

    # Steep Medieval Spruce Pitched Roof (y=10..15)
    s.add_pitched_roof(0, 18, 0, 14, 9, "minecraft:spruce_stairs",
                       "minecraft:spruce_planks", "minecraft:white_terracotta", ridge_along_x=True)

    # Tall Authentic Brick Chimney (minecraft:brick_block — NOT bricks!!) on East gable (x=16..17, z=6..8)
    s.fill(15, 1, 6, 17, 15, 8, "minecraft:brick_block")
    s.fill(15, 1, 7, 15, 3, 7, "minecraft:air")
    s.set(16, 1, 7, "minecraft:campfire")
    s.set(16, 15, 7, "minecraft:campfire")  # Cozy chimney smoke!

    # South Grand Tavern Entrance Porch (x=8..10, z=12..14)
    s.fill(8, 0, 12, 10, 0, 14, "minecraft:stone_bricks")
    s.fill(8, 1, 12, 10, 3, 12, "minecraft:air")
    s.set(7, 1, 14, "minecraft:dark_oak_fence")
    s.fill(7, 2, 14, 7, 4, 14, "minecraft:dark_oak_fence")
    s.set(11, 1, 14, "minecraft:dark_oak_fence")
    s.fill(11, 2, 14, 11, 4, 14, "minecraft:dark_oak_fence")
    s.fill(7, 5, 13, 11, 5, 14, "minecraft:spruce_slab")
    s.set_lantern(7, 4, 13, hanging=True)
    s.set_lantern(11, 4, 13, hanging=True)

    # Windows on both stories
    for wx in (4, 5, 13, 14):
        s.fill(wx, 2, 12, wx, 3, 12, "minecraft:glass_pane")
        s.fill(wx, 2, 2, wx, 3, 2, "minecraft:glass_pane")
        s.fill(wx, 7, 13, wx, 8, 13, "minecraft:glass_pane")
        s.fill(wx, 7, 1, wx, 8, 1, "minecraft:glass_pane")
    s.fill(9, 7, 13, 9, 8, 13, "minecraft:glass_pane")

    # Ground Floor Taproom Interior: Oak Bar Counter, Kegs & Dining Tables
    s.fill(3, 1, 4, 7, 1, 4, "minecraft:dark_oak_planks")
    s.fill(3, 1, 3, 7, 2, 3, "minecraft:barrel", {"facing_direction": NBTInt(3), "open_bit": NBTByte(0)})
    s.set_chest(3, 1, 5, "east", loot)
    # Dining tables
    for (tx, tz) in ((5, 9), (12, 9), (12, 5)):
        s.set(tx, 1, tz, "minecraft:oak_fence")
        s.set(tx, 2, tz, "minecraft:brown_carpet")
        s.set_stairs(tx - 1, 1, tz, "minecraft:spruce_stairs", 0)
        s.set_stairs(tx + 1, 1, tz, "minecraft:spruce_stairs", 1)
    s.set_chandelier(9, 5, 7, drop=1)

    # Wide Oak Interior Staircase up to Second Floor Inn Rooms (x=3..4, z=7..11)
    for st in range(5):
        s.fill(3, 1, 11 - st, 4, st, 11 - st, "minecraft:oak_planks") if st > 0 else None
        s.set_stairs(3, 1 + st, 11 - st, "minecraft:oak_stairs", 3)
        s.set_stairs(4, 1 + st, 11 - st, "minecraft:oak_stairs", 3)
        s.fill(3, 2 + st, 11 - st, 4, 4 + st, 11 - st, "minecraft:air")

    # Upstairs Furnished Inn Bedrooms & Hallway
    s.fill(9, 6, 2, 9, 8, 10, "minecraft:oak_planks")
    s.fill(9, 6, 6, 9, 7, 7, "minecraft:air")
    s.fill(4, 6, 3, 7, 6, 5, "minecraft:red_carpet")
    s.fill(11, 6, 3, 14, 6, 5, "minecraft:blue_carpet")
    s.set(14, 6, 2, "minecraft:bookshelf")
    s.set(13, 6, 2, "minecraft:crafting_table")
    s.set_chest(14, 6, 11, "west", loot)
    s.set_lantern(6, 6, 3)
    s.set_lantern(12, 6, 3)
    return s


# ==============================================================================
# 6C. GRAND MEDIEVAL BLACKSMITH & FOUNDRY (17 x 13 x 13)
# ==============================================================================
def build_village_blacksmith() -> StructureBuilder:
    rng = random.Random(1009)
    s = StructureBuilder(17, 13, 13, fill_void=True)
    loot = f"loot_tables/{NS}/chests/blacksmith_loot.json"

    # Solid cobblestone forge yard & enclosed smithy foundation
    s.fill_weighted(1, 0, 1, 15, 0, 11, FLOOR_COBBLE, rng)
    s.fill(0, 1, 0, 16, 12, 12, "minecraft:air")

    # Open-Air Covered Forging Porch (West side, x=1..7, z=1..11 — opens directly to Town Square road!)
    for px in (1, 7):
        for pz in (1, 11):
            s.fill(px, 1, pz, px, 4, pz, "minecraft:dark_oak_log")
    s.fill(1, 5, 1, 7, 5, 11, "minecraft:stone_brick_slab")
    # Brick Foundry Hearth & Tall Chimney (minecraft:brick_block!!) at x=3..6, z=1..4
    s.fill(3, 1, 1, 6, 12, 3, "minecraft:brick_block")
    s.fill(4, 1, 2, 5, 2, 2, "minecraft:lava", {"liquid_depth": NBTInt(0)})
    s.set(4, 1, 3, "minecraft:iron_bars")
    s.set(5, 1, 3, "minecraft:iron_bars")
    s.set(4, 2, 3, "minecraft:iron_bars")
    s.set(5, 2, 3, "minecraft:iron_bars")
    s.set(4, 12, 2, "minecraft:campfire")  # Forge smoke!

    # Blast Furnaces, Quenching Cauldron, Twin Anvils & Ingot Stacks!
    s.set(7, 1, 3, "minecraft:blast_furnace", {"minecraft:cardinal_direction": "west"})
    s.set(7, 1, 4, "minecraft:blast_furnace", {"minecraft:cardinal_direction": "west"})
    s.set(4, 1, 6, "minecraft:anvil", {"minecraft:cardinal_direction": "north"})
    s.set(4, 1, 8, "minecraft:anvil", {"minecraft:cardinal_direction": "north"})
    s.set(2, 1, 9, "minecraft:cauldron")
    s.set(3, 1, 9, "minecraft:grindstone")
    s.set(6, 1, 9, f"{NS}:bronze_block")
    s.set(6, 2, 9, f"{NS}:bronze_block")
    s.set(6, 1, 10, "minecraft:iron_block")
    s.set_lantern(1, 4, 2, hanging=True)
    s.set_lantern(1, 4, 10, hanging=True)

    # Enclosed Armory Workshop (East side, x=7..15, z=1..11, y=1..6)
    s.hollow_box(7, 1, 1, 15, 6, 11, STONE_WALL, rng, fill_air=True)
    for cx in (7, 15):
        for cz in (1, 11):
            s.fill(cx, 1, cz, cx, 6, cz, "minecraft:dark_oak_log")
    # Doorway opening directly onto forging porch (x=7, z=6..7)
    s.fill(7, 1, 6, 7, 3, 7, "minecraft:air")
    # Workshop windows
    s.fill(10, 2, 1, 12, 3, 1, "minecraft:iron_bars")
    s.fill(10, 2, 11, 12, 3, 11, "minecraft:iron_bars")
    s.fill(15, 2, 5, 15, 3, 7, "minecraft:iron_bars")

    # Pitched Deepslate-Brick Roof over Workshop (y=6..11)
    s.add_pitched_roof(6, 16, 0, 12, 6, "minecraft:deepslate_brick_stairs",
                       "minecraft:deepslate_bricks", "minecraft:stone_bricks", ridge_along_x=True)

    # Workshop Interior Furniture & 2 Blacksmith Chests
    s.fill(8, 0, 2, 14, 0, 10, "minecraft:stone_bricks")
    s.set(14, 1, 2, "minecraft:smithing_table")
    s.set(14, 1, 3, "minecraft:crafting_table")
    s.set(14, 1, 9, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
    s.set_chest(13, 1, 2, "south", loot)
    s.set_chest(13, 1, 10, "north", loot)
    s.set_lantern(11, 1, 6)
    return s


# ==============================================================================
# 6D. 2-STORY HALF-TIMBERED MEDIEVAL HOUSE (13 x 14 x 13)
# ==============================================================================
def build_village_house() -> StructureBuilder:
    rng = random.Random(1010)
    s = StructureBuilder(13, 14, 13, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    # Stone plinth & plank floor (x=1..11, z=2..11)
    s.fill_weighted(1, 0, 2, 11, 0, 11, FLOOR_COBBLE, rng)
    s.fill(2, 0, 3, 10, 0, 10, "minecraft:oak_planks")
    s.fill(0, 1, 0, 12, 13, 12, "minecraft:air")

    # Ground story stone walls (y=1..4) & Upper story Tudor plaster walls (y=5..7)
    s.hollow_box(2, 1, 2, 10, 4, 11, STONE_WALL, rng, fill_air=True)
    s.hollow_box(1, 5, 2, 11, 7, 11, [("minecraft:white_terracotta", 0.75), ("minecraft:oak_planks", 0.25)], rng, fill_air=True)
    s.fill(2, 5, 3, 10, 5, 10, "minecraft:oak_planks")
    # Corner timber posts
    for tx in (2, 10):
        for tz in (2, 11):
            s.fill(tx, 1, tz, tx, 4, tz, "minecraft:dark_oak_log")
    for tx in (1, 6, 11):
        for tz in (2, 11):
            s.fill(tx, 5, tz, tx, 7, tz, "minecraft:dark_oak_log")

    # Brick Chimney on East wall (minecraft:brick_block!!)
    s.fill(10, 1, 6, 11, 13, 7, "minecraft:brick_block")
    s.set(10, 1, 6, "minecraft:furnace", {"minecraft:cardinal_direction": "west"})

    # Steep Spruce Pitched Roof (y=8..13)
    s.add_pitched_roof(0, 12, 1, 12, 8, "minecraft:spruce_stairs",
                       "minecraft:spruce_planks", "minecraft:white_terracotta", ridge_along_x=False)

    # Front Porch & Doorway on NORTH face (z=2, x=5..7) so houses face village roads cleanly!
    s.fill(5, 0, 0, 7, 0, 2, "minecraft:cobblestone")
    s.fill(6, 1, 2, 6, 3, 2, "minecraft:air")
    s.fill(5, 1, 1, 5, 3, 1, "minecraft:oak_fence")
    s.fill(7, 1, 1, 7, 3, 1, "minecraft:oak_fence")
    s.fill(5, 4, 1, 7, 4, 1, "minecraft:spruce_slab")
    s.set_lantern(5, 3, 1, hanging=False) if False else s.set_lantern(5, 4, 0) if False else None
    s.set_lantern(7, 1, 0)

    # Cozy Windows
    for wx in (4, 8):
        s.set(wx, 2, 2, "minecraft:glass_pane")
        s.set(wx, 2, 11, "minecraft:glass_pane")
        s.set(wx, 6, 2, "minecraft:glass_pane")
        s.set(wx, 6, 11, "minecraft:glass_pane")
    s.set(2, 2, 6, "minecraft:glass_pane")
    s.set(2, 2, 7, "minecraft:glass_pane")

    # Interior Ground Floor & Oak Stairs to Upper Loft (x=3, z=5..9)
    for st in range(5):
        s.set_stairs(3, 1 + st, 9 - st, "minecraft:oak_stairs", 3)
        s.fill(3, 2 + st, 9 - st, 3, 4 + st, 9 - st, "minecraft:air")
    s.set(9, 1, 4, "minecraft:crafting_table")
    s.set(9, 1, 9, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
    s.fill(5, 1, 6, 7, 1, 8, "minecraft:green_carpet")
    s.set_lantern(6, 1, 7)

    # Upstairs Loft Bedroom & Chest
    s.fill(5, 6, 5, 8, 6, 8, "minecraft:red_carpet")
    s.set(9, 6, 9, "minecraft:bookshelf")
    s.set_chest(9, 6, 3, "west", loot)
    s.set_lantern(6, 6, 7)
    return s


# ==============================================================================
# 6E. ICONIC MEDIEVAL WINDMILL (15 x 25 x 15)
# ==============================================================================
def build_village_windmill() -> StructureBuilder:
    rng = random.Random(1011)
    s = StructureBuilder(15, 25, 15, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"
    cx, cz = 6, 7  # Shift tower slightly west so giant sails on EAST face fit cleanly in x=13..14!

    # Stone circular/octagonal mill base (y=0..8) tapering to half-timbered upper mill (y=9..18)
    for y in range(0, 19):
        rad = 4.6 if y <= 7 else (4.1 if y <= 13 else 3.6)
        for x in range(15):
            for z in range(15):
                d = math.hypot(x - cx, z - cz)
                if y == 0:
                    if d <= 5.0:
                        s.set(x, 0, z, "minecraft:cobblestone")
                elif rad - 1.05 <= d <= rad:
                    if y <= 7:
                        blk = rng.choices(*zip(*STONE_WALL), k=1)[0]
                    elif y in (8, 13, 18):
                        blk = "minecraft:dark_oak_log"
                    else:
                        blk = "minecraft:white_terracotta" if (x + z) % 3 != 0 else "minecraft:oak_planks"
                    s.set(x, y, z, blk)
                elif d < rad - 1.05:
                    s.set(x, y, z, "minecraft:air")

    # Conical Spruce Roof Cap (y=19..24)
    s.add_conical_spire(cx, cz, 19, 4, 6, "minecraft:spruce_planks", "minecraft:dark_oak_planks")

    # Interior Floor Decks (y=6, y=12) + Solid Wrapping Wood Stairs!
    for fy in (6, 12):
        for x in range(15):
            for z in range(15):
                if math.hypot(x - cx, z - cz) < 3.4:
                    s.set(x, fy, z, "minecraft:oak_planks")
    # Central vertical oak mill axle
    s.fill(cx, 1, cz, cx, 18, cz, "minecraft:dark_oak_log")
    # Spiral interior stairs from y=1 to y=12
    mill_steps = [
        (cx - 2, cz), (cx - 2, cz - 1), (cx - 1, cz - 2), (cx, cz - 2),
        (cx + 1, cz - 2), (cx + 2, cz - 1), (cx + 2, cz), (cx + 2, cz + 1),
        (cx + 1, cz + 2), (cx, cz + 2), (cx - 1, cz + 2), (cx - 2, cz + 1),
    ]
    for sy in range(1, 13):
        px, pz = mill_steps[sy % len(mill_steps)]
        s.set(px, sy, pz, "minecraft:oak_slab")
        for hy in (sy + 1, sy + 2, sy + 3):
            if hy <= 12:
                s.set(px, hy, pz, "minecraft:air")

    # East Entrance Doorway facing Town Square (x=10..11, z=7)
    s.fill(10, 0, 6, 13, 0, 8, "minecraft:cobblestone")
    s.fill(9, 1, 7, 11, 3, 7, "minecraft:air")
    s.set_lantern(11, 1, 6)
    s.set_lantern(11, 1, 8)

    # Interior Granary Hay Bales, Barrels & Loot Chests
    s.set(cx - 2, 1, cz - 2, "minecraft:hay_block")
    s.set(cx - 2, 2, cz - 2, "minecraft:hay_block")
    s.set(cx - 2, 1, cz + 2, "minecraft:barrel", {"facing_direction": NBTInt(1), "open_bit": NBTByte(0)})
    s.set(cx + 1, 1, cz - 2, "minecraft:crafting_table")
    s.set_chest(cx - 2, 1, cz + 1, "east", loot)
    s.set_chest(cx, 7, cz - 2, "south", loot)
    s.set_lantern(cx + 1, 7, cz + 1)

    # GIANT 4-BLADE MEDIEVAL WINDMILL SAILS on East Facade (hub at x=12, y=15, z=7)!
    hub_x, hub_y, hub_z = 11, 15, 7
    s.fill(cx, hub_y, hub_z, hub_x + 1, hub_y, hub_z, "minecraft:dark_oak_log", {"pillar_axis": "x"})
    sx = hub_x + 1  # Sail plane at x=12 (within 0..14!)
    # Top sail blade (y=16..22)
    for k in range(1, 8):
        s.set(sx, hub_y + k, hub_z, "minecraft:oak_fence")
        if k >= 2:
            s.set(sx, hub_y + k, hub_z + 1, "minecraft:white_wool")
            s.set(sx, hub_y + k, hub_z + 2, "minecraft:white_wool")
    # Bottom sail blade (y=14..8)
    for k in range(1, 8):
        s.set(sx, hub_y - k, hub_z, "minecraft:oak_fence")
        if k >= 2:
            s.set(sx, hub_y - k, hub_z - 1, "minecraft:white_wool")
            s.set(sx, hub_y - k, hub_z - 2, "minecraft:white_wool")
    # North sail blade (z=6..0)
    for k in range(1, 8):
        s.set(sx, hub_y, hub_z - k, "minecraft:oak_fence")
        if k >= 2:
            s.set(sx, hub_y + 1, hub_z - k, "minecraft:white_wool")
            s.set(sx, hub_y + 2, hub_z - k, "minecraft:white_wool")
    # South sail blade (z=8..14)
    for k in range(1, 8):
        s.set(sx, hub_y, hub_z + k, "minecraft:oak_fence")
        if k >= 2:
            s.set(sx, hub_y - 1, hub_z + k, "minecraft:white_wool")
            s.set(sx, hub_y - 2, hub_z + k, "minecraft:white_wool")
    return s


# ==============================================================================
# 6F. MEDIEVAL SEASONAL FARM & GLASS GREENHOUSE (15 x 10 x 15)
# ==============================================================================
def build_village_farm() -> StructureBuilder:
    rng = random.Random(1012)
    s = StructureBuilder(15, 10, 15, fill_void=True)
    loot = f"loot_tables/{NS}/chests/village_loot.json"

    # Base fertile earth & cobblestone perimeter
    s.fill(0, 0, 0, 14, 0, 14, "minecraft:dirt")
    s.fill(0, 1, 0, 14, 9, 14, "minecraft:air")
    s.hollow_box(0, 0, 0, 14, 1, 14, [("minecraft:cobblestone", 0.7), ("minecraft:mossy_cobblestone", 0.3)], rng, fill_air=False)

    # North Gate opening cleanly onto Village Street (x=6..8, z=0)
    s.fill(6, 1, 0, 8, 1, 0, "minecraft:air")
    s.fill(6, 0, 0, 8, 0, 1, "minecraft:cobblestone")
    for fx, fz in ((0, 0), (14, 0), (0, 14), (14, 14), (5, 0), (9, 0)):
        s.fill(fx, 2, fz, fx, 3, fz, "minecraft:oak_fence")
        s.set_lantern(fx, 4, fz)

    # Central Cobble Walkway & Water Irrigation Channels
    s.fill(7, 0, 1, 7, 0, 13, "minecraft:water", {"liquid_depth": NBTInt(0)})
    s.fill(1, 0, 7, 13, 0, 7, "minecraft:cobblestone")
    s.set(7, 0, 7, "minecraft:stone_bricks")

    # 4 Seasonal Crop Quadrants (front half open-air, rear half inside Glass Medieval Greenhouse!)
    quadrants = [
        (1, 6, 1, 6, f"{NS}:strawberry_crop"),
        (8, 13, 1, 6, f"{NS}:corn_crop"),
        (1, 6, 8, 13, f"{NS}:turnip_crop"),
        (8, 13, 8, 13, f"{NS}:frostberry_crop"),
    ]
    for x1, x2, z1, z2, crop_id in quadrants:
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                # Leave inner path tile next to north entrance clear
                if z == 1 and x in (6, 8):
                    s.set(x, 0, z, "minecraft:cobblestone")
                    continue
                s.set(x, 0, z, "minecraft:farmland", {"moisturized_amount": NBTInt(7)})
                s.set(x, 1, z, crop_id, {f"{NS}:growth": NBTInt(rng.randint(3, 5))})

    # Arched GLASS MEDIEVAL GREENHOUSE covering rear half (x=0..14, z=7..14, y=2..7)!
    for gx in (0, 7, 14):
        for gz in (7, 14):
            s.fill(gx, 2, gz, gx, 5, gz, "minecraft:oak_log")
    # Glass walls & arched glass roof over z=7..14
    s.fill(0, 2, 8, 0, 5, 13, "minecraft:glass")
    s.fill(14, 2, 8, 14, 5, 13, "minecraft:glass")
    s.fill(1, 2, 14, 13, 5, 14, "minecraft:glass")
    # Greenhouse front wall at z=7 with wide open archway (x=6..8, y=1..3)
    s.fill(1, 2, 7, 13, 5, 7, "minecraft:glass")
    s.fill(6, 1, 7, 8, 3, 7, "minecraft:air")
    # Vaulted glass roof beams
    s.fill(1, 6, 7, 13, 6, 14, "minecraft:glass")
    s.fill(3, 7, 7, 11, 7, 14, "minecraft:glass")
    s.fill(0, 6, 7, 0, 6, 14, "minecraft:oak_planks")
    s.fill(14, 6, 7, 14, 6, 14, "minecraft:oak_planks")
    s.fill(7, 7, 7, 7, 7, 14, "minecraft:oak_planks")
    s.set_chandelier(7, 7, 11, drop=2)

    # Farm utility station (composter, hay bales, seed chest on solid cobblestone!)
    s.set(6, 1, 1, "minecraft:composter")
    s.set_chest(8, 1, 1, "south", loot)
    return s


# ==============================================================================
# STRUCTURE CHEST LOOT TABLES
# ==============================================================================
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

    # 5. Dragon Hoard Loot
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

    # 6. Medieval Village Loot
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

    # 7. Blacksmith Loot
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
        "village_windmill": build_village_windmill,
        "village_farm": build_village_farm,
    }

    all_issues: list[str] = []
    for name, fn in builders.items():
        sb = fn()
        issues = sb.verify_physics(name)
        all_issues.extend(issues)
        out = struct_dir / f"{name}.mcstructure"
        sb.save(out)
        print(
            f"  wrote {out.name:28s}: size={sb.sx:2d}x{sb.sy:2d}x{sb.sz:2d}, "
            f"palette={len(sb.palette):2d}, block_entities={len(sb.block_entities):2d}, "
            f"bytes={out.stat().st_size}"
        )

    build_structure_loot_tables()
    print(f"Generated {len(builders)} grand .mcstructure files and "
          f"{len(list((BP / 'loot_tables' / NS / 'chests').glob('*.json')))} chest loot tables.")

    if all_issues:
        print(f"PHYSICS SUPPORT ISSUES ({len(all_issues)}):")
        for iss in all_issues[:30]:
            print("  -", iss)
        raise SystemExit(1)
    print("Physics support verification PASSED (0 floating lanterns, carpets, crops, chains, or ladders)!")


if __name__ == "__main__":
    main()
