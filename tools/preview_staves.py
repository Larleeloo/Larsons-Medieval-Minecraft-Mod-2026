#!/usr/bin/env python3
"""Render preview images of the 3D staff attachables straight from the generated pack files.

Reads RP/models/entity/<staff>.geo.json, the staff texture atlas and
RP/animations/larsons_medieval_staves.animation.json, poses them on a simplified vanilla
player rig (same bone pivots as the player model) and rasterises:
  * a close-up turntable of each staff head,
  * a third-person shot of a player holding each staff,
  * a first-person view (vanilla first-person arm pose).

Bedrock conventions used (verified against the vanilla rig, see notes in gen_staff_models.py):
  * model files are mirrored on X when rendered, so all maths happens in "physical" space
    with x negated; rotations are applied X, then Y, then Z (Mojang geometry schema)
  * a bone bound with q.item_slot_to_bone_name lands its model point (0, 24, 0) on the
    holder's item bone pivot (rightItem: [-6, 15, 1]; first person shifts it to z = 0)

Usage: python3 tools/preview_staves.py [output.png]   (default: docs/staff_models_preview.png)
"""

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"
STAVES = ("ruby_staff", "sapphire_staff", "citrine_staff")
NAMES = {"ruby_staff": "Ruby Ember Staff", "sapphire_staff": "Sapphire Frost Staff", "citrine_staff": "Citrine Sun Staff"}


# ------------------------------------------------------------------------------
# Transform maths (file coordinates in, physical right-handed coordinates out)
# ------------------------------------------------------------------------------
def rx(a):
    a = math.radians(a)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    a = math.radians(a)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    a = math.radians(a)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def rot_file(r):
    """Rotation matrix acting on *file* coordinates for a Bedrock [x, y, z] rotation."""
    return rz(-r[2]) @ ry(r[1]) @ rx(-r[0])


def affine(pivot=(0, 0, 0), rot=(0, 0, 0), pos=(0, 0, 0), scale=(1, 1, 1)):
    p = np.array(pivot, float)
    m = rot_file(rot) @ np.diag(np.array(scale, float))
    t = np.eye(4)
    t[:3, :3] = m
    t[:3, 3] = np.array(pos, float) + p - m @ p
    return t


def translate(v):
    t = np.eye(4)
    t[:3, 3] = np.array(v, float)
    return t


# ------------------------------------------------------------------------------
# Tiny Molang evaluator for the constant / sine-based expressions the pack uses
# ------------------------------------------------------------------------------
def molang(expr, t):
    if isinstance(expr, (int, float)):
        return float(expr)
    e = expr.replace("math.sin(", "_sin(").replace("math.cos(", "_cos(")
    e = re.sub(r"\b(q|query)\.life_time\b", "_t", e)
    return float(eval(e, {"__builtins__": {}}, {
        "_sin": lambda d: math.sin(math.radians(d)),
        "_cos": lambda d: math.cos(math.radians(d)),
        "_t": t,
    }))


def vec3(val, t, default):
    if val is None:
        return list(default)
    if isinstance(val, list):
        return [molang(v, t) for v in val]
    s = molang(val, t)
    return [s, s, s]


# ------------------------------------------------------------------------------
# Geometry -> list of textured quads
# ------------------------------------------------------------------------------
def cube_quads(origin, size, inflate=0.0):
    x0, y0, z0 = (o - inflate for o in origin)
    x1, y1, z1 = (o + s + inflate for o, s in zip(origin, size))
    # Corner order per face: top-left, top-right, bottom-right, bottom-left as seen from
    # outside with "up" = +y (side faces); u runs left->right, v runs top->bottom.
    return {
        "north": [(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)],
        "south": [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)],
        "east": [(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)],
        "west": [(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)],
        "up": [(x1, y1, z1), (x0, y1, z1), (x0, y1, z0), (x1, y1, z0)],
        "down": [(x1, y0, z0), (x0, y0, z0), (x0, y0, z1), (x1, y0, z1)],
    }


def load_staff(staff_id):
    geo = json.loads((RP / "models" / "entity" / f"{staff_id}.geo.json").read_text())
    g = geo["minecraft:geometry"][0]
    tex = np.array(Image.open(RP / "textures" / NS / "models" / "staves" / f"{staff_id}.png").convert("RGBA"))
    anims = json.loads((RP / "animations" / f"{NS}_staves.animation.json").read_text())["animations"]
    return g, tex, anims


def staff_quads(staff_id, root_tf, first_person, t=0.0):
    """World-space (file coords) quads for the staff, posed like the attachable does."""
    g, tex, anims = load_staff(staff_id)
    hold = anims[f"animation.{NS}.staff.hold_{'first' if first_person else 'third'}_person"]["bones"]
    idle = anims[f"animation.{NS}.{staff_id}.idle_magic"]["bones"]
    bones = {b["name"]: b for b in g["bones"]}
    cache = {}

    def bone_world(name):
        if name in cache:
            return cache[name]
        b = bones[name]
        ab = hold.get(name) or idle.get(name) or {}
        local = affine(b["pivot"], vec3(ab.get("rotation"), t, b.get("rotation", [0, 0, 0])),
                       vec3(ab.get("position"), t, (0, 0, 0)), vec3(ab.get("scale"), t, (1, 1, 1)))
        parent = root_tf if "binding" in b else bone_world(b["parent"])
        cache[name] = parent @ local
        return cache[name]

    quads = []
    for name, b in bones.items():
        m = bone_world(name)
        glow = name.startswith("glow")
        for c in b.get("cubes", []):
            for face, corners in cube_quads(c["origin"], c["size"], c.get("inflate", 0.0)).items():
                if face not in c["uv"]:
                    continue
                u, v = c["uv"][face]["uv"]
                du, dv = c["uv"][face]["uv_size"]
                pts = (m[:3, :3] @ np.array(corners, float).T).T + m[:3, 3]
                quads.append({"pts": pts, "tex": tex, "uv": (u, v, du, dv), "glow": glow})
    return quads


def flat_cube(origin, size, tf, color):
    out = []
    for face, corners in cube_quads(origin, size).items():
        pts = (tf[:3, :3] @ np.array(corners, float).T).T + tf[:3, 3]
        out.append({"pts": pts, "color": color, "glow": False})
    return out


SKIN = (196, 140, 106)
SHIRT = (38, 132, 142)
PANTS = (52, 58, 150)
HAIR = (70, 46, 26)


def player_quads(arm_tf):
    q = []
    body = np.eye(4)
    q += flat_cube((-4, 12, -2), (8, 12, 4), body, SHIRT)
    q += flat_cube((-4, 24, -4), (8, 8, 8), body, SKIN)
    q += flat_cube((-4.2, 29.5, -4.2), (8.4, 2.7, 8.4), body, HAIR)
    q += flat_cube((-8, 12, -2), (4, 6, 4), arm_tf, SKIN)
    q += flat_cube((-8.2, 18, -2.2), (4.4, 6.2, 4.4), arm_tf, SHIRT)
    q += flat_cube((4, 12, -2), (4, 6, 4), body, SKIN)
    q += flat_cube((3.8, 18, -2.2), (4.4, 6.2, 4.4), body, SHIRT)
    q += flat_cube((-3.9, 0, -2), (4, 12, 4), body, PANTS)
    q += flat_cube((-0.1, 0, -2), (4, 12, 4), body, PANTS)
    return q


# ------------------------------------------------------------------------------
# Rasteriser (z-buffer, perspective-correct UVs, nearest texel sampling)
# ------------------------------------------------------------------------------
LIGHT = np.array([0.35, 0.85, -0.4])
LIGHT /= np.linalg.norm(LIGHT)


def render(quads, cam_pos, cam_target, size=(480, 480), fov=40.0, ortho=None, bg=(34, 30, 46), up=(0, 1, 0)):
    w, h = size
    img = np.zeros((h, w, 3), float)
    img[:] = bg
    # vertical gradient backdrop
    grad = np.linspace(1.15, 0.75, h)[:, None, None]
    img *= grad
    zbuf = np.full((h, w), np.inf)

    # physical space: negate x of file coordinates
    flip = np.array([-1.0, 1.0, 1.0])
    cam = np.array(cam_pos, float) * flip
    tgt = np.array(cam_target, float) * flip
    fwd = tgt - cam
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array(up, float))
    right /= np.linalg.norm(right)
    cup = np.cross(right, fwd)
    f = 1.0 / math.tan(math.radians(fov) / 2.0)
    aspect = w / h

    for qd in quads:
        p = qd["pts"] * flip
        n = np.cross(p[1] - p[0], p[3] - p[0])
        nl = np.linalg.norm(n)
        if nl < 1e-9:
            continue
        n /= nl
        rel = p - cam
        cx = rel @ right
        cy = rel @ cup
        cz = rel @ fwd
        if ortho is None:
            if np.any(cz <= 0.5):
                continue
            sx = (cx * f / aspect / cz * 0.5 + 0.5) * w
            sy = (-cy * f / cz * 0.5 + 0.5) * h
            invz = 1.0 / cz
        else:
            sx = (cx / ortho / aspect * 0.5 + 0.5) * w
            sy = (-cy / ortho * 0.5 + 0.5) * h
            invz = np.ones(4)
        # backface cull (physical space normals point outward)
        view_dir = (p.mean(axis=0) - cam) if ortho is None else fwd
        if np.dot(n, view_dir) >= 0:
            continue
        shade = 0.55 + 0.45 * max(0.0, float(np.dot(n, LIGHT)))
        if "uv" in qd:
            u, v, du, dv = qd["uv"]
            uvs = np.array([[u, v], [u + du, v], [u + du, v + dv], [u, v + dv]], float)
        for tri in ((0, 1, 2), (0, 2, 3)):
            xs, ys = sx[list(tri)], sy[list(tri)]
            x0, x1 = int(max(0, math.floor(xs.min()))), int(min(w - 1, math.ceil(xs.max())))
            y0, y1 = int(max(0, math.floor(ys.min()))), int(min(h - 1, math.ceil(ys.max())))
            if x0 > x1 or y0 > y1:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            (ax, bx, cxx), (ay, by, cy_) = xs, ys
            den = (by - cy_) * (ax - cxx) + (cxx - bx) * (ay - cy_)
            if abs(den) < 1e-9:
                continue
            l0 = ((by - cy_) * (gx - cxx) + (cxx - bx) * (gy - cy_)) / den
            l1 = ((cy_ - ay) * (gx - cxx) + (ax - cxx) * (gy - cy_)) / den
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
            if not inside.any():
                continue
            iz = invz[list(tri)]
            wsum = l0 * iz[0] + l1 * iz[1] + l2 * iz[2]
            depth = 1.0 / wsum if ortho is None else (l0 * cz[tri[0]] + l1 * cz[tri[1]] + l2 * cz[tri[2]])
            sub = zbuf[y0:y1 + 1, x0:x1 + 1]
            mask = inside & (depth < sub)
            if not mask.any():
                continue
            if "uv" in qd:
                uv = uvs[list(tri)]
                pu = (l0 * iz[0] * uv[0, 0] + l1 * iz[1] * uv[1, 0] + l2 * iz[2] * uv[2, 0]) / wsum
                pv = (l0 * iz[0] * uv[0, 1] + l1 * iz[1] * uv[1, 1] + l2 * iz[2] * uv[2, 1]) / wsum
                tex = qd["tex"]
                ti = np.clip(np.floor(pu).astype(int), 0, tex.shape[1] - 1)
                tj = np.clip(np.floor(pv).astype(int), 0, tex.shape[0] - 1)
                texel = tex[tj, ti].astype(float)
                alpha = texel[..., 3] / 255.0
                mask &= alpha > 0.02
                if qd["glow"]:
                    lit = shade + (1.0 - shade) * (1.0 - alpha)
                    col = texel[..., :3] * lit[..., None] if np.ndim(lit) else texel[..., :3] * lit
                else:
                    mask &= alpha >= 0.5
                    col = texel[..., :3] * shade
            else:
                col = np.broadcast_to(np.array(qd["color"], float) * shade, mask.shape + (3,))
            region = img[y0:y1 + 1, x0:x1 + 1]
            region[mask] = col[mask]
            sub[mask] = depth[mask]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------------------
# Scenes
# ------------------------------------------------------------------------------
TP_ARM = affine((-5, 22, 0), (-18, 0, 0))                   # animation.player.holding
FP_ARM = affine((-5, 22, 0), (95, -45, 115), (13.5, -10, 12))  # first_person.empty_hand


def tp_root(arm_tf):
    return arm_tf @ translate((-6, 15 - 24, 1))


def fp_root():
    return FP_ARM @ translate((-6, 15 - 24, 0))


def scene_third_person(staff_id, t=0.0):
    q = player_quads(TP_ARM) + staff_quads(staff_id, tp_root(TP_ARM), False, t)
    return render(q, cam_pos=(-46, 30, -52), cam_target=(-2, 21, 0), size=(360, 480), fov=42)


def scene_third_person_back(staff_id, t=0.0):
    q = player_quads(TP_ARM) + staff_quads(staff_id, tp_root(TP_ARM), False, t)
    return render(q, cam_pos=(-40, 36, 62), cam_target=(-2, 22, 0), size=(360, 480), fov=42)


def scene_first_person(staff_id, t=0.0):
    arm = flat_cube((-8, 12, -2), (4, 6, 4), FP_ARM, SKIN) + flat_cube((-8.2, 18, -2.2), (4.4, 6.2, 4.4), FP_ARM, SHIRT)
    q = arm + staff_quads(staff_id, fp_root(), True, t)
    return render(q, cam_pos=(0, 24, 0), cam_target=(0, 24, 10), size=(640, 360), fov=70)


def scene_closeup(staff_id, yaw, t=0.0):
    # Staff alone, upright, rotated around its axis
    root = affine((0, 24, 0), (0, yaw, 0))
    g, _tex, anims = load_staff(staff_id)
    quads = staff_quads(staff_id, root, False, t)
    # undo the third-person hold so the close-up shows the bare model
    hold = anims[f"animation.{NS}.staff.hold_third_person"]["bones"]["staff"]
    undo = np.linalg.inv(affine((0, 24, 0), hold.get("rotation", [0, 0, 0]), hold.get("position", [0, 0, 0])))
    undo = root @ undo @ np.linalg.inv(root)
    for qd in quads:
        qd["pts"] = (undo[:3, :3] @ qd["pts"].T).T + undo[:3, 3]
    return render(quads, cam_pos=(0, 46, -60), cam_target=(0, 34, 0), size=(240, 480), ortho=22)


def contact_sheet(out_path):
    """3 rows (one per staff): close-ups at 0/35/90 degrees, third-person front & back;
    then a row of first-person views."""
    from PIL import ImageDraw
    rows = []
    for sid in STAVES:
        tiles = [scene_closeup(sid, yaw) for yaw in (0, 35, 90)]
        tiles += [scene_third_person(sid, 0.4), scene_third_person_back(sid, 0.4)]
        row = Image.new("RGB", (sum(tl.width for tl in tiles), 480), (20, 18, 28))
        x = 0
        for tl in tiles:
            row.paste(tl, (x, 0))
            x += tl.width
        ImageDraw.Draw(row).text((10, 8), NAMES[sid], fill=(235, 230, 245))
        rows.append(row)
    width = rows[0].width
    fp_w = width // 3
    fp = [scene_first_person(sid, 0.4).resize((fp_w, fp_w * 9 // 16), Image.Resampling.LANCZOS) for sid in STAVES]
    sheet = Image.new("RGB", (width, sum(r.height for r in rows) + fp[0].height), (20, 18, 28))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    for i, f in enumerate(fp):
        sheet.paste(f, (i * fp_w, y))
    ImageDraw.Draw(sheet).text((10, y + 8), "First person", fill=(235, 230, 245))
    sheet.save(out_path)
    print(f"Wrote {out_path} ({sheet.width}x{sheet.height})")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "staff_models_preview.png"
    contact_sheet(out)
