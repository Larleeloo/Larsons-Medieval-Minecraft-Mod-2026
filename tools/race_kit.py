#!/usr/bin/env python3
"""3D pixel-art model and texture kit for the Races of the Realm (Larson's Medieval Mod, Bedrock 1.26.70).

A race model is described in code as bones and boxes. Every box names a *material*
(skin, cloth, leather, metal, scales, bark, feathers, ...) and may carry *decals*
(faces, belts, emblems). The kit then:

  1. packs every box into a box-UV texture atlas automatically,
  2. paints each face with hue-shifted pixel art from a per-variant palette,
  3. writes the Bedrock ``.geo.json`` and one PNG per texture variant.

So one model description yields any number of skins (e.g. five Neanae skin colours)
that always line up with the geometry. Glowing pixels (eyes, gems, magma) are written
with a low alpha for the ``entity_emissive_alpha`` material; see ``GLOW_ALPHA``.
"""

from __future__ import annotations

import colorsys
import math
import random
from dataclasses import dataclass, field

from PIL import Image

NS = "larsons_medieval"
# Lower alpha = brighter glow under entity_emissive_alpha (never fully 0).
GLOW_ALPHA = 64

# Bedrock box-UV face rectangles relative to a box's uv origin (u, v) and size (w, h, d).
# north = front (-Z), south = back (+Z), west = -X (entity's right), east = +X (entity's left).
FACES = ("up", "down", "north", "south", "west", "east")


def face_rects(u: int, v: int, w: int, h: int, d: int) -> dict[str, tuple[int, int, int, int]]:
    return {
        "up": (u + d, v, w, d),
        "down": (u + d + w, v, w, d),
        "west": (u, v + d, d, h),
        "north": (u + d, v + d, w, h),
        "east": (u + d + w, v + d, d, h),
        "south": (u + 2 * d + w, v + d, w, h),
    }


# ---------------------------------------------------------------------------
# Colour helpers (hue-shifted ramps, as in the rest of the mod's pixel art)
# ---------------------------------------------------------------------------
def hexrgb(value: str | tuple) -> tuple[int, int, int]:
    if isinstance(value, tuple):
        return value[:3]
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def shade(rgb: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    """Hue-shifted shade: negative k darkens toward cool violet, positive k lightens toward warm gold."""
    if k == 0:
        return rgb
    r, g, b = (c / 255.0 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if k < 0:
        target, amt = 0.70, min(1.0, -k * 0.055)
        v = v * (1.0 - 0.15 * -k)
        if s > 0.08:
            s = min(1.0, s + 0.05 * -k)
    else:
        target, amt = 0.13, min(1.0, k * 0.045)
        v = min(1.0, v + (1.0 - v) * 0.20 * k + 0.05 * k)
        s = max(0.0, s - 0.06 * k)
    if s > 0.08:
        dh = ((target - h + 0.5) % 1.0) - 0.5
        h = (h + dh * amt) % 1.0
    r, g, b = colorsys.hsv_to_rgb(h, s, max(0.0, min(1.0, v)))
    return (round(r * 255), round(g * 255), round(b * 255))


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------------------
# Geometry builder
# ---------------------------------------------------------------------------
@dataclass
class Box:
    bone: str
    origin: tuple
    size: tuple
    mat: dict
    rot: tuple | None = None
    pivot: tuple | None = None
    inflate: float | None = None
    mirror: bool = False
    decals: list = field(default_factory=list)
    share: str | None = None
    uv: tuple | None = None


def M(kind: str, color: str, **opts) -> dict:
    """Material spec: kind of pixel pattern + palette key (+ options such as trim/glow/holes)."""
    d = {"kind": kind, "c": color}
    d.update(opts)
    return d


class Geo:
    def __init__(self, name: str, vis_w: float, vis_h: float, vis_oy: float, min_tex: int = 64):
        self.name = name
        self.identifier = f"geometry.{NS}.{name}"
        self.vis = (vis_w, vis_h, vis_oy)
        self.bones: list[dict] = []
        self.boxes: list[Box] = []
        self.min_tex = min_tex
        self.tex_w = 0
        self.tex_h = 0
        self.locators: dict[str, dict] = {}
        # Loadouts: ordered {name: [bones hidden in that loadout]}; index == q.variant in game.
        self.loadouts: dict[str, list[str]] | None = None
        # Bones whose texture uses see-through cut-outs (rendered with entity_alphatest).
        self.cutout_bones: list[str] = []
        # Render scale applied by the client entity (giant snakes, treants, ...).
        self.render_scale = 1.0

    # -- construction -------------------------------------------------------
    def bone(self, name: str, parent: str | None = None, pivot=(0, 0, 0), rot=None) -> str:
        if any(b["name"] == name for b in self.bones):
            raise ValueError(f"{self.name}: duplicate bone {name}")
        if parent and not any(b["name"] == parent for b in self.bones):
            raise ValueError(f"{self.name}: bone {name} has unknown parent {parent}")
        b = {"name": name, "pivot": [float(p) for p in pivot]}
        if parent:
            b["parent"] = parent
        if rot:
            b["rotation"] = [float(r) for r in rot]
        self.bones.append(b)
        return name

    def box(self, bone: str, origin, size, mat: dict, rot=None, pivot=None, inflate=None,
            mirror=False, decals=None, share=None) -> Box:
        if not any(b["name"] == bone for b in self.bones):
            raise ValueError(f"{self.name}: box on unknown bone {bone}")
        for s in size:
            if s < 0 or int(s) != s:
                raise ValueError(f"{self.name}: box sizes must be non-negative integers, got {size}")
        bx = Box(bone, tuple(origin), tuple(int(s) for s in size), mat, rot, pivot, inflate, mirror,
                 list(decals or []), share)
        if rot is not None and pivot is None:
            # Default the rotation pivot to the box centre.
            bx.pivot = tuple(origin[i] + size[i] / 2.0 for i in range(3))
        self.boxes.append(bx)
        return bx

    def locator(self, bone: str, name: str, pos) -> None:
        self.locators[name] = {"bone": bone, "pos": [float(p) for p in pos]}

    # -- UV packing ---------------------------------------------------------
    def pack(self) -> None:
        groups: dict[str, list[Box]] = {}
        order: list[str] = []
        for i, bx in enumerate(self.boxes):
            key = bx.share or f"__box{i}"
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(bx)
        rects = []
        for key in order:
            w, h, d = groups[key][0].size
            rw, rh = max(1, 2 * d + 2 * w), max(1, d + h)
            rects.append((key, rw, rh))
        rects.sort(key=lambda r: (-r[2], -r[1]))
        tex_w = self.min_tex
        while True:
            placed = {}
            x = y = shelf_h = 0
            ok = True
            for key, rw, rh in rects:
                if rw > tex_w:
                    ok = False
                    break
                if x + rw > tex_w:
                    x = 0
                    y += shelf_h
                    shelf_h = 0
                placed[key] = (x, y)
                x += rw
                shelf_h = max(shelf_h, rh)
            total_h = y + shelf_h
            if ok and total_h <= tex_w:
                break
            tex_w *= 2
            if tex_w > 1024:
                raise ValueError(f"{self.name}: texture atlas would exceed 1024px")
        self.tex_w = tex_w
        self.tex_h = tex_w
        # Shrink height to the smallest power of two that fits.
        while self.tex_h // 2 >= total_h and self.tex_h // 2 >= 32:
            self.tex_h //= 2
        for key, boxes in groups.items():
            for bx in boxes:
                bx.uv = placed[key]

    # -- export -------------------------------------------------------------
    def to_json(self) -> dict:
        if self.tex_w == 0:
            self.pack()
        bones_out = []
        for b in self.bones:
            out = dict(b)
            cubes = []
            for bx in self.boxes:
                if bx.bone != b["name"]:
                    continue
                c = {"origin": [round(float(o), 3) for o in bx.origin], "size": list(bx.size), "uv": list(bx.uv)}
                if bx.rot is not None:
                    c["rotation"] = [float(r) for r in bx.rot]
                    c["pivot"] = [round(float(p), 3) for p in bx.pivot]
                if bx.inflate:
                    c["inflate"] = bx.inflate
                if bx.mirror:
                    c["mirror"] = True
                cubes.append(c)
            if cubes:
                out["cubes"] = cubes
            locs = {n: l["pos"] for n, l in self.locators.items() if l["bone"] == b["name"]}
            if locs:
                out["locators"] = locs
            bones_out.append(out)
        vw, vh, voy = self.vis
        return {
            "format_version": "1.12.0",
            "minecraft:geometry": [
                {
                    "description": {
                        "identifier": self.identifier,
                        "texture_width": self.tex_w,
                        "texture_height": self.tex_h,
                        "visible_bounds_width": vw,
                        "visible_bounds_height": vh,
                        "visible_bounds_offset": [0, voy, 0],
                    },
                    "bones": bones_out,
                }
            ],
        }

    # -- painting -----------------------------------------------------------
    def paint(self, palette: dict, seed: int = 1) -> Image.Image:
        if self.tex_w == 0:
            self.pack()
        pal = {k: hexrgb(v) for k, v in palette.items()}
        img = Image.new("RGBA", (self.tex_w, self.tex_h), (0, 0, 0, 0))
        px = img.load()
        painted_groups = set()
        for idx, bx in enumerate(self.boxes):
            gkey = bx.share or f"__box{idx}"
            if gkey in painted_groups:
                continue
            painted_groups.add(gkey)
            u, v = bx.uv
            w, h, d = bx.size
            rects = face_rects(u, v, w, h, d)
            for face in FACES:
                fx, fy, fw, fh = rects[face]
                if fw <= 0 or fh <= 0:
                    continue
                rng = random.Random(f"{self.name}:{seed}:{idx}:{face}")
                paint_face(px, (fx, fy, fw, fh), face, bx, pal, rng)
            for dec in bx.decals:
                face, fn, kw = dec
                fx, fy, fw, fh = rects[face]
                if fw > 0 and fh > 0:
                    fn(px, (fx, fy, fw, fh), pal, **kw)
        return img


# ---------------------------------------------------------------------------
# Material painters
# ---------------------------------------------------------------------------
def _col(pal: dict, key: str) -> tuple[int, int, int]:
    if key not in pal:
        raise KeyError(f"palette is missing colour '{key}'")
    return pal[key]


def put(px, x: int, y: int, rgb: tuple[int, int, int], a: int = 255) -> None:
    px[x, y] = (rgb[0], rgb[1], rgb[2], a)


def paint_face(px, rect, face, bx: Box, pal: dict, rng: random.Random) -> None:
    fx, fy, fw, fh = rect
    mat = bx.mat
    kind = mat["kind"]
    base = _col(pal, mat["c"])
    side = face in ("north", "south", "west", "east")
    glow = mat.get("glow", False)
    alpha = GLOW_ALPHA if glow else 255
    for j in range(fh):
        for i in range(fw):
            t = 0.0
            col = None
            a = alpha
            r = rng.random()
            if kind == "flat":
                t = -1 if (side and j == fh - 1 and fh > 2) else 0
            elif kind == "skin":
                t = -1 if r < 0.05 else (1 if r < 0.08 else 0)
                if side and j == fh - 1 and fh > 3:
                    t -= 1
            elif kind == "cloth":
                t = -1 if i % 4 == 3 else 0
                if r < 0.05:
                    t += 1
                if side and mat.get("trim") and j >= fh - mat.get("hem", 1):
                    col = _col(pal, mat["trim"])
                    t = 1 if (i % 2 == 0 and j == fh - 1) else 0
                elif side and j == fh - 1 and fh > 3:
                    t -= 1
            elif kind == "leather":
                t = -1 if r < 0.2 else (1 if r < 0.28 else 0)
                if side and fh >= 5 and j == 1 and i % 2 == 0:
                    t = 2
                if side and j == fh - 1:
                    t -= 1
            elif kind in ("metal", "gold"):
                sheen = mat.get("sheen", 1.0)
                band = j % 4
                t = 1.3 if band == 0 else (-1.5 if band == 3 else (0.8 if r < 0.06 else 0))
                if band == 1 and fw > 3 and i in (1, fw - 2):
                    t = 2.0
                if face == "up":
                    t += 0.7
                if t > 0:
                    t *= sheen
                if side and (i == 0 or i == fw - 1) and fw > 2:
                    t -= 1
            elif kind == "fur":
                # Short downward tufts with soft highlights; low contrast so it reads as fur, not noise.
                tuft = (i * 3 + j) % 5
                t = -0.7 if tuft == 0 else (0.5 if tuft == 2 else (0.8 if (tuft == 3 and j % 2 == 0) else 0))
                if r < 0.10:
                    t += rng.choice((-0.6, 0.6))
                if side and j == fh - 1 and fh > 3:
                    t -= 0.5
            elif kind == "scales":
                # Overlapping rounded scales: lit crown, plain body, shadowed rim that
                # deepens toward the corners; alternate rows are offset by half a scale.
                sw, sh = mat.get("sw", 4), mat.get("sh", 3)
                row = j // sh
                ly = j % sh
                off = (sw // 2) if row % 2 else 0
                lx = (i + off) % sw
                inner = 0 < lx < sw - 1
                if ly == 0:
                    t = 0.7 if inner else -0.3
                elif ly == sh - 1:
                    t = -0.9 if inner else -1.4
                else:
                    t = 0.0 if inner else -0.6
                if r < 0.04:
                    t += 0.6
            elif kind == "plates":
                t = -2 if j % 3 == 0 else (1 if j % 3 == 1 else 0)
                if fw > 2 and (i == 0 or i == fw - 1):
                    t -= 1
            elif kind == "bark":
                groove = (i * 7 + idx_hash(bx) ) % 3 == 0
                t = -2 if groove else (-1 if r < 0.25 else (1 if r < 0.36 else 0))
                if (j + i * 3) % 11 == 0 and not groove:
                    t = 1
            elif kind == "leaves":
                t = rng.choice((-2, -1, -1, 0, 0, 0, 1, 1))
                if mat.get("flower") and r < 0.04:
                    col = _col(pal, mat["flower"])
                    t = 0
                if mat.get("holes") and r > 0.9 and 0 < i < fw - 1 and 0 < j < fh - 1:
                    a = 0
            elif kind == "stone":
                t = -1 if r < 0.24 else (1 if r < 0.34 else (-2 if r < 0.38 else 0))
                if mat.get("moss") and face == "up" and r > 0.7:
                    col = _col(pal, mat["moss"])
                    t = rng.choice((-1, 0, 0, 1))
                elif mat.get("moss") and side and j < 2 and r > 0.8:
                    col = _col(pal, mat["moss"])
            elif kind == "feather":
                lx, ly = i % 3, j % 4
                t = -2 if ly == 3 else (1 if lx == 1 else 0)
                if ((j // 4) % 2 == 1) and lx == 0:
                    t -= 1
                if side and mat.get("tip") and j >= fh - 2:
                    col = _col(pal, mat["tip"])
            elif kind == "hair":
                # Soft vertical strands: each column keeps its own tone, with the odd
                # strand break, so long hair reads as locks rather than a checkerboard.
                tone = (i * 7 + idx_hash(bx) * 5 + (3 if face in ("east", "west") else 0)) % 6
                t = (0.0, -0.6, 0.4, 0.0, -0.3, 0.7)[tone]
                if (j + i * 3) % 7 == 6:
                    t -= 0.5
                if side and j == fh - 1 and fh > 2:
                    t -= 0.8
                if face == "up":
                    t += 0.4
            elif kind == "horn":
                m3 = j % 3
                t = 1 if m3 == 0 else (-1 if m3 == 2 else 0)
                if mat.get("tip_up", True) and side and j < max(1, fh // 4):
                    t += 1.5
            elif kind == "wood":
                t = -1 if (i % 2 == 1 and r < 0.6) else (1 if r < 0.1 else 0)
                if side and fh > 4 and j % 5 == 4:
                    t -= 1
            elif kind == "blade":
                t = 2 if i == 0 else (-1 if i == fw - 1 else 0)
                if j % 5 == 2 and r < 0.5:
                    t += 1
                if face == "up":
                    t = 2
            elif kind == "glow":
                cx, cy = (fw - 1) / 2.0, (fh - 1) / 2.0
                dist = math.hypot(i - cx, j - cy) / max(1.0, max(fw, fh) / 2.0)
                t = 2 if dist < 0.35 else (1 if dist < 0.7 else 0)
                a = GLOW_ALPHA
            elif kind == "membrane":
                # Finger bones run from the leading edge to a darker, scalloped trailing edge.
                span = mat.get("span", 6)
                prog = (1.0 - j / max(1, fh - 1)) if face == "up" else j / max(1, fh - 1)
                vein = (i % span == 0)
                if vein:
                    col = _col(pal, mat.get("vein", mat["c"]))
                    t = 0.3 - 0.6 * prog
                else:
                    t = 0.5 - 1.3 * prog
                    if r < 0.15:
                        t -= 0.4
                    dist = abs((i % span) - span / 2.0) / (span / 2.0)
                    if prog > 1.0 - 0.22 * (1.0 - dist):
                        t -= 0.9
                if mat.get("stars") and not vein and r > 0.965:
                    col = _col(pal, mat["stars"])
                    t = 0
                    a = GLOW_ALPHA
            elif kind == "magma":
                # Cooled rock plates split by glowing lava seams (a jittered Voronoi pattern).
                gap = _crack_gap(i, j, mat.get("cell", 6), idx_hash(bx) * 7 + FACE_ID[face])
                if gap < 0.9:
                    col = _col(pal, mat["glowc"])
                    t = 1 if gap < 0.4 else 0
                    a = GLOW_ALPHA
                elif gap < 1.8:
                    col = mix(base, _col(pal, mat["glowc"]), 0.35)
                    t = -0.5
                else:
                    t = -1 if r < 0.25 else (0.6 if r < 0.35 else 0)
            elif kind == "ice":
                t = 1 if (i + j) % 5 == 0 else (-1 if r < 0.2 else 0)
                if r > 0.93:
                    t = 2
            elif kind == "bone":
                t = -1 if (j % 4 == 3) else (1 if r < 0.1 else 0)
            else:
                raise ValueError(f"unknown material kind {kind}")
            if face == "down" and kind not in ("glow",):
                t -= 1
            c = col if col is not None else base
            c = shade(c, t) if t else c
            put(px, fx + i, fy + j, c, a)


FACE_ID = {"north": 0, "south": 1, "east": 2, "west": 3, "up": 4, "down": 5}


def _crack_gap(i: int, j: int, cell: int, salt: int) -> float:
    """Distance between the nearest and second-nearest jittered seed (small = on a crack)."""
    cx, cy = i // cell, j // cell
    best = [1e9, 1e9]
    for gx in (cx - 1, cx, cx + 1):
        for gy in (cy - 1, cy, cy + 1):
            rr = random.Random((gx * 73856093) ^ (gy * 19349663) ^ (salt * 83492791))
            sx, sy = (gx + 0.15 + 0.7 * rr.random()) * cell, (gy + 0.15 + 0.7 * rr.random()) * cell
            d = math.hypot(i + 0.5 - sx, j + 0.5 - sy)
            if d < best[0]:
                best = [d, best[0]]
            elif d < best[1]:
                best[1] = d
    return best[1] - best[0]


def idx_hash(bx: Box) -> int:
    return int(abs(bx.origin[0] * 13 + bx.origin[1] * 7 + bx.origin[2] * 3)) % 3


# ---------------------------------------------------------------------------
# Decals (painted after the base material)
# ---------------------------------------------------------------------------
def decal(face: str, fn, **kw):
    return (face, fn, kw)


def dc_face(px, rect, pal, eyes="human", eye="eye", sclera="sclera", brow=None, mouth="line",
            mouth_c=None, teeth="tooth", eye_row=None, mouth_row=None, gap=None, beard=None,
            marks=None, glow_eyes=False, nose=None, blush=None, lashes=False):
    """Paint a pixel-art face on a head's front face."""
    fx, fy, fw, fh = rect
    er = eye_row if eye_row is not None else max(1, fh // 2 - 1)
    mr = mouth_row if mouth_row is not None else min(fh - 2, er + 3)
    g = gap if gap is not None else (2 if fw >= 8 else 1)
    # eye columns (left eye = viewer's left)
    ew = 2 if fw >= 6 else 1
    total = ew * 2 + g
    lx = (fw - total) // 2
    rx = lx + ew + g
    ecol = _col(pal, eye)
    ea = GLOW_ALPHA if glow_eyes else 255
    scol = _col(pal, sclera) if sclera in pal else (240, 240, 236)
    if marks:
        for mk in marks:
            kind, key = mk[0], mk[1]
            mc = _col(pal, key)
            if kind == "stripe_cheeks":
                for j in range(er + 1, min(fh, er + 3)):
                    put(px, fx + 0, fy + j, mc)
                    put(px, fx + fw - 1, fy + j, mc)
            elif kind == "brow_band":
                for i in range(fw):
                    put(px, fx + i, fy + max(0, er - 2), mc)
            elif kind == "chin_dots":
                for i in range(1, fw - 1, 2):
                    put(px, fx + i, fy + fh - 1, mc)
            elif kind == "tear_lines":
                put(px, fx + lx, fy + er + 1, mc)
                put(px, fx + lx, fy + er + 2, mc)
                put(px, fx + rx + ew - 1, fy + er + 1, mc)
                put(px, fx + rx + ew - 1, fy + er + 2, mc)
            elif kind == "forehead_gem":
                cx = fx + fw // 2
                put(px, cx - (1 if fw % 2 == 0 else 0), fy + max(0, er - 2), mc, GLOW_ALPHA)
                if fw % 2 == 0:
                    put(px, cx, fy + max(0, er - 2), mc, GLOW_ALPHA)
    if brow:
        bc = _col(pal, brow)
        for i in range(ew):
            put(px, fx + lx + i, fy + er - 1, bc)
            put(px, fx + rx + i, fy + er - 1, bc)
    if eyes == "human":
        put(px, fx + lx, fy + er, scol)
        put(px, fx + lx + ew - 1, fy + er, ecol, ea)
        put(px, fx + rx, fy + er, ecol, ea)
        put(px, fx + rx + ew - 1, fy + er, scol)
    elif eyes == "elf":
        put(px, fx + lx, fy + er, scol)
        put(px, fx + lx + ew - 1, fy + er, ecol, ea)
        put(px, fx + rx, fy + er, ecol, ea)
        put(px, fx + rx + ew - 1, fy + er, scol)
        if lashes:
            dark = shade(_col(pal, brow or eye), -3)
            put(px, fx + lx - 1 if lx > 0 else fx + lx, fy + er - 1, dark)
            put(px, fx + rx + ew if rx + ew < fw else fx + rx + ew - 1, fy + er - 1, dark)
    elif eyes in ("glow", "slit", "beast"):
        for i in range(ew):
            put(px, fx + lx + i, fy + er, ecol, GLOW_ALPHA)
            put(px, fx + rx + i, fy + er, ecol, GLOW_ALPHA)
        if eyes == "slit":
            pupil = shade(ecol, -4)
            put(px, fx + lx + ew - 1, fy + er, pupil)
            put(px, fx + rx, fy + er, pupil)
        if eyes == "beast" and er + 1 < fh:
            dark = shade(ecol, -3)
            put(px, fx + lx, fy + er + 1, dark)
            put(px, fx + rx + ew - 1, fy + er + 1, dark)
    elif eyes == "goblin":
        # big round yellow eyes with dark pupils
        for i in range(ew):
            put(px, fx + lx + i, fy + er, ecol, GLOW_ALPHA if glow_eyes else 255)
            put(px, fx + rx + i, fy + er, ecol, GLOW_ALPHA if glow_eyes else 255)
            if er + 1 < fh:
                put(px, fx + lx + i, fy + er + 1, shade(ecol, -1))
                put(px, fx + rx + i, fy + er + 1, shade(ecol, -1))
        put(px, fx + lx + ew - 1, fy + er, (20, 16, 12))
        put(px, fx + rx, fy + er, (20, 16, 12))
    elif eyes == "hollow":
        for i in range(ew):
            for j in (0, 1):
                if er + j < fh:
                    put(px, fx + lx + i, fy + er + j, (18, 12, 6))
                    put(px, fx + rx + i, fy + er + j, (18, 12, 6))
        put(px, fx + lx, fy + er, ecol, GLOW_ALPHA)
        put(px, fx + rx + ew - 1, fy + er, ecol, GLOW_ALPHA)
    if nose:
        nc = _col(pal, nose)
        cx = fx + fw // 2
        put(px, cx - (1 if fw % 2 == 0 else 0), fy + er + 1, nc)
    if blush:
        bc = _col(pal, blush)
        put(px, fx + lx, fy + er + 2 if er + 2 < fh else fy + er + 1, bc)
        put(px, fx + rx + ew - 1, fy + er + 2 if er + 2 < fh else fy + er + 1, bc)
    mc = _col(pal, mouth_c) if mouth_c else (40, 20, 18)
    cx0 = fx + fw // 2 - 1
    if mouth == "line" and mr < fh:
        for i in range(-1, 1 + (1 if fw >= 8 else 0)):
            put(px, cx0 + i + (0 if fw % 2 == 0 else 1), fy + mr, mc)
    elif mouth == "smile" and mr < fh:
        put(px, cx0, fy + mr, mc)
        put(px, cx0 + 1 + (fw % 2), fy + mr, mc)
        if mr - 1 >= 0:
            put(px, cx0 - 1, fy + mr - 1, mc)
            put(px, cx0 + 2 + (fw % 2), fy + mr - 1, mc)
    elif mouth in ("grin", "fangs", "tusks") and mr < fh:
        tc = _col(pal, teeth) if teeth in pal else (236, 230, 210)
        span = max(2, fw - 4)
        sx = fx + (fw - span) // 2
        for i in range(span):
            put(px, sx + i, fy + mr, mc)
        if mouth == "grin":
            for i in range(0, span, 2):
                put(px, sx + i, fy + mr, tc)
        elif mouth == "fangs" and mr + 1 < fh:
            put(px, sx + 0, fy + mr + 1, tc)
            put(px, sx + span - 1, fy + mr + 1, tc)
        elif mouth == "tusks" and mr - 1 >= 0:
            put(px, sx, fy + mr - 1, tc)
            put(px, sx + span - 1, fy + mr - 1, tc)
    if beard:
        bc = _col(pal, beard)
        for j in range(mr, fh):
            for i in range(fw):
                if j == mr and fw // 2 - 2 <= i <= fw // 2 + 1:
                    continue
                put(px, fx + i, fy + j, shade(bc, (-1, 0, 1)[(i + j) % 3]))


def dc_band(px, rect, pal, color="trim", rows=(0,), buckle=None):
    """Horizontal band (belt, collar, crown) across a face, with an optional centre buckle/gem."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    for r in rows:
        rr = r if r >= 0 else fh + r
        if 0 <= rr < fh:
            for i in range(fw):
                put(px, fx + i, fy + rr, shade(c, 1 if i % 3 == 0 else 0))
    if buckle and rows:
        bc = _col(pal, buckle)
        rr = rows[0] if rows[0] >= 0 else fh + rows[0]
        cx = fx + fw // 2 - (1 if fw % 2 == 0 else 0)
        if 0 <= rr < fh:
            put(px, cx, fy + rr, bc, GLOW_ALPHA if buckle in ("gem", "glow") else 255)
            if fw % 2 == 0:
                put(px, cx + 1, fy + rr, bc, GLOW_ALPHA if buckle in ("gem", "glow") else 255)


def dc_vstripe(px, rect, pal, color="trim", cols=None, width=1):
    """Vertical stripe(s) down a face (tabard trim, sash, spine stripe)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    cols = cols if cols is not None else [fw // 2 - width // 2]
    for c0 in cols:
        for k in range(width):
            i = c0 + k if c0 >= 0 else fw + c0 + k
            if 0 <= i < fw:
                for j in range(fh):
                    put(px, fx + i, fy + j, shade(c, 1 if j % 4 == 0 else 0))


def dc_emblem(px, rect, pal, color="trim", shape="diamond", accent=None, dy=0):
    """Small heraldic emblem centred on a face (tabards, shields, banners)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    ac = _col(pal, accent) if accent else shade(c, 2)
    cx = fx + fw // 2
    cy = fy + fh // 2 + dy
    pts = {
        "diamond": [(0, -2), (-1, -1), (0, -1), (1, -1), (-2, 0), (-1, 0), (1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)],
        "cross": [(0, -2), (0, -1), (-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0), (0, 1), (0, 2)],
        "leaf": [(0, -2), (-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0), (0, 1), (0, 2)],
        "sun": [(0, -2), (-2, 0), (2, 0), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (-1, 0), (1, 0), (0, 1)],
        "moon": [(-1, -2), (0, -2), (-2, -1), (-2, 0), (-2, 1), (-1, 2), (0, 2), (-1, -1), (-1, 1)],
        "skull": [(-1, -1), (0, -1), (1, -1), (-2, 0), (0, 0), (2, 0), (-1, 1), (1, 1), (-1, 2), (0, 2), (1, 2)],
        "flame": [(0, -2), (-1, -1), (0, -1), (-1, 0), (0, 0), (1, 0), (-2, 1), (-1, 1), (0, 1), (1, 1), (-1, 2), (0, 2), (1, 2)],
    }[shape]
    for dx, dy2 in pts:
        x, y = cx + dx, cy + dy2
        if fx <= x < fx + fw and fy <= y < fy + fh:
            put(px, x, y, c)
    if fx <= cx < fx + fw and fy <= cy < fy + fh:
        put(px, cx, cy, ac, GLOW_ALPHA if accent == "glow" else 255)


def dc_fill(px, rect, pal, color="trim", glow=False, rows=None):
    """Solid recolour of a whole face (or some of its rows), keeping a faint texture."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    for j in range(fh):
        if rows is not None and j not in rows:
            continue
        for i in range(fw):
            put(px, fx + i, fy + j, shade(c, (0, 0, 1, 0, -1)[(i * 3 + j) % 5]), GLOW_ALPHA if glow else 255)


def dc_dots(px, rect, pal, color="trim", every=3, glow=False, offset=0):
    """Scattered spots (freckles, rivets, magical runes)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    for j in range(fh):
        for i in range(fw):
            if (i * 2 + j * 3 + offset) % (every * 2 + 1) == 0:
                put(px, fx + i, fy + j, c, GLOW_ALPHA if glow else 255)


def dc_snake_eye(px, rect, pal, eye="eye", row=1, col=None):
    fx, fy, fw, fh = rect
    c = _col(pal, eye)
    i = col if col is not None else max(0, fw - 3)
    put(px, fx + i, fy + row, c, GLOW_ALPHA)
    if i + 1 < fw:
        put(px, fx + i + 1, fy + row, shade(c, -4))


def dc_diamonds(px, rect, pal, color="trim", period=4):
    """Diamond-back pattern (serpents, Neanae tattoos)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    for j in range(fh):
        for i in range(fw):
            if abs((i % period) - period // 2) + abs((j % period) - period // 2) == period // 2:
                put(px, fx + i, fy + j, shade(c, 1 if (i + j) % 2 else 0))


def dc_blend(px, rect, pal, color="trim", start=0.6, end=0.0, axis="v", flip=False):
    """Blend a colour over the existing pixels with a linear ramp (countershading, dorsal tint)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    n = fh if axis == "v" else fw
    for j in range(fh):
        for i in range(fw):
            k = j if axis == "v" else i
            f = k / max(1, n - 1)
            if flip:
                f = 1.0 - f
            amt = start + (end - start) * f
            if amt <= 0:
                continue
            r0, g0, b0, a0 = px[fx + i, fy + j]
            m = mix((r0, g0, b0), c, min(1.0, amt))
            px[fx + i, fy + j] = (m[0], m[1], m[2], a0)


def dc_center(px, rect, pal, color="trim", frac=0.5, amt=0.7, axis="h"):
    """Blend a colour into the middle band of a face (dorsal stripe along a back)."""
    fx, fy, fw, fh = rect
    c = _col(pal, color)
    n = fw if axis == "h" else fh
    for j in range(fh):
        for i in range(fw):
            k = i if axis == "h" else j
            d = abs((k + 0.5) / n - 0.5) * 2.0
            if d > frac:
                continue
            w = amt * (1.0 - 0.5 * (d / max(frac, 1e-6)))
            r0, g0, b0, a0 = px[fx + i, fy + j]
            m = mix((r0, g0, b0), c, w)
            px[fx + i, fy + j] = (m[0], m[1], m[2], a0)
