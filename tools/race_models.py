#!/usr/bin/env python3
"""Race model definitions (geometry + per-variant palettes) for Larson's Medieval Mod.

Each ``model_<race>()`` returns ``(Geo, variants)`` where ``variants`` maps a texture
variant name to its palette. ``tools/gen_races.py`` writes the geometry and textures;
``tools/render_race_preview.py`` renders previews of them.

Conventions (Bedrock geometry): 16 units = 1 block, the entity faces -Z, +X is the
entity's left. Rotations: +X tips a bone's top toward the front, +Y swings its +Z end
toward -X... see render_race_preview.rot_matrix. Weapons are modelled into the hands
(pointing forward along -Z) so every race carries its own pixel-art arms.
"""

from __future__ import annotations

from race_kit import (
    Geo,
    M,
    dc_band,
    dc_blend,
    dc_center,
    dc_diamonds,
    dc_dots,
    dc_emblem,
    dc_face,
    dc_fill,
    dc_snake_eye,
    dc_vstripe,
    decal,
)

MODELS = {}


def register(name):
    def wrap(fn):
        MODELS[name] = fn
        return fn

    return wrap


def build_model(name):
    return MODELS[name]()


# ---------------------------------------------------------------------------
# Shared anatomy helpers
# ---------------------------------------------------------------------------
def humanoid(g: Geo, leg, body, head, arm, mats: dict, leg_gap: float = 0.0, body_rot=None,
             head_drop: float = 0.0, arm_inset: float = 0.0, arm_raise: float = 0.0,
             leg_decals=None, body_decals=None, head_decals=None, arm_decals=None):
    """Build root/body/head/arms/legs bones in the mod's humanoid layout and return anchor points."""
    lw, lh, ld = leg
    bw, bh, bd = body
    hw, hh, hd = head
    aw, ah, ad = arm
    g.bone("root")
    g.bone("rightLeg", "root", pivot=(-(lw + leg_gap) / 2.0, lh, 0))
    g.box("rightLeg", (-lw - leg_gap / 2.0, 0, -ld / 2.0), leg, mats["leg"], share="leg", decals=leg_decals)
    g.bone("leftLeg", "root", pivot=((lw + leg_gap) / 2.0, lh, 0))
    g.box("leftLeg", (leg_gap / 2.0, 0, -ld / 2.0), leg, mats["leg"], share="leg", mirror=True)
    g.bone("body", "root", pivot=(0, lh, 0), rot=body_rot)
    g.box("body", (-bw / 2.0, lh, -bd / 2.0), body, mats["body"], decals=body_decals)
    top = lh + bh
    g.bone("head", "body", pivot=(0, top - head_drop, 0))
    g.box("head", (-hw / 2.0, top - head_drop, -hd / 2.0), head, mats["head"], decals=head_decals)
    shoulder = top + arm_raise
    ax = bw / 2.0 - arm_inset
    g.bone("rightArm", "body", pivot=(-ax - aw / 2.0, shoulder - 2, 0))
    g.box("rightArm", (-ax - aw, shoulder - ah, -ad / 2.0), arm, mats["arm"], share="arm", decals=arm_decals)
    g.bone("leftArm", "body", pivot=(ax + aw / 2.0, shoulder - 2, 0))
    g.box("leftArm", (ax, shoulder - ah, -ad / 2.0), arm, mats["arm"], share="arm", mirror=True)
    return {
        "hip": lh,
        "top": top,
        "shoulder": shoulder,
        "head_y0": top - head_drop,
        "head_top": top - head_drop + hh,
        "hw": hw,
        "hh": hh,
        "hd": hd,
        "bw": bw,
        "bd": bd,
        "rhand": (-ax - aw / 2.0, shoulder - ah, 0.0),
        "lhand": (ax + aw / 2.0, shoulder - ah, 0.0),
        "ax": ax,
        "aw": aw,
        "ad": ad,
    }


def pointed_ears(g: Geo, a: dict, length: int, mat, y_off: float = 3.0, up: float = 22.0, back: float = 18.0,
                 thick: int = 1, height: int = 2, share="ear"):
    """Long pointed (elven/goblin) ears that sweep out, up and back from the sides of the head.

    Each ear is a broad base plus a thin tip along its upper edge, so it tapers to a point.
    """
    y = a["head_y0"] + y_off
    hw = a["hw"]
    tip = max(2, length // 2) if length >= 4 else 0
    base_len = length - tip
    g.bone("ears", "head", pivot=(0, y, 0))
    for sx, mirror in ((-1, False), (1, True)):
        x_in = sx * hw / 2.0
        rot = (0, back * -sx, up * -sx)
        pivot = (x_in, y + height / 2.0, 0)
        bx0 = x_in - base_len if sx < 0 else x_in
        g.box("ears", (bx0, y, -thick / 2.0), (base_len, height, thick), mat, rot=rot, pivot=pivot,
              share=share, mirror=mirror)
        if tip:
            tx0 = x_in - length if sx < 0 else x_in + base_len
            g.box("ears", (tx0, y + height - 1, -thick / 2.0), (tip, 1, thick), mat, rot=rot, pivot=pivot,
                  share=f"{share}_tip", mirror=mirror)


def hair(g: Geo, a: dict, mat, back_len: int = 10, locks: bool = True, crown_h: int = 2, bone: str = "hair",
         crown: bool = True, taper: bool = True):
    """Hair: a snug crown layer (like the player skin's hat layer), a tapering back fall and side locks."""
    hw, hd, top = a["hw"], a["hd"], a["head_top"]
    g.bone(bone, "head", pivot=(0, top, 0))
    if crown:
        g.box(bone, (-hw / 2.0, top - crown_h, -hd / 2.0), (hw, crown_h, hd), mat, inflate=0.5)
    if back_len > 0:
        upper = back_len if not taper else max(2, round(back_len * 0.6))
        g.box(bone, (-hw / 2.0, top - upper, hd / 2.0), (hw, upper, 1), mat, inflate=0.25)
        if taper and back_len - upper > 0:
            lower = back_len - upper
            g.box(bone, (-hw / 2.0 + 1, top - upper - lower, hd / 2.0 + 0.25), (hw - 2, lower, 1), mat)
    if locks:
        g.box(bone, (-hw / 2.0 - 1, top - 7, -hd / 2.0), (1, 6, 2), mat, share=f"{bone}_lock")
        g.box(bone, (hw / 2.0, top - 7, -hd / 2.0), (1, 6, 2), mat, share=f"{bone}_lock", mirror=True)


def hood(g: Geo, a: dict, mat, bone: str = "hood", point: bool = True):
    """A cloth hood built from slabs so the face stays visible underneath."""
    hw, hh, hd, y0, top = a["hw"], a["hh"], a["hd"], a["head_y0"], a["head_top"]
    g.bone(bone, "head", pivot=(0, top, 0))
    g.box(bone, (-hw / 2.0 - 1, top, -hd / 2.0 - 1), (hw + 2, 1, hd + 2), mat)
    g.box(bone, (-hw / 2.0 - 1, y0 + 1, -hd / 2.0 - 1), (1, hh - 1, hd + 2), mat, share=f"{bone}_side")
    g.box(bone, (hw / 2.0, y0 + 1, -hd / 2.0 - 1), (1, hh - 1, hd + 2), mat, share=f"{bone}_side", mirror=True)
    g.box(bone, (-hw / 2.0, y0 - 1, hd / 2.0), (hw, hh + 1, 1), mat)
    g.box(bone, (-hw / 2.0, top - 1, -hd / 2.0 - 1), (hw, 1, 1), mat)
    if point:
        g.box(bone, (-2, top - 3, hd / 2.0), (4, 3, 4), mat, rot=(-30, 0, 0), pivot=(0, top, hd / 2.0))


def cape(g: Geo, a: dict, mat, length: int, extra_w: int = 2, decals=None, bone: str = "cape", flare: float = 0.0):
    top, bw, bd = a["top"], a["bw"], a["bd"]
    g.bone(bone, "body", pivot=(0, top, bd / 2.0), rot=(flare, 0, 0) if flare else None)
    g.box(bone, (-(bw + extra_w) / 2.0, top - length, bd / 2.0), (bw + extra_w, length, 1), mat, decals=decals)


def pauldrons(g: Geo, a: dict, mat, crest=None, h: int = 3):
    aw, ad, sh, ax = a["aw"], a["ad"], a["shoulder"], a["ax"]
    g.box("rightArm", (-ax - aw - 1, sh - h + 1, -ad / 2.0 - 1), (aw + 2, h, ad + 2), mat, share="pauldron")
    g.box("leftArm", (ax - 1, sh - h + 1, -ad / 2.0 - 1), (aw + 2, h, ad + 2), mat, share="pauldron", mirror=True)
    if crest:
        g.box("rightArm", (-ax - aw / 2.0 - 0.5, sh + 1, -ad / 2.0), (1, 2, ad), crest, share="crest")
        g.box("leftArm", (ax + aw / 2.0 - 0.5, sh + 1, -ad / 2.0), (1, 2, ad), crest, share="crest", mirror=True)


def tail(g: Geo, parent: str, base, segs, mat, droop: float = 35.0, curl: float = 8.0, tip=None, prefix="tail"):
    """A chain of tail bones trailing back from ``base`` (x, y, z). segs = list of (w, h, length)."""
    x, y, z = base
    prev = parent
    for i, (w, h, ln) in enumerate(segs):
        name = f"{prefix}{i + 1}"
        g.bone(name, prev, pivot=(x, y, z), rot=(droop if i == 0 else curl, 0, 0))
        g.box(name, (x - w / 2.0, y - h / 2.0, z), (w, h, ln), mat)
        prev = name
        z += ln
    if tip:
        tw, th, tl, tmat = tip
        g.box(prev, (x - tw / 2.0, y - th / 2.0, z - 1), (tw, th, tl), tmat)
    return prev


def bow(g: Geo, parent: str, hand, mat_wood, mat_string, limb: int = 8, bone: str = "bow", z_front: float = -3.0):
    """A recurved bow held upright in front of the hand (left hand by convention)."""
    hx, hy, _ = hand
    gy = hy + 1
    g.bone(bone, parent, pivot=(hx, gy, z_front))
    g.box(bone, (hx - 0.5, gy - 2, z_front - 0.5), (1, 4, 1), mat_wood)
    g.box(bone, (hx - 0.5, gy + 2, z_front - 0.5), (1, limb, 1), mat_wood, rot=(-16, 0, 0), pivot=(hx, gy + 2, z_front))
    g.box(bone, (hx - 0.5, gy - 2 - limb, z_front - 0.5), (1, limb, 1), mat_wood, rot=(16, 0, 0), pivot=(hx, gy - 2, z_front))
    import math as _m
    back = limb * _m.sin(_m.radians(16))
    g.box(bone, (hx - 0.5, gy - 2 - limb, z_front + back), (1, 2 * limb + 4, 0), mat_string)


def quiver(g: Geo, a: dict, mat, fletch, bone: str = "quiver", side: float = 1.0):
    bd = a["bd"]
    hip, top = a["hip"], a["top"]
    y0 = hip + (top - hip) * 0.35
    g.bone(bone, "body", pivot=(0, y0, bd / 2.0))
    g.box(bone, (-1.5, y0, bd / 2.0), (3, 9, 2), mat, rot=(0, 0, 28 * side), pivot=(0, y0 + 4, bd / 2.0))
    g.box(bone, (-1.5, y0 + 9, bd / 2.0 + 0.5), (3, 3, 1), fletch, rot=(0, 0, 28 * side), pivot=(0, y0 + 4, bd / 2.0))


def blade_weapon(g: Geo, parent: str, hand, bone: str, blade_len: int, blade_h: int, mat_blade, mat_grip,
                 mat_guard=None, curve: float = 0.0):
    """Sword/dagger/scimitar pointing forward from the fist."""
    hx, hy, _ = hand
    gy = hy + 1
    g.bone(bone, parent, pivot=(hx, gy, 0))
    g.box(bone, (hx - 0.5, gy - 0.5, -2.5), (1, 1, 4), mat_grip)
    if mat_guard:
        g.box(bone, (hx - 0.5, gy - 1.5, -3.5), (1, 3, 1), mat_guard)
    if curve:
        half = blade_len // 2
        g.box(bone, (hx - 0.5, gy - blade_h / 2.0, -3.5 - half), (1, blade_h, half), mat_blade)
        g.box(bone, (hx - 0.5, gy - blade_h / 2.0, -3.5 - 2 * half), (1, blade_h, half), mat_blade,
              rot=(-curve, 0, 0), pivot=(hx, gy, -3.5 - half))
    else:
        g.box(bone, (hx - 0.5, gy - blade_h / 2.0, -3.5 - blade_len), (1, blade_h, blade_len), mat_blade)


def staff(g: Geo, parent: str, hand, bone: str, length: int, mat_shaft, top_boxes, below: int = 12):
    """Upright staff/spear passing through the fist; top_boxes = [(origin_offset_xyz, size, mat)]."""
    hx, hy, _ = hand
    y0 = hy - below
    g.bone(bone, parent, pivot=(hx, hy + 1, 0))
    g.box(bone, (hx - 0.5, y0, -0.5), (1, length, 1), mat_shaft)
    for (ox, oy, oz), size, mat in top_boxes:
        g.box(bone, (hx + ox, y0 + length + oy, oz), size, mat)


# ===========================================================================
# 1. GOBLIN — hunched green raiders with huge ears, hooked noses and crude gear
# ===========================================================================
@register("goblin")
def model_goblin():
    g = Geo("goblin", 2, 2, 0.7)
    skin = M("skin", "skin")
    a = humanoid(
        g,
        leg=(3, 7, 3), body=(7, 7, 4), head=(8, 7, 7), arm=(3, 8, 3),
        mats={"leg": skin, "body": M("leather", "leather"), "head": skin, "arm": skin},
        leg_gap=1, body_rot=(12, 0, 0),
        head_decals=[decal("north", dc_face, eyes="goblin", eye="eye", mouth="grin", eye_row=2, mouth_row=6, gap=2)],
        body_decals=[decal("north", dc_band, color="metal", rows=(-1,), buckle="trim"),
                     decal("north", dc_vstripe, color="strap", cols=[1])],
        arm_decals=[decal("north", dc_band, color="leather", rows=(-2, -3))],
    )
    g.box("rightLeg", (-3.5, 0, -4), (3, 2, 4), M("skin", "skin2"), share="foot")
    g.box("leftLeg", (0.5, 0, -4), (3, 2, 4), M("skin", "skin2"), share="foot", mirror=True)
    g.box("body", (-3, 4, -2.5), (6, 4, 1), M("cloth", "cloth", trim="cloth2"))
    g.box("body", (-2.5, 8, -3), (5, 4, 1), M("skin", "skin2"))
    g.box("head", (-1, 15, -5.5), (2, 3, 2), M("skin", "skin"))
    g.box("head", (-0.5, 14.5, -6.5), (1, 2, 1), M("skin", "skin2"))
    pointed_ears(g, a, 6, M("skin", "skin2"), y_off=3.5, up=18, back=22, height=3)
    # Warrior loadout: dented iron cap + cleaver.  Archer loadout: hood + short bow + quiver.
    g.bone("cap", "head", pivot=(0, 21, 0))
    g.box("cap", (-4.5, 19.5, -4), (9, 2, 8), M("metal", "metal"))
    g.box("cap", (-1, 21.5, -1), (2, 2, 2), M("metal", "metal"))
    blade_weapon(g, "rightArm", a["rhand"], "cleaver", 5, 4, M("blade", "metal"), M("wood", "wood"))
    hood(g, a, M("cloth", "hood"), point=True)
    bow(g, "leftArm", a["lhand"], M("wood", "wood"), M("flat", "string"), limb=5)
    quiver(g, a, M("leather", "leather"), M("feather", "fletch"))
    g.loadouts = {"warrior": ["hood", "bow", "quiver"], "archer": ["cap", "cleaver"]}
    base = {
        "leather": "#6b4a2e", "cloth": "#7a3b2a", "cloth2": "#a86a3a", "metal": "#8e959e", "strap": "#4a3020",
        "trim": "#c8a040", "wood": "#7a5432", "eye": "#f4d23c", "sclera": "#f4d23c",
        "tooth": "#efe6c4", "hood": "#4a3b28", "string": "#d8d0b8", "fletch": "#e8e2d0",
    }
    variants = {
        "moss": {**base, "skin": "#5f8f3a", "skin2": "#8fb25a"},
        "bog": {**base, "skin": "#6f7d34", "skin2": "#a2a454", "cloth": "#4a5a7a"},
        "cave": {**base, "skin": "#4f7a62", "skin2": "#7fa58a", "cloth": "#5a2a4a"},
    }
    return g, variants


# ===========================================================================
# 2. DARK ELF — ash-skinned assassins and amethyst sorceresses of the deep
# ===========================================================================
@register("dark_elf")
def model_dark_elf():
    g = Geo("dark_elf", 2.5, 2.6, 1.1)
    skin = M("skin", "skin")
    a = humanoid(
        g,
        leg=(3, 13, 3), body=(7, 11, 4), head=(7, 8, 7), arm=(3, 12, 3),
        mats={"leg": M("leather", "leather"), "body": M("leather", "armor"), "head": skin, "arm": M("leather", "armor")},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="elf", eye="eye", glow_eyes=True, brow="hair", mouth="line",
                           mouth_c="lip", eye_row=4, mouth_row=6, lashes=True, marks=[("tear_lines", "mark")])],
        body_decals=[decal("north", dc_vstripe, color="trim", cols=[1, -2]),
                     decal("north", dc_band, color="metal", rows=(-3,), buckle="gem"),
                     decal("south", dc_emblem, color="trim", shape="moon")],
        leg_decals=[decal("north", dc_band, color="boot", rows=(-1, -2, -3, -4))],
        arm_decals=[decal("north", dc_band, color="metal", rows=(-3, -4))],
    )
    hair(g, a, M("hair", "hair"), back_len=13)
    pointed_ears(g, a, 7, M("skin", "skin"), y_off=3, up=18, back=12, height=3)
    cape(g, a, M("cloth", "cape", trim="trim"), 18, extra_w=2)
    pauldrons(g, a, M("metal", "metal", sheen=0.5))
    blade_weapon(g, "rightArm", a["rhand"], "dagger_r", 6, 2, M("blade", "blade"), M("leather", "boot"), M("metal", "metal"))
    blade_weapon(g, "leftArm", a["lhand"], "dagger_l", 6, 2, M("blade", "blade"), M("leather", "boot"), M("metal", "metal"))
    staff(g, "rightArm", a["rhand"], "staff", 26, M("wood", "staffwood"), [
        ((-1.5, 0, -1.5), (3, 4, 3), M("glow", "gem")),
        ((-2.5, -1, -0.5), (1, 4, 1), M("metal", "metal")),
        ((1.5, -1, -0.5), (1, 4, 1), M("metal", "metal")),
    ])
    g.loadouts = {"assassin": ["staff"], "sorceress": ["dagger_r", "dagger_l"]}
    base = {"leather": "#2e2836", "armor": "#2a2436", "trim": "#9aa4c0", "metal": "#6e6e88", "boot": "#1c1824",
            "blade": "#c8d0e8", "staffwood": "#3a2a3a", "gem": "#d060ff", "mark": "#5a3a7a", "lip": "#4a3a5a",
            "sclera": "#e8e0f0"}
    variants = {
        "ashen": {**base, "skin": "#8a8aa0", "hair": "#eeeef6", "eye": "#c23cff", "cape": "#3b1e4a"},
        "dusk": {**base, "skin": "#6f5c86", "hair": "#f0e6ff", "eye": "#ff4a6a", "cape": "#4a1622", "gem": "#ff5070"},
        "obsidian": {**base, "skin": "#4e4a5c", "hair": "#dcdce4", "eye": "#4af0ff", "cape": "#12303a",
                     "gem": "#40e8ff", "mark": "#2a4a5a"},
    }
    return g, variants


# ===========================================================================
# 3. HIGH ELF — radiant wardens and spellblades of the white spires
# ===========================================================================
@register("high_elf")
def model_high_elf():
    g = Geo("high_elf", 2.5, 2.8, 1.2)
    a = humanoid(
        g,
        leg=(3, 14, 3), body=(7, 12, 4), head=(7, 8, 7), arm=(3, 12, 3),
        mats={"leg": M("cloth", "robe"), "body": M("metal", "armor"), "head": M("skin", "skin"), "arm": M("cloth", "robe")},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="elf", eye="eye", glow_eyes=True, brow="hair", mouth="smile",
                           mouth_c="lip", eye_row=4, mouth_row=6, lashes=True,
                           marks=[("brow_band", "gold"), ("forehead_gem", "gem")])],
        body_decals=[decal("north", dc_emblem, color="gold", shape="sun", accent="gem", dy=-1),
                     decal("north", dc_band, color="gold", rows=(-1,))],
        leg_decals=[decal("north", dc_band, color="boot", rows=(-1, -2, -3, -4, -5))],
        arm_decals=[decal("north", dc_band, color="gold", rows=(-1, -3))],
    )
    g.box("body", (-4.5, 6, -3), (9, 9, 6), M("cloth", "robe", trim="gold", hem=1))
    g.box("body", (-2.5, 4, -3.5), (5, 11, 0), M("cloth", "tabard"),
          decals=[decal("north", dc_emblem, color="gold", shape="diamond", accent="gem", dy=1)])
    hair(g, a, M("hair", "hair"), back_len=14)
    pointed_ears(g, a, 7, M("skin", "skin"), y_off=3, up=20, back=10, height=3)
    cape(g, a, M("cloth", "cape", trim="gold"), 20, extra_w=2)
    pauldrons(g, a, M("gold", "gold"), crest=M("metal", "armor"))
    bow(g, "leftArm", a["lhand"], M("wood", "bowwood"), M("flat", "string"), limb=9, bone="longbow")
    quiver(g, a, M("leather", "leather"), M("feather", "fletch"))
    staff(g, "rightArm", a["rhand"], "glaive", 28, M("wood", "bowwood"), [
        ((-0.5, 0, -2.5), (1, 7, 3), M("blade", "blade")),
        ((-1, -1, -1), (2, 1, 2), M("gold", "gold")),
    ])
    g.loadouts = {"archer": ["glaive"], "warden": ["longbow", "quiver"]}
    base = {"gold": "#d8b040", "boot": "#5a4630", "leather": "#7a5a3a", "fletch": "#f4f0e8", "string": "#f0ead8",
            "bowwood": "#e0d0a8", "blade": "#e8f0ff", "lip": "#c88a80", "sclera": "#ffffff", "skin": "#f0d0b0"}
    variants = {
        "dawn": {**base, "robe": "#e8ecf4", "armor": "#d8dde8", "tabard": "#2a5ab0", "cape": "#f4f6fa",
                 "hair": "#f0d070", "eye": "#4ab0ff", "gem": "#60c8ff"},
        "sapphire": {**base, "robe": "#2c4f9e", "armor": "#c8d0e0", "tabard": "#e8ecf4", "cape": "#1e3a78",
                     "hair": "#f4f0e0", "eye": "#48e0c0", "gem": "#40f0d0", "gold": "#c8d0e0"},
        "verdant": {**base, "robe": "#2f7a5a", "armor": "#d8c890", "tabard": "#f0e8c8", "cape": "#1f5a40",
                    "hair": "#d07a40", "eye": "#70ff90", "gem": "#80ff80", "skin": "#e8c098"},
    }
    return g, variants


# ===========================================================================
# 4. WOOD ELF — hooded rangers of the deep forests
# ===========================================================================
@register("wood_elf")
def model_wood_elf():
    g = Geo("wood_elf", 2.5, 2.6, 1.1)
    a = humanoid(
        g,
        leg=(3, 13, 3), body=(7, 11, 4), head=(7, 8, 7), arm=(3, 12, 3),
        mats={"leg": M("leather", "pants"), "body": M("leather", "jerkin"), "head": M("skin", "skin"),
              "arm": M("cloth", "tunic")},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="elf", eye="eye", brow="hair", mouth="smile", mouth_c="lip",
                           eye_row=4, mouth_row=6, lashes=True, blush="freckle")],
        body_decals=[decal("north", dc_band, color="belt", rows=(-2,), buckle="gold"),
                     decal("north", dc_vstripe, color="belt", cols=[2]),
                     decal("north", dc_emblem, color="leafc", shape="leaf", dy=-2)],
        leg_decals=[decal("north", dc_band, color="boot", rows=(-1, -2, -3, -4, -5))],
        arm_decals=[decal("north", dc_band, color="belt", rows=(-1, -2, -3))],
    )
    # Under the hood only a fringe and a ponytail show.
    hair(g, a, M("hair", "hair"), back_len=0, crown=False, locks=False)
    g.box("hair", (-2.5, a["head_top"] - 2, -a["hd"] / 2.0 - 0.5), (5, 1, 1), M("hair", "hair"))
    g.box("hair", (-1, a["head_y0"] - 5, a["hd"] / 2.0 + 1), (2, 9, 1), M("hair", "hair"))
    pointed_ears(g, a, 6, M("skin", "skin"), y_off=3, up=16, back=14, height=3)
    hood(g, a, M("cloth", "cloak"), point=True)
    cape(g, a, M("cloth", "cloak", trim="leafc", hem=2), 17, extra_w=2)
    bow(g, "leftArm", a["lhand"], M("wood", "bowwood"), M("flat", "string"), limb=7)
    quiver(g, a, M("leather", "belt"), M("feather", "fletch"))
    base = {"pants": "#5a4a32", "jerkin": "#6a4a2a", "tunic": "#4a6a2a", "belt": "#3a2a1a", "boot": "#3e2e1e",
            "gold": "#c8a040", "bowwood": "#8a6a3a", "string": "#e8e0c8", "fletch": "#e0e8d0", "lip": "#b87870",
            "sclera": "#f8f8f0", "freckle": "#c88a60"}
    variants = {
        "greenwood": {**base, "skin": "#e8bc94", "hair": "#6a3e22", "eye": "#3ac060", "cloak": "#3f6e2e",
                      "leafc": "#8ac040"},
        "autumn": {**base, "skin": "#c8936a", "hair": "#b0502a", "eye": "#d89030", "cloak": "#8a4a22",
                   "leafc": "#e0a030", "tunic": "#7a5a2a"},
        "frostwood": {**base, "skin": "#f0d0b0", "hair": "#e0d8a8", "eye": "#50b0d8", "cloak": "#4a6a6e",
                      "leafc": "#a8d0d0", "tunic": "#3a5a5a"},
    }
    return g, variants


# ===========================================================================
# 5. DRUID — antlered keepers of the groves
# ===========================================================================
@register("druid")
def model_druid():
    g = Geo("druid", 2.5, 2.8, 1.2)
    a = humanoid(
        g,
        leg=(3, 6, 3), body=(8, 12, 5), head=(8, 8, 8), arm=(3, 12, 3),
        mats={"leg": M("cloth", "robe"), "body": M("cloth", "robe"), "head": M("skin", "skin"), "arm": M("cloth", "robe")},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="human", eye="eye", glow_eyes=True, brow="beard", mouth="none",
                           eye_row=3, mouth_row=6, nose="nose")],
        body_decals=[decal("north", dc_band, color="rope", rows=(-2,), buckle="amber"),
                     decal("north", dc_vstripe, color="trim", cols=[0, -1])],
        arm_decals=[decal("north", dc_band, color="trim", rows=(-1, -2))],
    )
    g.box("body", (-4.5, 1, -3), (9, 9, 6), M("cloth", "robe", trim="trim", hem=2))
    g.box("rightLeg", (-3.5, 0, -3.5), (3, 1, 4), M("leather", "boot"), share="foot")
    g.box("leftLeg", (0.5, 0, -3.5), (3, 1, 4), M("leather", "boot"), share="foot", mirror=True)
    # Long forked beard: broad under the moustache, narrowing toward the belt
    g.box("head", (-3, 15, -5), (6, 6, 2), M("hair", "beard"))
    g.box("head", (-2, 11, -5), (4, 4, 2), M("hair", "beard"))
    g.box("head", (-1.5, 9, -4.5), (1, 2, 1), M("hair", "beard"), share="beard_fork")
    g.box("head", (0.5, 9, -4.5), (1, 2, 1), M("hair", "beard"), share="beard_fork", mirror=True)
    g.box("head", (-3.5, 20, -5), (7, 1, 1), M("hair", "beard"))
    hood(g, a, M("cloth", "hood"), point=False)
    # Antler crown rising from the hood
    top = a["head_top"]
    for side, sx in (("r", -1), ("l", 1)):
        g.bone(f"antler_{side}", "hood", pivot=(sx * 3, top + 1, 0), rot=(0, 0, sx * 28))
        g.box(f"antler_{side}", (sx * 3 - 0.5, top + 1, -0.5), (1, 6, 1), M("horn", "antler"), share="antler_beam")
        g.box(f"antler_{side}", (sx * 3 - 0.5, top + 4, -2.5), (1, 1, 2), M("horn", "antler"), share="antler_tine")
        g.box(f"antler_{side}", (sx * 3 - 0.5 + sx * 1, top + 6, -0.5), (1, 3, 1), M("horn", "antler"),
              rot=(0, 0, sx * 30), pivot=(sx * 3, top + 6, 0), share="antler_tip")
        g.box(f"antler_{side}", (sx * 3 - 0.5 - sx * 1, top + 6, -0.5), (1, 3, 1), M("horn", "antler"),
              rot=(0, 0, -sx * 25), pivot=(sx * 3, top + 6, 0), share="antler_tip2")
    # Herb pouches
    g.box("body", (-4.5, 6, -2), (2, 3, 2), M("leather", "pouch"), share="pouch")
    g.box("body", (2.5, 6, -2), (2, 3, 2), M("leather", "pouch"), share="pouch", mirror=True)
    staff(g, "rightArm", a["rhand"], "staff", 30, M("bark", "staffwood"), [
        ((-1, 0, -1), (2, 2, 2), M("glow", "amber")),
        ((-2, 1, -2), (4, 3, 4), M("leaves", "leaf", flower="bloom")),
        ((-1.5, -2, -1.5), (3, 2, 3), M("bark", "staffwood")),
    ], below=5)
    base = {"skin": "#d8a880", "nose": "#b07860", "rope": "#c8a870", "amber": "#ffb030", "antler": "#d8c49a",
            "boot": "#4a3422", "pouch": "#7a5a32", "staffwood": "#5a4026", "leaf": "#4a8a30", "bloom": "#f0e070",
            "eye": "#7affc0"}
    variants = {
        "oak": {**base, "robe": "#4b6b32", "hood": "#3e5a28", "trim": "#c8a050", "beard": "#e0e0d8"},
        "rowan": {**base, "robe": "#7a3a28", "hood": "#5e2a1c", "trim": "#d8b060", "beard": "#9a9a92",
                  "bloom": "#e04030"},
        "ash": {**base, "robe": "#6a6a5a", "hood": "#545448", "trim": "#a8c070", "beard": "#f0ece0",
                "skin": "#c89870", "eye": "#c0ff70"},
    }
    return g, variants


# ===========================================================================
# 6. VAMPIRE — caped nobles of the night
# ===========================================================================
@register("vampire")
def model_vampire():
    g = Geo("vampire", 2.5, 2.6, 1.1)
    a = humanoid(
        g,
        leg=(3, 13, 3), body=(7, 11, 4), head=(7, 8, 7), arm=(3, 12, 3),
        mats={"leg": M("cloth", "trousers"), "body": M("cloth", "doublet"), "head": M("skin", "skin"),
              "arm": M("cloth", "doublet")},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="glow", eye="eye", brow="hair", mouth="fangs", mouth_c="lip",
                           teeth="fang", eye_row=4, mouth_row=6)],
        body_decals=[decal("north", dc_vstripe, color="vest", cols=[2], width=3),
                     decal("north", dc_dots, color="gold", every=2, offset=1),
                     decal("north", dc_band, color="gold", rows=(0,))],
        leg_decals=[decal("north", dc_band, color="boot", rows=(-1, -2, -3, -4, -5, -6))],
        arm_decals=[decal("north", dc_band, color="lining", rows=(-1, -2))],
    )
    hair(g, a, M("hair", "hair"), back_len=4, locks=False)
    g.box("hair", (-1, a["head_top"] - 2, -a["hd"] / 2.0 - 1), (2, 1, 1), M("hair", "hair"))
    # Tall flared collar and sweeping cape with crimson lining
    top, hd = a["top"], a["hd"]
    g.bone("collar", "body", pivot=(0, top, 2))
    g.box("collar", (-5.5, top - 1, hd / 2.0), (11, 9, 1), M("cloth", "doublet"), rot=(-12, 0, 0),
          pivot=(0, top - 1, hd / 2.0), decals=[decal("north", dc_fill, color="lining")])
    g.box("collar", (-5.5, top, -2), (1, 7, 6), M("cloth", "doublet"), rot=(0, 0, -20), pivot=(-4.5, top, 1),
          share="collar_side", decals=[decal("east", dc_fill, color="lining")])
    g.box("collar", (4.5, top, -2), (1, 7, 6), M("cloth", "doublet"), rot=(0, 0, 20), pivot=(4.5, top, 1),
          share="collar_side", mirror=True)
    cape(g, a, M("cloth", "capec", trim="lining", hem=1), 22, extra_w=3, flare=6,
         decals=[decal("north", dc_fill, color="lining")])
    blade_weapon(g, "rightArm", a["rhand"], "rapier", 11, 1, M("blade", "blade"), M("leather", "boot"), M("gold", "gold"))
    base = {"skin": "#e0dce6", "trousers": "#1a1418", "boot": "#120e10", "gold": "#d4a838", "lip": "#6a2030",
            "fang": "#ffffff", "blade": "#d8e0f0", "capec": "#141016"}
    variants = {
        "noble": {**base, "doublet": "#1c1418", "vest": "#8a1424", "hair": "#1a1416", "eye": "#ff2030",
                  "lining": "#9a1022"},
        "count": {**base, "doublet": "#241a34", "vest": "#4a2a6a", "hair": "#2a2a2a", "eye": "#ff3060",
                  "lining": "#4a1a6a", "gold": "#c8d0d8"},
        "elder": {**base, "doublet": "#2a2020", "vest": "#5a1010", "hair": "#e8e8f0", "eye": "#ff6020",
                  "lining": "#6a1010", "skin": "#d0ccd4"},
    }
    return g, variants


# ===========================================================================
# 7. DARTATZAL — horned, winged dragon-folk of the Nether forges
# ===========================================================================
@register("dartatzal")
def model_dartatzal():
    g = Geo("dartatzal", 3, 2.8, 1.2)
    scale = M("scales", "scale")
    a = humanoid(
        g,
        leg=(4, 12, 4), body=(8, 12, 5), head=(6, 6, 6), arm=(4, 12, 4),
        mats={"leg": scale, "body": scale, "head": scale, "arm": scale},
        leg_gap=0.5,
        head_decals=[decal("north", dc_face, eyes="slit", eye="eye", mouth="none", eye_row=1, gap=2)],
        body_decals=[decal("north", dc_band, color="armor", rows=(-1, -2), buckle="gem")],
        arm_decals=[decal("north", dc_band, color="armor", rows=(-2, -3))],
    )
    hy0 = a["head_y0"]
    # Draconic snout, jaw and nostrils
    g.box("head", (-2, hy0 + 0.5, -8), (4, 3, 5), scale,
          decals=[decal("north", dc_dots, color="nostril", every=2, offset=2)])
    g.bone("jaw", "head", pivot=(0, hy0 + 0.5, -3))
    g.box("jaw", (-2, hy0 - 0.5, -7.5), (4, 1, 5), M("plates", "belly"))
    # Swept-back horns and a spined frill
    for sx, s in ((-1, "r"), (1, "l")):
        g.bone(f"horn_{s}", "head", pivot=(sx * 2.0, hy0 + 5, -1), rot=(22, sx * 10, 0))
        g.box(f"horn_{s}", (sx * 2.0 - 1, hy0 + 4, -1), (2, 2, 5), M("horn", "horn", tip_up=False), share="horn_a")
        g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 2.0, hy0 + 5, 4), rot=(-18, 0, 0))
        g.box(f"horn_{s}2", (sx * 2.0 - 0.5, hy0 + 4.5, 4), (1, 1, 5), M("horn", "horn", tip_up=False), share="horn_b")
    for k in range(3):
        g.box("head", (-0.5, hy0 + 5 - k * 1.5, 1.5 + k * 1.2), (1, 2, 1), M("horn", "spine"), share="frill")
    # Belly plates, bronze pauldron and battle skirt
    g.box("body", (-3, 13, -3), (6, 10, 1), M("plates", "belly"))
    g.box("rightArm", (-8.5, 22, -2.5), (5, 3, 5), M("metal", "armor", sheen=0.6))
    g.box("rightArm", (-7.5, 25, -0.5), (1, 2, 1), M("horn", "spine"))
    g.box("body", (-4.5, 8, -3), (9, 5, 6), M("leather", "kilt", ), decals=[decal("north", dc_emblem, color="armor", shape="flame")])
    g.box("rightLeg", (-4.5, 0, -4.5), (4, 2, 3), M("horn", "horn"), share="claw")
    g.box("leftLeg", (0.5, 0, -4.5), (4, 2, 3), M("horn", "horn"), share="claw", mirror=True)
    # Folded leathery wings
    top = a["top"]
    for sx, s in ((-1, "r"), (1, "l")):
        g.bone(f"wing_{s}", "body", pivot=(sx * 2, top - 2, 2.5), rot=(-20, sx * 28, 0))
        g.box(f"wing_{s}", (sx * 2 - 0.5, top - 2, 2.5), (1, 1, 10), M("horn", "horn", tip_up=False), share="wing_bone")
        g.box(f"wing_{s}", (sx * 2, top - 11, 2.5), (0, 9, 10), M("membrane", "wing", vein="scale2"), share="wing_mem")
    tail(g, "body", (0, 14, 2.5), [(3, 3, 6), (2, 2, 6), (1, 1, 6)], scale, droop=50, curl=12,
         tip=(3, 1, 3, M("horn", "spine")))
    blade_weapon(g, "rightArm", a["rhand"], "scimitar", 10, 3, M("blade", "blade"), M("leather", "kilt"),
                 M("gold", "armor"), curve=22)
    base = {"horn": "#3a2a24", "spine": "#2a1e1a", "nostril": "#1a0e0a", "kilt": "#4a2a1a", "blade": "#e0d8c8",
            "gem": "#ff6020"}
    variants = {
        "ember": {**base, "scale": "#9a2a1c", "scale2": "#5e1410", "belly": "#e0a040", "wing": "#6a1a14",
                  "armor": "#8a6a34", "eye": "#ffd040"},
        "ash": {**base, "scale": "#3a3438", "scale2": "#1e1a1e", "belly": "#d06a2a", "wing": "#2a2024",
                "armor": "#5c5a66", "eye": "#ff7a20"},
        "gilded": {**base, "scale": "#a8822a", "scale2": "#5a4410", "belly": "#f0e0a0", "wing": "#7a3a1a",
                   "armor": "#9a9aa6", "eye": "#ff3a20", "horn": "#e8dcc0"},
    }
    return g, variants


# ===========================================================================
# 8. NEANAE — horned, tailed folk with many-coloured skin
# ===========================================================================
@register("neanae")
def model_neanae():
    g = Geo("neanae", 2.5, 2.9, 1.2)
    skin = M("skin", "skin")
    a = humanoid(
        g,
        leg=(3, 13, 3), body=(7, 11, 4), head=(7, 8, 7), arm=(3, 12, 3),
        mats={"leg": skin, "body": skin, "head": skin, "arm": skin},
        leg_gap=1,
        head_decals=[decal("north", dc_face, eyes="elf", eye="eye", glow_eyes=True, brow="hair", mouth="smile",
                           mouth_c="lip", eye_row=4, mouth_row=6, lashes=True,
                           marks=[("stripe_cheeks", "mark2"), ("forehead_gem", "gem")])],
        body_decals=[decal("north", dc_band, color="cloth", rows=(1, 2, 3)),
                     decal("north", dc_band, color="gold", rows=(0,), buckle="gem"),
                     decal("south", dc_diamonds, color="mark", period=4),
                     decal("west", dc_diamonds, color="mark2", period=4),
                     decal("east", dc_diamonds, color="mark2", period=4)],
        leg_decals=[decal("north", dc_diamonds, color="mark", period=6),
                    decal("north", dc_band, color="cloth", rows=(-1, -2, -3)),
                    decal("north", dc_band, color="gold", rows=(-4,))],
        arm_decals=[decal("north", dc_diamonds, color="mark2", period=4),
                    decal("north", dc_band, color="gold", rows=(3, -2))],
    )
    g.box("body", (-4, 10, -2.5), (8, 6, 5), M("cloth", "cloth", trim="gold", hem=1),
          decals=[decal("north", dc_emblem, color="gold", shape="diamond", accent="gem")])
    hair(g, a, M("hair", "hair"), back_len=0, locks=True)
    top = a["head_top"]
    g.bone("braid", "head", pivot=(0, top - 2, 3.5), rot=(14, 0, 0))
    g.box("braid", (-1, top - 13, 3.5), (2, 11, 2), M("hair", "hair"), decals=[decal("south", dc_band, color="gold", rows=(2, -2))])
    for sx, s in ((-1, "r"), (1, "l")):
        # Horns rise from the temples, flare outward, then sweep back to a point
        g.bone(f"horn_{s}", "head", pivot=(sx * 2.5, top - 1, -1), rot=(-18, 0, sx * 24))
        g.box(f"horn_{s}", (sx * 2.5 - 1, top - 1, -2), (2, 5, 2), M("horn", "horn"), share="horn_a")
        g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 2.5, top + 4, -1), rot=(-42, 0, sx * 10))
        g.box(f"horn_{s}2", (sx * 2.5 - 0.5, top + 4, -1.5), (1, 5, 1), M("horn", "horn"), share="horn_b")
    last = tail(g, "body", (0, 13, 2), [(1, 1, 6), (1, 1, 6), (1, 1, 5), (1, 1, 5)], skin, droop=55, curl=-14)
    # Spade-shaped tail tip: a diamond turned on the tail's axis
    g.box(last, (-1.5, 11.5, 23.5), (3, 3, 1), M("skin", "mark"), rot=(0, 0, 45), pivot=(0, 13, 24))
    staff(g, "rightArm", a["rhand"], "spear", 30, M("wood", "spearwood"), [
        ((-0.5, 0, -1), (1, 5, 2), M("blade", "blade")),
        ((-1, -1, -1), (2, 1, 2), M("gold", "gold")),
        ((-0.5, -4, -0.5), (1, 3, 1), M("cloth", "mark2")),
    ], below=13)
    base = {"gold": "#e8c048", "spearwood": "#6a4a2a", "blade": "#e8e8f0", "lip": "#5a2a3a", "sclera": "#ffffff",
            "horn": "#2a2028"}
    variants = {
        "crimson": {**base, "skin": "#b8323f", "mark": "#f0c050", "mark2": "#5a1030", "hair": "#1a1018",
                    "cloth": "#1e1a2a", "eye": "#ffe060", "gem": "#40f0ff"},
        "azure": {**base, "skin": "#3a6fd0", "mark": "#f0f4ff", "mark2": "#1a2a6a", "hair": "#f0f0f8",
                  "cloth": "#d8a020", "eye": "#ffffff", "gem": "#ff5090", "horn": "#e8e0d0"},
        "violet": {**base, "skin": "#7a3fb8", "mark": "#40e0c0", "mark2": "#3a1a6a", "hair": "#e0c0ff",
                   "cloth": "#204a3a", "eye": "#80fff0", "gem": "#ffe040"},
        "jade": {**base, "skin": "#2f9a6a", "mark": "#e040a0", "mark2": "#145a3a", "hair": "#201418",
                 "cloth": "#6a1a3a", "eye": "#ffb0e0", "gem": "#ffa020"},
        "amber": {**base, "skin": "#d88a2a", "mark": "#1a3a8a", "mark2": "#8a3a10", "hair": "#3a1a0a",
                  "cloth": "#1a2a5a", "eye": "#60d0ff", "gem": "#60d0ff", "horn": "#f0e8d8"},
        "orchid": {**base, "skin": "#d070b0", "mark": "#30d0f0", "mark2": "#7a2a6a", "hair": "#f8f0ff",
                   "cloth": "#2a3a6a", "eye": "#d0ffff", "gem": "#30f0a0"},
    }
    return g, variants


# ===========================================================================
# 9-11. DRAGONS — Frost Wyrm, Infernal Wyrm, Void Drake
# ===========================================================================
def dragon(name: str, style: str):
    g = Geo(name, 9, 4.5, 1.6, min_tex=128)
    sc = M("scales", "scale", sw=4, sh=3)
    if style == "infernal":
        sc = M("magma", "scale", glowc="glowc")
    def hide(*extra, dorsal=0.55, flank=0.45):
        """Countershading: a darker dorsal band and flanks that lighten toward the belly."""
        out = [decal("up", dc_center, color="scale2", frac=0.8, amt=dorsal)]
        for f in ("west", "east", "north", "south"):
            out.append(decal(f, dc_blend, color="scale2", start=flank, end=0.0))
            out.append(decal(f, dc_blend, color="belly", start=0.0, end=0.22))
        return out + list(extra)

    g.bone("root")
    g.bone("body", "root", pivot=(0, 20, 0))
    g.box("body", (-8, 14, -14), (16, 14, 28), sc,
          decals=hide(decal("down", dc_fill, color="belly"),
                      decal("down", dc_band, color="scale2", rows=tuple(range(0, 28, 3)))))
    g.box("body", (-7, 13, -20), (14, 12, 6), sc, decals=hide(decal("down", dc_fill, color="belly")))
    # Deep chest keel and broad shoulders where the wings root
    g.box("body", (-6, 11, -19), (12, 3, 13), M("plates", "belly"))
    g.box("body", (-9, 23, -13), (18, 6, 9), sc, decals=hide())
    # Spinal ridge
    spike_mat = {"frost": M("ice", "spike", glow=True), "infernal": M("horn", "spike"),
                 "void": M("glow", "spike")}[style]
    for k, z in enumerate((-17, -10, -3, 4, 11)):
        h = 5 if k in (1, 2) else 4
        g.box("body", (-1, 28, z), (2, h, 4), spike_mat, share="spike_big" if h == 5 else "spike_small")
    # Neck, head, jaw
    g.bone("neck1", "body", pivot=(0, 24, -18), rot=(-28, 0, 0))
    g.box("neck1", (-4, 20, -28), (8, 8, 10), sc, decals=hide(decal("down", dc_fill, color="belly")))
    g.box("neck1", (-0.5, 28, -26), (1, 3, 3), spike_mat, share="spike_tiny")
    g.bone("neck2", "neck1", pivot=(0, 24, -28), rot=(-14, 0, 0))
    g.box("neck2", (-3.5, 20.5, -37), (7, 7, 9), sc, decals=hide(decal("down", dc_fill, color="belly")))
    g.box("neck2", (-0.5, 27.5, -35), (1, 3, 3), spike_mat, share="spike_tiny")
    g.bone("head", "neck2", pivot=(0, 24, -37), rot=(36, 0, 0))
    eyes = decal("north", dc_face, eyes="slit", eye="eye", mouth="none", eye_row=1, gap=4)
    g.box("head", (-5, 20, -47), (10, 8, 10), sc, decals=hide(dorsal=0.4, flank=0.3) + [eyes])
    g.box("head", (-4, 20, -57), (8, 5, 10), sc,
          decals=[decal("north", dc_dots, color="nostril", every=3, offset=1), decal("down", dc_fill, color="belly")])
    g.box("head", (-4.5, 27, -47.5), (9, 1, 6), M("plates", "scale2"))
    g.bone("jaw", "head", pivot=(0, 20.5, -46))
    g.box("jaw", (-3.5, 18.5, -56), (7, 2, 10), M("plates", "belly"),
          decals=[decal("up", dc_dots, color="tooth", every=1)])
    # Horn styles
    if style == "frost":
        for k, (x, z, rz, rx) in enumerate(((-4, -42, 30, 35), (4, -42, -30, 35), (-2, -41, 12, 45), (2, -41, -12, 45),
                                            (0, -40, 0, 50))):
            g.box("head", (x - 0.5, 27, z), (1 if k > 1 else 2, 7 if k < 2 else 5, 1 if k > 1 else 2),
                  M("ice", "horn", glow=True), rot=(rx, 0, rz), pivot=(x, 27, z + 1), share=f"icehorn{min(k, 2)}")
        g.box("jaw", (-3, 14.5, -50), (6, 4, 1), M("hair", "beard"))
        g.box("jaw", (-2, 12.5, -48), (4, 3, 1), M("hair", "beard"))
    elif style == "infernal":
        for sx, s in ((-1, "r"), (1, "l")):
            g.bone(f"horn_{s}", "head", pivot=(sx * 4, 26, -41), rot=(10, 0, -sx * 30))
            g.box(f"horn_{s}", (sx * 4 - 1.5, 25, -41), (3, 3, 7), M("horn", "horn", tip_up=False), share="ihorn_a")
            g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 4, 26, -34), rot=(-70, 0, 0))
            g.box(f"horn_{s}2", (sx * 4 - 1, 25.5, -34), (2, 2, 6), M("horn", "horn", tip_up=False), share="ihorn_b")
            g.bone(f"horn_{s}3", f"horn_{s}2", pivot=(sx * 4, 26, -28), rot=(-60, 0, 0))
            g.box(f"horn_{s}3", (sx * 4 - 0.5, 25.5, -28), (1, 1, 4), M("horn", "horn", tip_up=False), share="ihorn_c")
    else:  # void
        for sx, s in ((-1, "r"), (1, "l")):
            g.bone(f"horn_{s}", "head", pivot=(sx * 3.5, 27, -41), rot=(32, -sx * 12, 0))
            g.box(f"horn_{s}", (sx * 3.5 - 1, 26, -41), (2, 2, 10), M("horn", "horn", tip_up=False), share="vhorn_a")
            g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 3.5, 27, -31), rot=(14, 0, 0))
            g.box(f"horn_{s}2", (sx * 3.5 - 0.5, 26.5, -31), (1, 1, 8), M("glow", "spike"), share="vhorn_b")
        g.box("head", (-5, 22, -47.1), (10, 0, 0), M("flat", "scale"))  # keeps UV atlas stable
    # Wings
    mem = M("membrane", "wing", vein="vein", stars="stars") if style == "void" else M("membrane", "wing", vein="vein")
    for sx, s in ((1, "l"), (-1, "r")):
        x0 = 8 if sx > 0 else -34
        g.bone(f"wing_{s}", "body", pivot=(sx * 8, 27, -8), rot=(0, 0, -sx * 12))
        g.box(f"wing_{s}", (x0, 26, -10), (26, 3, 4), sc, share="wing_arm", mirror=sx < 0)
        g.box(f"wing_{s}", (x0, 27, -6), (26, 0, 20), mem, share="wing_mem", mirror=sx < 0)
        x1 = 34 if sx > 0 else -58
        g.bone(f"wing_{s}_tip", f"wing_{s}", pivot=(sx * 34, 27, -8), rot=(0, 0, -sx * 10))
        g.box(f"wing_{s}_tip", (x1, 26.5, -9.5), (24, 2, 3), sc, share="wing_finger", mirror=sx < 0)
        g.box(f"wing_{s}_tip", (x1, 27, -6.5), (24, 0, 18), mem, share="wing_mem2", mirror=sx < 0)
        g.box(f"wing_{s}_tip", (x1 + (22 if sx > 0 else 0), 25.5, -11), (2, 2, 2), M("horn", "horn"), share="wing_claw")
    # Legs
    for sx, s in ((1, "l"), (-1, "r")):
        lx = 5 if sx > 0 else -11
        g.bone(f"leg_f{s}", "body", pivot=(sx * 7, 15, -12))
        g.box(f"leg_f{s}", (lx, 6, -15.5), (6, 9, 7), sc, share="leg_upper", mirror=sx < 0, decals=hide())
        g.box(f"leg_f{s}", (lx + 0.5, 0, -16), (5, 6, 6), sc, share="leg_lower", mirror=sx < 0)
        g.box(f"leg_f{s}", (lx + 0.5, 0, -19), (5, 1, 3), M("horn", "horn"), share="claws", mirror=sx < 0)
        g.bone(f"leg_b{s}", "body", pivot=(sx * 7, 16, 9))
        g.box(f"leg_b{s}", (lx - 0.5, 6, 5), (7, 10, 8), sc, share="leg_upper_b", mirror=sx < 0, decals=hide())
        g.box(f"leg_b{s}", (lx + 0.5, 0, 7), (5, 6, 6), sc, share="leg_lower", mirror=sx < 0)
        g.box(f"leg_b{s}", (lx + 0.5, 0, 4), (5, 1, 3), M("horn", "horn"), share="claws", mirror=sx < 0)
    # Tail
    segs = [(10, 10, 16), (8, 8, 16), (6, 6, 14), (4, 4, 12)]
    z = 14
    prev = "body"
    for i, (w, h, ln) in enumerate(segs):
        name = f"tail{i + 1}"
        g.bone(name, prev, pivot=(0, 21, z), rot=(6 if i == 0 else 3, 0, 0))
        g.box(name, (-w / 2.0, 21 - h / 2.0, z), (w, h, ln), sc, decals=hide(decal("down", dc_fill, color="belly")))
        g.box(name, (-0.5, 21 + h / 2.0, z + 3), (1, 3, 4), spike_mat, share="spike_tail")
        prev = name
        z += ln
    if style == "frost":
        g.box(prev, (-3, 19, z - 1), (6, 4, 6), M("ice", "spike", glow=True))
    elif style == "infernal":
        g.box(prev, (-2, 18, z - 1), (4, 6, 7), M("glow", "glowc"))
    else:
        g.box(prev, (-0.5, 17, z - 1), (1, 8, 8), M("glow", "spike"))
    return g


@register("frost_wyrm")
def model_frost_wyrm():
    g = dragon("frost_wyrm", "frost")
    pal = {"scale": "#8cc0e0", "scale2": "#2f5f92", "belly": "#e6f4fc", "horn": "#dff6ff", "spike": "#9ae8ff",
           "wing": "#5f9fd0", "vein": "#d8f2ff", "eye": "#40f0ff", "nostril": "#24486a", "tooth": "#ffffff",
           "beard": "#f4fbff"}
    return g, {"glacier": pal}


@register("infernal_wyrm")
def model_infernal_wyrm():
    g = dragon("infernal_wyrm", "infernal")
    pal = {"scale": "#2a1a18", "scale2": "#1a0e0e", "glowc": "#ff7a20", "belly": "#5a2a18", "horn": "#1c1418",
           "spike": "#24181c", "wing": "#4a1410", "vein": "#ff6a1a", "eye": "#ffcc30", "nostril": "#ff9a30",
           "tooth": "#f0e0c0"}
    return g, {"caldera": pal}


@register("void_drake")
def model_void_drake():
    g = dragon("void_drake", "void")
    pal = {"scale": "#2a1c3a", "scale2": "#120a1a", "belly": "#4a3066", "horn": "#2a1838", "spike": "#d050ff",
           "wing": "#120c1a", "vein": "#5a2a7a", "stars": "#f0b0ff", "eye": "#ff40ff", "nostril": "#c040ff",
           "tooth": "#e8e0f0"}
    return g, {"abyss": pal}


# ===========================================================================
# 12. CENTAUR — horse-bodied archers of the open steppe
# ===========================================================================
@register("centaur")
def model_centaur():
    g = Geo("centaur", 3, 3.2, 1.4)
    coat = M("fur", "coat")
    g.bone("root")
    g.bone("body", "root", pivot=(0, 17, 0))
    g.box("body", (-5, 12, -9), (10, 10, 21), coat)
    g.box("body", (-6, 17.5, -2), (12, 5, 9), M("cloth", "blanket", trim="trim", hem=1),
          decals=[decal("west", dc_emblem, color="trim", shape="sun"), decal("east", dc_emblem, color="trim", shape="sun")])
    for name, x, z in (("legFR", -3, -6), ("legFL", 3, -6), ("legBR", -3, 9), ("legBL", 3, 9)):
        g.bone(name, "body", pivot=(x, 12, z))
        g.box(name, (x - 1.5, 2, z - 1.5), (3, 10, 3), coat, share="horse_leg", mirror=x > 0)
        g.box(name, (x - 2, 0, z - 2), (4, 2, 4), M("horn", "hoof", tip_up=False), share="hoof", mirror=x > 0)
        g.box(name, (x - 1.5, 2, z - 1.5), (3, 3, 3), M("hair", "fetlock"), share="fetlock", mirror=x > 0)
    g.bone("tail1", "body", pivot=(0, 21, 12), rot=(32, 0, 0))
    g.box("tail1", (-1.5, 9, 12), (3, 12, 3), M("hair", "mane"))
    # Human torso rising from the horse's chest
    g.bone("torso", "body", pivot=(0, 22, -7))
    g.box("torso", (-4, 21, -9.5), (8, 11, 4), M("leather", "vest"),
          decals=[decal("north", dc_band, color="belt", rows=(-1,), buckle="trim"),
                  decal("north", dc_vstripe, color="belt", cols=[2])])
    g.bone("head", "torso", pivot=(0, 32, -7.5))
    g.box("head", (-4, 32, -11.5), (8, 8, 8), M("skin", "skin"),
          decals=[decal("north", dc_face, eyes="human", eye="eye", brow="mane", mouth="line", mouth_c="lip",
                        eye_row=4, mouth_row=6, marks=[("stripe_cheeks", "paint")])])
    g.bone("hair", "head", pivot=(0, 40, -7.5))
    g.box("hair", (-5, 39, -12.5), (10, 2, 10), M("hair", "mane"))
    g.box("hair", (-5, 27, -3.5), (10, 12, 2), M("hair", "mane"))
    g.box("hair", (-1.5, 41, -9), (3, 1, 8), M("feather", "fletch"))
    g.bone("rightArm", "torso", pivot=(-5.5, 30, -7.5))
    g.box("rightArm", (-7, 20, -9), (3, 12, 3), M("skin", "skin"), share="carm",
          decals=[decal("north", dc_band, color="belt", rows=(-1, -2, -3))])
    g.bone("leftArm", "torso", pivot=(5.5, 30, -7.5))
    g.box("leftArm", (4, 20, -9), (3, 12, 3), M("skin", "skin"), share="carm", mirror=True)
    g.box("rightArm", (-8, 29, -10), (5, 3, 5), M("leather", "belt"), share="cpaul")
    g.box("leftArm", (3, 29, -10), (5, 3, 5), M("leather", "belt"), share="cpaul", mirror=True)
    bow(g, "leftArm", (5.5, 20, -7.5), M("wood", "bowwood"), M("flat", "string"), limb=8, z_front=-11)
    g.bone("quiver", "body", pivot=(5, 18, 0))
    g.box("quiver", (5, 13, -3), (2, 9, 3), M("leather", "belt"), rot=(-25, 0, 0))
    g.box("quiver", (5.5, 21, -1), (1, 3, 2), M("feather", "fletch"), rot=(-25, 0, 0), pivot=(6, 17.5, -1.5))
    base = {"trim": "#d8b048", "vest": "#7a5232", "belt": "#4a321e", "lip": "#9a5a4a", "bowwood": "#7a5430",
            "string": "#e8e0c8", "fletch": "#f0ece0", "eye": "#3a2a1a", "sclera": "#f4f4ee", "hoof": "#3a3230",
            "paint": "#b03020"}
    variants = {
        "chestnut": {**base, "coat": "#8a4a22", "mane": "#3a2214", "fetlock": "#f0e8d8", "skin": "#c88a5a",
                     "blanket": "#2a5a8a"},
        "dapple": {**base, "coat": "#9c9ea4", "mane": "#e8e8e8", "fetlock": "#5a5a60", "skin": "#f0c8a0",
                   "blanket": "#8a2a2a", "paint": "#3050b0"},
        "midnight": {**base, "coat": "#2a2426", "mane": "#141012", "fetlock": "#e8e4dc", "skin": "#8a5a3a",
                     "blanket": "#b08a2a", "trim": "#e8e0c8"},
        "palomino": {**base, "coat": "#d8a850", "mane": "#f4ead0", "fetlock": "#f8f4e8", "skin": "#e0b080",
                     "blanket": "#3a7a3a"},
    }
    return g, variants


# ===========================================================================
# 13. MINOTAUR — the labyrinth's horned brute with a great labrys
# ===========================================================================
@register("minotaur")
def model_minotaur():
    g = Geo("minotaur", 4, 3.6, 1.6)
    fur = M("fur", "fur")
    a = humanoid(
        g,
        leg=(6, 16, 6), body=(14, 15, 8), head=(10, 9, 9), arm=(5, 16, 5),
        mats={"leg": fur, "body": M("skin", "hide"), "head": fur, "arm": M("skin", "hide")},
        leg_gap=2, body_rot=(8, 0, 0),
        head_decals=[decal("north", dc_face, eyes="beast", eye="eye", mouth="none", eye_row=3, gap=4)],
        body_decals=[decal("north", dc_band, color="belt", rows=(-1, -2), buckle="gold"),
                     decal("north", dc_vstripe, color="scar", cols=[4])],
        arm_decals=[decal("north", dc_band, color="belt", rows=(-1, -2, -3))],
    )
    g.box("rightLeg", (-8.5, 0, -3.5), (6, 3, 7), M("horn", "hoof", tip_up=False), share="hoof")
    g.box("leftLeg", (2.5, 0, -3.5), (6, 3, 7), M("horn", "hoof", tip_up=False), share="hoof", mirror=True)
    g.box("body", (-5, 10, -4.5), (10, 7, 1), M("leather", "belt"))
    g.box("body", (-8, 27, -5), (16, 5, 10), fur)
    hy0 = a["head_y0"]
    g.box("head", (-4, hy0, -9.5), (8, 5, 5), M("skin", "muzzle"),
          decals=[decal("north", dc_dots, color="nostril", every=2, offset=3)])
    g.box("head", (-2, hy0 - 1.5, -10), (4, 2, 0), M("gold", "gold"))
    for sx, s in ((-1, "r"), (1, "l")):
        g.bone(f"horn_{s}", "head", pivot=(sx * 5, hy0 + 7, 0), rot=(0, 0, sx * 8))
        g.box(f"horn_{s}", (sx * 5 + (-6 if sx < 0 else 0), hy0 + 6, -1.5), (6, 3, 3), M("horn", "horn", tip_up=False),
              share="mhorn_a", mirror=sx > 0)
        g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 11, hy0 + 7.5, 0), rot=(28, 0, sx * 18))
        g.box(f"horn_{s}2", (sx * 11 - 1, hy0 + 6.5, -1), (2, 7, 2), M("horn", "horn"), share="mhorn_b")
        g.box(f"horn_{s}2", (sx * 11 - 0.5, hy0 + 13.5, -0.5), (1, 3, 1), M("horn", "horntip"), share="mhorn_c")
        g.box("head", (sx * 5 + (-3 if sx < 0 else 0), hy0 + 4, -1), (3, 2, 1), fur, share="mear", mirror=sx > 0)
    tail(g, "body", (0, 18, 4), [(2, 2, 6), (2, 2, 6)], fur, droop=55, curl=10, tip=(4, 4, 4, M("hair", "tuft")))
    # The great labrys
    hx, hy, _ = a["rhand"]
    g.bone("labrys", "rightArm", pivot=(hx, hy + 1, 0))
    g.box("labrys", (hx - 1, hy, -24), (2, 2, 27), M("wood", "haft"))
    g.box("labrys", (hx - 0.5, hy + 2, -24), (1, 7, 7), M("blade", "blade"))
    g.box("labrys", (hx - 0.5, hy - 7, -24), (1, 7, 7), M("blade", "blade"))
    g.box("labrys", (hx - 1.5, hy - 0.5, -22), (3, 3, 3), M("gold", "gold"))
    base = {"belt": "#3a2a1a", "gold": "#d8a830", "haft": "#5a3a22", "blade": "#c8ccd4", "hoof": "#2a2420",
            "horn": "#e8dcc0", "horntip": "#3a3028", "nostril": "#1a1010", "scar": "#c87a6a", "eye": "#ff3020"}
    variants = {
        "black": {**base, "fur": "#2b2522", "hide": "#4a3e38", "muzzle": "#5a4a44", "tuft": "#1a1412"},
        "auburn": {**base, "fur": "#6e3a22", "hide": "#8a5a40", "muzzle": "#a87a60", "tuft": "#3a1a0e"},
        "ashen": {**base, "fur": "#8a8682", "hide": "#a8a098", "muzzle": "#c8c0b8", "tuft": "#4a4644",
                  "eye": "#ffb020"},
    }
    return g, variants


# ===========================================================================
# 14. LIVING GARGOYLE — winged stone sentinels
# ===========================================================================
@register("gargoyle")
def model_gargoyle():
    g = Geo("gargoyle", 4.5, 2.6, 1.0)
    stone = M("stone", "stone", moss="moss")
    a = humanoid(
        g,
        leg=(4, 10, 4), body=(9, 10, 6), head=(8, 7, 8), arm=(4, 13, 4),
        mats={"leg": stone, "body": stone, "head": stone, "arm": stone},
        leg_gap=1, body_rot=(22, 0, 0),
        head_decals=[decal("north", dc_face, eyes="glow", eye="eye", mouth="fangs", mouth_c="maw", teeth="fang",
                           eye_row=2, mouth_row=5, gap=2)],
        body_decals=[decal("north", dc_emblem, color="rune", shape="skull", accent="glow")],
        arm_decals=[decal("north", dc_band, color="crack", rows=(4,))],
    )
    g.box("rightLeg", (-4.5, 0, -5), (4, 2, 6), stone, share="gfoot")
    g.box("leftLeg", (0.5, 0, -5), (4, 2, 6), stone, share="gfoot", mirror=True)
    g.box("rightArm", (-9.5, 7, -3), (4, 2, 2), M("horn", "claw", tip_up=False), share="gclaw")
    g.box("leftArm", (4.5, 7, -3), (4, 2, 2), M("horn", "claw", tip_up=False), share="gclaw", mirror=True)
    hy0, top = a["head_y0"], a["head_top"]
    g.box("head", (-4, hy0 + 4, -5), (8, 2, 1), stone)
    g.box("head", (-2.5, hy0, -6), (5, 3, 2), stone, decals=[decal("north", dc_dots, color="maw", every=2)])
    for sx, s in ((-1, "r"), (1, "l")):
        g.bone(f"horn_{s}", "head", pivot=(sx * 3, top, 1), rot=(-30, 0, -sx * 20))
        g.box(f"horn_{s}", (sx * 3 - 1, top - 1, 0), (2, 5, 2), M("horn", "horn"), share="ghorn_a")
        g.bone(f"horn_{s}2", f"horn_{s}", pivot=(sx * 3, top + 4, 1), rot=(-45, 0, 0))
        g.box(f"horn_{s}2", (sx * 3 - 0.5, top + 4, 0.5), (1, 4, 1), M("horn", "horn"), share="ghorn_b")
        g.box("head", (sx * 4 + (-2 if sx < 0 else 0), hy0 + 4, 0), (2, 3, 1), stone, rot=(0, -sx * 30, -sx * 20),
              pivot=(sx * 4, hy0 + 5, 0.5), share="gear", mirror=sx > 0)
    for sx, s in ((-1, "r"), (1, "l")):
        x0 = -17 if sx < 0 else 3
        g.bone(f"wing_{s}", "body", pivot=(sx * 3, 19, 3), rot=(0, -sx * 20, -sx * 10))
        g.box(f"wing_{s}", (x0, 18, 2), (14, 2, 2), stone, share="gwing_arm", mirror=sx > 0)
        g.box(f"wing_{s}", (x0, 6, 3), (14, 12, 0), M("membrane", "wing", vein="stone"), share="gwing_mem", mirror=sx > 0)
        g.box(f"wing_{s}", ((x0 if sx < 0 else x0 + 12), 20, 2), (2, 3, 2), M("horn", "claw"), share="gwing_claw")
    tail(g, "body", (0, 11, 3), [(2, 2, 5), (2, 2, 5), (1, 1, 5)], stone, droop=40, curl=14,
         tip=(3, 1, 3, M("horn", "claw")))
    base = {"rune": "#2a2a30", "glow": "#ff8a20", "crack": "#3a3a40", "claw": "#2a2a2e", "horn": "#4a4a50",
            "maw": "#140e0e", "fang": "#d8d4c8"}
    variants = {
        "granite": {**base, "stone": "#8a8a8e", "moss": "#5a7a3a", "eye": "#ff8a20", "wing": "#6a6a70"},
        "basalt": {**base, "stone": "#3e3c44", "moss": "#7a2a20", "eye": "#ff3a20", "wing": "#2e2c34",
                   "horn": "#24222a", "glow": "#ff4020"},
        "sandstone": {**base, "stone": "#c8b080", "moss": "#8a9a4a", "eye": "#40e0ff", "wing": "#a89060",
                      "horn": "#8a7448", "glow": "#40e0ff"},
    }
    return g, variants


# ===========================================================================
# 15. GIANT SNAKE — jungle pythons, desert cobras, swamp vipers, cave serpents
# ===========================================================================
@register("giant_snake")
def model_giant_snake():
    g = Geo("giant_snake", 3.5, 2, 0.4)
    g.render_scale = 1.25
    sc = M("scales", "scale")

    def segdec():
        return [decal("up", dc_diamonds, color="pattern", period=4), decal("down", dc_fill, color="belly"),
                decal("down", dc_band, color="pattern", rows=(0, 3, 6))]

    g.bone("root")
    g.bone("body", "root", pivot=(0, 2.5, -4), rot=(-10, 0, 0))
    g.box("body", (-3, 0, -4), (6, 5, 8), sc, decals=segdec())
    g.bone("head", "body", pivot=(0, 3, -4), rot=(10, 0, 0))
    g.box("head", (-3.5, 1, -12), (7, 5, 8), sc,
          decals=[decal("up", dc_diamonds, color="pattern", period=3),
                  decal("west", dc_snake_eye, eye="eye", row=1, col=5),
                  decal("east", dc_snake_eye, eye="eye", row=1, col=1)])
    g.box("head", (-2.5, 1.5, -15), (5, 3, 3), sc, decals=[decal("north", dc_dots, color="nostril", every=1, offset=1)])
    g.box("head", (-2, 0, -14.5), (1, 2, 1), M("bone", "fang"), share="fang")
    g.box("head", (1, 0, -14.5), (1, 2, 1), M("bone", "fang"), share="fang", mirror=True)
    g.bone("jaw", "head", pivot=(0, 1.5, -5))
    g.box("jaw", (-3, 0, -15), (6, 1, 10), M("plates", "belly"))
    g.bone("tongue", "jaw", pivot=(0, 1, -15))
    g.box("tongue", (-0.5, 1, -19), (1, 0, 4), M("flat", "tongue"))
    g.box("tongue", (-1.5, 1, -20), (3, 0, 1), M("flat", "tongue"))
    g.bone("hood", "body", pivot=(0, 3, -2))
    g.box("hood", (-7, 0, -1.5), (14, 10, 0), M("scales", "pattern"),
          decals=[decal("north", dc_emblem, color="belly", shape="diamond"), decal("south", dc_fill, color="belly")])
    segs = [(6, 5, 9), (6, 5, 9), (5, 4, 9), (5, 4, 9), (4, 3, 9), (3, 3, 8), (2, 2, 7)]
    z = 4
    prev = "body"
    for i, (w, h, ln) in enumerate(segs):
        name = f"seg{i + 1}"
        g.bone(name, prev, pivot=(0, h / 2.0, z))
        g.box(name, (-w / 2.0, 0, z), (w, h, ln), sc, decals=segdec())
        prev = name
        z += ln
    g.box(prev, (-1, 0, z), (2, 2, 3), M("horn", "rattle", tip_up=False))
    g.loadouts = {"python": ["hood"], "cobra": [], "viper": ["hood"], "serpent": ["hood"]}
    variants = {
        "python": {"scale": "#4a7a2a", "pattern": "#c8b030", "belly": "#d8d090", "eye": "#ffd020",
                   "nostril": "#1a2a10", "fang": "#f0ece0", "tongue": "#c02040", "rattle": "#3a4a1a"},
        "cobra": {"scale": "#b08a50", "pattern": "#5a3a20", "belly": "#e8d8a8", "eye": "#ff6020",
                  "nostril": "#2a1a10", "fang": "#ffffff", "tongue": "#202020", "rattle": "#8a6a3a"},
        "viper": {"scale": "#3a4a2a", "pattern": "#14140e", "belly": "#8a8a5a", "eye": "#a0ff40",
                  "nostril": "#0a0a06", "fang": "#e8ffe0", "tongue": "#802060", "rattle": "#2a2a1a"},
        "serpent": {"scale": "#2a5a5a", "pattern": "#e070a0", "belly": "#a0d0c0", "eye": "#ff40ff",
                    "nostril": "#0a2020", "fang": "#ffffff", "tongue": "#40e0ff", "rattle": "#e070a0"},
    }
    return g, variants


# ===========================================================================
# 16. HARPY — winged, taloned shriekers of the high cliffs
# ===========================================================================
@register("harpy")
def model_harpy():
    g = Geo("harpy", 5, 2.4, 1.0)
    feather = M("feather", "feather", tip="tip")
    g.bone("root")
    for sx, s in ((-1, "rightLeg"), (1, "leftLeg")):
        x = sx * 2
        g.bone(s, "root", pivot=(x, 12, 0))
        g.box(s, (x - 1.5, 7, -2), (3, 5, 4), feather, share="thigh", mirror=sx > 0)
        g.box(s, (x - 1, 2, -1), (2, 5, 2), M("scales", "talon"), share="shin", mirror=sx > 0)
        g.box(s, (x - 1.5, 0, -3.5), (3, 2, 5), M("horn", "claw", tip_up=False), share="talon", mirror=sx > 0)
    g.bone("body", "root", pivot=(0, 12, 0))
    g.box("body", (-3, 12, -2), (6, 10, 4), feather,
          decals=[decal("north", dc_band, color="wrap", rows=(1, 2, 3)), decal("north", dc_band, color="gold", rows=(0,))])
    g.bone("head", "body", pivot=(0, 22, 0))
    g.box("head", (-3.5, 22, -3.5), (7, 7, 7), M("skin", "skin"),
          decals=[decal("north", dc_face, eyes="beast", eye="eye", brow="hair", mouth="fangs", mouth_c="lip",
                        teeth="fang", eye_row=3, mouth_row=5)])
    g.bone("hair", "head", pivot=(0, 29, 0))
    g.box("hair", (-4.5, 28, -4.5), (9, 2, 9), M("hair", "hair"))
    g.box("hair", (-4.5, 21, 3.5), (9, 8, 2), M("hair", "hair"))
    for k, rx in enumerate((-35, -15, 10)):
        g.box("hair", (-0.5 + (k - 1) * 2, 29, 1), (1, 5, 1), M("feather", "feather", tip="tip"),
              rot=(rx, 0, (k - 1) * -15), pivot=((k - 1) * 2, 29, 1.5), share="crest")
    for sx, s in ((-1, "r"), (1, "l")):
        arm = "rightArm" if sx < 0 else "leftArm"
        x0 = -15 if sx < 0 else 3
        g.bone(arm, "body", pivot=(sx * 3, 21, 0), rot=(0, 0, -sx * 10))
        g.box(arm, (x0, 20, -1.5), (12, 2, 3), feather, share="warm", mirror=sx > 0)
        g.box(arm, (x0, 9, 0.5), (12, 11, 0), M("feather", "feather", tip="tip"), share="wplane", mirror=sx > 0)
        x1 = -25 if sx < 0 else 15
        g.bone(f"wing_{s}_tip", arm, pivot=(sx * 15, 21, 0), rot=(0, 0, -sx * 8))
        g.box(f"wing_{s}_tip", (x1, 20.5, -1), (10, 1, 2), feather, share="wtip", mirror=sx > 0)
        g.box(f"wing_{s}_tip", (x1, 7.5, 0.5), (10, 13, 0), M("feather", "feather", tip="tip"), share="wtplane",
              mirror=sx > 0)
    g.bone("tail1", "body", pivot=(0, 13, 2), rot=(20, 0, 0))
    g.box("tail1", (-3.5, 13, 2), (7, 0, 8), M("feather", "feather", tip="tip"))
    base = {"claw": "#2a2420", "talon": "#c8a040", "gold": "#e0b840", "lip": "#6a3030", "fang": "#ffffff"}
    variants = {
        "storm": {**base, "feather": "#6a7080", "tip": "#e8e8f0", "skin": "#e0c0a0", "hair": "#2a2a3a",
                  "eye": "#ffd040", "wrap": "#3a4a6a"},
        "sunset": {**base, "feather": "#a04a24", "tip": "#f0c060", "skin": "#c89070", "hair": "#6a1a10",
                   "eye": "#ffe060", "wrap": "#5a2a14"},
        "raven": {**base, "feather": "#24202c", "tip": "#6a4a9a", "skin": "#d8c8c0", "hair": "#120e16",
                  "eye": "#ff3030", "wrap": "#4a1a2a"},
    }
    return g, variants


# ===========================================================================
# 17. TREANT — towering walking trees, guardians of old forests
# ===========================================================================
@register("treant")
def model_treant():
    g = Geo("treant", 5, 5.5, 2.2, min_tex=128)
    bark = M("bark", "bark")
    a = humanoid(
        g,
        leg=(7, 18, 7), body=(14, 22, 10), head=(12, 11, 10), arm=(5, 22, 5),
        mats={"leg": bark, "body": bark, "head": bark, "arm": bark},
        leg_gap=2,
        head_decals=[decal("north", dc_face, eyes="hollow", eye="eye", mouth="grin", mouth_c="hollowc", teeth="hollowc",
                           eye_row=4, mouth_row=8, gap=4)],
        body_decals=[decal("up", dc_dots, color="moss", every=1), decal("north", dc_emblem, color="hollowc", shape="leaf",
                                                                        accent="glow", dy=-3)],
        arm_decals=[decal("up", dc_dots, color="moss", every=1)],
    )
    g.cutout_bones = ["canopy", "clumps"]
    g.box("rightLeg", (-10, 0, -5), (10, 3, 10), M("bark", "root"), share="rootfoot")
    g.box("leftLeg", (0, 0, -5), (10, 3, 10), M("bark", "root"), share="rootfoot", mirror=True)
    hy0 = a["head_y0"]
    g.box("head", (-6, hy0 + 6, -6), (12, 2, 1), bark)
    g.box("head", (-1, hy0 + 3, -7), (2, 3, 2), bark)
    for k, x in enumerate((-11, -9.5, -8)):
        g.box("rightArm", (x, 12, -2 + k), (1, 6, 1), M("bark", "root"), share=f"twig{k}")
        g.box("leftArm", (-x - 1, 12, -2 + k), (1, 6, 1), M("bark", "root"), share=f"twig{k}", mirror=True)
    g.bone("canopy", "head", pivot=(0, hy0 + 11, 0))
    leaves = M("leaves", "leaf", holes=True, flower="bloom")
    g.box("canopy", (-14, hy0 + 9, -12), (28, 11, 24), leaves)
    g.box("canopy", (-9, hy0 + 20, -8), (18, 6, 16), leaves)
    g.box("canopy", (-1, hy0 + 8, -1), (2, 6, 2), bark)
    g.bone("clumps", "body", pivot=(0, 40, 0))
    g.box("clumps", (-12, 30, -4), (2, 9, 2), bark, rot=(0, 0, 30), pivot=(-7, 36, -3), share="branch")
    g.box("clumps", (10, 30, 2), (2, 9, 2), bark, rot=(0, 0, -30), pivot=(7, 36, 3), share="branch", mirror=True)
    g.box("clumps", (-18, 36, -6), (7, 6, 7), leaves, share="clump")
    g.box("clumps", (11, 36, 0), (7, 6, 7), leaves, share="clump", mirror=True)
    g.box("body", (3, 40, -2), (3, 1, 3), M("skin", "mushroom"), decals=[decal("up", dc_dots, color="mushspot", every=1)])
    g.box("body", (4, 39, -1), (1, 1, 1), M("flat", "mushstem"))
    base = {"eye": "#ffb030", "hollowc": "#1a1008", "glow": "#ffcf50", "mushroom": "#c02a20", "mushspot": "#f0e8e0",
            "mushstem": "#e8dcc8"}
    variants = {
        "oak": {**base, "bark": "#5a3e24", "root": "#4a3220", "leaf": "#3e7a2a", "moss": "#5a9a34", "bloom": "#c82a20"},
        "birch": {**base, "bark": "#d8d4c8", "root": "#8a8478", "leaf": "#7aa83a", "moss": "#8ab84a",
                  "bloom": "#f0e050", "hollowc": "#2a2420"},
        "autumn": {**base, "bark": "#4a3020", "root": "#3a2418", "leaf": "#c86a20", "moss": "#8a7a30",
                   "bloom": "#8a2010"},
        "blossom": {**base, "bark": "#3a2a24", "root": "#2a1e1a", "leaf": "#e8a0c0", "moss": "#6a9a4a",
                    "bloom": "#fff4f8", "eye": "#ff80c0", "glow": "#ffb0d8"},
    }
    return g, variants
