#!/usr/bin/env python3
"""Generate crisp medieval pixel-art PNG textures for all blocks, items, armor layers,
custom entities, and pack icons, plus assemble RP/texts/en_US.lang."""

import json
import random
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"

BLK_TEX = RP / "textures" / NS / "blocks"
ITM_TEX = RP / "textures" / NS / "items"
ARM_TEX = RP / "textures" / NS / "models" / "armor"
ENT_TEX = RP / "textures" / NS / "entity"

for d in (BLK_TEX, ITM_TEX, ARM_TEX, ENT_TEX):
    d.mkdir(parents=True, exist_ok=True)


def clamp(v: int) -> int:
    return max(0, min(255, int(v)))


def shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int, int]:
    return (clamp(rgb[0] * factor), clamp(rgb[1] * factor), clamp(rgb[2] * factor), 255)


def mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int, int]:
    return (
        clamp(c1[0] * (1 - t) + c2[0] * t),
        clamp(c1[1] * (1 - t) + c2[1] * t),
        clamp(c1[2] * (1 - t) + c2[2] * t),
        255,
    )


PALETTES = {
    "iron": {"dark": (105, 110, 118), "mid": (184, 190, 198), "hi": (236, 240, 246)},
    "bronze": {"dark": (118, 66, 24), "mid": (196, 126, 56), "hi": (240, 188, 108)},
    "emerald": {"dark": (12, 115, 52), "mid": (38, 206, 98), "hi": (148, 250, 178)},
    "diamond": {"dark": (24, 134, 146), "mid": (74, 224, 226), "hi": (188, 252, 252)},
    "ruby": {"dark": (118, 14, 34), "mid": (214, 34, 66), "hi": (255, 134, 152)},
    "sapphire": {"dark": (16, 46, 128), "mid": (46, 114, 232), "hi": (146, 198, 255)},
    "citrine": {"dark": (152, 92, 14), "mid": (238, 172, 38), "hi": (255, 236, 138)},
    "quartz": {"dark": (175, 168, 160), "mid": (234, 229, 222), "hi": (255, 253, 249)},
    "dragon": {"dark": (48, 14, 34), "mid": (154, 26, 58), "hi": (246, 186, 58)},
    "wood": {"dark": (78, 52, 28), "mid": (126, 88, 48), "hi": (162, 118, 68)},
}


def draw_sprite(pattern: list[str], color_map: dict[str, tuple[int, int, int, int]]) -> Image.Image:
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(pattern):
        for x, ch in enumerate(row):
            if ch in color_map:
                px[x, y] = color_map[ch]
    return img


# --- 1. PACK ICON (128x128 Medieval Heraldic Crest) ---
def gen_pack_icons() -> None:
    img = Image.new("RGBA", (128, 128), (28, 22, 34, 255))
    draw = ImageDraw.Draw(img)
    # Stone castle background gradient
    for y in range(128):
        c = mix((34, 26, 48), (18, 14, 24), y / 128)
        draw.line([(0, y), (127, y)], fill=c)
    # Outer ornate gold frame
    draw.rectangle([4, 4, 123, 123], outline=(218, 165, 58, 255), width=4)
    draw.rectangle([10, 10, 117, 117], outline=(136, 92, 28, 255), width=2)
    # Heraldic shield polygon
    shield = [(24, 20), (104, 20), (104, 70), (64, 112), (24, 70)]
    draw.polygon(shield, fill=(134, 22, 40, 255), outline=(235, 185, 68, 255))
    # Inner shield quartering (crimson & sapphire)
    draw.polygon([(64, 24), (100, 24), (100, 68), (64, 106)], fill=(30, 74, 168, 255))
    # Crossed golden sword & battleaxe silhouette in center
    draw.line([(36, 86), (92, 30)], fill=(238, 238, 246, 255), width=6)
    draw.line([(92, 86), (36, 30)], fill=(238, 238, 246, 255), width=6)
    # Central glowing ruby/citrine jewel
    draw.polygon([(64, 42), (78, 58), (64, 74), (50, 58)], fill=(250, 196, 54, 255), outline=(255, 248, 200, 255))
    draw.polygon([(64, 48), (72, 58), (64, 68), (56, 58)], fill=(224, 34, 68, 255))
    # Castle merlons at top of shield
    for mx in range(28, 96, 16):
        draw.rectangle([mx, 14, mx + 9, 22], fill=(228, 182, 72, 255))
    img.save(BP / "pack_icon.png")
    img.save(RP / "pack_icon.png")


# --- 2. BLOCK TEXTURES ---
def make_stone_base(deepslate: bool, seed: int) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGBA", (16, 16))
    px = img.load()
    base = (72, 74, 82) if deepslate else (126, 126, 128)
    for y in range(16):
        for x in range(16):
            delta = rng.randint(-14, 14)
            if deepslate and y % 4 == 0:
                delta -= 8
            px[x, y] = (clamp(base[0] + delta), clamp(base[1] + delta), clamp(base[2] + delta), 255)
    return img


def make_ore_texture(gem_pal: dict, deepslate: bool, seed: int) -> Image.Image:
    img = make_stone_base(deepslate, seed)
    px = img.load()
    # Crystalline ore pockets
    pockets = [
        (3, 3), (4, 3), (3, 4), (4, 4),
        (10, 4), (11, 4), (11, 5), (12, 5),
        (6, 9), (7, 9), (7, 10), (8, 10), (6, 10),
        (12, 11), (13, 11), (12, 12),
        (2, 12), (3, 12), (3, 13),
    ]
    for i, (x, y) in enumerate(pockets):
        if i % 4 == 0:
            px[x, y] = (*gem_pal["hi"], 255)
        elif i % 3 == 0:
            px[x, y] = (*gem_pal["dark"], 255)
        else:
            px[x, y] = (*gem_pal["mid"], 255)
    return img


def make_storage_block(pal: dict, style: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGBA", (16, 16))
    px = img.load()
    for y in range(16):
        for x in range(16):
            edge = min(x, y, 15 - x, 15 - y)
            n = rng.uniform(-0.07, 0.07)
            if edge == 0:
                c = shade(pal["dark"], 0.9 + n)
            elif edge == 1:
                c = shade(pal["hi"] if (x < 14 and y < 14) else pal["dark"], 0.95 + n)
            else:
                if style == "crystal":
                    # Faceted crystal diagonals
                    diag = ((x + y) % 5 == 0) or ((x - y) % 6 == 0)
                    c = shade(pal["hi"] if diag else pal["mid"], 0.96 + n)
                elif style == "budding":
                    # Budding block with crisp cross fracture in center
                    is_cross = (abs(x - y) <= 1 or abs((15 - x) - y) <= 1) and 3 <= x <= 12 and 3 <= y <= 12
                    c = shade(pal["dark"], 0.65) if is_cross else shade(pal["mid"], 0.95 + n)
                    if (x == y or x + y == 15) and 4 <= x <= 11:
                        c = (*pal["hi"], 255)
                else:
                    # Beveled medieval metal/gem block
                    center_shine = (abs(x - 7.5) + abs(y - 7.5)) < 4.5
                    c = shade(pal["hi"] if center_shine else pal["mid"], 0.95 + n)
            px[x, y] = c
    return img


def make_citrine_lantern() -> Image.Image:
    pal_b = PALETTES["bronze"]
    pal_c = PALETTES["citrine"]
    img = Image.new("RGBA", (16, 16))
    px = img.load()
    for y in range(16):
        for x in range(16):
            if x in (0, 1, 14, 15) or y in (0, 1, 14, 15) or (x in (7, 8) and (y < 3 or y > 12)):
                px[x, y] = (*pal_b["dark" if (x + y) % 2 == 0 else "mid"], 255)
            elif x in (2, 13) or y in (2, 13):
                px[x, y] = (*pal_b["hi"], 255)
            else:
                dist = abs(x - 7.5) + abs(y - 7.5)
                if dist < 3.5:
                    px[x, y] = (255, 252, 200, 255)
                elif dist < 6.0:
                    px[x, y] = (*pal_c["hi"], 255)
                else:
                    px[x, y] = (*pal_c["mid"], 255)
    return img


def make_crystal_bud_texture(pal: dict, stage: int) -> Image.Image:
    # stage: 0=small, 1=medium, 2=large, 3=cluster
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    d, m, h = (*pal["dark"], 255), (*pal["mid"], 255), (*pal["hi"], 255)
    if stage == 0:
        draw.polygon([(6, 15), (7, 10), (9, 10), (10, 15)], fill=m, outline=d)
        draw.line([(8, 11), (8, 14)], fill=h)
    elif stage == 1:
        draw.polygon([(4, 15), (6, 8), (8, 6), (10, 8), (12, 15)], fill=m, outline=d)
        draw.line([(7, 8), (7, 14)], fill=h)
        draw.line([(8, 7), (8, 13)], fill=h)
    elif stage == 2:
        draw.polygon([(3, 15), (4, 8), (6, 9), (6, 15)], fill=d)
        draw.polygon([(10, 15), (11, 7), (13, 9), (13, 15)], fill=m, outline=d)
        draw.polygon([(5, 15), (6, 4), (8, 2), (10, 4), (11, 15)], fill=m, outline=d)
        draw.line([(7, 4), (7, 14)], fill=h)
        draw.point((8, 3), fill=(255, 255, 255, 255))
    else:
        # Full radiant crystal cluster
        draw.polygon([(1, 15), (2, 7), (4, 5), (6, 9), (6, 15)], fill=m, outline=d)
        draw.polygon([(10, 15), (11, 6), (13, 4), (15, 8), (14, 15)], fill=m, outline=d)
        draw.polygon([(5, 15), (6, 3), (8, 0), (10, 3), (11, 15)], fill=m, outline=d)
        draw.line([(8, 1), (8, 14)], fill=h)
        draw.line([(7, 4), (7, 13)], fill=h)
        draw.line([(3, 7), (4, 13)], fill=h)
        draw.line([(12, 6), (12, 13)], fill=h)
        draw.point((8, 1), fill=(255, 255, 255, 255))
    return img


def make_crop_stage(crop_type: str, stage: int) -> Image.Image:
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = img.load()
    rng = random.Random(hash((crop_type, stage)) & 0xFFFF)

    leaf_colors = {
        "strawberry": ((36, 112, 40), (62, 156, 56)),
        "corn": ((58, 128, 38), (94, 168, 52)),
        "turnip": ((42, 116, 48), (74, 154, 68)),
        "frostberry": ((32, 92, 108), (76, 156, 178)),
    }
    ld, lh = leaf_colors[crop_type]
    height = 3 + stage * 2  # 3px up to 13px tall
    if crop_type == "corn":
        height = min(15, 3 + stage * 3)

    # Draw stalks/foliage from bottom y=15 upward
    for col in (3, 7, 11):
        col_h = min(15, height + rng.randint(-1, 1))
        for dy in range(col_h):
            y = 15 - dy
            w = 1 if dy > col_h - 3 else 2
            for dx in range(-w, w + 1):
                x = col + dx
                if 0 <= x < 16 and 0 <= y < 16:
                    if rng.random() < 0.78:
                        c = lh if (dy + x) % 2 == 0 else ld
                        px[x, y] = (*c, 255)

    # Fruit / crop buds at higher stages
    if stage >= 3:
        spots = [(4, 12), (8, 10), (12, 12), (6, 8), (10, 9)] if stage == 5 else [(4, 13), (10, 12)]
        for sx, sy in spots:
            if crop_type == "strawberry":
                col = (255, 250, 240, 255) if stage == 3 else (228, 34, 54, 255)
                px[sx, sy] = col
                if stage >= 4 and sy + 1 < 16:
                    px[sx, sy + 1] = (182, 20, 38, 255)
            elif crop_type == "corn":
                col = (242, 206, 58, 255) if stage >= 4 else (196, 186, 88, 255)
                for dy in range(3):
                    if 0 <= sy - dy < 16:
                        px[sx, sy - dy] = col
            elif crop_type == "turnip":
                # Plump purple-white turnip bulb near soil
                for dx in (-1, 0, 1):
                    if 0 <= sx + dx < 16:
                        px[sx + dx, 14] = (158, 72, 174, 255)
                        px[sx + dx, 15] = (238, 224, 202, 255)
            elif crop_type == "frostberry":
                col = (146, 232, 255, 255) if stage == 5 else (96, 186, 224, 255)
                px[sx, sy] = col
                if sx + 1 < 16:
                    px[sx + 1, sy] = (220, 248, 255, 255)
    return img


def gen_all_block_textures() -> None:
    make_ore_texture(PALETTES["ruby"], False, 101).save(BLK_TEX / "ruby_ore.png")
    make_ore_texture(PALETTES["ruby"], True, 102).save(BLK_TEX / "deepslate_ruby_ore.png")
    make_ore_texture(PALETTES["sapphire"], False, 103).save(BLK_TEX / "sapphire_ore.png")
    make_ore_texture(PALETTES["sapphire"], True, 104).save(BLK_TEX / "deepslate_sapphire_ore.png")

    make_storage_block(PALETTES["ruby"], "metal", 201).save(BLK_TEX / "ruby_block.png")
    make_storage_block(PALETTES["sapphire"], "metal", 202).save(BLK_TEX / "sapphire_block.png")
    make_storage_block(PALETTES["bronze"], "metal", 203).save(BLK_TEX / "bronze_block.png")
    make_storage_block(PALETTES["quartz"], "crystal", 204).save(BLK_TEX / "quartz_crystal_block.png")
    make_storage_block(PALETTES["citrine"], "crystal", 205).save(BLK_TEX / "citrine_block.png")
    make_storage_block(PALETTES["quartz"], "budding", 206).save(BLK_TEX / "budding_quartz.png")
    make_storage_block(PALETTES["citrine"], "budding", 207).save(BLK_TEX / "budding_citrine.png")
    make_citrine_lantern().save(BLK_TEX / "citrine_lantern.png")

    for fam in ("quartz", "citrine"):
        names = [f"small_{fam}_bud", f"medium_{fam}_bud", f"large_{fam}_bud", f"{fam}_cluster"]
        for stage, bname in enumerate(names):
            make_crystal_bud_texture(PALETTES[fam], stage).save(BLK_TEX / f"{bname}.png")

    for crop in ("strawberry", "corn", "turnip", "frostberry"):
        for stage in range(6):
            make_crop_stage(crop, stage).save(BLK_TEX / f"{crop}_crop_{stage}.png")


# --- 3. ITEM ICON TEMPLATES (16x16 Crisp Medieval Pixel Art) ---
SPRITES = {
    "gem": [
        "................",
        "......dddd......",
        "....ddhmhhdd....",
        "...dhhmmmmhhd...",
        "..dhhmmmmmmmmd..",
        "..dhmmhmmmmmdm..",
        "..dmmmmmmmmmdm..",
        "..dmmmmmmmmmdm..",
        "...dmmmmmmmdm...",
        "...dmmmmmmmdm...",
        "....dmmmmmdm....",
        ".....dmmmdm.....",
        "......dmdm......",
        ".......dd.......",
        "................",
        "................",
    ],
    "ingot": [
        "................",
        "................",
        "................",
        "......dddddd....",
        "....ddhhhhhhd...",
        "...dhhmmmmmmd...",
        "..dhhmmmmmmmd...",
        ".dhhmmmmmmmd....",
        ".dmmmmmmmmmd....",
        ".dmmmmmmmmd.....",
        ".dmmddddddd.....",
        "..dd............",
        "................",
        "................",
        "................",
        "................",
    ],
    "crystal": [
        "................",
        ".......d........",
        "......dhd.......",
        ".....dhmd.......",
        ".....dhmmd......",
        "....dhmmmd......",
        "....dmmmmmmd....",
        "...dhmmmmmd.....",
        "...dmmmmmmmd....",
        "...dmmmmmmmd....",
        "....dmmmmmd.....",
        "....dmmmmd......",
        ".....dmmd.......",
        "......dd........",
        "................",
        "................",
    ],
    "helmet": [
        "................",
        "................",
        "....dddddddd....",
        "...dhhhhhhhhd...",
        "..dhhmmmmmmhhd..",
        "..dmmmmmmmmmdm..",
        "..dmmddmmddmdm..",
        "..dmmddmmddmdm..",
        "..dmmdmmmmmdmm..",
        "..dmmd....dmmm..",
        "..dmm......dmm..",
        "..ddd......ddd..",
        "................",
        "................",
        "................",
        "................",
    ],
    "chestplate": [
        "................",
        "..ddd......ddd..",
        ".dhhdd....ddhhd.",
        ".dmmmddddddmmmd.",
        ".dmmmmhmmmmmmmd.",
        ".dmmmmhmmmmmmmd.",
        ".dmmmdmmmmmdmmd.",
        "..dddmmmmmmddd..",
        "...dmmmmmmmmd...",
        "...dmmhmmmhmd...",
        "...dmmmmmmmmd...",
        "...dmmddddmmd...",
        "...dmmmmmmmmd...",
        "....dddddddd....",
        "................",
        "................",
    ],
    "leggings": [
        "................",
        "................",
        "...dddddddddd...",
        "...dhhhhhhhhd...",
        "...dmmmmmmmmd...",
        "...dmmddddmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dmmd..dmmd...",
        "...dddd..dddd...",
        "................",
        "................",
    ],
    "boots": [
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "..dddd....dddd..",
        "..dhhd....dhhd..",
        "..dmmd....dmmd..",
        "..dmmd....dmmd..",
        ".dmmmd....dmmmd.",
        ".dmmmd....dmmmd.",
        ".ddddd....ddddd.",
        "................",
        "................",
        "................",
    ],
    "pickaxe": [
        "................",
        ".....ddddddd....",
        "...ddhhhhhddd...",
        "..dhhmmmmmdhmd..",
        "..dmmdddddmmd...",
        ".........dswd...",
        "........dswd....",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        "..dd............",
        "................",
    ],
    "axe": [
        "................",
        ".......ddddd....",
        "......dhhhhmd...",
        ".....dhhmmmmd...",
        ".....dmmmmhmd...",
        "......dddmwd....",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        ".dwd............",
        "..d.............",
        "................",
    ],
    "shovel": [
        "................",
        "..........dddd..",
        ".........dhhhmd.",
        ".........dmmmmd.",
        ".........dmmmmd.",
        "........ddmddd..",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        ".dwd............",
        "..d.............",
        "................",
    ],
    "hoe": [
        "................",
        "......dddddd....",
        ".....dhhhhhmd...",
        ".....dmmddmmd...",
        "..........dmd...",
        ".........dswd...",
        "........dswd....",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        "..dd............",
        "................",
    ],
    "sword": [
        ".............dd.",
        "............dhmd",
        "...........dhmd.",
        "..........dhmd..",
        ".........dhmd...",
        "........dhmd....",
        ".......dhmd.....",
        "......dhmd......",
        "....ddhmd.......",
        "...dhhmd........",
        "....dswdd.......",
        "...dswdhmd......",
        "..dswd..d.......",
        ".dswd...........",
        ".dgd............",
        "................",
    ],
    "battleaxe": [
        "................",
        "......ddd..ddd..",
        ".....dhhmddmhhd.",
        "....dhhmmmmmmhhd",
        "....dmmmmmmmmmmd",
        ".....dmmmwmmmmd.",
        "......ddswdddd..",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        ".dgd............",
        "................",
    ],
    "warhammer": [
        "................",
        "........dddd....",
        ".......dhhhhd...",
        "......dhhmmmmd..",
        ".....dhhmmmmmmmd",
        ".....dmmmmmmmmmd",
        "......dmmmmmmmd.",
        ".......dswmmmd..",
        "......dswdddd...",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        ".dgd............",
        "................",
    ],
    "halberd": [
        ".............dd.",
        "............dhmd",
        ".........dddhmd.",
        "........dhhmhmd.",
        "........dmmmmd..",
        ".........ddswd..",
        "........dswd....",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        "dswd............",
        ".dd.............",
    ],
    "dagger": [
        "................",
        "................",
        "................",
        "................",
        "..........dd....",
        ".........dhmd...",
        "........dhmd....",
        ".......dhmd.....",
        "......dhmd......",
        "....ddhmd.......",
        "....dswd........",
        "...dswdd........",
        "..dgd...........",
        "................",
        "................",
        "................",
    ],
    "greatsword": [
        ".............ddd",
        "............dhhd",
        "...........dhhmd",
        "..........dhhmd.",
        ".........dhhmd..",
        "........dhhmd...",
        ".......dhhmd....",
        "......dhhmd.....",
        "...dddhhmd......",
        "..dggggmd.......",
        "...ddswggd......",
        "...dswd.ggd.....",
        "..dswd...d......",
        ".dswd...........",
        "dggd............",
        ".dd.............",
    ],
    "staff": [
        "...........dddd.",
        "..........dhhhhd",
        "..........dhmmhd",
        "..........dhhhhd",
        ".........dgdggd.",
        "........dswgd...",
        ".......dswd.....",
        "......dswd......",
        ".....dswd.......",
        "....dswd........",
        "...dswd.........",
        "..dswd..........",
        ".dswd...........",
        ".dgd............",
        "................",
        "................",
    ],
}


def render_material_sprite(kind: str, mat: str) -> Image.Image:
    p = PALETTES[mat]
    w = PALETTES["wood"]
    g = PALETTES["citrine"]
    cmap = {
        "d": (*p["dark"], 255),
        "m": (*p["mid"], 255),
        "h": (*p["hi"], 255),
        "s": (*w["dark"], 255),
        "w": (*w["mid"], 255),
        "g": (*g["mid"], 255),
    }
    return draw_sprite(SPRITES[kind], cmap)


def gen_all_item_textures() -> None:
    # Base gems, ingots, drops
    render_material_sprite("gem", "ruby").save(ITM_TEX / "ruby.png")
    render_material_sprite("gem", "sapphire").save(ITM_TEX / "sapphire.png")
    render_material_sprite("ingot", "bronze").save(ITM_TEX / "bronze_ingot.png")
    render_material_sprite("crystal", "quartz").save(ITM_TEX / "quartz_crystal.png")
    render_material_sprite("crystal", "citrine").save(ITM_TEX / "citrine_shard.png")

    # Raw Bronze Blend (chunky copper+iron ore nugget)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([3, 4, 12, 13], fill=(176, 108, 64, 255), outline=(92, 52, 28, 255))
    for x, y, c in [(5, 6, (216, 134, 78, 255)), (8, 7, (198, 202, 210, 255)), (6, 9, (226, 148, 86, 255)), (9, 10, (162, 166, 174, 255)), (7, 5, (244, 176, 108, 255))]:
        d.rectangle([x, y, x + 1, y + 1], fill=c)
    img.save(ITM_TEX / "raw_bronze_blend.png")

    # Dragon Scale (ornate dark-crimson armored scale with gold rim)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(8, 1), (13, 5), (12, 12), (8, 15), (4, 12), (3, 5)], fill=(138, 22, 48, 255), outline=(44, 10, 22, 255))
    d.polygon([(8, 3), (11, 6), (8, 12), (5, 6)], fill=(198, 42, 68, 255))
    d.line([(8, 3), (8, 13)], fill=(246, 192, 68, 255))
    img.save(ITM_TEX / "dragon_scale.png")

    # Boar Tusk (curved ivory tusk)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(3, 13), (5, 8), (9, 4), (13, 3), (11, 7), (7, 11), (5, 14)], fill=(238, 228, 204, 255), outline=(124, 108, 88, 255))
    d.line([(5, 11), (11, 5)], fill=(255, 252, 242, 255))
    img.save(ITM_TEX / "boar_tusk.png")

    # Armor + Tools for 4 custom tiers
    for tier in ("bronze", "emerald", "ruby", "sapphire"):
        for piece in ("helmet", "chestplate", "leggings", "boots"):
            render_material_sprite(piece, tier).save(ITM_TEX / f"{tier}_{piece}.png")
        for tool in ("pickaxe", "axe", "shovel", "hoe", "sword"):
            render_material_sprite(tool, tier).save(ITM_TEX / f"{tier}_{tool}.png")

    # Medieval Weapons across 6 tiers
    for tier in ("iron", "bronze", "emerald", "diamond", "ruby", "sapphire"):
        for wtype in ("battleaxe", "warhammer", "halberd", "dagger", "greatsword"):
            render_material_sprite(wtype, tier).save(ITM_TEX / f"{tier}_{wtype}.png")

    # Legendary Dragonbane Greatsword
    render_material_sprite("greatsword", "dragon").save(ITM_TEX / "dragonbane_greatsword.png")

    # Arcane Staves
    for mat in ("citrine", "sapphire", "ruby"):
        render_material_sprite("staff", mat).save(ITM_TEX / f"{mat}_staff.png")

    # Seasonal Seeds
    seed_cols = {
        "strawberry_seeds": ((228, 186, 86), (176, 62, 52)),
        "corn_seeds": ((248, 212, 64), (196, 148, 28)),
        "turnip_seeds": ((166, 98, 178), (116, 64, 128)),
        "frostberry_seeds": ((132, 226, 255), (66, 148, 198)),
    }
    for sname, (c1, c2) in seed_cols.items():
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for sx, sy in [(4, 5), (9, 4), (6, 8), (11, 8), (5, 11), (9, 12)]:
            d.rectangle([sx, sy, sx + 1, sy + 1], fill=(*c1, 255))
            d.point((sx + 1, sy + 1), fill=(*c2, 255))
        img.save(ITM_TEX / f"{sname}.png")

    # Seasonal Foods
    # Strawberry
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(5, 5), (11, 5), (12, 9), (8, 14), (4, 9)], fill=(224, 34, 52, 255), outline=(122, 16, 28, 255))
    d.rectangle([5, 3, 11, 5], fill=(54, 152, 58, 255))
    for pt in [(6, 7), (9, 7), (7, 10), (10, 10), (8, 12)]:
        d.point(pt, fill=(255, 226, 132, 255))
    img.save(ITM_TEX / "strawberry.png")

    # Strawberry Pie
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 4, 13, 13], fill=(214, 158, 86, 255), outline=(128, 84, 38, 255))
    d.ellipse([4, 6, 11, 11], fill=(212, 38, 58, 255))
    d.line([(4, 8), (11, 8)], fill=(226, 174, 104, 255))
    d.line([(7, 6), (7, 11)], fill=(226, 174, 104, 255))
    img.save(ITM_TEX / "strawberry_pie.png")

    # Corn & Roasted Corn
    for cname, cob_c, hi_c in [
        ("corn", (242, 206, 56), (255, 238, 132)),
        ("roasted_corn", (204, 128, 34), (242, 178, 66)),
    ]:
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.polygon([(4, 12), (10, 3), (13, 5), (7, 14)], fill=(*cob_c, 255), outline=(122, 82, 18, 255))
        d.line([(6, 11), (11, 5)], fill=(*hi_c, 255))
        d.polygon([(3, 13), (6, 9), (7, 14)], fill=(58, 146, 52, 255))
        d.polygon([(7, 14), (10, 10), (11, 13)], fill=(44, 118, 42, 255))
        img.save(ITM_TEX / f"{cname}.png")

    # Turnip
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(6, 2), (8, 6), (10, 2), (11, 5), (5, 5)], fill=(58, 152, 62, 255))
    d.ellipse([4, 6, 12, 13], fill=(238, 224, 200, 255), outline=(128, 92, 136, 255))
    d.pieslice([4, 6, 12, 13], 180, 360, fill=(168, 76, 182, 255))
    d.line([(8, 13), (8, 15)], fill=(214, 198, 176, 255))
    img.save(ITM_TEX / "turnip.png")

    # Turnip Stew
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.pieslice([2, 5, 14, 14], 0, 180, fill=(138, 86, 46, 255), outline=(78, 46, 22, 255))
    d.ellipse([3, 6, 13, 10], fill=(216, 138, 64, 255), outline=(92, 54, 26, 255))
    for pt, c in [((5, 8), (176, 86, 184, 255)), ((9, 7), (238, 118, 34, 255)), ((7, 9), (86, 164, 64, 255))]:
        d.point(pt, fill=c)
    img.save(ITM_TEX / "turnip_stew.png")

    # Frostberry & Frostberry Tart
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(7, 3), (9, 6)], fill=(64, 122, 138, 255))
    for bx, by in [(5, 7), (9, 6), (7, 10)]:
        d.ellipse([bx, by, bx + 4, by + 4], fill=(96, 204, 246, 255), outline=(38, 104, 154, 255))
        d.point((bx + 1, by + 1), fill=(224, 250, 255, 255))
    img.save(ITM_TEX / "frostberry.png")

    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 4, 13, 13], fill=(218, 174, 104, 255), outline=(136, 94, 42, 255))
    d.ellipse([4, 6, 11, 11], fill=(104, 212, 250, 255))
    d.point((7, 8), fill=(238, 252, 255, 255))
    d.point((9, 9), fill=(238, 252, 255, 255))
    img.save(ITM_TEX / "frostberry_tart.png")

    # Medieval Codex (crimson-gold leather tome)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([3, 2, 13, 14], fill=(142, 28, 42, 255), outline=(58, 14, 22, 255))
    d.rectangle([4, 2, 5, 14], fill=(96, 18, 28, 255))
    d.rectangle([6, 4, 11, 12], outline=(238, 192, 68, 255))
    d.rectangle([8, 6, 9, 10], fill=(252, 224, 106, 255))
    d.line([(4, 13), (12, 13)], fill=(236, 226, 198, 255))
    img.save(ITM_TEX / "medieval_codex.png")

    # Season Sundial (bronze + citrine + 4-season quadrants)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 2, 13, 13], fill=(196, 128, 56, 255), outline=(96, 54, 18, 255))
    d.rectangle([4, 4, 7, 7], fill=(84, 206, 86, 255))   # Spring
    d.rectangle([8, 4, 11, 7], fill=(246, 214, 64, 255))  # Summer
    d.rectangle([4, 8, 7, 11], fill=(224, 122, 42, 255))  # Autumn
    d.rectangle([8, 8, 11, 11], fill=(112, 214, 248, 255)) # Winter
    d.rectangle([7, 7, 8, 8], fill=(255, 252, 220, 255))
    img.save(ITM_TEX / "season_sundial.png")

    # Wayfinder Compass (bronze rim + sapphire crystal needle)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 2, 13, 13], fill=(42, 46, 62, 255), outline=(206, 142, 62, 255))
    d.polygon([(8, 3), (10, 8), (8, 13), (6, 8)], fill=(66, 164, 255, 255))
    d.polygon([(8, 3), (9, 7), (7, 7)], fill=(240, 62, 78, 255))
    d.point((8, 8), fill=(255, 246, 196, 255))
    img.save(ITM_TEX / "wayfinder_compass.png")


# --- 4. WORN 3D ARMOR TEXTURES (64x32 Vanilla Humanoid Armor UV Layout) ---
def gen_armor_layer_textures() -> None:
    for tier in ("bronze", "emerald", "ruby", "sapphire"):
        pal = PALETTES[tier]
        d_col, m_col, h_col = (*pal["dark"], 255), (*pal["mid"], 255), (*pal["hi"], 255)
        trim = (232, 194, 96, 255) if tier != "bronze" else (246, 214, 142, 255)

        # Layer 1: Helmet (0..32, 0..16), Boots (0..16, 16..32), Chestplate (16..40, 16..32), Arms/Pauldrons (40..56, 16..32)
        l1 = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
        dr = ImageDraw.Draw(l1)
        # Helmet cube
        dr.rectangle([0, 0, 31, 15], fill=m_col)
        dr.rectangle([0, 0, 31, 2], fill=h_col)
        dr.rectangle([0, 13, 31, 15], fill=d_col)
        # Visor opening on front face of helmet (8..16, 8..16)
        dr.rectangle([9, 10, 14, 13], fill=(0, 0, 0, 0))
        dr.line([(8, 9), (15, 9)], fill=trim)
        # Boots (0..16, 16..32)
        dr.rectangle([0, 24, 15, 31], fill=m_col)
        dr.rectangle([0, 24, 15, 25], fill=trim)
        dr.rectangle([0, 30, 15, 31], fill=d_col)
        # Chestplate torso (16..40, 16..32)
        dr.rectangle([16, 16, 39, 31], fill=m_col)
        dr.rectangle([16, 16, 39, 19], fill=h_col)
        dr.rectangle([20, 20, 27, 29], fill=h_col, outline=d_col)
        dr.rectangle([22, 22, 25, 25], fill=trim)
        dr.rectangle([16, 29, 39, 31], fill=d_col)
        # Pauldrons / sleeves (40..56, 16..32)
        dr.rectangle([40, 16, 55, 27], fill=m_col)
        dr.rectangle([40, 16, 55, 20], fill=h_col)
        dr.line([(40, 21), (55, 21)], fill=trim)
        dr.rectangle([40, 26, 55, 27], fill=d_col)
        l1.save(ARM_TEX / f"{tier}_1.png")

        # Layer 2: Leggings waistband (16..40, 16..32) & Leg plates (0..16, 16..32)
        l2 = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
        dr2 = ImageDraw.Draw(l2)
        dr2.rectangle([16, 25, 39, 31], fill=d_col)
        dr2.line([(16, 27), (39, 27)], fill=trim)
        dr2.rectangle([0, 16, 15, 30], fill=m_col)
        dr2.rectangle([0, 16, 15, 19], fill=h_col)
        dr2.rectangle([0, 24, 15, 25], fill=d_col)
        dr2.line([(4, 16), (4, 30)], fill=d_col)
        dr2.line([(12, 16), (12, 30)], fill=d_col)
        l2.save(ARM_TEX / f"{tier}_2.png")


# --- 5. CUSTOM ENTITY TEXTURES ---
def fill_scaled_skin(img: Image.Image, base_rgb: tuple[int, int, int], dark_rgb: tuple[int, int, int], seed: int) -> None:
    rng = random.Random(seed)
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            t = 0.0 if (x + y) % 3 == 0 else rng.uniform(0.05, 0.35)
            px[x, y] = mix(base_rgb, dark_rgb, t)


def gen_entity_textures() -> None:
    # 1. Overworld Dragon (128x128 — crimson obsidian scales, molten gold horns/belly, glowing amber eyes)
    drg = Image.new("RGBA", (128, 128))
    fill_scaled_skin(drg, (118, 22, 34), (42, 12, 20), 501)
    d = ImageDraw.Draw(drg)
    # Wing membranes (0..54, 64..110) in smoky dark ember membrane with gold veins
    d.rectangle([0, 64, 55, 112], fill=(64, 16, 24, 255))
    for x in range(0, 56, 8):
        d.line([(x, 64), (x, 112)], fill=(148, 36, 38, 255))
    # Wing bone struts
    d.rectangle([0, 56, 55, 63], fill=(48, 18, 24, 255))
    d.rectangle([0, 84, 55, 89], fill=(48, 18, 24, 255))
    # Dorsal spines & horns in burnished bone-gold
    d.rectangle([0, 40, 20, 54], fill=(228, 178, 66, 255))
    d.rectangle([96, 0, 127, 15], fill=(218, 198, 154, 255))
    # Head front face (uv 60,22 size 10x9x11 -> front face is at x=60+11=71..81, y=22+11=33..42)
    d.rectangle([71, 33, 80, 41], fill=(134, 26, 38, 255))
    # Glowing golden dragon eyes!
    d.rectangle([72, 35, 74, 37], fill=(255, 224, 64, 255))
    d.point((73, 36), fill=(180, 20, 20, 255))
    d.rectangle([77, 35, 79, 37], fill=(255, 224, 64, 255))
    d.point((78, 36), fill=(180, 20, 20, 255))
    # Molten gold belly under body (bottom face of 16x12x28 at uv 0,0 -> x=16+28=44..60, y=0..28)
    d.rectangle([44, 0, 59, 27], fill=(212, 146, 52, 255))
    for y in range(2, 27, 3):
        d.line([(44, y), (59, y)], fill=(154, 92, 28, 255))
    drg.save(ENT_TEX / "overworld_dragon.png")

    # 2. Wild Boar (64x64 — rugged dark russet hide, dark bristled mane, bright ivory tusks, red eyes)
    boar = Image.new("RGBA", (64, 64))
    fill_scaled_skin(boar, (108, 68, 46), (68, 40, 26), 502)
    d = ImageDraw.Draw(boar)
    # Bristled dark mane (uv 0,26)
    d.rectangle([0, 26, 29, 41], fill=(44, 28, 20, 255))
    # Snout (uv 0,42) pinkish-brown mud snout + nostrils
    d.rectangle([0, 42, 19, 49], fill=(142, 92, 74, 255))
    d.point((4, 46), fill=(48, 24, 20, 255))
    d.point((6, 46), fill=(48, 24, 20, 255))
    # Ivory tusks (uv 20,42)
    d.rectangle([20, 42, 29, 49], fill=(244, 236, 214, 255))
    # Fierce eyes on head front (uv 30,26 size 9x8x8 -> front x=38..47, y=34..42)
    d.rectangle([39, 36, 40, 37], fill=(224, 42, 36, 255))
    d.rectangle([45, 36, 46, 37], fill=(224, 42, 36, 255))
    # Hooves at bottom of legs (uv 0,50 & 14,50)
    d.rectangle([0, 57, 27, 60], fill=(38, 28, 24, 255))
    boar.save(ENT_TEX / "boar.png")

    # 3. Orc Warrior (64x64 — olive-green skin, tusks, iron armor pauldrons, leather belt)
    orc = Image.new("RGBA", (64, 64))
    fill_scaled_skin(orc, (84, 126, 58), (54, 86, 36), 503)
    d = ImageDraw.Draw(orc)
    # Armored leather/iron torso (uv 0,18 size 11x13x7 -> y=18..37)
    d.rectangle([0, 25, 35, 37], fill=(82, 58, 38, 255))
    d.rectangle([7, 25, 17, 36], fill=(102, 72, 46, 255), outline=(56, 38, 24, 255))
    d.line([(7, 25), (17, 35)], fill=(148, 152, 160, 255), width=2)  # iron baldric strap
    # Belt & war kilt (uv 0,38)
    d.rectangle([0, 38, 35, 47], fill=(64, 44, 28, 255))
    d.rectangle([10, 44, 14, 46], fill=(208, 156, 56, 255))  # brass buckle
    # Iron pauldrons (uv 36,36)
    d.rectangle([36, 36, 63, 47], fill=(124, 130, 140, 255))
    for x in range(38, 62, 4):
        d.line([(x, 36), (x, 47)], fill=(78, 82, 92, 255))
    # White tusks (uv 36,6)
    d.rectangle([36, 6, 43, 12], fill=(246, 240, 224, 255))
    # Head front face (uv 0,0 size 9x9x9 -> front x=9..18, y=9..18)
    d.rectangle([10, 12, 11, 13], fill=(224, 52, 34, 255))
    d.rectangle([15, 12, 16, 13], fill=(224, 52, 34, 255))
    d.line([(11, 16), (15, 16)], fill=(44, 64, 30, 255))
    # Boots on legs (uv 0,48)
    d.rectangle([0, 56, 24, 63], fill=(58, 42, 28, 255))
    orc.save(ENT_TEX / "orc.png")

    # 4. Medieval Wizard (64x64 — indigo arcane robes, gold stars, silver beard, glowing staff orb)
    wiz = Image.new("RGBA", (64, 64))
    fill_scaled_skin(wiz, (38, 52, 128), (24, 32, 86), 504)
    d = ImageDraw.Draw(wiz)
    # Face skin (uv 0,0 size 8x8x8 -> front x=8..16, y=8..16)
    d.rectangle([8, 8, 15, 15], fill=(224, 186, 156, 255))
    d.point((10, 11), fill=(46, 186, 248, 255))  # glowing arcane eyes!
    d.point((13, 11), fill=(46, 186, 248, 255))
    # Silver-white beard (uv 32,0)
    d.rectangle([32, 0, 47, 12], fill=(224, 228, 236, 255))
    for x in range(33, 46, 2):
        d.line([(x, 0), (x, 12)], fill=(186, 192, 206, 255))
    # Gold rune trim on robes & hat brim
    d.line([(0, 42), (30, 42)], fill=(238, 192, 64, 255))
    d.line([(0, 52), (35, 52)], fill=(238, 192, 64, 255))
    for sx, sy in [(8, 28), (12, 34), (40, 38), (44, 48)]:
        d.point((sx, sy), fill=(252, 224, 96, 255))
    # Wooden staff shaft (uv 56,20)
    d.rectangle([56, 20, 63, 45], fill=(116, 78, 42, 255))
    # Glowing arcane crystal orb on staff (uv 48,54)
    d.rectangle([48, 54, 63, 63], fill=(116, 226, 255, 255))
    d.rectangle([52, 56, 59, 61], fill=(226, 250, 255, 255))
    wiz.save(ENT_TEX / "wizard.png")

    # 5. Dragon Fireball (32x32 glowing molten core)
    fb = Image.new("RGBA", (32, 32), (242, 118, 24, 255))
    d = ImageDraw.Draw(fb)
    for y in range(0, 32, 2):
        for x in range(0, 32, 2):
            c = (255, 226, 92, 255) if (x + y) % 4 == 0 else (218, 54, 18, 255)
            d.rectangle([x, y, x + 1, y + 1], fill=c)
    fb.save(ENT_TEX / "dragon_fireball.png")

    # 6. Arcane Bolt (32x32 radiant violet-cyan crystal orb)
    ab = Image.new("RGBA", (32, 32), (118, 68, 238, 255))
    d = ImageDraw.Draw(ab)
    for y in range(0, 32, 2):
        for x in range(0, 32, 2):
            c = (146, 236, 255, 255) if (x + y) % 4 == 0 else (98, 42, 214, 255)
            d.rectangle([x, y, x + 1, y + 1], fill=c)
    ab.save(ENT_TEX / "arcane_bolt.png")


# --- 6. ASSEMBLE RP/texts/en_US.lang ---
def gen_rp_lang() -> None:
    lines = [
        "pack.name=Larson's Medieval Mod (Resource Pack)",
        "pack.description=Textures, 3D armor, custom mobs, crystal geodes, and medieval assets for Larson's Medieval Mod.",
        "",
        "# Custom Blocks",
        f"tile.{NS}:ruby_ore.name=Ruby Ore",
        f"tile.{NS}:deepslate_ruby_ore.name=Deepslate Ruby Ore",
        f"tile.{NS}:sapphire_ore.name=Sapphire Ore",
        f"tile.{NS}:deepslate_sapphire_ore.name=Deepslate Sapphire Ore",
        f"tile.{NS}:ruby_block.name=Block of Ruby",
        f"tile.{NS}:sapphire_block.name=Block of Sapphire",
        f"tile.{NS}:bronze_block.name=Block of Bronze",
        f"tile.{NS}:quartz_crystal_block.name=Block of Quartz Crystal",
        f"tile.{NS}:budding_quartz.name=Budding Quartz",
        f"tile.{NS}:small_quartz_bud.name=Small Quartz Bud",
        f"tile.{NS}:medium_quartz_bud.name=Medium Quartz Bud",
        f"tile.{NS}:large_quartz_bud.name=Large Quartz Bud",
        f"tile.{NS}:quartz_cluster.name=Quartz Cluster",
        f"tile.{NS}:citrine_block.name=Block of Citrine",
        f"tile.{NS}:budding_citrine.name=Budding Citrine",
        f"tile.{NS}:small_citrine_bud.name=Small Citrine Bud",
        f"tile.{NS}:medium_citrine_bud.name=Medium Citrine Bud",
        f"tile.{NS}:large_citrine_bud.name=Large Citrine Bud",
        f"tile.{NS}:citrine_cluster.name=Citrine Cluster",
        f"tile.{NS}:citrine_lantern.name=Citrine Lantern",
        f"tile.{NS}:strawberry_crop.name=Strawberry Plant",
        f"tile.{NS}:corn_crop.name=Golden Corn Stalk",
        f"tile.{NS}:turnip_crop.name=Turnip Plant",
        f"tile.{NS}:frostberry_crop.name=Frostberry Bush",
        "",
        "# Custom Entities & Spawn Eggs",
        f"entity.{NS}:overworld_dragon.name=Overworld Dragon",
        f"item.spawn_egg.entity.{NS}:overworld_dragon.name=Spawn Overworld Dragon",
        f"entity.{NS}:boar.name=Wild Boar",
        f"item.spawn_egg.entity.{NS}:boar.name=Spawn Wild Boar",
        f"entity.{NS}:orc.name=Orc",
        f"item.spawn_egg.entity.{NS}:orc.name=Spawn Orc",
        f"entity.{NS}:wizard.name=Wizard",
        f"item.spawn_egg.entity.{NS}:wizard.name=Spawn Wizard",
        f"entity.{NS}:dragon_fireball.name=Dragon Fireball",
        f"entity.{NS}:arcane_bolt.name=Arcane Bolt",
        "",
        "# Custom Items",
    ]
    item_lang_path = ROOT / "tools" / "_item_lang.json"
    if item_lang_path.exists():
        item_lang = json.loads(item_lang_path.read_text(encoding="utf-8"))
        for k, v in sorted(item_lang.items()):
            lines.append(f"{k}={v}")

    (RP / "texts" / "en_US.lang").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    gen_pack_icons()
    gen_all_block_textures()
    gen_all_item_textures()
    gen_armor_layer_textures()
    gen_entity_textures()
    gen_rp_lang()
    print(
        f"Generated textures: {len(list(BLK_TEX.glob('*.png')))} blocks, "
        f"{len(list(ITM_TEX.glob('*.png')))} items, "
        f"{len(list(ARM_TEX.glob('*.png')))} armor layers, "
        f"{len(list(ENT_TEX.glob('*.png')))} entities, + pack_icon.png & en_US.lang."
    )


if __name__ == "__main__":
    main()
