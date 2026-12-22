#!/usr/bin/env python3
"""Isometric + top-down preview renderer for .mcstructure files.

  python3 tools/render_stronghold_preview.py races/goblin_core [more ...]
  python3 tools/render_stronghold_preview.py --all
  python3 tools/render_stronghold_preview.py --sheet docs/race_strongholds_preview.png

Reads packs/BP/structures/larsons_medieval/<path>.mcstructure and writes
tools/previews/strongholds/<name>.png (gitignored) showing the piece from the
south-east, from the north-west and from above. Colours are approximate block
averages; it is a silhouette and layout check, not a game render.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SDIR = ROOT / "packs" / "BP" / "structures" / "larsons_medieval"
OUT = ROOT / "tools" / "previews" / "strongholds"


# -- minimal little-endian NBT reader ------------------------------------------
class _R:
    def __init__(self, b):
        self.b, self.i = b, 0

    def take(self, fmt):
        v = struct.unpack_from("<" + fmt, self.b, self.i)
        self.i += struct.calcsize("<" + fmt)
        return v[0]

    def string(self):
        n = self.take("H")
        s = self.b[self.i:self.i + n].decode("utf-8", "replace")
        self.i += n
        return s

    def payload(self, t):
        if t == 1:
            return self.take("b")
        if t == 2:
            return self.take("h")
        if t == 3:
            return self.take("i")
        if t == 4:
            return self.take("q")
        if t == 5:
            return self.take("f")
        if t == 6:
            return self.take("d")
        if t == 7:
            n = self.take("i")
            v = self.b[self.i:self.i + n]
            self.i += n
            return v
        if t == 8:
            return self.string()
        if t == 9:
            et = self.take("B")
            n = self.take("i")
            if et == 3:
                arr = np.frombuffer(self.b, dtype="<i4", count=n, offset=self.i)
                self.i += 4 * n
                return arr
            return [self.payload(et) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                tt = self.take("B")
                if tt == 0:
                    return d
                k = self.string()
                d[k] = self.payload(tt)
        if t == 11:
            n = self.take("i")
            v = list(struct.unpack_from(f"<{n}i", self.b, self.i))
            self.i += 4 * n
            return v
        raise ValueError(f"bad tag {t}")


def read_mcstructure(path: Path):
    r = _R(path.read_bytes())
    assert r.take("B") == 10
    r.string()
    root = r.payload(10)
    sx, sy, sz = root["size"]
    st = root["structure"]
    idx = np.asarray(st["block_indices"][0], dtype=np.int32).reshape(sx, sy, sz)
    pal = st["palette"]["default"]["block_palette"]
    names = [p["name"] for p in pal]
    return idx, names, root


# -- colours ---------------------------------------------------------------------
DYES = {"light_gray": (157, 157, 151), "light_blue": (58, 179, 218), "white": (234, 236, 236),
        "orange": (240, 118, 19), "magenta": (189, 68, 179), "yellow": (248, 197, 39), "lime": (112, 185, 25),
        "pink": (237, 141, 172), "gray": (62, 68, 71), "cyan": (21, 137, 145), "purple": (121, 42, 172),
        "blue": (53, 57, 157), "brown": (114, 71, 40), "green": (84, 109, 27), "red": (161, 39, 34),
        "black": (20, 21, 25)}
TABLE = [
    ("jigsaw", (255, 0, 255)), ("cherry_leaves", (235, 165, 200)), ("azalea_leaves", (95, 130, 50)),
    ("pale_oak_leaves", (160, 170, 160)), ("leaves", (60, 115, 40)),
    ("glowstone", (255, 220, 120)), ("shroomlight", (255, 165, 80)), ("froglight", (240, 230, 170)),
    ("sea_lantern", (200, 230, 225)), ("lantern", (255, 200, 90)), ("torch", (255, 200, 60)),
    ("campfire", (255, 140, 40)), ("lava", (255, 110, 20)), ("magma", (190, 75, 25)),
    ("water", (50, 90, 200)), ("blue_ice", (110, 160, 240)), ("packed_ice", (150, 180, 230)), ("ice", (170, 200, 240)),
    ("snow", (240, 245, 250)), ("crying_obsidian", (70, 25, 120)), ("obsidian", (28, 18, 42)),
    ("gilded_blackstone", (80, 62, 40)), ("blackstone", (42, 36, 46)), ("polished_basalt", (92, 92, 97)),
    ("smooth_basalt", (65, 65, 70)), ("basalt", (78, 78, 83)), ("deepslate", (72, 72, 78)),
    ("tuff", (110, 112, 102)), ("calcite", (226, 226, 220)), ("quartz", (236, 231, 224)), ("diorite", (198, 198, 198)),
    ("end_stone", (219, 222, 158)), ("end_brick", (219, 222, 158)), ("purpur", (170, 122, 170)),
    ("end_rod", (240, 240, 230)), ("amethyst", (150, 100, 200)), ("dark_prismarine", (50, 90, 78)),
    ("prismarine", (95, 160, 150)), ("red_nether_brick", (72, 12, 14)), ("nether_brick", (46, 23, 28)),
    ("netherrack", (112, 42, 42)), ("nether_wart_block", (125, 18, 18)), ("warped_wart", (20, 120, 118)),
    ("crimson_nylium", (130, 30, 30)), ("warped_nylium", (30, 110, 100)), ("crimson", (122, 52, 72)),
    ("warped", (42, 112, 110)), ("soul_sand", (82, 62, 50)), ("soul_soil", (75, 57, 46)), ("soul", (80, 200, 220)),
    ("bone", (226, 221, 200)), ("skull", (220, 220, 210)), ("gold", (242, 202, 62)), ("iron_bars", (120, 120, 125)),
    ("chain", (55, 58, 68)), ("iron", (212, 212, 212)), ("copper", (192, 110, 80)), ("diamond", (100, 230, 230)),
    ("emerald", (50, 200, 100)), ("lapis", (40, 70, 180)), ("mossy", (98, 120, 88)), ("moss", (90, 130, 50)),
    ("cracked_stone_brick", (110, 110, 110)), ("chiseled_stone", (120, 120, 120)), ("stone_brick", (124, 124, 124)),
    ("cobble", (112, 112, 112)), ("andesite", (134, 134, 134)), ("granite", (150, 105, 90)),
    ("smooth_stone", (160, 160, 160)), ("dripstone", (130, 100, 85)), ("red_sandstone", (185, 100, 40)),
    ("sandstone", (216, 202, 152)), ("red_sand", (190, 100, 40)), ("sand", (220, 210, 160)),
    ("mud_brick", (140, 105, 80)), ("packed_mud", (142, 107, 80)), ("mud", (60, 55, 55)), ("brick", (150, 82, 70)),
    ("resin", (220, 110, 40)), ("hay", (200, 170, 50)), ("target", (225, 200, 190)),
    ("grass_block", (95, 150, 60)), ("grass_path", (150, 128, 78)), ("podzol", (100, 70, 40)),
    ("coarse", (120, 88, 60)), ("rooted", (130, 95, 70)), ("dirt", (120, 85, 60)), ("farmland", (90, 60, 40)),
    ("mushroom_stem", (205, 198, 186)), ("red_mushroom_block", (180, 40, 40)), ("brown_mushroom_block", (150, 112, 82)),
    ("dark_oak", (70, 50, 30)), ("spruce", (102, 76, 50)), ("birch", (200, 190, 140)), ("jungle", (160, 115, 80)),
    ("acacia", (170, 90, 50)), ("mangrove", (118, 50, 45)), ("cherry", (222, 172, 160)), ("pale_oak", (222, 212, 206)),
    ("oak", (160, 130, 80)), ("bamboo", (190, 170, 80)), ("bookshelf", (140, 100, 60)), ("chest", (162, 112, 40)),
    ("barrel", (132, 92, 50)), ("web", (232, 232, 232)), ("glass", (200, 222, 240)), ("vine", (50, 100, 30)),
    ("short_grass", (90, 140, 55)), ("tall_grass", (90, 140, 55)), ("fern", (80, 130, 50)), ("stone", (125, 125, 125)),
]
_cache: dict = {}


def color_of(name: str):
    if name in _cache:
        return _cache[name]
    s = name.split(":", 1)[-1]
    col = None
    for dye in sorted(DYES, key=len, reverse=True):
        if s.startswith(dye + "_") and any(k in s for k in ("wool", "concrete", "terracotta", "glass", "carpet",
                                                              "candle", "banner", "shulker", "bed")):
            c = DYES[dye]
            if "terracotta" in s:
                c = tuple(int(v * 0.75 + 40) for v in c)
            col = c
            break
    if col is None:
        for k, c in TABLE:
            if k in s:
                col = c
                break
    if col is None:
        col = (140, 140, 140)
    _cache[name] = col
    return col


SKIP = ("air", "light_block", "structure_void")


def render(idx, names, scale=3, title=None):
    sx, sy, sz = idx.shape
    keep = np.array([not any(n.split(":", 1)[-1].startswith(k) for k in SKIP) for n in names] + [False])
    pal_rgb = np.array([color_of(n) for n in names] + [(0, 0, 0)], dtype=np.float32)
    ii = np.where(idx < 0, len(names), idx)
    solid = keep[ii]
    views = []
    for flip in (False, True):
        sol = solid[::-1, :, ::-1] if flip else solid
        cid = ii[::-1, :, ::-1] if flip else ii
        views.append(_iso(sol, cid, pal_rgb, scale))
    top = _top(solid, ii, pal_rgb, max(2, scale))
    h = max(v.shape[0] for v in views + [top])
    w = sum(v.shape[1] for v in views) + top.shape[1] + 40
    canvas = np.full((h + 10, w, 3), 245, dtype=np.uint8)
    x = 10
    for v in views + [top]:
        canvas[5:5 + v.shape[0], x:x + v.shape[1]] = v
        x += v.shape[1] + 10
    return Image.fromarray(canvas)


def _iso(solid, cid, pal_rgb, S):
    sx, sy, sz = solid.shape
    # visible faces: top (y+1 empty), south (+z empty), east (+x empty)
    pad = np.zeros((sx + 1, sy + 1, sz + 1), dtype=bool)
    pad[:sx, :sy, :sz] = solid
    top_v = solid & ~pad[:sx, 1:sy + 1, :sz]
    south_v = solid & ~pad[:sx, :sy, 1:sz + 1]
    east_v = solid & ~pad[1:sx + 1, :sy, :sz]
    vis = top_v | south_v | east_v
    xs, ys, zs = np.nonzero(vis)
    W = (sx + sz) * S * 2 + 4 * S
    H = (sx + sz) * S + sy * 2 * S + 4 * S
    u0 = sz * 2 * S + 2 * S
    v0 = sy * 2 * S + 2 * S
    # sprite: 4S wide, 4S tall (top diamond 2S tall, sides 2S)
    sprite_u, sprite_v, sprite_f = [], [], []
    for pv in range(4 * S):
        for pu in range(4 * S):
            cu, cv = pu - 2 * S + 0.5, pv + 0.5
            if abs(cu) / (2 * S) + abs(cv - S) / S <= 1.0:
                f = 0
            else:
                edge = 2 * S - abs(cu) / 2
                if abs(cu) <= 2 * S and edge <= cv <= edge + 2 * S:
                    f = 1 if cu < 0 else 2
                else:
                    continue
            sprite_u.append(pu)
            sprite_v.append(pv)
            sprite_f.append(f)
    su, sv, sf = np.array(sprite_u), np.array(sprite_v), np.array(sprite_f)
    base_u = u0 + (xs - zs) * 2 * S - 2 * S
    base_v = v0 + (xs + zs) * S - ys * 2 * S - S
    depth = xs + ys + zs
    col = pal_rgb[cid[xs, ys, zs]]
    jitter = ((xs * 7 + ys * 13 + zs * 5) % 7 - 3) * 0.018
    shade = np.array([1.0, 0.78, 0.62], dtype=np.float32)
    U = (base_u[:, None] + su[None, :]).ravel()
    V = (base_v[:, None] + sv[None, :]).ravel()
    F = np.broadcast_to(sf[None, :], (len(xs), len(sf))).ravel()
    D = np.broadcast_to(depth[:, None], (len(xs), len(sf))).ravel()
    C = (col[:, None, :] * (shade[sf][None, :, None] + jitter[:, None, None])).reshape(-1, 3)
    ok = (U >= 0) & (U < W) & (V >= 0) & (V < H)
    U, V, D, C = U[ok], V[ok], D[ok], C[ok]
    pix = V * W + U
    order = np.lexsort((D, pix))
    pix_s = pix[order]
    last = np.ones(len(pix_s), dtype=bool)
    last[:-1] = pix_s[1:] != pix_s[:-1]
    sel = order[last]
    img = np.full((H, W, 3), 245, dtype=np.float32)
    img.reshape(-1, 3)[pix[sel]] = C[sel]
    # trim
    nz = np.argwhere(img.sum(axis=2) != 245 * 3)
    if len(nz):
        (v_a, u_a), (v_b, u_b) = nz.min(0), nz.max(0)
        img = img[max(0, v_a - 4):v_b + 5, max(0, u_a - 4):u_b + 5]
    return np.clip(img, 0, 255).astype(np.uint8)


def _top(solid, cid, pal_rgb, S):
    sx, sy, sz = solid.shape
    any_col = solid.any(axis=1)
    ytop = np.where(any_col, sy - 1 - np.argmax(solid[:, ::-1, :], axis=1), 0)
    xs, zs = np.nonzero(any_col)
    col = pal_rgb[cid[xs, ytop[xs, zs], zs]]
    shade = 0.55 + 0.45 * (ytop[xs, zs] / max(1, sy - 1))
    img = np.full((sz, sx, 3), 245, dtype=np.float32)
    img[zs, xs] = col * shade[:, None]
    img = np.repeat(np.repeat(img, S, axis=0), S, axis=1)
    return np.clip(img, 0, 255).astype(np.uint8)


# race -> 1 to look at it from the north-west corner instead of the south-east
SHEET = {
    "goblin": 0, "dark_elf": 0, "high_elf": 0, "wood_elf": 0, "druid": 0, "vampire": 1, "centaur": 0, "minotaur": 0,
    "gargoyle": 0, "giant_snake": 0, "harpy": 1, "treant": 0, "dartatzal": 0, "neanae": 0, "frost_wyrm": 1,
    "void_drake": 1, "infernal_wyrm": 1,
}
BACK, INK = (30, 30, 36), (240, 226, 178)


def stronghold_sheet(path: Path, sites=None):
    """All race strongholds on one page, each on the top of its own hillside."""
    from PIL import ImageDraw, ImageFont

    sites = sites or SHEET
    titles = dict(re.findall(r'(\w+): \{ title: "([^"]+)"', (ROOT / "packs/BP/scripts/race_sites.js").read_text()))
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    cols, cw = 3, 620
    shots = []
    for race, flip in sites.items():
        idx, names, root = read_mcstructure(SDIR / "races" / f"{race}_core.mcstructure")
        start = json.loads((ROOT / f"packs/BP/worldgen/structures/race_{race}.json").read_text())
        start = start["minecraft:jigsaw"]["start_height"]["value"]["absolute"]
        if start <= 0:  # overworld pieces start this far below the surface
            ground = -start
        else:
            ground = int(next(e for e in root["structure"]["entities"] if e["CustomName"].startswith("lmsite"))["Pos"][1]) - 1
        idx = idx[:, max(0, ground - 6):, :].copy()
        for k, n in enumerate(names):
            if n == "minecraft:lime_stained_glass":  # stands in for the terrain's own surface
                idx[idx == k] = -1
        cid = np.where(idx < 0, len(names), idx)
        solid = np.array([not n.split(":", 1)[-1].startswith(SKIP) for n in names] + [False])[cid]
        if flip:
            solid, cid = solid[::-1, :, ::-1], cid[::-1, :, ::-1]
        view = _iso(solid, cid, np.array([color_of(n) for n in names] + [(0, 0, 0)], dtype=np.float32), 2)
        view[(view == 245).all(axis=2)] = BACK
        img = Image.fromarray(view)
        f = min((cw - 24) / img.width, 1.0)
        shots.append((titles[race], img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)))
    lines = [shots[i:i + cols] for i in range(0, len(shots), cols)]
    heights = [max(img.height for _, img in line) + 64 for line in lines]
    sheet = Image.new("RGB", (cols * cw, sum(heights) + 12), BACK)
    d = ImageDraw.Draw(sheet)
    y = 0
    for line, h in zip(lines, heights):
        x = (cols - len(line)) * cw // 2
        for title, img in line:
            sheet.paste(img, (x + (cw - img.width) // 2, y + h - img.height))
            d.text((x + 14, y + 12), title, fill=INK, font=font)
            x += cw
        y += h
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path)
    print(f"Rendered {path}")


def main(argv):
    if argv and argv[0] == "--sheet":
        stronghold_sheet(Path(argv[1]))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    if argv and argv[0] == "--all":
        paths = sorted((SDIR / "races").glob("*.mcstructure"))
    else:
        paths = [SDIR / f"{a}.mcstructure" for a in argv]
    for p in paths:
        idx, names, _ = read_mcstructure(p)
        scale = 3 if max(idx.shape) <= 48 else 2
        img = render(idx, names, scale=scale)
        out = OUT / f"{p.stem}.png"
        img.save(out)
        print(f"{p.relative_to(SDIR)} {idx.shape} -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
