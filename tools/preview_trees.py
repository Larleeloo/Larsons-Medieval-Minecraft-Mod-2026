#!/usr/bin/env python3
"""Isometric previews of the custom biome trees (PIL only).

Renders the voxel trees that ``gen_trees.py`` grows, without touching the add-on:

    python3 tools/preview_trees.py                      # docs/forest_preview.png (forest scenes)
    python3 tools/preview_trees.py --sheets /tmp/sheets # one species sheet per forest group
    python3 tools/preview_trees.py --species kapok banyan --out /tmp/rainforest.png

Blocks are drawn as shaded cubes seen from the south-east, back to front. Hidden faces are
culled, logs show end grain on the face their pillar axis points at, and leaves get a little
per-block noise so canopies read as foliage rather than flat colour.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_trees as G  # noqa: E402
from tree_kit import DECOR  # noqa: E402
from tree_species import FORESTS, SPECIES  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOREST = {f["key"]: f for f in FORESTS}
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
COS30 = math.cos(math.pi / 6)

# ------------------------------------------------------------------------------ palette
# wood -> (bark, end grain)
WOOD_COLORS = {
    "oak": ((104, 82, 50), (176, 143, 88)),
    "spruce": ((62, 42, 22), (120, 88, 52)),
    "birch": ((222, 220, 212), (200, 180, 122)),
    "jungle": ((88, 70, 28), (170, 120, 80)),
    "acacia": ((106, 98, 88), (172, 92, 50)),
    "dark_oak": ((62, 46, 26), (92, 66, 36)),
    "mangrove": ((86, 66, 44), (118, 52, 46)),
    "cherry": ((56, 34, 46), (222, 172, 162)),
    "pale_oak": ((92, 82, 78), (226, 214, 206)),
    "poplar": ((158, 150, 128), (204, 186, 140)),
}
LEAF_COLORS = {
    "oak_leaves": (78, 128, 42),
    "spruce_leaves": (52, 88, 58),
    "birch_leaves": (118, 156, 66),
    "jungle_leaves": (52, 142, 30),
    "acacia_leaves": (98, 132, 34),
    "dark_oak_leaves": (44, 98, 24),
    "cherry_leaves": (238, 168, 206),
    "mangrove_leaves": (82, 132, 38),
    "pale_oak_leaves": (168, 172, 162),
    "azalea_leaves": (98, 128, 46),
    "azalea_leaves_flowered": (176, 112, 170),
    "orange_poplar_leaves": (224, 124, 36),
    "red_poplar_leaves": (176, 42, 32),
    "yellow_poplar_leaves": (226, 196, 52),
    "golden_autumn_leaves": (232, 168, 40),
    "frost_pine_leaves": (150, 190, 204),
    "shadowwood_leaves": (38, 72, 92),
    "elder_willow_leaves": (104, 142, 62),
    "palm_frond_leaves": (92, 162, 48),
    "wisteria_blossom_leaves": (172, 128, 222),
    "moonpetal_blossom_leaves": (236, 234, 246),
}
OTHER_COLORS = {
    "red_mushroom_block": (196, 40, 38),
    "brown_mushroom_block": (150, 110, 78),
    "mushroom_stem": (208, 202, 186),
    "shroomlight": (244, 156, 72),
    "vine": (62, 112, 30),
    "moss_carpet": (92, 124, 42),
    "moss_block": (92, 124, 42),
    "snow_layer": (244, 248, 252),
    "snow": (244, 248, 252),
    "cocoa": (156, 92, 40),
    "glow_lichen": (112, 146, 124),
    "lantern": (232, 180, 82),
    "iron_chain": (64, 66, 76),
    "chain": (64, 66, 76),
    "pale_hanging_moss": (186, 186, 176),
    "pale_moss_carpet": (186, 186, 176),
    "cave_vines": (70, 112, 40),
    "cave_vines_body_with_berries": (214, 140, 44),
    "cave_vines_head_with_berries": (214, 140, 44),
    "weeping_vines": (134, 22, 22),
    "hanging_roots": (162, 112, 92),
    "mangrove_roots": (78, 62, 42),
    "muddy_mangrove_roots": (72, 62, 52),
    "mangrove_propagule": (102, 152, 62),
    "brown_mushroom": (150, 110, 78),
    "red_mushroom": (200, 42, 40),
    "shelf_mushroom": (184, 134, 82),
    "bee_nest": (204, 162, 62),
    "creaking_heart": (140, 92, 62),
    "spore_blossom": (222, 112, 172),
    "sea_pickle": (110, 130, 50),
    "pink_petals": (238, 150, 196),
    "leaf_litter": (172, 116, 58),
    "closed_eyeblossom": (112, 104, 96),
    "open_eyeblossom": (238, 140, 60),
    "waterlily": (44, 112, 40),
    "bamboo": (110, 160, 50),
    "cactus": (80, 130, 50),
}
GROUND_COLORS = {
    "grass": (96, 148, 58),
    "snow": (236, 242, 248),
    "sand": (218, 204, 152),
    "red_sand": (184, 98, 44),
    "podzol": (108, 78, 42),
    "mycelium": (124, 104, 116),
    "mud": (66, 60, 56),
    "pale": (150, 152, 140),
    "moss": (88, 118, 44),
    "stone": (128, 128, 128),
}
THIN = {"moss_carpet", "snow_layer", "pale_moss_carpet", "pink_petals", "leaf_litter", "waterlily"}
SMALL = {"cocoa", "lantern", "iron_chain", "chain", "brown_mushroom", "red_mushroom", "mangrove_propagule",
         "shelf_mushroom", "glow_lichen", "spore_blossom", "sea_pickle"}
SHADE = {"top": 1.0, "x": 0.8, "z": 0.64}


def _short(block: str) -> str:
    return block.split(":", 1)[1] if ":" in block else block


def _noise(x: int, y: int, z: int, salt: int = 0) -> float:
    h = zlib.crc32(f"{x},{y},{z},{salt}".encode()) & 0xFFFF
    return h / 65535.0


def _wood_key(name: str) -> str | None:
    n = name.replace("stripped_", "")
    for suffix in ("_log", "_wood"):
        if n.endswith(suffix):
            return n[: -len(suffix)]
    return None


def block_faces(block: str, states: dict) -> dict:
    """Base colour of each visible face of a block, before shading and noise."""
    name = _short(block)
    wk = _wood_key(name)
    if wk in WOOD_COLORS:
        bark, grain = WOOD_COLORS[wk]
        if name.startswith("stripped_"):
            bark = tuple(min(255, int(c * 0.55 + g * 0.6)) for c, g in zip(bark, grain))
        if name.endswith("_wood"):
            return {"top": bark, "x": bark, "z": bark}
        axis = str(states.get("pillar_axis", "y"))
        return {f: (grain if f == {"y": "top", "x": "x", "z": "z"}.get(axis, "top") else bark)
                for f in ("top", "x", "z")}
    if name in LEAF_COLORS:
        c = LEAF_COLORS[name]
        return {"top": c, "x": c, "z": c}
    c = OTHER_COLORS.get(name)
    if c is None:
        c = (160, 60, 200)  # unknown blocks stand out on purpose
    return {"top": c, "x": c, "z": c}


# ------------------------------------------------------------------------------ renderer
class Scene:
    """A set of voxels plus an optional ground slab, rendered isometrically."""

    def __init__(self):
        self.cells: dict[tuple[int, int, int], tuple[str, dict, int]] = {}
        self.ground: dict[tuple[int, int], tuple[int, int, int]] = {}

    def add_tree(self, t, ox: int = 0, oz: int = 0) -> None:
        for (x, y, z), cell in t.cells.items():
            if y < 0:
                continue
            self.cells[(x + ox, y, z + oz)] = cell

    def add_ground(self, x0: int, x1: int, z0: int, z1: int, kind: str = "grass", seed: int = 1) -> None:
        base = GROUND_COLORS[kind]
        rng = random.Random(seed)
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                k = 0.9 + 0.14 * rng.random()
                self.ground[(x, z)] = tuple(min(255, int(c * k)) for c in base)

    def render(self, s: float = 6.0, pad: int = 12, bg=(0, 0, 0, 0)) -> Image.Image:
        pts = list(self.cells) + [(x, -1, z) for (x, z) in self.ground]
        if not pts:
            return Image.new("RGBA", (8, 8), bg)
        xs = [(p[0] - p[2]) * COS30 * s for p in pts]
        ys = [(p[0] + p[2]) * 0.5 * s - p[1] * s for p in pts]
        min_x, max_x = min(xs) - 2 * s, max(xs) + 2 * s
        min_y, max_y = min(ys) - 2 * s, max(ys) + 2 * s
        w = int(max_x - min_x) + 2 * pad
        h = int(max_y - min_y) + 2 * pad
        ox, oy = pad - min_x, pad - min_y
        img = Image.new("RGBA", (w, h), bg)
        dr = ImageDraw.Draw(img)

        def P(x, y, z):
            return (ox + (x - z) * COS30 * s, oy + (x + z) * 0.5 * s - y * s)

        def occludes(key) -> bool:
            c = self.cells.get(key)
            return c is not None and c[2] > DECOR and _short(c[0]) not in THIN

        items = []
        for (x, z), col in self.ground.items():
            items.append((x - 1 + z, 0, (x, -1, z), None, col))
        for key, (b, st, prio) in self.cells.items():
            items.append((key[0] + key[1] + key[2], 1, key, (b, st, prio), None))
        items.sort(key=lambda it: (it[0], it[1]))

        for _, kind, (x, y, z), cell, gcol in items:
            if cell is None:
                if (x, 0, z) in self.cells and occludes((x, 0, z)):
                    continue
                quad = [P(x, 0, z), P(x + 1, 0, z), P(x + 1, 0, z + 1), P(x, 0, z + 1)]
                dr.polygon(quad, fill=gcol)
                if (x + 1, z) not in self.ground:
                    dr.polygon([P(x + 1, -1, z), P(x + 1, 0, z), P(x + 1, 0, z + 1), P(x + 1, -1, z + 1)],
                               fill=tuple(int(c * 0.62) for c in gcol))
                if (x, z + 1) not in self.ground:
                    dr.polygon([P(x, -1, z + 1), P(x + 1, -1, z + 1), P(x + 1, 0, z + 1), P(x, 0, z + 1)],
                               fill=tuple(int(c * 0.5) for c in gcol))
                continue
            b, st, prio = cell
            name = _short(b)
            faces = block_faces(b, st)
            leafy = name in LEAF_COLORS or "mushroom_block" in name
            n = _noise(x, y, z)
            k = 0.88 + 0.2 * n if leafy else 0.95 + 0.08 * n
            if leafy and _noise(x, y, z, 7) < 0.16:
                k *= 0.82
            # thin and small blocks get a reduced box
            x0, x1, y0, y1, z0, z1 = x, x + 1, y, y + 1, z, z + 1
            if name in THIN:
                y1 = y + 0.14
            elif name in SMALL:
                x0, x1, z0, z1 = x + 0.28, x + 0.72, z + 0.28, z + 0.72
                y0, y1 = (y + 0.25, y + 0.75) if name in ("lantern", "cocoa", "glow_lichen") else (y, y + 0.5)
            elif name == "vine" or name.startswith("cave_vines") or name in ("weeping_vines", "hanging_roots",
                                                                         "pale_hanging_moss"):
                x0, x1, z0, z1 = x + 0.18, x + 0.82, z + 0.18, z + 0.82
            full = (x0, x1, y0, y1, z0, z1) == (x, x + 1, y, y + 1, z, z + 1)
            for face in ("top", "x", "z"):
                if full:
                    nb = {"top": (x, y + 1, z), "x": (x + 1, y, z), "z": (x, y, z + 1)}[face]
                    if occludes(nb):
                        continue
                col = tuple(max(0, min(255, int(c * k * SHADE[face]))) for c in faces[face])
                if face == "top":
                    quad = [P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)]
                elif face == "x":
                    quad = [P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)]
                else:
                    quad = [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]
                dr.polygon(quad, fill=col)
        bbox = img.getbbox()
        if bbox:
            img = img.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(w, bbox[2] + pad),
                            min(h, bbox[3] + pad)))
        return img


def finished(key: str, snowy: bool = False):
    t = G.grow(key, snowy)
    t.anchor()
    t.tidy()
    return t


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    except OSError:
        return ImageFont.load_default()


# ------------------------------------------------------------------------------ layouts
GROUND_FOR = {
    "snowy_taiga": "snow", "snowy_plains": "snow", "snowy_peaks": "snow", "desert": "sand", "beach": "sand",
    "badlands": "red_sand", "wooded_badlands": "red_sand", "old_growth_taiga": "podzol",
    "mushroom_fields": "mycelium", "mangrove_swamp": "mud", "swamp": "mud", "pale_garden": "pale",
    "windswept": "stone", "dark_forest": "moss",
}


def species_sheet(group: str, s: float = 4.0) -> Image.Image:
    """One row per forest group: every species it grows, with names and sizes."""
    fg = FOREST[group]
    snowy = fg.get("snowy", False)
    tiles = []
    for key, _w in fg["species"]:
        t = finished(key, snowy)
        sc = Scene()
        sc.add_tree(t)
        sc.add_ground(-6, 6, -6, 6, GROUND_FOR.get(group, "grass"))
        img = sc.render(s)
        x0, x1, y0, y1, z0, z1 = t.bounds()
        tiles.append((img, SPECIES[key]["title"], f"{x1 - x0 + 1}x{z1 - z0 + 1} wide, {y1 + 1} tall"))
    title_f, label_f, small_f = font(26, True), font(16, True), font(13)
    h = max(im.height for im, *_ in tiles) + 70
    w = sum(im.width for im, *_ in tiles) + 20 * (len(tiles) + 1)
    sheet = Image.new("RGB", (max(w, 600), h + 50), (236, 232, 220))
    d = ImageDraw.Draw(sheet)
    d.text((20, 12), fg["title"], font=title_f, fill=(40, 36, 30))
    x = 20
    for im, name, size in tiles:
        sheet.paste(im, (x, 50 + h - 70 - im.height), im)
        d.text((x, h - 10), name, font=label_f, fill=(40, 36, 30))
        d.text((x, h + 10), size, font=small_f, fill=(90, 84, 74))
        x += im.width + 20
    return sheet


def forest_scene(group: str, n: int = 9, size: int = 64, s: float = 3.0, seed: int = 3) -> Image.Image:
    """A patch of one forest: weighted species picks scattered with a minimum trunk spacing."""
    fg = FOREST[group]
    snowy = fg.get("snowy", False)
    rng = random.Random(seed + zlib.crc32(group.encode()))
    keys = [k for k, _ in fg["species"]]
    weights = [w for _, w in fg["species"]]
    cache = {}
    sc = Scene()
    half = size // 2
    sc.add_ground(-half, half, -half, half, GROUND_FOR.get(group, "grass"), seed)
    placed = []
    tries = 0
    chosen = list(keys)
    rng.shuffle(chosen)
    while len(placed) < n and tries < 400:
        tries += 1
        key = chosen[len(placed)] if len(placed) < len(chosen) else rng.choices(keys, weights)[0]
        x, z = rng.randint(-half + 6, half - 6), rng.randint(-half + 6, half - 6)
        if any(math.hypot(x - px, z - pz) < 12 for px, pz in placed):
            continue
        if key not in cache:
            cache[key] = finished(key, snowy)
        sc.add_tree(cache[key], x, z)
        placed.append((x, z))
    return sc.render(s)


def preview(out: str, groups: list[str], s: float = 2.6) -> None:
    title_f, label_f = font(34, True), font(20, True)
    tiles = []
    for g in groups:
        img = forest_scene(g, s=s)
        tiles.append((img, FOREST[g]["title"]))
    cols = 3
    rows = math.ceil(len(tiles) / cols)
    cw = max(im.width for im, _ in tiles)
    ch = max(im.height for im, _ in tiles) + 40
    W, H = cols * cw + 40, rows * ch + 90
    sheet = Image.new("RGB", (W, H), (236, 232, 220))
    d = ImageDraw.Draw(sheet)
    d.text((24, 22), "Larson's Medieval Mod: grand open forests", font=title_f, fill=(40, 36, 30))
    for i, (im, name) in enumerate(tiles):
        cx, cy = 20 + (i % cols) * cw, 80 + (i // cols) * ch
        sheet.paste(im, (cx + (cw - im.width) // 2, cy + ch - 40 - im.height), im)
        d.text((cx + 12, cy + ch - 34), name, font=label_f, fill=(40, 36, 30))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print(f"wrote {out} ({W}x{H})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "forest_preview.png"))
    ap.add_argument("--sheets", help="write one species sheet per forest group into this folder")
    ap.add_argument("--groups", nargs="*", help="forest groups to include (default: a showcase set)")
    ap.add_argument("--species", nargs="*", help="render just these species side by side")
    ap.add_argument("--scale", type=float, default=None)
    args = ap.parse_args()
    if args.species:
        sc_imgs = []
        for k in args.species:
            sc = Scene()
            sc.add_tree(finished(k))
            sc.add_ground(-6, 6, -6, 6)
            sc_imgs.append(sc.render(args.scale or 5.0))
        w = sum(i.width for i in sc_imgs) + 10 * len(sc_imgs)
        h = max(i.height for i in sc_imgs)
        out = Image.new("RGB", (w, h), (236, 232, 220))
        x = 0
        for i in sc_imgs:
            out.paste(i, (x, h - i.height), i)
            x += i.width + 10
        out.save(args.out)
        print(f"wrote {args.out}")
        return
    if args.sheets:
        os.makedirs(args.sheets, exist_ok=True)
        for g in args.groups or list(FOREST):
            path = os.path.join(args.sheets, f"{g}.png")
            species_sheet(g, args.scale or 4.0).save(path)
            print(f"wrote {path}")
        return
    groups = args.groups or ["forest", "birch", "dark_forest", "old_growth_taiga", "snowy_taiga", "jungle",
                             "swamp", "savanna", "cherry_grove"]
    preview(args.out, groups, args.scale or 2.6)


if __name__ == "__main__":
    main()
