#!/usr/bin/env python3
"""Generate the hand-held 3D pixel-art models for the three Arcane Staves.

For each staff (Ruby Ember, Sapphire Frost, Citrine Sun) this writes:
  * RP/models/entity/<staff>.geo.json      - voxel-style geometry (1 texel = 1 model pixel),
                                             root bone bound to the holder's hand
  * RP/textures/larsons_medieval/models/staves/<staff>.png
                                           - auto-packed, hand-shaded pixel-art texture atlas
  * RP/attachables/<staff>.json            - replaces the flat held sprite with the 3D model
and, shared by all three:
  * RP/animations/larsons_medieval_staves.animation.json
        first/third-person hold poses + per-staff idle magic (flickering flames,
        spinning frost-star, turning sunburst)
  * RP/render_controllers/larsons_medieval_staves.render_controllers.json
        body uses the vanilla enchant-glint logic, bones named glow_* render emissive

Every cube is axis-aligned with whole-pixel sizes so each face maps 1:1 onto texels,
the same chunky style as the mod's other 3D models. The inventory icons are untouched.
"""

import json
import random
import zlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"

TEX_REL = f"textures/{NS}/models/staves"
TEX_DIR = RP / TEX_REL
GEO_DIR = RP / "models" / "entity"
ATT_DIR = RP / "attachables"
ANIM_FILE = RP / "animations" / f"{NS}_staves.animation.json"
RC_FILE = RP / "render_controllers" / f"{NS}_staves.render_controllers.json"
RC_ID = f"controller.render.{NS}.staff"

# The hand grips the staff at this model point. A bound bone's model point (0, 24, 0)
# lands on the holder's item bone, so rotations about this pivot turn the staff in the fist.
GRIP = (0.0, 24.0, 0.0)

# Hold poses (bone "staff"), tuned with tools/preview_staves.py against the vanilla player
# rig. Third person: relative to the vanilla "holding" arm pose (-18 deg) the staff stands
# almost upright, leaning 10 deg forward and 12 deg outward so it clears the arm and the
# face, head above the player's own head. First person: the fist grips just below the
# head, which sits up and to the right of the crosshair, facing the camera.
HOLD_THIRD_PERSON = {"rotation": [27.4, 3.7, -11.4], "position": [0.0, 0.0, -1.5]}
HOLD_FIRST_PERSON = {"rotation": [32.5, -41.1, 155.3], "position": [-0.1, 2.75, 1.2]}

FACES = ("north", "south", "east", "west", "up", "down")

# ==============================================================================
# PALETTES - 6-tone hue-shifted ramps: 0 outline, 1 deep shadow, 2 shadow,
# 3 midtone, 4 highlight, 5 specular (matches gen_textures_and_lang.py style)
# ==============================================================================
PAL = {
    # Warm oak staff wood (same family as the item sprites' W/w/s/o wood tones)
    "oak": [(46, 26, 14), (82, 48, 24), (112, 68, 34), (140, 92, 48), (172, 120, 68), (204, 156, 98)],
    # Ebony "dragonwood" with crimson grain for the Ruby Ember Staff
    "ebony": [(18, 8, 12), (36, 16, 22), (56, 26, 32), (80, 38, 42), (116, 48, 52), (156, 70, 64)],
    "leather_red": [(44, 14, 14), (72, 24, 22), (98, 36, 30), (128, 50, 40), (158, 70, 52), (190, 102, 74)],
    "leather_blue": [(10, 14, 40), (20, 30, 72), (30, 48, 110), (44, 70, 150), (70, 104, 190), (120, 156, 226)],
    "gold": [(74, 40, 10), (122, 72, 16), (176, 116, 24), (222, 160, 44), (248, 206, 82), (255, 244, 172)],
    "silver": [(46, 52, 74), (84, 94, 120), (128, 140, 166), (176, 188, 210), (218, 228, 244), (255, 255, 255)],
    "obsidian": [(14, 8, 22), (30, 18, 44), (52, 32, 74), (78, 50, 108), (112, 78, 150), (156, 120, 196)],
    "ruby": [(56, 8, 30), (112, 14, 44), (166, 22, 54), (218, 38, 68), (252, 106, 118), (255, 208, 212)],
    "sapphire": [(12, 18, 66), (22, 46, 134), (34, 82, 196), (56, 128, 242), (126, 194, 255), (220, 244, 255)],
    "citrine": [(74, 32, 8), (136, 68, 14), (192, 114, 20), (238, 168, 34), (255, 220, 88), (255, 250, 200)],
    "flame": [(120, 16, 8), (178, 36, 12), (226, 78, 20), (250, 140, 36), (255, 204, 74), (255, 246, 190)],
    "ice": [(60, 118, 170), (92, 158, 210), (134, 198, 238), (178, 226, 250), (218, 244, 255), (250, 254, 255)],
    "sunfire": [(150, 70, 10), (214, 120, 18), (250, 170, 30), (255, 204, 52), (255, 226, 96), (255, 246, 170)],
}

# Material -> (palette, painter style, glows?)
MATERIALS = {
    "oak": ("oak", "wood", False),
    "ebony": ("ebony", "wood", False),
    "leather_red": ("leather_red", "leather", False),
    "leather_blue": ("leather_blue", "leather", False),
    "gold": ("gold", "metal", False),
    "silver": ("silver", "metal", False),
    "obsidian": ("obsidian", "stone", False),
    "ruby": ("ruby", "gem", True),
    "sapphire": ("sapphire", "gem", True),
    "citrine": ("citrine", "gem", True),
    "flame": ("flame", "flame", True),
    "ice": ("ice", "ice", True),
    "sunfire": ("sunfire", "ray", True),
    # Claw points and accent rings: same gold, painted a step brighter
    "gold_bright": ("gold", "metal_bright", False),
}


class Box:
    """Axis-aligned cube given by its min/max corners in model pixels."""

    def __init__(self, x0, y0, z0, x1, y1, z1, mat, faces=FACES):
        self.lo = (float(x0), float(y0), float(z0))
        self.hi = (float(x1), float(y1), float(z1))
        self.size = tuple(round(h - l, 4) for l, h in zip(self.lo, self.hi))
        for s in self.size:
            if s <= 0 or abs(s - round(s)) > 1e-6:
                raise ValueError(f"Cube sizes must be whole pixels: {self.size}")
        self.mat = mat
        self.faces = faces
        self.uv: dict[str, tuple[int, int, int, int]] = {}

    def face_dims(self, face):
        w, h, d = (int(round(s)) for s in self.size)
        return {
            "north": (w, h), "south": (w, h),
            "east": (d, h), "west": (d, h),
            "up": (w, d), "down": (w, d),
        }[face]


class Bone:
    def __init__(self, name, pivot, parent=None, binding=None):
        self.name = name
        self.pivot = [float(v) for v in pivot]
        self.parent = parent
        self.binding = binding
        self.boxes: list[Box] = []

    def add(self, *boxes):
        self.boxes.extend(boxes)
        return self


def column(x_half, z_half, y0, y1, mat):
    """Centered square column helper."""
    return Box(-x_half, y0, -z_half, x_half, y1, z_half, mat)


def bitmap_boxes(rows, x_left, y_top, z0, z1, mat_for_char):
    """Extrude a pixel sprite (rows top->bottom) into cubes, merging horizontal runs.
    Column 0 sits at x_left, row 0 occupies y_top-1..y_top."""
    boxes = []
    for r, row in enumerate(rows):
        y1 = y_top - r
        y0 = y1 - 1
        c = 0
        while c < len(row):
            ch = row[c]
            if ch not in mat_for_char:
                c += 1
                continue
            start = c
            while c < len(row) and row[c] == ch:
                c += 1
            boxes.append(Box(x_left + start, y0, z0, x_left + c, y1, z1, mat_for_char[ch]))
    return boxes


# ==============================================================================
# 1. RUBY EMBER STAFF - obsidian dragon-claw cradling a blazing ruby, ebony shaft
# ==============================================================================
def build_ruby():
    staff = Bone("staff", GRIP, binding="q.item_slot_to_bone_name(c.item_slot)")
    H = 35.0  # head collar base
    staff.add(
        # Gold ferrule (a ruby is set in its foot, see pommel())
        column(1.5, 1.5, 13, 15, "gold"),
        # Ebony shaft (lower), crimson leather grip, ebony shaft (upper)
        column(1, 1, 15, 19, "ebony"),
        column(1.5, 1.5, 19, 20, "gold"),
        column(1, 1, 20, 28, "leather_red"),
        column(1.5, 1.5, 28, 29, "gold"),
        column(1, 1, 29, 33, "ebony"),
        # Ornate stepped neck: thin gold ring, then the gilded claw palm
        column(1.5, 1.5, 33, 34, "gold"),
        column(1, 1, 34, H, "ebony"),
        column(2, 2, H, H + 2, "gold"),
        column(2.5, 2.5, H + 2, H + 3, "gold"),
    )
    # Four obsidian dragon talons rising from the palm's corners and curling over the
    # ruby, leaving its faces open to the light from every side
    for sx in (1, -1):
        for sz in (1, -1):
            def talon(r0, r1, y0, y1, mat):
                xa, xb = sorted((sx * r0, sx * r1))
                za, zb = sorted((sz * r0, sz * r1))
                return Box(xa, y0, za, xb, y1, zb, mat)

            staff.add(
                talon(1.5, 3.5, H + 3, H + 5, "gold"),         # gilded knuckle
                talon(2.5, 3.5, H + 5, H + 9, "obsidian"),     # rising finger
                talon(1.5, 2.5, H + 9, H + 10, "obsidian"),    # curling over the gem
                talon(1.0, 2.0, H + 10, H + 11, "gold_bright"),  # claw point
            )
    # Blazing faceted ruby held in the claw (emissive)
    gem = Bone("glow_gem", (0, H + 6.5, 0), parent="staff")
    gem.add(
        column(1, 1, H + 3, H + 4, "ruby"),
        column(2, 2, H + 4, H + 9, "ruby"),
        column(1, 1, H + 9, H + 10, "ruby"),
    )
    # Ember crown: flames licking up from the gem (emissive, flicker animation)
    flame = Bone("glow_flame", (0, H + 10, 0), parent="staff")
    flame.add(
        column(1, 1, H + 10, H + 12, "flame"),
        Box(-0.5, H + 12, -0.5, 0.5, H + 14, 0.5, "flame"),
        Box(1, H + 11, -0.5, 2, H + 13, 0.5, "flame"),
        Box(-2, H + 10, -0.5, -1, H + 12, 0.5, "flame"),
        Box(-0.5, H + 10, 1, 0.5, H + 11, 2, "flame"),
        Box(-0.5, H + 11, -2, 0.5, H + 12, -1, "flame"),
    )
    return [staff, gem, flame, pommel("ruby")]


def pommel(gem_mat):
    """Small glowing gem set into the staff's foot."""
    return Bone("glow_pommel", (0, 12.5, 0), parent="staff").add(Box(-0.5, 12, -0.5, 0.5, 13, 0.5, gem_mat))


# ==============================================================================
# 2. SAPPHIRE FROST STAFF - silver crescent moon cradling a spinning frost-star
# ==============================================================================
def build_sapphire():
    staff = Bone("staff", GRIP, binding="q.item_slot_to_bone_name(c.item_slot)")
    H = 38.0
    staff.add(
        # Silver pommel holding a small sapphire
        column(1.5, 1.5, 13, 15, "silver"),
        # Oak shaft (as on the item icon), deep-blue leather grip, silver bands
        column(1, 1, 15, 19, "oak"),
        column(1.5, 1.5, 19, 20, "silver"),
        column(1, 1, 20, 28, "leather_blue"),
        column(1.5, 1.5, 28, 29, "silver"),
        column(1, 1, 29, 32, "oak"),
        column(1.5, 1.5, 32, 33, "silver"),
        column(1, 1, 33, H, "oak"),
        column(2, 2, H, H + 2, "silver"),
    )
    # Silver crescent moon (extruded pixel sprite, 2px deep), opening upward
    crescent = [
        "#........#",  # row 0 -> top tips
        "#........#",
        "##......##",
        ".#......#.",
        ".##....##.",
        "..######..",
    ]
    staff.add(*bitmap_boxes(crescent, -5, H + 8, -1, 1, {"#": "silver"}))
    # Glowing icicles dripping from the crescent's lower curve
    icicles = Bone("glow_icicles", (0, H + 2, 0), parent="staff").add(
        Box(-3.5, H + 1, -0.5, -2.5, H + 3, 0.5, "ice"),
        Box(2.5, H + 1, -0.5, 3.5, H + 3, 0.5, "ice"),
    )
    # Floating sapphire frost-star (emissive, spins and bobs)
    star = Bone("glow_star", (0, H + 8, 0), parent="staff")
    star.add(
        Box(-0.5, H + 4, -0.5, 0.5, H + 5, 0.5, "sapphire"),
        column(1, 1, H + 5, H + 11, "sapphire"),
        Box(-0.5, H + 11, -0.5, 0.5, H + 13, 0.5, "sapphire"),
        # Frost-star ice spikes radiating through the crystal's heart
        Box(-3, H + 7.5, -0.5, -1, H + 8.5, 0.5, "ice"),
        Box(1, H + 7.5, -0.5, 3, H + 8.5, 0.5, "ice"),
        Box(-0.5, H + 7.5, -3, 0.5, H + 8.5, -1, "ice"),
        Box(-0.5, H + 7.5, 1, 0.5, H + 8.5, 3, "ice"),
    )
    return [staff, icicles, star, pommel("sapphire")]


# ==============================================================================
# 3. CITRINE SUN STAFF - turning golden sunburst around a radiant citrine orb
# ==============================================================================
def build_citrine():
    staff = Bone("staff", GRIP, binding="q.item_slot_to_bone_name(c.item_slot)")
    H = 34.0
    C = H + 9.0  # sun centre
    staff.add(
        # Gold ferrule with a citrine-capped foot
        column(1.5, 1.5, 13, 15, "gold"),
        column(1, 1, 15, 19, "oak"),
        column(1.5, 1.5, 19, 20, "gold"),
        column(1, 1, 20, 28, "leather_red"),
        column(1.5, 1.5, 28, 29, "gold"),
        column(1, 1, 29, H, "oak"),
        column(2, 2, H, H + 2, "gold"),
        column(1.5, 1.5, H + 2, H + 3, "gold_bright"),
        column(1, 1, H + 3, C - 5, "gold"),
    )
    # Sunburst halo: gold ring (1px deep) that slowly turns, with radiant rays
    ring = Bone("sun_ring", (0, C, 0), parent="staff")
    ring_rows = [
        "...####...",
        ".##....##.",
        ".#......#.",
        "#........#",
        "#........#",
        "#........#",
        "#........#",
        ".#......#.",
        ".##....##.",
        "...####...",
    ]
    ring.add(*bitmap_boxes(ring_rows, -5, C + 5, -0.5, 0.5, {"#": "gold"}))
    rays = Bone("glow_rays", (0, C, 0), parent="sun_ring")
    ray_rows = [
        "........##........",  # C+8..C+9  (crown ray)
        "........##........",
        "..#.....##.....#..",  # diagonal rays step out from the ring
        "...#..........#...",
        "..................",
        "..................",
        "..................",
        "..................",
        "###............###",  # C..C+1   (side rays, 2px tall, centred on the sun)
        "###............###",  # C-1..C
        "..................",
        "..................",
        "..................",
        "..................",
        "...#..........#...",
        "..#............#..",  # C-7..C-6
    ]
    rays.add(*bitmap_boxes(ray_rows, -9, C + 9, -0.5, 0.5, {"#": "sunfire"}))
    # Radiant citrine orb (voxel sphere, emissive, gently pulses)
    orb = Bone("glow_orb", (0, C, 0), parent="staff")
    orb.add(
        column(2, 2, C - 2, C + 2, "citrine"),
        column(1, 1, C + 2, C + 3, "citrine"),
        column(1, 1, C - 3, C - 2, "citrine"),
        Box(-3, C - 1, -1, -2, C + 1, 1, "citrine"),
        Box(2, C - 1, -1, 3, C + 1, 1, "citrine"),
        Box(-1, C - 1, -3, 1, C + 1, -2, "citrine"),
        Box(-1, C - 1, 2, 1, C + 1, 3, "citrine"),
    )
    return [staff, ring, rays, orb, pommel("citrine")]


STAVES = {
    "ruby_staff": {
        "build": build_ruby,
        "idle": {
            "glow_flame": {
                "scale": [
                    "1.0 + math.sin(q.life_time * 900.0) * 0.08",
                    "1.0 + math.sin(q.life_time * 610.0) * 0.22 + math.sin(q.life_time * 1270.0) * 0.08",
                    "1.0 + math.cos(q.life_time * 900.0) * 0.08",
                ],
                "rotation": [0.0, "q.life_time * 90.0", 0.0],
            },
            "glow_gem": {"scale": "1.0 + math.sin(q.life_time * 240.0) * 0.04"},
        },
    },
    "sapphire_staff": {
        "build": build_sapphire,
        "idle": {
            "glow_star": {
                "rotation": [0.0, "q.life_time * 60.0", 0.0],
                "position": [0.0, "math.sin(q.life_time * 120.0) * 0.6", 0.0],
            },
        },
    },
    "citrine_staff": {
        "build": build_citrine,
        "idle": {
            "sun_ring": {"rotation": [0.0, 0.0, "q.life_time * 30.0"]},
            "glow_orb": {"scale": "1.0 + math.sin(q.life_time * 180.0) * 0.07"},
        },
    },
}


# ==============================================================================
# TEXTURE PAINTING
# ==============================================================================
def face_rng(staff_id, bone, idx, face):
    return random.Random(zlib.crc32(f"{staff_id}:{bone}:{idx}:{face}".encode()))


def clamp_tone(t):
    return max(0, min(5, t))


# Emissive strength via alpha on glow_* bones (entity_emissive_alpha): lower alpha glows more.
GLOW_ALPHA = {5: 96, 4: 120, 3: 150, 2: 175, 1: 200, 0: 220}


def paint_face(img, rect, face, box, rng, glow_bone):
    u0, v0, fw, fh = rect
    pal_name, style, glows = MATERIALS[box.mat]
    # Partial alpha only on glow_* bones (entity_emissive_alpha); elsewhere it would be cut out
    glows = glows and glow_bone
    pal = PAL[pal_name]
    px = img.load()
    face_bias = {"up": 1, "down": -1}.get(face, 0)
    side = face not in ("up", "down")

    for y in range(fh):
        for x in range(fw):
            t = 3
            if style == "wood":
                if side:
                    t = 3 if rng.random() > 0.3 else 2
                    if fw >= 2 and x == 0:
                        t = 4
                    elif fw >= 2 and x == fw - 1:
                        t = 2
                    if rng.random() < 0.08:
                        t = 1  # knot / grain fleck
                    elif rng.random() < 0.10:
                        t = min(5, t + 1)
                else:
                    t = 3 if (x + y) % 2 == 0 else 2
            elif style == "leather":
                if side:
                    if y % 3 == 0:
                        t = 1  # wrap seam
                    else:
                        t = 4 if (x + y) % 3 == 1 else 3
                    if fw >= 2 and x == fw - 1 and t > 2:
                        t -= 1
                else:
                    t = 2
            elif style in ("metal", "metal_bright"):
                if side:
                    if fh >= 2 and y == 0:
                        t = 5 if style == "metal_bright" else 4
                    elif fh >= 2 and y == fh - 1:
                        t = 2
                    else:
                        t = 4 if (x % 2 == 0) else 3
                    if fw >= 3 and x == fw - 1:
                        t -= 1
                    if fw >= 3 and x == 1 and y == 0:
                        t = 5
                    if fw == 1 and fh == 1:
                        t = 5 if style == "metal_bright" else 4
                else:
                    t = 4 if (x + y) % 2 == 0 else 3
                    if style == "metal_bright":
                        t += 1
            elif style == "stone":
                t = 2
                r = rng.random()
                if r < 0.10:
                    t = 4  # violet sheen fleck
                elif r < 0.30:
                    t = 3
                elif r < 0.40:
                    t = 1
                if side and fh >= 3 and y == 0:
                    t = max(t, 3)
            elif style == "gem":
                if side:
                    s = (x + 0.5) / fw + (y + 0.5) / fh
                    t = 4 if s < 0.85 else (2 if s > 1.35 else 3)
                    if x == 0 and y == 0 and fw >= 2:
                        t = 5
                    elif (x == fw - 1 or y == fh - 1) and fw >= 3 and fh >= 3 and t > 1:
                        t = max(1, t - 1)
                else:
                    t = 4 if face == "up" else 2
                    if face == "up" and x == fw // 2 and y == fh // 2:
                        t = 5
            elif style == "flame":
                if side:
                    frac = y / max(1, fh - 1) if fh > 1 else 0.5
                    t = 4 if frac < 0.3 else (3 if frac < 0.7 else 2)
                    if rng.random() < 0.15:
                        t = clamp_tone(t + 1)
                else:
                    t = 4 if face == "up" else 2
            elif style == "ray":
                t = 4 if side else (5 if face == "up" else 3)
                if side and (x + y) % 3 == 0:
                    t = 5
            elif style == "ice":
                edge = x in (0, fw - 1) or y in (0, fh - 1)
                t = 5 if (edge and (x + y) % 2 == 0) else 4
                if fw >= 3 and fh >= 3 and not edge:
                    t = 3
            t = clamp_tone(t + (face_bias if style not in ("flame",) else 0))
            alpha = GLOW_ALPHA[t] if glows else 255
            px[u0 + x, v0 + y] = (*pal[t], alpha)


# ==============================================================================
# ATLAS PACKING
# ==============================================================================
def pack_faces(bones, width=64):
    rects = []
    for bone in bones:
        for bi, box in enumerate(bone.boxes):
            for face in box.faces:
                fw, fh = box.face_dims(face)
                rects.append((fh, fw, bone.name, bi, face, box))
    # Tallest first keeps shelves tight; stable tie-break keeps output deterministic
    rects.sort(key=lambda r: (-r[0], -r[1], r[2], r[3], FACES.index(r[4])))
    x = y = shelf_h = 0
    for fh, fw, _bn, _bi, face, box in rects:
        if x + fw > width:
            x = 0
            y += shelf_h
            shelf_h = 0
        box.uv[face] = (x, y, fw, fh)
        x += fw
        shelf_h = max(shelf_h, fh)
    used_h = y + shelf_h
    height = 16
    while height < used_h:
        height *= 2
    return width, height


def build_texture(staff_id, bones, width, height):
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for bone in bones:
        for bi, box in enumerate(bone.boxes):
            for face in box.faces:
                paint_face(img, box.uv[face], face, box, face_rng(staff_id, bone.name, bi, face),
                           bone.name.startswith("glow"))
    return img


# ==============================================================================
# JSON WRITERS
# ==============================================================================
def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def num(v):
    v = round(float(v), 4)
    return int(v) if v == int(v) else v


def geo_json(staff_id, bones, width, height):
    out_bones = []
    lo = [1e9, 1e9, 1e9]
    hi = [-1e9, -1e9, -1e9]
    for bone in bones:
        b = {"name": bone.name, "pivot": [num(v) for v in bone.pivot]}
        if bone.parent:
            b["parent"] = bone.parent
        if bone.binding:
            b["binding"] = bone.binding
        cubes = []
        for box in bone.boxes:
            for i in range(3):
                lo[i] = min(lo[i], box.lo[i])
                hi[i] = max(hi[i], box.hi[i])
            uv = {}
            for face in box.faces:
                u, v, fw, fh = box.uv[face]
                uv[face] = {"uv": [u, v], "uv_size": [fw, fh]}
            cubes.append({
                "origin": [num(c) for c in box.lo],
                "size": [num(s) for s in box.size],
                "uv": uv,
            })
        b["cubes"] = cubes
        out_bones.append(b)
    return {
        "format_version": "1.16.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.{staff_id}",
                    "texture_width": width,
                    "texture_height": height,
                    # Generous bounds: the held staff swings well outside the holder's box
                    "visible_bounds_width": 4,
                    "visible_bounds_height": 4.5,
                    "visible_bounds_offset": [0, 1.5, 0],
                },
                "bones": out_bones,
            }
        ],
    }


def anim_json():
    anims = {
        f"animation.{NS}.staff.hold_first_person": {
            "loop": True,
            "bones": {"staff": dict(HOLD_FIRST_PERSON)},
        },
        f"animation.{NS}.staff.hold_third_person": {
            "loop": True,
            "bones": {"staff": dict(HOLD_THIRD_PERSON)},
        },
    }
    for staff_id, spec in STAVES.items():
        anims[f"animation.{NS}.{staff_id}.idle_magic"] = {"loop": True, "bones": spec["idle"]}
    return {"format_version": "1.10.0", "animations": anims}


def render_controller_json():
    return {
        "format_version": "1.10.0",
        "render_controllers": {
            RC_ID: {
                "geometry": "Geometry.default",
                "materials": [
                    {"*": "variable.is_enchanted ? Material.enchanted : Material.default"},
                    {"glow*": "Material.glow"},
                ],
                "textures": ["Texture.default", "Texture.enchanted"],
            }
        },
    }


def attachable_json(staff_id):
    return {
        "format_version": "1.10.0",
        "minecraft:attachable": {
            "description": {
                "identifier": f"{NS}:{staff_id}",
                "materials": {
                    "default": "entity_alphatest",
                    "enchanted": "entity_alphatest_glint",
                    "glow": "entity_emissive_alpha",
                },
                "textures": {
                    "default": f"{TEX_REL}/{staff_id}",
                    "enchanted": "textures/misc/enchanted_item_glint",
                },
                "geometry": {"default": f"geometry.{NS}.{staff_id}"},
                "animations": {
                    "hold_first_person": f"animation.{NS}.staff.hold_first_person",
                    "hold_third_person": f"animation.{NS}.staff.hold_third_person",
                    "idle_magic": f"animation.{NS}.{staff_id}.idle_magic",
                },
                "scripts": {
                    "animate": [
                        {"hold_first_person": "c.is_first_person"},
                        {"hold_third_person": "!c.is_first_person"},
                        "idle_magic",
                    ]
                },
                "render_controllers": [RC_ID],
            }
        },
    }


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    for staff_id, spec in STAVES.items():
        bones = spec["build"]()
        width, height = pack_faces(bones)
        build_texture(staff_id, bones, width, height).save(TEX_DIR / f"{staff_id}.png")
        write_json(GEO_DIR / f"{staff_id}.geo.json", geo_json(staff_id, bones, width, height))
        write_json(ATT_DIR / f"{staff_id}.json", attachable_json(staff_id))
        n_cubes = sum(len(b.boxes) for b in bones)
        print(f"{staff_id}: {len(bones)} bones, {n_cubes} cubes, {width}x{height} texture atlas")
    write_json(ANIM_FILE, anim_json())
    write_json(RC_FILE, render_controller_json())
    print("Wrote staff attachables, geometry, textures, animations and render controller.")


if __name__ == "__main__":
    main()
