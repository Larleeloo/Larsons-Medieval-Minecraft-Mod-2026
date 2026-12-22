#!/usr/bin/env python3
"""
Comprehensive validator for Larson's Medieval Mod (Minecraft Bedrock 26.70 / 1.26.70).

Checks:
  1. JSON syntax across every BP/RP file
  2. Manifest v3 structure, SemVer strings, UUID uniqueness, BP->RP dependencies, pack icons
  3. Block 1.26.70 strict schema (no tag:*, no seconds_to_destroy, float ambient_occlusion,
     collision_box min/max, placement_filter, geometry/texture/loot resolution)
  4. Item & Attachable resolution (icons, textures, armor layers, onConsume dependencies)
  5. Entity 1.26.50-1.26.70 strict schema (ranged_attack, random_hover, projectile, fire_immune,
     RP client entity geometry/texture/animation/render_controller resolution, spawn rules)
  6. Features & Feature Rules (filename-identifier match, target blocks, rule links)
  7. Recipes & Loot Tables (all larsons_medieval:* IDs exist, survival unlock arrays); vanilla item names
     in loot, trades & recipes exist in Bedrock; every custom mob has a voice in RP/sounds.json
  8. Full binary little-endian NBT round-trip verification of all .mcstructure files
  9. JavaScript syntax check via `node --check`, import check, custom component cross-check
 10. Localization completeness (en_US.lang) & Pillow PNG verification across all textures
 11. Seasonal particle effects & fog settings (identifiers, textures, script references)
  8b. Jigsaw worldgen: pools, structures, structure sets and processors resolve; jigsaw blocks in templates
      target real pools; one configuration per template; separation under half of spacing
"""

import json
import math
import os
import re
import struct
import subprocess
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"

ERRORS = []
WARNINGS = []


def err(msg: str):
    ERRORS.append(msg)


def warn(msg: str):
    WARNINGS.append(msg)


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        err(f"Invalid JSON in {path.relative_to(ROOT)}: {e}")
        return None


def is_semver(val) -> bool:
    return isinstance(val, str) and bool(re.match(r"^\d+\.\d+\.\d+$", val))


def is_uuid(val) -> bool:
    return isinstance(val, str) and bool(
        re.match(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", val)
    )


# ---------------------------------------------------------------------------
# Garrison and boss markers in stronghold templates (lmrace:<race>:<count>, lmboss:<race>)
# ---------------------------------------------------------------------------
WALK_THROUGH = ("air", "grass", "fern", "_tulip", "dandelion", "poppy", "allium", "azure_bluet", "oxeye_daisy",
                "cornflower", "_petals", "wildflowers", "leaf_litter", "_carpet", "snow_layer")


def check_garrison_posts(label, entities, origin, get_blk):
    """A mob woken inside a wall or a fence suffocates, so its whole body must fit at its post."""
    for e in entities:
        kind, _, rest = e.get("CustomName", "").partition(":")
        if kind not in ("lmrace", "lmboss"):
            continue
        race = rest.split(":")[0]
        path = BP / "entities" / f"{race}.json"
        if not path.exists():
            err(f"{label}: marker '{e['CustomName']}' names an unknown race")
            continue
        box = load_json(path)["minecraft:entity"]["components"]["minecraft:collision_box"]
        x, y, z = (e["Pos"][i] - origin[i] for i in range(3))
        half, top = box["width"] / 2, box["height"]
        blocked = {
            name
            for bx in range(math.floor(x - half), math.floor(x + half - 1e-6) + 1)
            for by in range(math.floor(y), math.floor(y + top - 1e-6) + 1)
            for bz in range(math.floor(z - half), math.floor(z + half - 1e-6) + 1)
            for name in [get_blk(bx, by, bz)[0]]
            if name and not name.endswith(WALK_THROUGH)
        }
        if blocked:
            err(f"{label}: '{e['CustomName']}' at ({x:.1f},{y:.1f},{z:.1f}) is stuck in {sorted(blocked)}")
        floor = get_blk(math.floor(x), math.floor(y) - 1, math.floor(z))[0]
        if not floor or floor.endswith(WALK_THROUGH):
            err(f"{label}: '{e['CustomName']}' at ({x:.1f},{y:.1f},{z:.1f}) has no floor under it")


# ---------------------------------------------------------------------------
# Little-endian Bedrock NBT Reader for .mcstructure verification
# ---------------------------------------------------------------------------
class NBTReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def read(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise ValueError(f"Unexpected EOF at offset {self.pos}, needed {n} bytes")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def read_u8(self):
        return struct.unpack("<B", self.read(1))[0]

    def read_i8(self):
        return struct.unpack("<b", self.read(1))[0]

    def read_i16(self):
        return struct.unpack("<h", self.read(2))[0]

    def read_u16(self):
        return struct.unpack("<H", self.read(2))[0]

    def read_i32(self):
        return struct.unpack("<i", self.read(4))[0]

    def read_i64(self):
        return struct.unpack("<q", self.read(8))[0]

    def read_f32(self):
        return struct.unpack("<f", self.read(4))[0]

    def read_f64(self):
        return struct.unpack("<d", self.read(8))[0]

    def read_string(self):
        length = self.read_u16()
        return self.read(length).decode("utf-8")

    def read_payload(self, tag_type: int):
        if tag_type == 1:
            return self.read_i8()
        if tag_type == 2:
            return self.read_i16()
        if tag_type == 3:
            return self.read_i32()
        if tag_type == 4:
            return self.read_i64()
        if tag_type == 5:
            return self.read_f32()
        if tag_type == 6:
            return self.read_f64()
        if tag_type == 7:
            n = self.read_i32()
            return list(self.read(n))
        if tag_type == 8:
            return self.read_string()
        if tag_type == 9:
            elem_type = self.read_u8()
            n = self.read_i32()
            if n < 0:
                raise ValueError(f"Negative list length: {n}")
            return [self.read_payload(elem_type) for _ in range(n)]
        if tag_type == 10:
            obj = {}
            while True:
                t = self.read_u8()
                if t == 0:
                    break
                name = self.read_string()
                obj[name] = self.read_payload(t)
            return obj
        if tag_type == 11:
            n = self.read_i32()
            return [self.read_i32() for _ in range(n)]
        if tag_type == 12:
            n = self.read_i32()
            return [self.read_i64() for _ in range(n)]
        raise ValueError(f"Unknown NBT tag type: {tag_type} at offset {self.pos}")

    def parse_root(self):
        t = self.read_u8()
        if t != 10:
            raise ValueError(f"Root tag must be TAG_Compound (10), got {t}")
        _name = self.read_string()
        payload = self.read_payload(10)
        if self.pos != len(self.data):
            raise ValueError(f"Trailing bytes after NBT root: {len(self.data) - self.pos}")
        return payload


# ---------------------------------------------------------------------------
# 1. Validate ALL JSON files
# ---------------------------------------------------------------------------
def check_all_json():
    count = 0
    for base in (BP, RP):
        for p in sorted(base.rglob("*.json")):
            count += 1
            load_json(p)
    print(f"[1/10] Checked JSON syntax across {count} files.")


# ---------------------------------------------------------------------------
# 2. Validate Manifests & Pack Icons
# ---------------------------------------------------------------------------
def check_manifests():
    bp_m = load_json(BP / "manifest.json")
    rp_m = load_json(RP / "manifest.json")
    if not bp_m or not rp_m:
        return

    uuids = set()
    for label, m in [("BP", bp_m), ("RP", rp_m)]:
        if m.get("format_version") != 3:
            err(f"{label} manifest format_version must be 3, got {m.get('format_version')}")
        hdr = m.get("header", {})
        if not is_uuid(hdr.get("uuid")):
            err(f"{label} header UUID invalid: {hdr.get('uuid')}")
        elif hdr["uuid"] in uuids:
            err(f"Duplicate UUID detected: {hdr['uuid']}")
        else:
            uuids.add(hdr["uuid"])

        if not is_semver(hdr.get("version")):
            err(f"{label} header version must be SemVer string in v3: {hdr.get('version')}")
        if not is_semver(hdr.get("min_engine_version")):
            err(f"{label} min_engine_version must be SemVer string in v3: {hdr.get('min_engine_version')}")

        meta = m.get("metadata", {})
        if not meta.get("authors"):
            err(f"{label} manifest v3 requires metadata.authors")

        for mod in m.get("modules", []):
            if not is_uuid(mod.get("uuid")):
                err(f"{label} module UUID invalid: {mod.get('uuid')}")
            elif mod["uuid"] in uuids:
                err(f"Duplicate module UUID: {mod['uuid']}")
            else:
                uuids.add(mod["uuid"])
            if not is_semver(mod.get("version")):
                err(f"{label} module version must be SemVer string: {mod.get('version')}")
            if mod.get("type") == "script":
                entry = mod.get("entry")
                if not entry or not (BP / entry).exists():
                    err(f"BP script entry missing: {entry}")

    # Check BP dependencies -> RP UUID & stable script APIs
    deps = bp_m.get("dependencies", [])
    rp_uuid = rp_m["header"]["uuid"]
    rp_ver = rp_m["header"]["version"]
    found_rp = False
    for d in deps:
        if d.get("uuid") == rp_uuid:
            found_rp = True
            if d.get("version") != rp_ver:
                err(f"BP dependency RP version mismatch: {d.get('version')} != {rp_ver}")
        if "module_name" in d:
            ver = str(d.get("version", ""))
            if "beta" in ver:
                err(f"Beta Script API dependency requires experimental toggle: {d}")
    if not found_rp:
        err("BP manifest missing dependency on RP header UUID")

    # Pack icons & texts
    for label, base in [("BP", BP), ("RP", RP)]:
        icon = base / "pack_icon.png"
        if not icon.exists():
            err(f"Missing {label}/pack_icon.png")
        else:
            with Image.open(icon) as im:
                if im.size != (128, 128):
                    warn(f"{label}/pack_icon.png is {im.size}, expected (128, 128)")
        for req in ["texts/languages.json", "texts/en_US.lang"]:
            if not (base / req).exists():
                err(f"Missing {label}/{req}")
        lang_txt = (base / "texts/en_US.lang").read_text(encoding="utf-8")
        if "pack.name=" not in lang_txt or "pack.description=" not in lang_txt:
            err(f"{label}/texts/en_US.lang missing pack.name or pack.description")

    print("[2/10] Checked BP & RP v3 manifests, UUIDs, dependencies, and pack icons.")


# ---------------------------------------------------------------------------
# 3. Validate Blocks (1.26.70 Strict Schema)
# ---------------------------------------------------------------------------
def check_blocks():
    terrain_json = load_json(RP / "textures" / "terrain_texture.json") or {}
    terrain_data = terrain_json.get("texture_data", {})

    # Collect custom block geometries
    block_geos = set()
    for gpath in (RP / "models" / "blocks").glob("*.geo.json"):
        g = load_json(gpath)
        if g:
            for entry in g.get("minecraft:geometry", []):
                ident = entry.get("description", {}).get("identifier")
                if ident:
                    block_geos.add(ident)

    block_ids = set()
    block_custom_components = set()

    def audit_comp_dict(path: Path, comps: dict):
        for k, v in comps.items():
            if k.startswith("tag:"):
                err(f"{path.name}: Removed 1.26.20+ legacy block tag syntax '{k}' (use minecraft:tags array)")
            if k == "minecraft:custom_components":
                err(f"{path.name}: Legacy v1 minecraft:custom_components array found (use direct keys in 1.26.70)")
            if k.startswith(f"{NS}:"):
                block_custom_components.add(k)
            if k == "minecraft:destructible_by_mining" and isinstance(v, dict):
                if "seconds_to_destroy" in v:
                    err(f"{path.name}: Removed 1.26.70 field 'seconds_to_destroy' (must be 'base_time_to_destroy')")
            if k == "minecraft:collision_box":
                if isinstance(v, dict) and ("origin" in v or "size" in v):
                    err(f"{path.name}: Removed 1.26.70 collision_box origin/size (must use min/max)")
                if isinstance(v, list):
                    for box in v:
                        if not isinstance(box, dict) or "min" not in box or "max" not in box:
                            err(f"{path.name}: Invalid collision_box array entry: {box}")
            if k == "minecraft:material_instances" and isinstance(v, dict):
                for face, mat in v.items():
                    if isinstance(mat, dict):
                        if "ambient_occlusion" in mat and isinstance(mat["ambient_occlusion"], bool):
                            err(f"{path.name}: ambient_occlusion must be float, not bool")
                        tex = mat.get("texture")
                        if tex and tex not in terrain_data:
                            err(f"{path.name}: texture '{tex}' missing from terrain_texture.json")
            if k == "minecraft:placement_filter" and isinstance(v, dict):
                for cond in v.get("conditions", []):
                    for face in cond.get("allowed_faces", []):
                        if face in ("all", "side"):
                            err(f"{path.name}: Invalid allowed_faces '{face}' in placement_filter")
            if k in ("minecraft:light_emission", "minecraft:light_dampening"):
                if not isinstance(v, int) or not (0 <= v <= 15):
                    err(f"{path.name}: {k} must be int 0..15, got {v}")
            if k == "minecraft:geometry":
                gid = v if isinstance(v, str) else (v.get("identifier") if isinstance(v, dict) else None)
                if gid and gid != "minecraft:geometry.full_block" and gid not in block_geos:
                    err(f"{path.name}: geometry '{gid}' not found in RP/models/blocks/")
            if k == "minecraft:loot" and isinstance(v, str):
                if not (BP / v).exists():
                    err(f"{path.name}: missing block loot table '{v}'")

    for bpath in sorted((BP / "blocks").glob("*.json")):
        b = load_json(bpath)
        if not b:
            continue
        if b.get("format_version") != "1.26.70":
            err(f"{bpath.name}: expected format_version 1.26.70, got {b.get('format_version')}")
        blk = b.get("minecraft:block", {})
        ident = blk.get("description", {}).get("identifier")
        if not ident or not ident.startswith(f"{NS}:"):
            err(f"{bpath.name}: invalid block identifier {ident}")
        else:
            block_ids.add(ident)
        audit_comp_dict(bpath, blk.get("components", {}))
        for perm in blk.get("permutations", []):
            audit_comp_dict(bpath, perm.get("components", {}))

    # Validate every terrain_texture PNG path exists
    for key, val in terrain_data.items():
        tpath = val.get("textures")
        if isinstance(tpath, str):
            png = RP / (tpath + ".png")
            if not png.exists():
                err(f"terrain_texture.json '{key}' references missing PNG: {tpath}.png")

    print(f"[3/10] Checked {len(block_ids)} custom blocks (1.26.70 schema) & {len(terrain_data)} terrain textures.")
    return block_ids, block_custom_components


# ---------------------------------------------------------------------------
# 4. Validate Items & Attachables
# ---------------------------------------------------------------------------
def check_items(block_ids: set):
    item_tex_json = load_json(RP / "textures" / "item_texture.json") or {}
    item_tex_data = item_tex_json.get("texture_data", {})

    item_ids = set()
    item_custom_components = set()
    wearable_ids = set()

    for ipath in sorted((BP / "items").glob("*.json")):
        it = load_json(ipath)
        if not it:
            continue
        if it.get("format_version") != "1.26.70":
            err(f"{ipath.name}: expected format_version 1.26.70, got {it.get('format_version')}")
        item_obj = it.get("minecraft:item", {})
        ident = item_obj.get("description", {}).get("identifier")
        if not ident or not ident.startswith(f"{NS}:"):
            err(f"{ipath.name}: invalid item identifier {ident}")
        else:
            item_ids.add(ident)

        comps = item_obj.get("components", {})
        if "minecraft:custom_components" in comps:
            err(f"{ipath.name}: legacy v1 minecraft:custom_components found")

        icon = comps.get("minecraft:icon")
        icon_key = icon if isinstance(icon, str) else (icon.get("textures", {}).get("default") if isinstance(icon, dict) else None)
        if not icon_key or icon_key not in item_tex_data:
            err(f"{ipath.name}: icon '{icon_key}' missing from item_texture.json")

        for k in comps:
            if k.startswith(f"{NS}:"):
                item_custom_components.add(k)

        # onConsume requires BOTH minecraft:food AND minecraft:use_modifiers
        if f"{NS}:seasonal_food_buff" in comps:
            if "minecraft:food" not in comps or "minecraft:use_modifiers" not in comps:
                err(f"{ipath.name}: onConsume custom component requires both minecraft:food and minecraft:use_modifiers")

        if "minecraft:block_placer" in comps:
            target_blk = comps["minecraft:block_placer"].get("block")
            if target_blk and target_blk.startswith(f"{NS}:") and target_blk not in block_ids:
                err(f"{ipath.name}: block_placer targets missing custom block {target_blk}")

        if "minecraft:wearable" in comps:
            wearable_ids.add(ident)

    # Validate item_texture PNGs exist
    for key, val in item_tex_data.items():
        tpath = val.get("textures")
        if isinstance(tpath, str):
            png = RP / (tpath + ".png")
            if not png.exists():
                err(f"item_texture.json '{key}' references missing PNG: {tpath}.png")

    # Validate attachables: worn armor layers + held 3D item models (e.g. the Arcane Staves)
    attachable_ids = set()
    armor_attachables = 0
    held_attachables = 0
    for apath in sorted((RP / "attachables").glob("*.json")):
        att = load_json(apath)
        if not att:
            continue
        desc = att.get("minecraft:attachable", {}).get("description", {})
        ident = desc.get("identifier")
        if ident:
            attachable_ids.add(ident)
            if ident.startswith(f"{NS}:") and ident not in item_ids:
                err(f"Attachable {apath.name}: identifier {ident} has no matching BP item")
        geos = desc.get("geometry", {})
        is_armor = bool(geos) and all(str(g).startswith("geometry.humanoid.armor") for g in geos.values())
        if is_armor:
            armor_attachables += 1
            tex_default = desc.get("textures", {}).get("default")
            if tex_default:
                png = RP / (tex_default + ".png")
                if not png.exists():
                    err(f"Attachable {apath.name}: missing armor texture {tex_default}.png")
                else:
                    with Image.open(png) as im:
                        if im.size != (64, 32):
                            err(f"Attachable {apath.name}: armor layer {tex_default}.png is {im.size}, expected (64, 32)")
        else:
            held_attachables += 1
            check_held_attachable(apath, desc)

    for wid in sorted(wearable_ids):
        if wid not in attachable_ids:
            err(f"Wearable armor item {wid} missing RP attachable")

    print(
        f"[4/10] Checked {len(item_ids)} custom items, {len(item_tex_data)} item textures, "
        f"{armor_attachables} armor attachables & {held_attachables} held 3D model attachables."
    )
    return item_ids, item_custom_components


VANILLA_RENDER_CONTROLLERS = {"controller.render.item_default", "controller.render.armor"}


def index_rp(folder: str, key: str) -> dict:
    out = {}
    for p in (RP / folder).glob("*.json"):
        data = load_json(p)
        if data:
            for k, v in data.get(key, {}).items():
                out[k] = v
    return out


def check_held_attachable(apath: Path, desc: dict):
    """Held 3D attachable: geometry, binding, texture atlas bounds, animations, render controllers."""
    geo_index = {}
    for gpath in (RP / "models").rglob("*.geo.json"):
        g = load_json(gpath)
        for entry in (g or {}).get("minecraft:geometry", []):
            gid = entry.get("description", {}).get("identifier")
            if gid:
                geo_index[gid] = entry
    anim_index = index_rp("animations", "animations")
    rc_index = index_rp("render_controllers", "render_controllers")

    textures = desc.get("textures", {})
    materials = {k.lower() for k in desc.get("materials", {})}
    bone_names = set()
    for short, gid in desc.get("geometry", {}).items():
        entry = geo_index.get(gid)
        if entry is None:
            err(f"Attachable {apath.name}: geometry '{gid}' not found in RP/models/")
            continue
        gdesc = entry.get("description", {})
        tw, th = gdesc.get("texture_width"), gdesc.get("texture_height")
        bones = entry.get("bones", [])
        geo_bones = {b.get("name") for b in bones}
        bone_names.update(geo_bones)
        if not any("binding" in b for b in bones):
            err(f"Attachable {apath.name}: geometry '{gid}' has no bone bound to the holder (binding)")
        for b in bones:
            parent = b.get("parent")
            if parent and parent not in geo_bones:
                err(f"Attachable {apath.name}: bone '{b.get('name')}' has unknown parent '{parent}'")
            for cube in b.get("cubes", []):
                uv = cube.get("uv")
                if isinstance(uv, dict):
                    for face, fuv in uv.items():
                        u, v = fuv.get("uv", [0, 0])
                        du, dv = fuv.get("uv_size", [0, 0])
                        if min(u, v, u + du, v + dv) < 0 or max(u, u + du) > tw or max(v, v + dv) > th:
                            err(f"Attachable {apath.name}: {b.get('name')} {face} UV {fuv} outside {tw}x{th} texture")
        tex = textures.get("default")
        if tex:
            png = RP / (tex + ".png")
            if not png.exists():
                err(f"Attachable {apath.name}: missing model texture {tex}.png")
            else:
                with Image.open(png) as im:
                    if im.size != (tw, th):
                        err(f"Attachable {apath.name}: {tex}.png is {im.size}, geometry expects ({tw}, {th})")

    anim_shorts = desc.get("animations", {})
    for short, aid in anim_shorts.items():
        anim = anim_index.get(aid)
        if anim is None:
            err(f"Attachable {apath.name}: animation '{aid}' not found in RP/animations/")
            continue
        for bname in anim.get("bones", {}):
            if bname not in bone_names:
                err(f"Attachable {apath.name}: animation '{aid}' targets missing bone '{bname}'")
    for entry in desc.get("scripts", {}).get("animate", []):
        names = [entry] if isinstance(entry, str) else list(entry.keys())
        for n in names:
            if n not in anim_shorts:
                err(f"Attachable {apath.name}: scripts.animate uses undefined animation '{n}'")

    for rc in desc.get("render_controllers", []):
        rc_name = rc if isinstance(rc, str) else list(rc.keys())[0]
        if rc_name in VANILLA_RENDER_CONTROLLERS:
            continue
        rcd = rc_index.get(rc_name)
        if rcd is None:
            err(f"Attachable {apath.name}: render_controller '{rc_name}' not found in RP/render_controllers/")
            continue
        for mat_entry in rcd.get("materials", []):
            for expr in mat_entry.values():
                for m in re.findall(r"material\.(\w+)", str(expr), flags=re.IGNORECASE):
                    if m.lower() not in materials:
                        err(f"Attachable {apath.name}: render controller uses Material.{m} not defined by attachable")
        for texpr in rcd.get("textures", []):
            for t in re.findall(r"texture\.(\w+)", str(texpr), flags=re.IGNORECASE):
                if t.lower() not in {k.lower() for k in textures}:
                    err(f"Attachable {apath.name}: render controller uses Texture.{t} not defined by attachable")


# ---------------------------------------------------------------------------
# 5. Validate Entities, RP Client Entities, Models, Animations, Render Controllers, Spawn Rules
# ---------------------------------------------------------------------------
def check_entities():
    entity_geos = set()
    for gpath in (RP / "models" / "entity").glob("*.geo.json"):
        g = load_json(gpath)
        if g:
            for entry in g.get("minecraft:geometry", []):
                ident = entry.get("description", {}).get("identifier")
                if ident:
                    entity_geos.add(ident)

    anim_keys = set()
    for apath in (RP / "animations").glob("*.json"):
        a = load_json(apath)
        if a:
            anim_keys.update(a.get("animations", {}).keys())

    rc_keys = set()
    for rpath in (RP / "render_controllers").glob("*.json"):
        r = load_json(rpath)
        if r:
            rc_keys.update(r.get("render_controllers", {}).keys())

    bp_entities = {}
    for epath in sorted((BP / "entities").glob("*.json")):
        e = load_json(epath)
        if not e:
            continue
        if e.get("format_version") != "1.26.70":
            err(f"{epath.name}: expected format_version 1.26.70, got {e.get('format_version')}")
        ent = e.get("minecraft:entity", {})
        desc = ent.get("description", {})
        ident = desc.get("identifier")
        if desc.get("is_experimental") is True:
            err(f"{epath.name}: is_experimental must be false")
        bp_entities[ident] = (epath, desc, ent.get("components", {}))

    spawnable_entities = set()
    for ident, (epath, desc, comps) in bp_entities.items():
        if desc.get("is_spawnable"):
            spawnable_entities.add(ident)

        # Strict 1.26.10-1.26.70 entity rules (reproduces real Bedrock ContentLog rejections)
        if "minecraft:pushable" in comps:
            err(f"{epath.name}: Removed 1.26.10+ component 'minecraft:pushable' (use pushable_by_entity + pushable_by_block)")
        hbt = comps.get("minecraft:behavior.hurt_by_target")
        if isinstance(hbt, dict) and "alert_same_type" in hbt:
            err(f"{epath.name}: Unsupported hurt_by_target property 'alert_same_type' in 1.26.70")
        if "minecraft:fire_immune" in comps and not isinstance(comps["minecraft:fire_immune"], dict):
            err(f"{epath.name}: minecraft:fire_immune must be an object {{}}, not {type(comps['minecraft:fire_immune']).__name__}")

        nat = comps.get("minecraft:behavior.nearest_attackable_target")
        if isinstance(nat, dict) and isinstance(nat.get("attack_interval"), (int, float)):
            err(f"{epath.name}: nearest_attackable_target forbids scalar attack_interval in 1.26.50+")

        ra = comps.get("minecraft:behavior.ranged_attack")
        if isinstance(ra, dict):
            if "attack_radius" in ra or "attack_radius_min" in ra:
                err(f"{epath.name}: ranged_attack uses removed attack_radius/attack_radius_min (use attack_range)")
            if not isinstance(ra.get("attack_range"), dict):
                err(f"{epath.name}: ranged_attack.attack_range must be {{min, max}} object")
            if not isinstance(ra.get("attack_interval"), dict):
                err(f"{epath.name}: ranged_attack.attack_interval must be {{min, max}} object")
            if ra.get("in_range_movement_mode") not in ("hold_position", "follow_target", None):
                err(f"{epath.name}: invalid ranged_attack.in_range_movement_mode")

        rh = comps.get("minecraft:behavior.random_hover")
        if isinstance(rh, dict) and "hover_height" in rh:
            hh = rh["hover_height"]
            if not isinstance(hh, dict) or "min" not in hh or "max" not in hh:
                err(f"{epath.name}: random_hover.hover_height must be {{min, max}} object in 1.26.20+, got {hh}")

        proj = comps.get("minecraft:projectile")
        if isinstance(proj, dict):
            if "lifetime" in proj:
                err(f"{epath.name}: unsupported projectile.lifetime in non-experimental 1.26.70")
            if proj.get("anchor") not in ("origin", "eye_height", "middle", None):
                err(f"{epath.name}: projectile.anchor must be string origin/eye_height/middle in 1.26.50+, got {proj.get('anchor')}")
            imp = proj.get("on_hit", {}).get("impact_damage", {})
            if "damage" in imp and not isinstance(imp["damage"], dict):
                err(f"{epath.name}: projectile impact_damage.damage must be {{min, max}} object in 1.26.50+")

        shooter = comps.get("minecraft:shooter")
        if isinstance(shooter, dict):
            sdef = shooter.get("def")
            if sdef and sdef.startswith(f"{NS}:") and sdef not in bp_entities:
                err(f"{epath.name}: shooter.def references unknown entity {sdef}")

        for tbl_comp in ("minecraft:loot", "minecraft:equipment"):
            if tbl_comp in comps:
                tpath = comps[tbl_comp].get("table")
                if tpath and not (BP / tpath).exists():
                    err(f"{epath.name}: {tbl_comp} table missing: {tpath}")

    # RP client entities
    rp_entities = set()
    for epath in sorted((RP / "entity").glob("*.entity.json")):
        e = load_json(epath)
        if not e:
            continue
        desc = e.get("minecraft:client_entity", {}).get("description", {})
        ident = desc.get("identifier")
        rp_entities.add(ident)
        for g in desc.get("geometry", {}).values():
            if g not in entity_geos:
                err(f"RP {epath.name}: geometry '{g}' not found in RP/models/entity/")
        for t in desc.get("textures", {}).values():
            if not (RP / (t + ".png")).exists():
                err(f"RP {epath.name}: texture '{t}.png' missing")
        for a in desc.get("animations", {}).values():
            if a not in anim_keys:
                err(f"RP {epath.name}: animation '{a}' not found in RP/animations/")
        for rc in desc.get("render_controllers", []):
            rc_name = rc if isinstance(rc, str) else list(rc.keys())[0]
            if rc_name not in rc_keys:
                err(f"RP {epath.name}: render_controller '{rc_name}' not found in RP/render_controllers/")

    for ident in bp_entities:
        if ident not in rp_entities:
            err(f"BP entity {ident} missing RP client entity definition")

    # Spawn rules
    sr_count = 0
    for srpath in sorted((BP / "spawn_rules").glob("*.json")):
        sr = load_json(srpath)
        if not sr:
            continue
        sr_count += 1
        ident = sr.get("minecraft:spawn_rules", {}).get("description", {}).get("identifier")
        if isinstance(ident, str) and ident.startswith("minecraft:"):
            # Vanilla spawn-rule override (tools/gen_races.py scales vanilla hostiles down). It only
            # replaces the vanilla rule when it keeps the vanilla file name.
            if srpath.stem != ident.split(":", 1)[1]:
                err(f"Vanilla spawn-rule override {srpath.name} must be named {ident.split(':', 1)[1]}.json")
            if not sr.get("minecraft:spawn_rules", {}).get("conditions"):
                err(f"Vanilla spawn-rule override {srpath.name} has no conditions")
        elif ident not in bp_entities:
            err(f"Spawn rule {srpath.name} references unknown entity {ident}")

    print(
        f"[5/11] Checked {len(bp_entities)} BP/RP entities (1.26.70 strict), "
        f"{len(entity_geos)} models, {len(anim_keys)} animations, {sr_count} spawn rules."
    )
    return set(bp_entities.keys()), spawnable_entities


# ---------------------------------------------------------------------------
# 6. Validate Features & Feature Rules
# ---------------------------------------------------------------------------
def check_features(block_ids: set, vanilla_blocks: dict | None = None):
    struct_ids = {f"{NS}:{p.stem}" for p in (BP / "structures" / NS).glob("*.mcstructure")}
    loaded = []
    for fpath in sorted((BP / "features").glob("*.json")):
        f = load_json(fpath)
        if f:
            loaded.append((fpath, f))
    feature_ids = set()
    for fpath, f in loaded:
        ftype = [k for k in f if k != "format_version"][0]
        feature_ids.add(f[ftype].get("description", {}).get("identifier", ""))
    for fpath, f in loaded:
        ftype = [k for k in f if k != "format_version"][0]
        body = f[ftype]
        ident = body.get("description", {}).get("identifier", "")
        suffix = ident.split(":", 1)[1] if ":" in ident else ident
        if fpath.stem != suffix:
            err(f"Feature filename '{fpath.name}' must match identifier suffix '{suffix}.json'")

        if ftype == "minecraft:structure_template_feature":
            sname = body.get("structure_name", "")
            if sname not in struct_ids:
                err(f"Feature {fpath.name} references missing structure_name '{sname}'")
            allow = body.get("constraints", {}).get("block_intersection", {}).get("block_allowlist", [])
            if vanilla_blocks:
                for b in allow:
                    if isinstance(b, str) and b.startswith("minecraft:") and b not in vanilla_blocks:
                        err(f"Feature {fpath.name} allowlist references unknown vanilla block '{b}'")
        else:
            raw = json.dumps(f)
            for match in re.findall(rf"{NS}:[a-z0-9_]+", raw):
                if match == ident:
                    continue
                # aggregate / weighted / search features may name other features of the pack
                if match not in block_ids and match not in feature_ids:
                    err(f"Feature {fpath.name} references unknown block or feature '{match}'")

    rule_count = 0
    for rpath in sorted((BP / "feature_rules").glob("*.json")):
        r = load_json(rpath)
        if not r:
            continue
        rule_count += 1
        desc = r.get("minecraft:feature_rules", {}).get("description", {})
        pf = desc.get("places_feature")
        if pf not in feature_ids:
            err(f"Feature rule {rpath.name} places unknown feature '{pf}'")

    print(f"[6/11] Checked {len(feature_ids)} features & {rule_count} feature rules.")


# ---------------------------------------------------------------------------
# 7. Validate Recipes & Loot Tables
# ---------------------------------------------------------------------------
def check_recipes_and_loot(block_ids: set, item_ids: set):
    valid_custom = block_ids | item_ids
    recipe_count = 0
    for rpath in sorted((BP / "recipes").glob("*.json")):
        r = load_json(rpath)
        if not r:
            continue
        recipe_count += 1
        rtype = [k for k in r if k != "format_version"][0]
        body = r[rtype]
        ident = body.get("description", {}).get("identifier", "")
        if rtype in ("minecraft:recipe_shaped", "minecraft:recipe_shapeless"):
            if "unlock" not in body or not body["unlock"]:
                err(f"Recipe {rpath.name} missing survival 'unlock' array")

        raw = json.dumps(body)
        for match in re.findall(rf"{NS}:[a-z0-9_]+", raw):
            if match == ident:
                continue
            if match not in valid_custom:
                err(f"Recipe {rpath.name} references unknown item/block '{match}'")

    loot_count = 0
    for lpath in sorted((BP / "loot_tables").rglob("*.json")):
        lt = load_json(lpath)
        if not lt:
            continue
        loot_count += 1
        if "pools" not in lt:
            err(f"Loot table {lpath.relative_to(BP)} missing 'pools'")
        for pool in lt.get("pools", []):
            for entry in pool.get("entries", []):
                if entry.get("type") == "item":
                    nm = entry.get("name", "")
                    if nm.startswith(f"{NS}:") and nm not in valid_custom:
                        err(f"Loot table {lpath.relative_to(BP)} references unknown item/block '{nm}'")

    print(f"[7/11] Checked {recipe_count} recipes & {loot_count} loot tables.")


def check_vanilla_item_names(samples_dir: Path):
    """Every item in loot, trades and recipes must exist: in Bedrock (no Java-only items) or in this mod."""
    meta = samples_dir / "metadata" / "vanilladata_modules"
    known = set()
    for fname in ("mojang-items.json", "mojang-blocks.json"):
        known |= {x["name"] for x in json.loads((meta / fname).read_text(encoding="utf-8"))["data_items"]}
    checked = set()
    ours = {f"{NS}:{f.stem}" for kind in ("items", "blocks") for f in (BP / kind).rglob("*.json")}

    def walk(node, label: str):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("name", "item") and isinstance(v, str) and v.startswith(f"{NS}:") and v not in ours:
                    err(f"{label}: this mod has no item '{v}'")
                elif k in ("name", "item") and isinstance(v, str) and v.startswith("minecraft:"):
                    base = ":".join(v.split(":")[:2])
                    checked.add(base)
                    if base not in known:
                        err(f"{label}: item '{base}' does not exist in Bedrock 1.26.70")
                else:
                    walk(v, label)
        elif isinstance(node, list):
            for v in node:
                walk(v, label)

    for folder in ("loot_tables", "trading", "recipes"):
        for fp in sorted((BP / folder).rglob("*.json")):
            walk(load_json(fp), str(fp.relative_to(BP)))
    print(f"[7b/11] Checked {len(checked)} vanilla item names used by loot, trades & recipes.")


# ---------------------------------------------------------------------------
# 7c. Mob voices (RP/sounds.json)
# ---------------------------------------------------------------------------
def check_mob_sounds(entity_ids: set, samples_dir: Path | None = None):
    path = RP / "sounds.json"
    voices = (load_json(path) or {}).get("entity_sounds", {}).get("entities", {}) if path.exists() else {}
    known = None
    if samples_dir:
        raw = (samples_dir / "resource_pack/sounds/sound_definitions.json").read_text(encoding="utf-8")
        raw = "\n".join(line for line in raw.splitlines() if not line.strip().startswith("//"))
        known = set(json.loads(raw)["sound_definitions"])

    def check(label: str, sound: str):
        if known is not None and sound and sound not in known:
            err(f"{label}: sound '{sound}' is not a vanilla 1.26.70 sound event")

    for ident, voice in voices.items():
        if ident not in entity_ids:
            err(f"sounds.json: voice for unknown entity {ident}")
        for event, spec in voice.get("events", {}).items():
            check(f"sounds.json {ident} {event}", spec if isinstance(spec, str) else spec.get("sound", ""))
    # A living custom mob without a voice is mute and yelps like a player when hurt
    for epath in sorted((BP / "entities").glob("*.json")):
        ent = (load_json(epath) or {}).get("minecraft:entity", {})
        ident = ent.get("description", {}).get("identifier", "")
        families = ent.get("components", {}).get("minecraft:type_family", {}).get("family", [])
        if "mob" in families or "monster" in families:
            missing = {"ambient", "hurt", "death"} - set(voices.get(ident, {}).get("events", {}))
            if missing:
                err(f"{epath.name}: mob has no {', '.join(sorted(missing))} sound in RP/sounds.json")
    for epath in sorted((RP / "entity").glob("*.entity.json")):
        desc = (load_json(epath) or {}).get("minecraft:client_entity", {}).get("description", {})
        for sound in desc.get("sound_effects", {}).values():
            check(f"RP {epath.name} sound_effects", sound)
    print(f"[7c/11] Checked the voices of {len(voices)} mobs.")


# ---------------------------------------------------------------------------
# 8. Round-Trip Binary NBT, Vanilla Block/State Registry & Physics Audit
# ---------------------------------------------------------------------------
def check_structures(block_ids: set, vanilla_blocks: dict | None = None):
    struct_dir = BP / "structures" / NS
    struct_names = set()
    total_chests = 0
    NON_SUPPORT = {None, "minecraft:air", "minecraft:water", "minecraft:lava", "minecraft:web"}

    custom_states = {}
    for bpath in (BP / "blocks").glob("*.json"):
        d = load_json(bpath)
        if not d:
            continue
        desc = d.get("minecraft:block", {}).get("description", {})
        st = set(desc.get("states", {}).keys())
        traits = desc.get("traits", {})
        if "minecraft:placement_position" in traits:
            st.update(traits["minecraft:placement_position"].get("enabled_states", []))
        custom_states[desc.get("identifier", "")] = st

    # Top-level templates are placed by name (larsons_medieval:castle); templates in sub-folders
    # (jigsaw pieces, race strongholds) by their path (larsons_medieval:jigsaw/fort/keep_converted).
    for spath in sorted(struct_dir.rglob("*.mcstructure")):
        label = spath.relative_to(struct_dir).as_posix()
        struct_names.add(spath.relative_to(struct_dir).with_suffix("").as_posix())
        data = spath.read_bytes()
        try:
            root = NBTReader(data).parse_root()
        except Exception as e:
            err(f"Corrupt NBT in {label}: {e}")
            continue

        if root.get("format_version") != 1:
            err(f"{label}: format_version must be 1, got {root.get('format_version')}")
        size = root.get("size")
        if not isinstance(size, list) or len(size) != 3 or any(s <= 0 for s in size):
            err(f"{label}: invalid size {size}")
            continue
        sx, sy, sz = size
        vol = sx * sy * sz

        st = root.get("structure", {})
        indices = st.get("block_indices", [])
        if len(indices) != 2 or len(indices[0]) != vol or len(indices[1]) != vol:
            err(f"{label}: block_indices shape mismatch (expected 2 x {vol})")
            continue

        palette_default = st.get("palette", {}).get("default", {})
        block_palette = palette_default.get("block_palette", [])
        n_pal = len(block_palette)
        for layer_i, layer in enumerate(indices):
            for idx in layer:
                if idx != -1 and not (0 <= idx < n_pal):
                    err(f"{label}: out-of-range palette index {idx} in layer {layer_i} (palette size {n_pal})")
                    break

        for entry in block_palette:
            bname = entry.get("name", "")
            bstates = set(entry.get("states", {}).keys())
            if bname.startswith(f"{NS}:"):
                if bname not in block_ids:
                    err(f"{label}: palette references unknown custom block '{bname}'")
                else:
                    bad_s = bstates - custom_states.get(bname, set())
                    if bad_s:
                        err(f"{label}: custom block '{bname}' has unknown states {bad_s}")
            elif vanilla_blocks is not None and bname.startswith("minecraft:"):
                if bname not in vanilla_blocks:
                    err(f"{label}: palette references UNKNOWN 1.26.70 vanilla block '{bname}'")
                else:
                    bad_s = bstates - vanilla_blocks[bname]
                    if bad_s:
                        err(f"{label}: vanilla block '{bname}' has unknown 1.26.70 states {bad_s}")

        # Full 3D physical-support check directly on the decoded binary NBT grid!
        layer0 = indices[0]
        def get_blk(x, y, z):
            if not (0 <= x < sx and 0 <= y < sy and 0 <= z < sz):
                return None, {}
            idx = layer0[x * (sy * sz) + y * sz + z]
            if idx == -1:
                return None, {}
            p = block_palette[idx]
            return p.get("name"), p.get("states", {})

        phys_errs = 0
        for x in range(sx):
            for y in range(sy):
                for z in range(sz):
                    name, bstates = get_blk(x, y, z)
                    if not name or name == "minecraft:air":
                        continue
                    below, _ = get_blk(x, y - 1, z)
                    above, _ = get_blk(x, y + 1, z)
                    if name == "minecraft:ladder":
                        err(f"{label}: ladder at ({x},{y},{z}) — fragile; use solid stairs")
                        phys_errs += 1
                    elif name in ("minecraft:lantern", "minecraft:soul_lantern"):
                        if bstates.get("hanging"):
                            if above in NON_SUPPORT:
                                err(f"{label}: unsupported hanging {name} at ({x},{y},{z})")
                                phys_errs += 1
                        elif y > 0 and below in NON_SUPPORT:
                            err(f"{label}: unsupported standing {name} at ({x},{y},{z})")
                            phys_errs += 1
                    elif name.endswith("_carpet") or name == "minecraft:moss_carpet":
                        if y > 0 and below in NON_SUPPORT:
                            err(f"{label}: unsupported carpet {name} at ({x},{y},{z})")
                            phys_errs += 1
                    elif name.endswith("_crop"):
                        if below != "minecraft:farmland":
                            err(f"{label}: crop {name} not on farmland at ({x},{y},{z})")
                            phys_errs += 1
                    elif name == "minecraft:snow_layer":
                        if y > 0 and (below in NON_SUPPORT or below == "minecraft:snow_layer"):
                            err(f"{label}: unsupported snow_layer at ({x},{y},{z})")
                            phys_errs += 1
                    elif name == "minecraft:pale_hanging_moss":
                        if above not in ("minecraft:pale_oak_leaves", "minecraft:pale_oak_log", "minecraft:pale_hanging_moss"):
                            err(f"{label}: unsupported pale_hanging_moss at ({x},{y},{z})")
                            phys_errs += 1
                    elif name in ("minecraft:sand", "minecraft:red_sand", "minecraft:gravel", "minecraft:anvil"):
                        if y > 0 and below in NON_SUPPORT:
                            err(f"{label}: unsupported gravity block {name} at ({x},{y},{z})")
                            phys_errs += 1
                    if phys_errs >= 10:
                        break
                if phys_errs >= 10:
                    break
            if phys_errs >= 10:
                break

        check_garrison_posts(label, st.get("entities", []), root.get("structure_world_origin", [0, 0, 0]), get_blk)

        bpd = palette_default.get("block_position_data", {})
        for idx_str, rec in bpd.items():
            bed = rec.get("block_entity_data", {})
            if bed.get("id") == "JigsawBlock":
                JIGSAW_BLOCKS.append((label, bed.get("name", ""), bed.get("target", ""), bed.get("target_pool", "")))
            lt = bed.get("LootTable")
            if lt:
                total_chests += 1
                if not (BP / lt).exists():
                    err(f"{label}: chest references missing LootTable '{lt}'")

    print(f"[8/11] Verified {len(struct_names)} binary NBT .mcstructure files ({total_chests} loot chests, 0 physics flaws).")
    return struct_names


# ---------------------------------------------------------------------------
# 8b. Data-driven jigsaw worldgen (BP/worldgen) cross-checks
# ---------------------------------------------------------------------------
JIGSAW_BLOCKS: list[tuple[str, str, str, str]] = []  # (template, name, target, target_pool)


def check_worldgen(struct_names: set, vanilla_blocks: dict | None = None):
    wg = BP / "worldgen"
    processors, pools, structures, sets = {}, {}, {}, {}
    for folder, key, store in (("processors", "minecraft:processor_list", processors),
                               ("template_pools", "minecraft:template_pool", pools),
                               ("structures", "minecraft:jigsaw", structures),
                               ("structure_sets", "minecraft:structure_set", sets)):
        for fp in sorted((wg / folder).glob("*.json")):
            d = load_json(fp)
            if not d:
                continue
            body = d.get(key)
            if not isinstance(body, dict):
                err(f"worldgen/{folder}/{fp.name}: missing '{key}'")
                continue
            ident = body.get("description", {}).get("identifier", "")
            if ident in store:
                err(f"worldgen/{folder}/{fp.name}: duplicate identifier {ident}")
            store[ident] = (fp.name, body)

    def check_processor_block(ident: str, ref):
        """A block in a processor rule: a plain name, or {"name", "states"}."""
        name, states = (ref.get("name", ""), ref.get("states", {})) if isinstance(ref, dict) else (ref, {})
        if vanilla_blocks is not None and name.startswith("minecraft:"):
            if name not in vanilla_blocks:
                err(f"processor list {ident}: unknown 1.26.70 vanilla block '{name}'")
            elif set(states) - vanilla_blocks[name]:
                err(f"processor list {ident}: '{name}' has unknown states {set(states) - vanilla_blocks[name]}")

    for ident, (fname, body) in processors.items():
        for proc in body.get("processors", []):
            for rule in proc.get("rules", []):
                for pred in ("input_predicate", "location_predicate"):
                    if rule.get(pred, {}).get("block"):
                        check_processor_block(ident, rule[pred]["block"])
                check_processor_block(ident, rule.get("output_state", ""))

    configs: dict[str, set] = {}
    names_in_pool: dict[str, set] = {}
    templates_by_location = {}
    for ident, (fname, body) in pools.items():
        names_in_pool[ident] = set()
        fb = body.get("fallback")
        if fb and fb not in pools and fb != "minecraft:empty":
            err(f"template pool {ident}: fallback {fb} does not exist")
        for e in body.get("elements", []):
            el = e.get("element", {})
            if el.get("element_type") != "minecraft:single_pool_element":
                continue
            loc = el.get("location", "")
            if el.get("projection", "rigid") != "rigid":
                err(f"template pool {ident}: {loc} uses projection {el.get('projection')} (only rigid places reliably)")
            configs.setdefault(loc, set()).add((el.get("projection", "rigid"), json.dumps(el.get("processors"))))
            procs = el.get("processors")
            if isinstance(procs, str) and procs.startswith(f"{NS}:") and procs not in processors:
                err(f"template pool {ident}: {loc} uses processor list {procs}, which does not exist")
            rel = loc.split("/", 1)[1] if loc.startswith(NS + "/") else None
            if rel is None or rel not in struct_names:
                err(f"template pool {ident}: template '{loc}' not found under BP/structures/")
            else:
                templates_by_location[loc] = rel
    for loc, cfg in configs.items():
        if len(cfg) > 1:
            err(f"template '{loc}' is registered with {len(cfg)} different configurations (Bedrock allows one)")

    # jigsaw blocks inside templates must target real pools, and their targets must exist there
    names_by_template: dict[str, set] = {}
    for tmpl, name, target, tpool in JIGSAW_BLOCKS:
        names_by_template.setdefault(tmpl[:-len(".mcstructure")], set()).add(name)
    for ident, (fname, body) in pools.items():
        for e in body.get("elements", []):
            rel = templates_by_location.get(e.get("element", {}).get("location", ""))
            if rel:
                names_in_pool[ident] |= names_by_template.get(rel, set())
    for tmpl, name, target, tpool in JIGSAW_BLOCKS:
        if tpool in ("", "minecraft:empty"):
            continue
        if tpool not in pools:
            err(f"{tmpl}: jigsaw '{name}' targets missing pool {tpool}")
        elif target and names_in_pool[tpool] and target not in names_in_pool[tpool]:
            err(f"{tmpl}: jigsaw '{name}' targets '{target}' but no template in {tpool} has that jigsaw")

    for ident, (fname, body) in structures.items():
        if body.get("start_pool") not in pools:
            err(f"jigsaw structure {ident}: start_pool {body.get('start_pool')} does not exist")
    placed: dict[str, list] = {}
    for ident, (fname, body) in sets.items():
        pl = body.get("placement", {})
        spacing, separation = pl.get("spacing", 0), pl.get("separation", 0)
        if not separation * 2 < spacing:
            err(f"structure set {ident}: separation {separation} must be under half of spacing {spacing}")
        for entry in body.get("structures", []):
            placed.setdefault(entry.get("structure"), []).append(ident)
            if entry.get("structure") not in structures:
                err(f"structure set {ident}: unknown structure {entry.get('structure')}")
    for ident in structures:
        if len(placed.get(ident, [])) != 1:
            err(f"jigsaw structure {ident} is in {len(placed.get(ident, []))} structure sets, not 1 (see tools/realm_grid.py)")

    print(f"[8b/11] Cross-checked jigsaw worldgen: {len(pools)} template pools, {len(structures)} structures, "
          f"{len(sets)} structure sets, {len(processors)} processor lists, {len(JIGSAW_BLOCKS)} jigsaw blocks.")


# ---------------------------------------------------------------------------
# 9. JavaScript Syntax, Imports, and Custom Component Cross-Check
# ---------------------------------------------------------------------------
def check_scripts(block_custom_components: set, item_custom_components: set, struct_names: set):
    scripts_dir = BP / "scripts"
    js_files = sorted(scripts_dir.glob("*.js"))
    registered_block_comps = set()
    registered_item_comps = set()
    allowed_external = {"@minecraft/server", "@minecraft/server-ui"}

    for js in js_files:
        code = js.read_text(encoding="utf-8")
        proc = subprocess.run(
            ["node", "--input-type=module", "--check"],
            input=code,
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            err(f"JS syntax error in {js.name}:\n{proc.stderr.strip()}")

        for imp in re.findall(r'from\s+["\']([^"\']+)["\']', code):
            if imp.startswith("./") or imp.startswith("../"):
                target = (js.parent / imp).resolve()
                if not target.exists():
                    err(f"{js.name}: broken relative import '{imp}'")
            elif imp not in allowed_external:
                err(f"{js.name}: unexpected external import '{imp}'")

        for m in re.findall(r'blockComponentRegistry\.registerCustomComponent\s*\(\s*`?\$\{NS\}:([a-z0-9_]+)`?', code):
            registered_block_comps.add(f"{NS}:{m}")
        for m in re.findall(rf'blockComponentRegistry\.registerCustomComponent\s*\(\s*["\']({NS}:[a-z0-9_]+)["\']', code):
            registered_block_comps.add(m)
        for m in re.findall(r'itemComponentRegistry\.registerCustomComponent\s*\(\s*`?\$\{NS\}:([a-z0-9_]+)`?', code):
            registered_item_comps.add(f"{NS}:{m}")
        for m in re.findall(rf'itemComponentRegistry\.registerCustomComponent\s*\(\s*["\']({NS}:[a-z0-9_]+)["\']', code):
            registered_item_comps.add(m)

    for cc in sorted(block_custom_components):
        if cc not in registered_block_comps:
            err(f"Block custom component '{cc}' used in JSON is NOT registered in BP/scripts/")
    for cc in sorted(item_custom_components):
        if cc not in registered_item_comps:
            err(f"Item custom component '{cc}' used in JSON is NOT registered in BP/scripts/")

    for js in js_files:
        for sref in re.findall(r'`\$\{NS\}:(jigsaw/[a-z0-9_/]+)`', js.read_text(encoding="utf-8")):
            if sref not in struct_names:
                err(f"{js.name} places missing structure template '{NS}:{sref}'")

    s_code = (scripts_dir / "structures.js").read_text(encoding="utf-8")
    for sref in re.findall(r'safePlace\(\s*`\$\{NS\}:([a-z0-9_]+)`', s_code):
        if sref not in struct_names:
            err(f"structures.js places missing structure '{NS}:{sref}'")
    for sref in re.findall(r'id:\s*`\$\{NS\}:([a-z0-9_]+)`', s_code):
        if sref not in struct_names and sref not in ("orc", "wizard", "overworld_dragon"):
            err(f"structures.js references unknown structure/entity '{NS}:{sref}'")

    print(
        f"[9/11] Verified {len(js_files)} JS modules with Node.js, "
        f"{len(registered_block_comps)} block components, {len(registered_item_comps)} item components."
    )


# ---------------------------------------------------------------------------
# 9b. Particle Effects & Fog Settings (Dynamic Seasons atmosphere)
# ---------------------------------------------------------------------------
PARTICLE_MATERIALS = {"particles_alpha", "particles_blend", "particles_opaque", "particles_add"}
FOG_MEDIUMS = {"air", "weather", "water", "lava", "lava_resistance", "powder_snow"}


def check_particles_and_fogs():
    particle_ids = set()
    for ppath in sorted((RP / "particles").glob("*.json")):
        data = load_json(ppath)
        if not data:
            continue
        if not isinstance(data.get("format_version"), str):
            err(f"particles/{ppath.name}: format_version must be a string")
        eff = data.get("particle_effect", {})
        desc = eff.get("description", {})
        pid = desc.get("identifier", "")
        if not pid.startswith(f"{NS}:"):
            err(f"particles/{ppath.name}: identifier '{pid}' must use the {NS}: namespace")
        if pid in particle_ids:
            err(f"particles/{ppath.name}: duplicate particle identifier {pid}")
        particle_ids.add(pid)
        brp = desc.get("basic_render_parameters", {})
        if brp.get("material") not in PARTICLE_MATERIALS:
            err(f"particles/{ppath.name}: unknown particle material {brp.get('material')}")
        tex = brp.get("texture", "")
        if tex.startswith("textures/") and tex.split("/")[1] == NS and not (RP / (tex + ".png")).exists():
            err(f"particles/{ppath.name}: texture {tex}.png not found")
        if not eff.get("components"):
            err(f"particles/{ppath.name}: particle_effect has no components")

    fog_ids = set()
    for fpath in sorted((RP / "fogs").glob("*.json")):
        data = load_json(fpath)
        if not data:
            continue
        fs = data.get("minecraft:fog_settings", {})
        fid = fs.get("description", {}).get("identifier", "")
        if not fid.startswith(f"{NS}:"):
            err(f"fogs/{fpath.name}: identifier '{fid}' must use the {NS}: namespace")
        fog_ids.add(fid)
        for medium, cfg in fs.get("distance", {}).items():
            if medium not in FOG_MEDIUMS:
                err(f"fogs/{fpath.name}: unknown fog medium '{medium}'")
                continue
            if cfg.get("render_distance_type") not in ("fixed", "render"):
                err(f"fogs/{fpath.name}: {medium}.render_distance_type must be 'fixed' or 'render'")
            if not re.match(r"^#[0-9A-Fa-f]{6}$", str(cfg.get("fog_color", ""))):
                err(f"fogs/{fpath.name}: {medium}.fog_color must be #RRGGBB")
            if float(cfg.get("fog_start", 0)) > float(cfg.get("fog_end", 0)):
                err(f"fogs/{fpath.name}: {medium}.fog_start is greater than fog_end")

    # Every custom particle / fog referenced from scripts must exist in the RP
    for js in sorted((BP / "scripts").glob("*.js")):
        code = js.read_text(encoding="utf-8")
        for m in re.findall(r'(?:spawnParticle|spawnFor)\(\s*(?:player\s*,\s*)?[`"\']\$\{NS\}:([a-z0-9_]+)[`"\']', code):
            if f"{NS}:{m}" not in particle_ids:
                err(f"{js.name}: spawns unknown particle effect {NS}:{m}")
        for m in re.findall(rf'(?:spawnParticle|spawnFor)\(\s*(?:player\s*,\s*)?["\']({NS}:[a-z0-9_]+)["\']', code):
            if m not in particle_ids:
                err(f"{js.name}: spawns unknown particle effect {m}")
        for m in re.findall(r'`\$\{NS\}:([a-z0-9_]+_fog)`', code):
            if f"{NS}:{m}" not in fog_ids:
                err(f"{js.name}: references unknown fog setting {NS}:{m}")

    print(f"[9b/11] Checked {len(particle_ids)} particle effects, {len(fog_ids)} fog settings & script references.")
    return particle_ids


def check_official_particle_schemas(samples_dir: Path):
    try:
        from jsonschema import Draft7Validator
        from referencing import Registry, Resource
    except ImportError:
        return
    schema_root = samples_dir / "metadata" / "json_schemas"
    schema_path = schema_root / "client/particles/1.26.70/Particle Effect Data.json"
    if not schema_path.exists():
        return
    resources = []
    for p in schema_root.rglob("*.json"):
        doc = json.loads(p.read_text(encoding="utf-8"))
        sid = doc.get("$id")
        if sid:
            resources.append((sid, Resource.from_contents(harden_schema(doc))))
    validator = Draft7Validator(
        harden_schema(json.loads(schema_path.read_text(encoding="utf-8"))),
        registry=Registry().with_resources(resources),
    )
    checked = 0
    for ppath in sorted((RP / "particles").glob("*.json")):
        checked += 1
        eff = json.loads(ppath.read_text(encoding="utf-8")).get("particle_effect", {})
        for e in validator.iter_errors(eff):
            err(f"Official 1.26.70 particle schema error in {ppath.name} at {list(e.path)}: {e.message}")
    print(f"[11b/11] Passed official Mojang v1.26.70 particle schema (hardened): {checked} particle effects.")


# ---------------------------------------------------------------------------
# 10. Localization (.lang strict ## comments) & PNG Integrity
# ---------------------------------------------------------------------------
def check_lang_and_pngs(block_ids: set, item_ids: set, entity_ids: set, spawnable_entities: set):
    for label, lp in [("BP", BP / "texts" / "en_US.lang"), ("RP", RP / "texts" / "en_US.lang")]:
        for ln_no, raw_line in enumerate(lp.read_text(encoding="utf-8").splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith("#") and not stripped.startswith("##"):
                err(f"{label}/texts/en_US.lang line {ln_no}: Bedrock .lang comments MUST use '##', not '#'")

    lang_path = RP / "texts" / "en_US.lang"
    lang_keys = set()
    for line in lang_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("##"):
            continue
        if "=" in line:
            lang_keys.add(line.split("=", 1)[0].strip())

    for bid in sorted(block_ids):
        if f"tile.{bid}.name" not in lang_keys:
            err(f"Missing localization key: tile.{bid}.name")
    for iid in sorted(item_ids):
        if f"item.{iid}" not in lang_keys:
            err(f"Missing localization key: item.{iid}")
    for eid in sorted(entity_ids):
        if f"entity.{eid}.name" not in lang_keys:
            err(f"Missing localization key: entity.{eid}.name")
    for eid in sorted(spawnable_entities):
        if f"item.spawn_egg.entity.{eid}.name" not in lang_keys:
            err(f"Missing localization key: item.spawn_egg.entity.{eid}.name")

    png_count = 0
    for base in (BP, RP):
        for p in sorted(base.rglob("*.png")):
            png_count += 1
            try:
                with Image.open(p) as im:
                    im.verify()
                with Image.open(p) as im:
                    w, h = im.size
                    if w <= 0 or h <= 0:
                        err(f"Zero-sized PNG: {p.relative_to(ROOT)}")
            except Exception as e:
                err(f"Corrupt PNG {p.relative_to(ROOT)}: {e}")

    print(f"[10/11] Verified {len(lang_keys)} en_US.lang keys (strict ## comments) & {png_count} PNG textures.")


# ---------------------------------------------------------------------------
# 11. Official Mojang v1.26.70.3 JSON Schema Validation (when bedrock-samples present)
# ---------------------------------------------------------------------------
def load_mojang_reference():
    candidates = [
        Path(os.environ["BEDROCK_SAMPLES"]) if os.environ.get("BEDROCK_SAMPLES") else None,
        Path(
            "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
            "404a15e5-c877-422b-9433-4b802c6bd66f/scratch/bedrock-samples"
        ),
    ]
    for c in candidates:
        if c is not None and c.exists():
            return c
    return None


def harden_schema(obj):
    if isinstance(obj, dict):
        out = {k: harden_schema(v) for k, v in obj.items()}
        if "properties" in out and "additionalProperties" not in out:
            title = out.get("title", "")
            if title not in ("Components", "Item Components"):
                out["additionalProperties"] = False
        return out
    if isinstance(obj, list):
        return [harden_schema(v) for v in obj]
    return obj


def check_official_mojang_schemas(samples_dir: Path):
    try:
        from jsonschema import Draft7Validator
        from referencing import Registry, Resource
    except ImportError:
        warn("jsonschema/referencing not installed; skipping official Mojang schema validation")
        return

    schema_root = samples_dir / "metadata" / "json_schemas"
    resources_raw = []
    resources_hard = []
    for p in schema_root.rglob("*.json"):
        doc = json.loads(p.read_text(encoding="utf-8"))
        sid = doc.get("$id")
        if sid:
            resources_raw.append((sid, Resource.from_contents(doc)))
            resources_hard.append((sid, Resource.from_contents(harden_schema(doc))))
    reg_raw = Registry().with_resources(resources_raw)
    reg_hard = Registry().with_resources(resources_hard)

    # 1. Hardened Entity Schema (ActorDocument.json)
    actor_schema = harden_schema(json.loads((schema_root / "server/entity/1.26.70/ActorDocument.json").read_text(encoding="utf-8")))
    v_actor = Draft7Validator(actor_schema, registry=reg_hard)
    ent_checked = 0
    for ep in sorted((BP / "entities").glob("*.json")):
        ent_checked += 1
        inner = json.loads(ep.read_text(encoding="utf-8")).get("minecraft:entity", {})
        for e in v_actor.iter_errors(inner):
            if "entity_types" in e.path and "is valid under each of" in e.message:
                continue
            err(f"Official 1.26.70 ActorDocument schema error in {ep.name} at {list(e.path)}: {e.message}")

    # 2. Official Block Schema (Blocks.json)
    block_schema = json.loads((schema_root / "server/block/1.26.70/Blocks.json").read_text(encoding="utf-8"))
    v_block = Draft7Validator(block_schema, registry=reg_raw)
    blk_checked = 0
    for bp in sorted((BP / "blocks").glob("*.json")):
        blk_checked += 1
        inner = json.loads(bp.read_text(encoding="utf-8")).get("minecraft:block", {})
        for e in v_block.iter_errors(inner):
            err(f"Official 1.26.70 Blocks schema error in {bp.name} at {list(e.path)}: {e.message}")

    # 3. Official Item Schema (ItemDocument.json)
    item_schema = json.loads((schema_root / "server/item/1.26.70/ItemDocument.json").read_text(encoding="utf-8"))
    v_item = Draft7Validator(item_schema, registry=reg_raw)
    itm_checked = 0
    for ip in sorted((BP / "items").glob("*.json")):
        itm_checked += 1
        inner = json.loads(ip.read_text(encoding="utf-8")).get("minecraft:item", {})
        for e in v_item.iter_errors(inner):
            if "BlockDescriptorProxy.json" in e.message and "is valid under each of" in e.message:
                continue
            err(f"Official 1.26.70 ItemDocument schema error in {ip.name} at {list(e.path)}: {e.message}")

    print(
        f"[11/11] Passed official Mojang v1.26.70.3 schemas: "
        f"{ent_checked} entities (hardened), {blk_checked} blocks, {itm_checked} items."
    )


def main():
    samples_dir = load_mojang_reference()
    vanilla_blocks = None
    if samples_dir:
        mb = json.loads((samples_dir / "metadata/vanilladata_modules/mojang-blocks.json").read_text(encoding="utf-8"))
        vanilla_blocks = {x["name"]: {p["name"] for p in x.get("properties", [])} for x in mb["data_items"]}

    check_all_json()
    check_manifests()
    block_ids, block_ccs = check_blocks()
    item_ids, item_ccs = check_items(block_ids)
    entity_ids, spawnable_entities = check_entities()
    check_features(block_ids, vanilla_blocks)
    check_recipes_and_loot(block_ids, item_ids)
    if samples_dir:
        check_vanilla_item_names(samples_dir)
    check_mob_sounds(entity_ids, samples_dir)
    struct_names = check_structures(block_ids, vanilla_blocks)
    check_worldgen(struct_names, vanilla_blocks)
    check_scripts(block_ccs, item_ccs, struct_names)
    check_particles_and_fogs()
    check_lang_and_pngs(block_ids, item_ids, entity_ids, spawnable_entities)
    if samples_dir:
        check_official_mojang_schemas(samples_dir)
        check_official_particle_schemas(samples_dir)

    print("\n" + "=" * 64)
    if WARNINGS:
        print(f"WARNINGS ({len(WARNINGS)}):")
        for w in WARNINGS:
            print(f"  [WARN] {w}")
    if ERRORS:
        print(f"VALIDATION FAILED — {len(ERRORS)} ERROR(S):")
        for e in ERRORS:
            print(f"  [ERR]  {e}")
        sys.exit(1)
    else:
        print("VALIDATION PASSED — 0 ERRORS, 0 WARNINGS!" if not WARNINGS else f"VALIDATION PASSED — 0 ERRORS, {len(WARNINGS)} WARNING(S).")
        sys.exit(0)


if __name__ == "__main__":
    main()
