"""Core voxel + jigsaw tooling for Larson's Medieval jigsaw worldgen.

Every piece is a rigid Bedrock ``.mcstructure`` template.  Pieces connect
through real ``minecraft:jigsaw`` blocks (JigsawBlock block entities), and the
registry writes the matching ``worldgen`` JSON (template pools, jigsaw
structures, structure sets).

Conventions shared by every family:
  * Local ``y = 0`` is the ground layer (road surface / floor).  Horizontal
    connectors sit in that layer, so all connected pieces share one floor level.
  * A connector's ``final_state`` is the ground block it stands in.
  * Pieces fill their whole bounding box with explicit air unless a cell is
    deliberately left as structure void (e.g. under a stilt deck), so terrain,
    grass and stray tree parts inside a piece are cleared.
"""
from __future__ import annotations

import json
import random
import sys
import zlib
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from gen_structures import (  # noqa: E402
    BLOCK_VERSION,
    BP,
    NS,
    TAG_COMPOUND,
    TAG_FLOAT,
    TAG_INT,
    TAG_LIST,
    NBTByte,
    NBTInt,
    NBTList,
    StructureBuilder,
    encode_nbt_root,
)

MC = "minecraft:"
FORMAT = "1.26.70"
STRUCT_ROOT = BP / "structures" / NS / "jigsaw"
WORLDGEN = BP / "worldgen"
MANIFEST = Path(__file__).resolve().parent / "generated_worldgen_files.json"
LOOT_PREFIX = f"loot_tables/{NS}/chests"

FACE = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}
VEC = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}
# Stair "weirdo_direction": the side the tall back of the stair sits on.
STAIR = {"east": 0, "west": 1, "south": 2, "north": 3}
# Bed / loom / fence-gate style "direction" ints (0=south,1=west,2=north,3=east).
DIR4 = {"south": 0, "west": 1, "north": 2, "east": 3}
LEFT_OF = {"north": "west", "west": "south", "south": "east", "east": "north"}
RIGHT_OF = {v: k for k, v in LEFT_OF.items()}

# Dye colour indices used by beds and banners.
COLOR = {"white": 0, "orange": 1, "magenta": 2, "light_blue": 3, "yellow": 4, "lime": 5, "pink": 6,
         "gray": 7, "light_gray": 8, "cyan": 9, "purple": 10, "blue": 11, "brown": 12, "green": 13,
         "red": 14, "black": 15}

AIR = MC + "air"

# Blocks that never count as a solid neighbour for fence / wall / pane joins.
_THIN = ("air", "water", "lava", "pane", "iron_bars", "fence", "_wall", "door", "trapdoor", "stairs", "slab",
         "carpet", "torch", "lantern", "chain", "rail", "sign", "banner", "bed", "chest", "campfire", "bell",
         "candle", "leaves", "crop", "wheat", "carrots", "potatoes", "beetroot", "poppy", "dandelion", "tulip",
         "orchid", "allium", "bluet", "daisy", "cornflower", "lily", "short_grass", "tall_grass", "fern", "vine",
         "sweet_berry", "flower_pot", "lectern", "brewing_stand", "cauldron", "anvil", "grindstone", "hopper",
         "snow_layer", "web", "end_rod", "lightning_rod", "decorated_pot", "jigsaw", "frond", "farmland",
         "grass_path", "composter", "stonecutter", "enchanting", "cake", "button", "lever", "pressure_plate",
         "scaffolding", "glass")


def _is_solid(name):
    if name is None:
        return False
    return not any(t in name for t in _THIN)


# Vanilla blocks that carry pillar_axis besides *_log/_wood/_stem/_hyphae (from mojang-blocks.json 1.26.70)
_AXIS_BLOCKS = {MC + n for n in (
    "bamboo_block", "stripped_bamboo_block", "basalt", "polished_basalt", "bone_block", "calcite_pillar",
    "chiseled_quartz_block", "quartz_block", "quartz_pillar", "smooth_quartz", "purpur_block", "purpur_pillar",
    "deepslate", "infested_deepslate", "hay_block", "iron_chain", "muddy_mangrove_roots", "creaking_heart",
    "ochre_froglight", "pearlescent_froglight", "verdant_froglight")}


def has_axis(block: str) -> bool:
    return block.endswith(("_log", "_wood", "_stem", "_hyphae", "copper_chain")) or block in _AXIS_BLOCKS


class Piece(StructureBuilder):
    """A jigsaw-ready template piece."""

    def __init__(self, path: str, sx: int, sy: int, sz: int, air: bool = True):
        super().__init__(sx, sy, sz, fill_void=not air)
        self.path = path  # e.g. "towns/heartland/plaza"
        self.entities: list[dict] = []
        self.jigsaws: list[dict] = []
        self.rng = random.Random(zlib.crc32(path.encode()))

    # -- location helpers -------------------------------------------------
    @property
    def location(self) -> str:
        return f"{NS}/jigsaw/{self.path}"

    # -- raw block access --------------------------------------------------
    def set(self, x, y, z, block, states=None):  # noqa: A003 - mirrors StructureBuilder
        if states and "pillar_axis" in states and block and not has_axis(block):
            # style palettes swap logs for stone (e.g. cut sandstone frames): drop the axis there
            states = {k: v for k, v in states.items() if k != "pillar_axis"} or None
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            i = self._idx(x, y, z)
            self.grid[i] = -1 if block is None else self._pal(block, states)
            self.block_entities.pop(i, None)

    def name_at(self, x, y, z):
        return self.get(x, y, z)[0]

    def box(self, x1, y1, z1, x2, y2, z2, block, states=None):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    self.set(x, y, z, block, states)

    def mix(self, x1, y1, z1, x2, y2, z2, weighted, states=None):
        """Fill with a weighted random mix [(block, weight), ...]."""
        blocks = [b for b, _ in weighted]
        weights = [w for _, w in weighted]
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    self.set(x, y, z, self.rng.choices(blocks, weights)[0], states)

    def walls(self, x1, y1, z1, x2, y2, z2, block, states=None):
        """Four vertical walls of a box (no floor / ceiling)."""
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                self.set(x, y, z1, block, states)
                self.set(x, y, z2, block, states)
            for z in range(z1, z2 + 1):
                self.set(x1, y, z, block, states)
                self.set(x2, y, z, block, states)

    def walls_mix(self, x1, y1, z1, x2, y2, z2, weighted):
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                self.mix(x, y, z1, x, y, z1, weighted)
                self.mix(x, y, z2, x, y, z2, weighted)
            for z in range(z1, z2 + 1):
                self.mix(x1, y, z, x1, y, z, weighted)
                self.mix(x2, y, z, x2, y, z, weighted)

    def replace(self, x1, y1, z1, x2, y2, z2, old, new, states=None):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    if self.name_at(x, y, z) == old:
                        self.set(x, y, z, new, states)

    # -- shaped blocks ------------------------------------------------------
    def stairs(self, x, y, z, block, high_side, top=False):
        """Stair whose tall back is on ``high_side`` (north/south/east/west)."""
        self.set(x, y, z, block, {"upside_down_bit": bool(top), "weirdo_direction": NBTInt(STAIR[high_side])})

    def slab(self, x, y, z, block, top=False):
        self.set(x, y, z, block, {"minecraft:vertical_half": "top" if top else "bottom"})

    def log(self, x, y, z, block, axis="y"):
        self.set(x, y, z, block, {"pillar_axis": axis})

    def logs(self, x1, y1, z1, x2, y2, z2, block, axis="y"):
        self.box(x1, y1, z1, x2, y2, z2, block, {"pillar_axis": axis})

    def leaves(self, x, y, z, block):
        if block.startswith(MC):
            self.set(x, y, z, block, {"persistent_bit": True, "update_bit": False})
        else:
            self.set(x, y, z, block)

    def lantern(self, x, y, z, hanging=False, soul=False):
        self.set(x, y, z, MC + ("soul_lantern" if soul else "lantern"), {"hanging": bool(hanging)})

    def chandelier(self, x, y_ceiling, z, drop=2, soul=False):
        for k in range(1, drop):
            self.set(x, y_ceiling - k, z, MC + "iron_chain", {"pillar_axis": "y"})
        self.lantern(x, y_ceiling - drop, z, hanging=True, soul=soul)

    def door(self, x, y, z, block, facing, hinge=False):
        st = {"minecraft:cardinal_direction": facing, "door_hinge_bit": bool(hinge), "open_bit": False}
        self.set(x, y, z, block, dict(st, upper_block_bit=False))
        self.set(x, y + 1, z, block, dict(st, upper_block_bit=True))

    def trapdoor(self, x, y, z, block, facing, open_=False, top=False):
        self.set(x, y, z, block, {"direction": NBTInt(DIR4[facing]), "open_bit": bool(open_),
                                  "upside_down_bit": bool(top)})

    def gate(self, x, y, z, block, facing, open_=False):
        self.set(x, y, z, block, {"minecraft:cardinal_direction": facing, "in_wall_bit": False,
                                  "open_bit": bool(open_)})

    def facing_block(self, x, y, z, block, facing):
        self.set(x, y, z, block, {"minecraft:cardinal_direction": facing})

    def campfire(self, x, y, z, lit=True):
        self.set(x, y, z, MC + "campfire", {"extinguished": not lit, "minecraft:cardinal_direction": "north"})

    def hay(self, x, y, z, axis="y"):
        self.set(x, y, z, MC + "hay_block", {"pillar_axis": axis, "deprecated": NBTInt(0)})

    def water(self, x, y, z):
        self.set(x, y, z, MC + "water", {"liquid_depth": NBTInt(0)})

    def farmland(self, x, y, z):
        self.set(x, y, z, MC + "farmland", {"moisturized_amount": NBTInt(7)})

    def crop(self, x, y, z, block, growth):
        if block.startswith(NS):
            self.set(x, y, z, block, {f"{NS}:growth": NBTInt(min(5, growth))})
        else:
            self.set(x, y, z, block, {"growth": NBTInt(growth)})

    def bell(self, x, y, z, attachment="standing", direction="north"):
        self.set(x, y, z, MC + "bell", {"attachment": attachment, "direction": NBTInt(DIR4[direction]),
                                        "toggle_bit": False})

    def torch(self, x, y, z, facing="top"):
        self.set(x, y, z, MC + "torch", {"torch_facing_direction": facing})

    # -- blocks with block entities ----------------------------------------
    def _be(self, x, y, z, data):
        data = dict(data)
        data.update({"x": NBTInt(x), "y": NBTInt(y), "z": NBTInt(z), "isMovable": NBTByte(1)})
        self.block_entities[self._idx(x, y, z)] = {"block_entity_data": data}

    def chest(self, x, y, z, facing, loot):
        self.set(x, y, z, MC + "chest", {"minecraft:cardinal_direction": facing})
        self._be(x, y, z, {"id": "Chest", "LootTable": f"{LOOT_PREFIX}/{loot}.json", "LootTableSeed": NBTInt(0)})

    def barrel(self, x, y, z, loot=None, facing="up"):
        self.set(x, y, z, MC + "barrel", {"facing_direction": NBTInt(FACE[facing]), "open_bit": False})
        if loot:
            self._be(x, y, z, {"id": "Barrel", "LootTable": f"{LOOT_PREFIX}/{loot}.json",
                               "LootTableSeed": NBTInt(0)})

    def bed(self, x, y, z, head_dir, color="red"):
        """Foot at (x,y,z); the head lies one block toward ``head_dir``."""
        dx, dz = VEC[head_dir]
        for part, (px, pz) in ((False, (x, z)), (True, (x + dx, z + dz))):
            self.set(px, y, pz, MC + "bed", {"direction": NBTInt(DIR4[head_dir]), "head_piece_bit": part,
                                             "occupied_bit": False})
            self._be(px, y, pz, {"id": "Bed", "color": NBTByte(COLOR[color])})

    def banner(self, x, y, z, facing, base="red", patterns=()):
        """Wall banner hanging on the face of the block behind it, facing ``facing``."""
        self.set(x, y, z, MC + "wall_banner", {"facing_direction": NBTInt(FACE[facing])})
        pats = NBTList(TAG_COMPOUND, [{"Color": NBTInt(COLOR[c]), "Pattern": p} for p, c in patterns])
        self._be(x, y, z, {"id": "Banner", "Base": NBTInt(COLOR[base]), "Type": NBTInt(0), "Patterns": pats})

    def spawner(self, x, y, z, entity_id):
        self.set_spawner(x, y, z, entity_id)

    # -- jigsaw connectors ---------------------------------------------------
    def jig(self, x, y, z, facing, name, target="minecraft:empty", pool="minecraft:empty",
            final="minecraft:air", joint="rollable", priority=0, selection=0):
        self.set(x, y, z, MC + "jigsaw", {"facing_direction": NBTInt(FACE[facing]), "rotation": NBTInt(0)})
        self._be(x, y, z, {
            "id": "JigsawBlock", "final_state": final, "joint": joint, "name": name, "target": target,
            "target_pool": pool, "placement_priority": NBTInt(priority), "selection_priority": NBTInt(selection),
        })
        self.jigsaws.append({"pos": (x, y, z), "facing": facing, "name": name, "target": target, "pool": pool,
                             "final": final})

    # -- entities -------------------------------------------------------------
    def ent(self, identifier, x, y, z, name=None, yaw=0.0):
        e = {
            "identifier": identifier if ":" in identifier else MC + identifier,
            "Pos": NBTList(TAG_FLOAT, [float(x) + 0.5, float(y), float(z) + 0.5]),
            "Rotation": NBTList(TAG_FLOAT, [float(yaw), 0.0]),
            "Persistent": NBTByte(1),
        }
        if name:
            e["CustomName"] = name
            e["CustomNameVisible"] = NBTByte(0)
        self.entities.append(e)

    def marker(self, x, y, z, kind):
        """Invisible landmark marker the script turns into a Wayfinder entry."""
        self.ent(f"{NS}:landmark_marker", x, y, z, name=f"lm_landmark:{kind}")

    # -- finishing --------------------------------------------------------------
    def _connect(self):
        """Give fences, walls, panes and bars their neighbour connection states."""
        for x in range(self.sx):
            for y in range(self.sy):
                for z in range(self.sz):
                    name, st = self.get(x, y, z)
                    if not name:
                        continue
                    kind = None
                    if name.endswith("_fence") or name == MC + "fence":
                        kind = "fence"
                    elif name.endswith("_wall") and "sign" not in name:
                        kind = "wall"
                    elif name.endswith("glass_pane") or name == MC + "iron_bars":
                        kind = "pane"
                    if not kind:
                        continue
                    conn = {}
                    for d, (dx, dz) in VEC.items():
                        n = self.name_at(x + dx, y, z + dz)
                        if n is None:
                            ok = False
                        elif kind == "fence":
                            ok = n.endswith("_fence") or "fence_gate" in n or _is_solid(n)
                        elif kind == "wall":
                            ok = (n.endswith("_wall") or "fence_gate" in n or n.endswith("glass_pane")
                                  or n == MC + "iron_bars" or _is_solid(n))
                        else:
                            ok = (n.endswith("glass_pane") or n == MC + "iron_bars" or n.endswith("_wall")
                                  or _is_solid(n))
                        conn[d] = ok
                    if kind == "wall":
                        above = self.name_at(x, y + 1, z)
                        straight = (conn["north"] and conn["south"] and not conn["east"] and not conn["west"]) or \
                                   (conn["east"] and conn["west"] and not conn["north"] and not conn["south"])
                        post = not straight or (above is not None and above != AIR)
                        tall = above is not None and (_is_solid(above) or above.endswith("_wall"))
                        new = {f"wall_connection_type_{d}": (("tall" if tall else "short") if c else "none")
                               for d, c in conn.items()}
                        new["wall_post_bit"] = bool(post)
                    else:
                        new = {f"minecraft:connection_{d}": bool(c) for d, c in conn.items()}
                    keep = {k: v for k, v in st.items() if not k.startswith(("wall_connection", "minecraft:connection"))
                            and k != "wall_post_bit"}
                    keep.update(new)
                    i = self._idx(x, y, z)
                    be = self.block_entities.get(i)
                    self.grid[i] = self._pal(name, keep)
                    if be:
                        self.block_entities[i] = be

    def finish(self):
        self._connect()
        return self

    def save(self, path: Path) -> None:  # noqa: D401 - adds entities to the base writer
        pal_nbt = NBTList(TAG_COMPOUND)
        used = sorted(set(i for i in self.grid if i >= 0))
        remap = {old: new for new, old in enumerate(used)}
        for old in used:
            name, st = self.palette[old]
            st_nbt = {k: (NBTByte(1 if v else 0) if isinstance(v, bool) else v) for k, v in st.items()}
            pal_nbt.append({"name": name, "states": st_nbt, "version": NBTInt(BLOCK_VERSION)})
        grid = [remap[i] if i >= 0 else -1 for i in self.grid]
        pos_data = {str(idx): data for idx, data in self.block_entities.items()}
        root = {
            "format_version": NBTInt(1),
            "size": NBTList(TAG_INT, [self.sx, self.sy, self.sz]),
            "structure": {
                "block_indices": NBTList(TAG_LIST, [NBTList(TAG_INT, grid), NBTList(TAG_INT, [-1] * len(grid))]),
                "entities": NBTList(TAG_COMPOUND, self.entities),
                "palette": {"default": {"block_palette": pal_nbt, "block_position_data": pos_data}},
            },
            "structure_world_origin": NBTList(TAG_INT, [0, 0, 0]),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode_nbt_root(root))


# ---------------------------------------------------------------------------
# Registry of pieces, pools, structures and structure sets
# ---------------------------------------------------------------------------
class Registry:
    def __init__(self):
        self.pieces: dict[str, Piece] = {}
        self.pools: dict[str, dict] = {}
        self.structures: dict[str, dict] = {}
        self.sets: dict[str, dict] = {}

    def add(self, piece: Piece) -> Piece:
        if piece.path in self.pieces:
            raise ValueError(f"duplicate piece {piece.path}")
        piece.finish()
        self.pieces[piece.path] = piece
        return piece

    def pool(self, pool_id: str, elements, fallback: str | None = None):
        """elements: [(Piece | path | None, weight)]; None = empty element."""
        out = []
        for el, w in elements:
            if el is None:
                out.append((None, w))
            else:
                path = el.path if isinstance(el, Piece) else el
                out.append((path, w))
        self.pools[pool_id] = {"elements": out, "fallback": fallback}
        return pool_id

    def structure(self, sid, start_pool, biome_filters, max_depth, *, max_distance=80, step="surface_structures",
                  terrain="beard_thin", projection="world_surface", start_height=0, start_jigsaw=None):
        d = {
            "description": {"identifier": sid},
            "step": step,
            "terrain_adaptation": terrain,
            "start_pool": start_pool,
            "max_depth": max_depth,
            "start_height": {"type": "constant", "value": {"absolute": start_height}},
            "heightmap_projection": projection,
            "max_distance_from_center": max_distance,
            "biome_filters": biome_filters,
        }
        if projection == "none":
            del d["heightmap_projection"]
        if start_jigsaw:
            d["start_jigsaw_name"] = start_jigsaw
        self.structures[sid] = d

    def structure_set(self, set_id, entries, salt, spacing, separation, spread="triangular"):
        self.sets[set_id] = {
            "description": {"identifier": set_id},
            "placement": {"type": "minecraft:random_spread", "salt": salt, "spacing": spacing,
                          "separation": separation, "spread_type": spread},
            "structures": [{"structure": s, "weight": w} for s, w in entries],
        }

    # -- output -----------------------------------------------------------------
    def write(self):
        """Write templates and worldgen JSON.

        Other generators (for example the race strongholds) share BP/worldgen, so only
        the files this generator wrote last time (listed in MANIFEST) are removed before
        writing. The template folder structures/larsons_medieval/jigsaw/ is ours alone.
        """
        import shutil
        if STRUCT_ROOT.exists():
            shutil.rmtree(STRUCT_ROOT)
        if MANIFEST.exists():
            for rel in json.loads(MANIFEST.read_text())["files"]:
                f = BP / rel
                if f.exists():
                    f.unlink()
        written: list[str] = []
        for p in self.pieces.values():
            p.save(STRUCT_ROOT / f"{p.path}.mcstructure")

        def fname(ident):
            return ident.split(":", 1)[1].replace("/", "_") + ".json"

        def _out(folder, ident, data):
            path = WORLDGEN / folder / fname(ident)
            _wjson(path, data)
            written.append(path.relative_to(BP).as_posix())

        for pid, pool in self.pools.items():
            elems = []
            for path, w in pool["elements"]:
                if path is None:
                    elems.append({"element": {"element_type": "minecraft:empty_pool_element"}, "weight": w})
                else:
                    elems.append({"element": {"element_type": "minecraft:single_pool_element",
                                              "location": self.pieces[path].location, "projection": "rigid"},
                                  "weight": w})
            body = {"description": {"identifier": pid}, "elements": elems}
            if pool["fallback"]:
                body["fallback"] = pool["fallback"]
            _out("template_pools", pid, {"format_version": FORMAT, "minecraft:template_pool": body})
        for sid, s in self.structures.items():
            _out("structures", sid, {"format_version": FORMAT, "minecraft:jigsaw": s})
        for sid, s in self.sets.items():
            _out("structure_sets", sid, {"format_version": FORMAT, "minecraft:structure_set": s})
        MANIFEST.write_text(json.dumps({"comment": "Worldgen files written by tools/gen_jigsaw_structures.py",
                                        "files": sorted(written)}, indent=1) + "\n")

    # -- self checks --------------------------------------------------------------
    def check(self) -> list[str]:
        issues = []
        names_by_pool: dict[str, set] = {}
        for pid, pool in self.pools.items():
            ns = set()
            for path, _ in pool["elements"]:
                if path is None:
                    continue
                if path not in self.pieces:
                    issues.append(f"pool {pid} references unknown piece {path}")
                    continue
                ns.update(j["name"] for j in self.pieces[path].jigsaws)
            names_by_pool[pid] = ns
            if pool["fallback"] and pool["fallback"] not in self.pools:
                issues.append(f"pool {pid} fallback {pool['fallback']} missing")
        for p in self.pieces.values():
            for j in p.jigsaws:
                x, y, z = j["pos"]
                if j["pool"] != "minecraft:empty":
                    if j["pool"] not in self.pools:
                        issues.append(f"{p.path}: jigsaw at {j['pos']} targets unknown pool {j['pool']}")
                    elif j["target"] not in names_by_pool[j["pool"]] and \
                            any(e is not None for e, _ in self.pools[j["pool"]]["elements"]):
                        issues.append(f"{p.path}: no piece in {j['pool']} has a jigsaw named {j['target']}")
                f = j["facing"]
                if f in VEC:
                    dx, dz = VEC[f]
                    nx, nz = x + dx, z + dz
                    if 0 <= nx < p.sx and 0 <= nz < p.sz:
                        issues.append(f"{p.path}: jigsaw at {j['pos']} facing {f} does not face out of the piece")
            issues.extend(p.verify_physics(p.path))
        for sid, s in self.structures.items():
            if s["start_pool"] not in self.pools:
                issues.append(f"structure {sid} start pool missing")
        for st in self.sets.values():
            pl = st["placement"]
            if not pl["separation"] * 2 < pl["spacing"]:
                issues.append(f"set {st['description']['identifier']}: separation must be < spacing / 2")
            for e in st["structures"]:
                if e["structure"] not in self.structures:
                    issues.append(f"set references unknown structure {e['structure']}")
        return issues


def _wjson(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


# Biome filter helpers ---------------------------------------------------------
def tag(t, neg=False):
    return {"test": "has_biome_tag", "operator": "!=" if neg else "==", "value": t}


def any_of(*tests):
    return {"any_of": list(tests)}

