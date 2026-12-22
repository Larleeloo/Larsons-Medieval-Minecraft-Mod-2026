#!/usr/bin/env python3
"""Software preview renderer for race models built with tools/race_kit.py.

Renders a model's bind pose (with its textures) from the front-left and back-right so the
pixel art and proportions can be checked without launching Minecraft:

    python3 tools/render_race_preview.py goblin dark_elf      # -> tools/previews/<race>.png
    python3 tools/render_race_preview.py --all
    python3 tools/render_race_preview.py --sheet docs/races_preview.png   # every race on one page

Rotation conventions follow Bedrock geometry: X and Z rotations turn the opposite way to a
right-handed system, Y the same way, applied X then Y then Z; +X is the entity's left side.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

OUT = Path(__file__).resolve().parent / "previews"


def rot_matrix(r) -> np.ndarray:
    rx, ry, rz = (math.radians(-r[0]), math.radians(r[1]), math.radians(-r[2]))
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def face_quads(origin, size, inflate, uv):
    """Return list of (corners[4][3], tex_rect, normal_name) using Bedrock box-UV conventions."""
    x0, y0, z0 = (origin[i] - inflate for i in range(3))
    x1, y1, z1 = (origin[i] + size[i] + inflate for i in range(3))
    w, h, d = size
    u, v = uv
    rects = {
        "up": (u + d, v, w, d),
        "down": (u + d + w, v, w, d),
        "west": (u, v + d, d, h),
        "north": (u + d, v + d, w, h),
        "east": (u + d + w, v + d, d, h),
        "south": (u + 2 * d + w, v + d, w, h),
    }
    quads = {
        "north": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],
        "south": [(x1, y1, z1), (x0, y1, z1), (x0, y0, z1), (x1, y0, z1)],
        "west": [(x0, y1, z1), (x0, y1, z0), (x0, y0, z0), (x0, y0, z1)],
        "east": [(x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (x1, y0, z0)],
        "up": [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
        "down": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
    }
    out = []
    for f in quads:
        fx, fy, fw, fh = rects[f]
        if fw <= 0 or fh <= 0:
            continue
        out.append((np.array(quads[f], dtype=float), (fx, fy, fw, fh), f))
    return out


LIGHT = {"up": 1.0, "down": 0.5, "north": 0.82, "south": 0.82, "west": 0.64, "east": 0.64}


def render(geo_json: dict, tex: Image.Image, yaw: float, pitch: float, scale: float, size=(360, 420),
           pose: dict | None = None, hidden: set | None = None) -> Image.Image:
    g = geo_json["minecraft:geometry"][0]
    bones = {b["name"]: b for b in g["bones"]}
    pose = pose or {}
    hidden = hidden or set()

    def bone_chain(name):
        chain = []
        while name:
            chain.append(bones[name])
            name = bones[name].get("parent")
        return chain

    texa = np.array(tex.convert("RGBA"))
    tw, th = tex.size
    W, H = size
    img = np.zeros((H, W, 4), dtype=np.uint8)
    img[..., :3] = (38, 40, 48)
    img[..., 3] = 255
    zbuf = np.full((H, W), np.inf)

    view = rot_matrix((0, 0, 0))
    ay, ap = math.radians(yaw), math.radians(pitch)
    Ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(-ap), -math.sin(-ap)], [0, math.sin(-ap), math.cos(-ap)]])
    view = Rx @ Ry
    vis_off = g["description"].get("visible_bounds_offset", [0, 1, 0])[1] * 16

    for b in g["bones"]:
        chain = bone_chain(b["name"])
        if any(bb["name"] in hidden for bb in chain):
            continue
        for c in b.get("cubes", []):
            for corners, (fx, fy, fw, fh), fname in face_quads(c["origin"], c["size"], c.get("inflate", 0), c["uv"]):
                pts = corners.copy()
                if "rotation" in c:
                    R = rot_matrix(c["rotation"])
                    p = np.array(c["pivot"])
                    pts = (pts - p) @ R.T + p
                for bb in chain:
                    r = list(bb.get("rotation", [0, 0, 0]))
                    extra = pose.get(bb["name"])
                    if extra:
                        r = [r[i] + extra[i] for i in range(3)]
                    if any(r):
                        R = rot_matrix(r)
                        p = np.array(bb["pivot"])
                        pts = (pts - p) @ R.T + p
                # mirror to visual space (+X model = entity's left) and apply camera
                vis = pts.copy()
                vis[:, 0] = -vis[:, 0]
                vis[:, 1] -= vis_off
                cam = vis @ view.T
                sx = W / 2 - cam[:, 0] * scale
                sy = H / 2 - cam[:, 1] * scale
                sz = cam[:, 2]
                uvs = [(fx, fy), (fx + fw, fy), (fx + fw, fy + fh), (fx, fy + fh)]
                if c.get("mirror"):
                    uvs = [(fx + fw, fy), (fx, fy), (fx, fy + fh), (fx + fw, fy + fh)]
                light = LIGHT[fname]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    P = np.array([[sx[i], sy[i]] for i in tri])
                    Z = np.array([sz[i] for i in tri])
                    UV = np.array([uvs[i] for i in tri], dtype=float)
                    x_min = max(int(math.floor(P[:, 0].min())), 0)
                    x_max = min(int(math.ceil(P[:, 0].max())), W - 1)
                    y_min = max(int(math.floor(P[:, 1].min())), 0)
                    y_max = min(int(math.ceil(P[:, 1].max())), H - 1)
                    if x_min > x_max or y_min > y_max:
                        continue
                    xs, ys = np.meshgrid(np.arange(x_min, x_max + 1) + 0.5, np.arange(y_min, y_max + 1) + 0.5)
                    (x0, y0), (x1, y1), (x2, y2) = P
                    den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                    if abs(den) < 1e-9:
                        continue
                    l0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
                    l1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
                    l2 = 1 - l0 - l1
                    inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
                    if not inside.any():
                        continue
                    zz = l0 * Z[0] + l1 * Z[1] + l2 * Z[2]
                    uu = l0 * UV[0, 0] + l1 * UV[1, 0] + l2 * UV[2, 0]
                    vv = l0 * UV[0, 1] + l1 * UV[1, 1] + l2 * UV[2, 1]
                    ui = np.clip(np.floor(uu).astype(int), fx, fx + fw - 1)
                    vi = np.clip(np.floor(vv).astype(int), fy, fy + fh - 1)
                    ui = np.clip(ui, 0, tw - 1)
                    vi = np.clip(vi, 0, th - 1)
                    texel = texa[vi, ui]
                    yy = (ys - 0.5).astype(int)
                    xx = (xs - 0.5).astype(int)
                    mask = inside & (texel[..., 3] > 0) & (zz < zbuf[yy, xx])
                    if not mask.any():
                        continue
                    zbuf[yy[mask], xx[mask]] = zz[mask]
                    col = texel[mask][:, :3].astype(float)
                    glow = texel[mask][:, 3] < 200
                    shaded = np.where(glow[:, None], col, col * light)
                    img[yy[mask], xx[mask], :3] = np.clip(shaded, 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def preview_sheet(name: str, geo_json: dict, textures: dict[str, Image.Image], scale: float | None = None,
                  pose: dict | None = None, loadouts: dict | None = None) -> Path:
    g = geo_json["minecraft:geometry"][0]["description"]
    vb = max(g["visible_bounds_width"], g["visible_bounds_height"] * 0.8)
    sc = scale or max(2.0, min(9.0, 330.0 / (vb * 16)))
    panels = []
    lo_items = list((loadouts or {"default": []}).items())
    for k, (vname, tex) in enumerate(textures.items()):
        lo_name, hide = lo_items[k % len(lo_items)]
        a = render(geo_json, tex, yaw=-32, pitch=16, scale=sc, pose=pose, hidden=set(hide))
        b = render(geo_json, tex, yaw=148, pitch=16, scale=sc, pose=pose, hidden=set(hide))
        panels.append((f"{vname} / {lo_name}", a, b))
    W = 360 * 2
    H = 420 * len(panels)
    sheet = Image.new("RGBA", (W + 160, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(sheet)
    for i, (vname, a, b) in enumerate(panels):
        sheet.paste(a, (0, i * 420))
        sheet.paste(b, (360, i * 420))
        d.text((8, i * 420 + 6), f"{name} [{vname}]", fill=(255, 230, 160, 255))
    # texture atlas thumbnail
    first = next(iter(textures.values()))
    t = first.resize((150, int(150 * first.size[1] / first.size[0])), Image.NEAREST)
    sheet.paste(t, (W + 5, 5), t)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    sheet.save(path)
    return path


SHEET = [
    ("goblin", "Goblins"), ("dark_elf", "Dark Elves"), ("high_elf", "High Elves"), ("wood_elf", "Wood Elves"),
    ("druid", "Druids"), ("vampire", "Vampires"), ("neanae", "Neanae"), ("dartatzal", "Dartatzal"),
    ("centaur", "Centaurs"), ("minotaur", "Minotaurs"), ("gargoyle", "Living Gargoyles"), ("harpy", "Harpies"),
    ("giant_snake", "Giant Serpents"), ("treant", "Treants"),
    ("frost_wyrm", "Frost Wyrm"), ("void_drake", "Void Drake"), ("infernal_wyrm", "Infernal Wyrm"),
]
BACK, INK = (30, 30, 36), (240, 226, 178)


def trimmed(img: Image.Image) -> Image.Image:
    """Cut the renderer's plain backdrop away and leave the model on the sheet's own."""
    a = np.array(img)[..., :3]
    empty = (a == (38, 40, 48)).all(axis=2)
    a[empty] = BACK
    ys, xs = np.nonzero(~empty)
    return Image.fromarray(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1])


def race_sheet(path: Path) -> None:
    """Every race on one page: three looks of each people, one large view of each dragon."""
    import race_models
    from PIL import ImageFont

    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 21)
    cols, cw, ch = 4, 400, 330
    dragons = [r for r in SHEET if r[0] in ("frost_wyrm", "void_drake", "infernal_wyrm")]
    folk = [r for r in SHEET if r not in dragons]
    rows = math.ceil(len(folk) / cols)
    dw, dh = cols * cw // len(dragons), 400
    sheet = Image.new("RGB", (cols * cw, rows * ch + dh), BACK)
    d = ImageDraw.Draw(sheet)

    def shots(race, count, box_w, box_h, stacked=False):
        geo, variants = race_models.build_model(race)
        gj, loadouts = geo.to_json(), list((getattr(geo, "loadouts", None) or {"default": []}).values())
        views = [trimmed(render(gj, geo.paint(pal, seed=k), yaw=-32, pitch=14, scale=9.0, size=(1300, 1100),
                                hidden=set(loadouts[k % len(loadouts)])))
                 for k, pal in enumerate(list(variants.values())[:count])]
        if stacked:
            f = min(box_h / sum(v.height for v in views), box_w / max(v.width for v in views))
        else:
            f = min(box_h / max(v.height for v in views), box_w / sum(v.width for v in views))
        return [v.resize((max(1, int(v.width * f)), max(1, int(v.height * f))), Image.LANCZOS) for v in views]

    def place(race, title, x, y, w, h, count):
        d.text((x + 12, y + 8), title, fill=INK, font=font)
        if race == "giant_snake":  # long and low: one above the other
            cy = y + 46
            for v in shots(race, 4, w - 90, h - 74, stacked=True):
                sheet.paste(v, (x + (w - v.width) // 2, cy))
                cy += v.height + 6
            return
        views = shots(race, count, w - 24, h - 56)
        gap = (w - sum(v.width for v in views)) // (len(views) + 1)
        cx = x + gap
        for v in views:
            sheet.paste(v, (cx, y + h - 12 - v.height))
            cx += v.width + gap

    for i, (race, title) in enumerate(folk):
        # the last row is short: centre it
        left = len(folk) - i // cols * cols
        off = (cols - min(cols, left)) * cw // 2
        place(race, title, off + i % cols * cw, i // cols * ch, cw, ch, 2 if race in ("centaur", "harpy", "treant") else 3)
    for i, (race, title) in enumerate(dragons):
        place(race, title, i * dw, rows * ch, dw, dh, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path, optimize=True)
    print(f"Rendered {path}")


def main(argv: list[str]) -> None:
    import race_models

    if argv and argv[0] == "--sheet":
        race_sheet(Path(argv[1]))
        return
    names = list(race_models.MODELS) if (not argv or argv == ["--all"]) else argv
    for n in names:
        geo, variants = race_models.build_model(n)
        gj = geo.to_json()
        texs = {vn: geo.paint(pal, seed=k) for k, (vn, pal) in enumerate(variants.items())}
        p = preview_sheet(n, gj, texs, loadouts=getattr(geo, "loadouts", None))
        print(f"Rendered {p}")


if __name__ == "__main__":
    main(sys.argv[1:])
