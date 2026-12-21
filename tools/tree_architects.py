#!/usr/bin/env python3
"""Tree architects: parameterised growth models that turn a species recipe into voxels.

Each architect draws one silhouette family (broadleaf crowns, whorled conifers, palms,
parasols, bottle trunks, buttressed emergents, banyans, strangler figs, mangroves, gnarled
windswept trees, snags, giant mushrooms and Joshua trees). Species in ``tree_species.py``
are recipes for these architects plus decoration passes.
"""

from __future__ import annotations

import math

from tree_kit import BRANCH, DECOR, LEAF, MUSHROOM_STEM, NS, TRUNK, WOODS, Tree, lerp, polar, smooth


def WOODS_LOG(wood: str) -> str:
    return WOODS[wood][0]
from gen_structures import NBTByte, NBTInt


def spine_at(spine, y: float):
    y = int(round(y))
    lo, hi = spine[0][0], spine[-1][0]
    y = max(lo, min(hi, y))
    return spine[y - lo]


def _lean(t: Tree, amount: float):
    a = t.rng.random() * 6.283
    return (math.cos(a) * amount, math.sin(a) * amount)


# ======================================================================================
# Broadleaf crowns
# ======================================================================================

def crown(t: Tree, sp, wood: str, leaves, accent, accent_p: float, H: float, *, shape: str = "dome",
          crown_w: float = 0.42, crown_h: float = 0.3, crown_y: float = 0.66, limbs: int = 7,
          fork=(0.42, 0.68), limb_r: float = 0.85, puff: float = 0.45, sub: int = 2, top: bool = True,
          squash: float = 0.72, edge: float = 0.3, scale: float = 1.0, a0: float | None = None,
          arc: float = 0.25) -> None:
    """Grow limbs from a trunk spine out to an ellipsoidal crown shell, each ending in a cloud."""
    rng = t.rng
    top_y, tx, tz, _ = sp[-1]
    Rw = H * crown_w * scale * t.fit
    Rh = H * crown_h * scale
    C = (tx, H * crown_y, tz)
    a0 = rng.random() * 6.283 if a0 is None else a0
    for i in range(limbs):
        a = a0 + i * 6.283 / limbs + rng.uniform(-0.32, 0.32)
        s = spine_at(sp, H * rng.uniform(*fork))
        start = (s[1], s[0], s[2])
        if shape == "vase":
            f, dy = rng.uniform(0.72, 0.96), rng.uniform(0.05, 0.6)
        elif shape == "oval":
            f, dy = rng.uniform(0.5, 0.85), rng.uniform(-0.4, 0.62)
        elif shape == "column":
            f, dy = rng.uniform(0.35, 0.72), rng.uniform(-0.62, 0.72)
        elif shape == "wide":
            f, dy = rng.uniform(0.75, 0.98), rng.uniform(-0.45, 0.12)
        elif shape == "umbrella":
            f, dy = rng.uniform(0.7, 0.98), rng.uniform(-0.15, 0.25)
        else:
            f, dy = rng.uniform(0.6, 0.92), rng.uniform(-0.22, 0.5)
        end = (C[0] + math.cos(a) * Rw * f, max(C[1] + dy * Rh, start[1] + 1.5), C[2] + math.sin(a) * Rw * f)
        if shape == "vase":
            ctrl = (lerp(start[0], end[0], 0.22), lerp(start[1], end[1], 0.85), lerp(start[2], end[2], 0.22))
        elif shape == "umbrella":
            ctrl = (lerp(start[0], end[0], 0.35), end[1] + 1.0, lerp(start[2], end[2], 0.35))
        else:
            ctrl = (lerp(start[0], end[0], 0.5), lerp(start[1], end[1], 0.5) + Rh * arc, lerp(start[2], end[2], 0.5))
        pts = t.limb(start, end, min(limb_r, max(0.5, s[3] * 0.85)), 0.45, wood, ctrl=ctrl)
        pr = Rw * puff * rng.uniform(0.85, 1.15)
        t.cloud(end, pr, leaves, accent, accent_p, squash=squash, edge=edge)
        for k in range(sub):
            p = pts[int(len(pts) * rng.uniform(0.45, 0.8))]
            side = a + (1 if k % 2 == 0 else -1) * rng.uniform(0.6, 1.25)
            L = Rw * rng.uniform(0.28, 0.45)
            q = (p[0] + math.cos(side) * L, p[1] + rng.uniform(0.5, 2.5), p[2] + math.sin(side) * L)
            t.limb(p, q, 0.45, 0.45, wood)
            t.cloud(q, pr * rng.uniform(0.6, 0.8), leaves, accent, accent_p, squash=squash, edge=edge)
    if top:
        t.cloud((C[0], C[1] + Rh * 0.6, C[2]), Rw * puff * 1.05, leaves, accent, accent_p, squash=squash, edge=edge)


def broadleaf(t: Tree, *, wood: str, leaves, accent=None, accent_p: float = 0.0, height: int = 30,
              trunk_r=(1.1, 0.55), flare: float = 0.9, flare_h: float = 2.5, lean: float = 0.0,
              wiggle: float = 0.25, twin: float = 0.0, trunks: int = 1, roots: int = 0,
              root_reach: float = 3.0, root_h: float = 2.2, hollow: int = 0, **cw) -> list:
    """Oaks, elms, lindens, beeches, maples, blossom trees: trunk(s) + limb-and-cloud crown."""
    rng = t.rng
    H = height
    crown_y = cw.get("crown_y", 0.66)
    crown_h = cw.get("crown_h", 0.3)
    trunk_top = int(H * min(0.95, crown_y + crown_h * 0.35))
    spines = []
    n = max(trunks, 2 if twin > 0 else 1)
    if n > 1:
        ta = rng.random() * 6.283
        spread = twin if twin > 0 else 0.6
        for i in range(n):
            a = ta + i * 6.283 / n
            off = polar(a, 0.6 + 0.25 * n)
            lv = polar(a, spread * H * 0.17 * t.fit)
            h = int(trunk_top * rng.uniform(0.86, 1.0))
            spines.append(t.trunk(h, trunk_r[0], trunk_r[1], wood, base=off, lean=lv, flare=flare,
                                  flare_h=flare_h, wiggle=wiggle))
    else:
        spines.append(t.trunk(trunk_top, trunk_r[0], trunk_r[1], wood, lean=_lean(t, lean),
                              flare=flare, flare_h=flare_h, wiggle=wiggle))
    if roots:
        t.roots(roots, root_reach, root_h, wood, base_r=trunk_r[0])
    if hollow:
        _hollow_base(t, spines[0], hollow)
    scale = 1.0 if n == 1 else 0.82
    limbs = cw.pop("limbs", 7)
    for sp in spines:
        crown(t, sp, wood, leaves, accent, accent_p, H, limbs=limbs if n == 1 else max(4, int(limbs * 0.7)),
              scale=scale, **cw)
    return spines


def _hollow_base(t: Tree, sp, height: int) -> None:
    """Hollow out the lower trunk and open a doorway (a walk-in elder tree)."""
    y0, cx, cz, r = sp[0]
    inner = max(0.6, r - 1.2)
    for y in range(0, height + 1):
        _, cx, cz, r = spine_at(sp, y)
        inner = max(0.6, r - 1.15)
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            for z in range(int(cz - r - 1), int(cz + r + 2)):
                if (x - cx) ** 2 + (z - cz) ** 2 <= inner * inner + 0.3:
                    t.drop(x, y, z)
    # doorway on +x side
    _, cx, cz, r = sp[0]
    for y in range(0, min(height, 3)):
        for x in range(int(round(cx)), int(round(cx + r)) + 2):
            t.drop(x, y, int(round(cz)))
    # lantern hanging inside the hollow
    t.put(int(round(cx)), height, int(round(cz)), "minecraft:lantern", {"hanging": NBTByte(1)}, DECOR, force=True)
    t.bark(int(round(cx)), height + 1, int(round(cz)), t.wood, TRUNK)


# ======================================================================================
# Conifers
# ======================================================================================

def _profile(kind: str, u: float) -> float:
    u = max(0.0, min(1.0, u))
    if kind == "spire":
        return (1 - u) ** 1.35
    if kind == "column":
        return math.sqrt(max(0.0, 1 - u ** 4)) * (1 - 0.15 * u)
    if kind == "ovoid":
        return math.sin(math.pi * min(1.0, 0.14 + u * 0.9)) ** 0.75
    if kind == "flat_top":
        return min(1.0, (1 - u) * 1.6) * (0.75 + 0.25 * u)
    return (1 - u) ** 0.95


def conifer(t: Tree, *, wood: str, leaves, accent=None, accent_p: float = 0.0, height: int = 36,
            trunk_r=(1.0, 0.45), flare: float = 0.8, base: float = 0.24, radius: float = 6.0,
            profile: str = "cone", tier: int = 3, tier_depth: float = 0.45, branches: int = 7,
            skirt: float = 0.5, spire: int = 3, lean: float = 0.0, jag: float = 0.85,
            sparse: float = 0.0, bare_top: int = 0, top_wood: str | None = None, wiggle: float = 0.15,
            roots: int = 0, root_reach: float = 3.0, root_h: float = 2.5, base_xz=(0.0, 0.0),
            lean_vec=None, flare_h: float = 2.5) -> list:
    """Spruces, firs, redwoods, sequoias, larches, hemlocks: whorled tiers on a straight bole."""
    rng = t.rng
    H = height
    sp = t.trunk(H - 1, trunk_r[0], trunk_r[1], wood, base=base_xz, lean=lean_vec or _lean(t, lean),
                 flare=flare, flare_h=flare_h, wiggle=wiggle)
    if roots:
        t.roots(roots, root_reach, root_h, wood, base_r=trunk_r[0], center=base_xz)
    yb = int(H * base)
    leaf_top = H - 1 - bare_top
    span = max(1, leaf_top - yb)
    layer = 0
    for y in range(yb, leaf_top + 1):
        u = (y - yb) / span
        R = radius * t.fit * _profile(profile, u) + 0.6
        ph = ((y - yb) % tier) / tier
        Rl = R * (1.0 - tier_depth * ph)
        whorl = (y - yb) % tier == 0
        if whorl:
            layer += 1
        th = layer * 2.39996
        _, cx, cz, tr = spine_at(sp, y)
        for x in range(int(cx - Rl - 2), int(cx + Rl + 3)):
            for z in range(int(cz - Rl - 2), int(cz + Rl + 3)):
                dx, dz = x - cx, z - cz
                d = math.hypot(dx, dz)
                if d > Rl + 0.5:
                    continue
                c = 0.5 + 0.5 * math.cos(branches * (math.atan2(dz, dx) - th))
                Re = Rl * (1 - jag * 0.42 * (1 - c))
                if d > Re:
                    continue
                if Re > 4.2 and 1.8 < d < Re - 2.3:
                    continue  # hollow interior, only the needle shell shows
                if sparse and d > 1.5 and rng.random() < sparse * (0.4 + 0.6 * (1 - c)):
                    continue
                if d > Re - 0.8 and rng.random() < 0.18:
                    continue
                t.leaf(x, y, z, t.pick(leaves, accent, accent_p))
                if whorl and skirt and d > Re * 0.7 and rng.random() < skirt:
                    t.leaf(x, y - 1, z, t.pick(leaves, accent, accent_p))
        if whorl and Rl >= 2.6:
            for b in range(branches):
                a = th + b * 6.283 / branches
                L = Rl * rng.uniform(0.45, 0.62)
                steps = int(L)
                for k in range(1, steps + 1):
                    bx = cx + math.cos(a) * (tr + k * 0.95)
                    bz = cz + math.sin(a) * (tr + k * 0.95)
                    by = y - (1 if k > steps * 0.7 and Rl > 4 else 0)
                    ax = "x" if abs(math.cos(a)) > abs(math.sin(a)) else "z"
                    t.log(int(round(bx)), by, int(round(bz)), wood, ax, BRANCH)
    _, cx, cz, _ = sp[-1]
    tx, tz = int(round(cx)), int(round(cz))
    if bare_top:
        tw = top_wood or wood
        for y in range(leaf_top + 1, H):
            t.put(tx, y, tz, WOODS_LOG(tw), {"pillar_axis": "y"}, TRUNK, force=True)
        # a couple of dead spikes
        for _ in range(2):
            a = rng.random() * 6.283
            y = rng.randint(leaf_top + 1, H - 1)
            t.limb((tx, y, tz), (tx + math.cos(a) * 3, y + 1.5, tz + math.sin(a) * 3), 0.45, 0.45, tw)
    else:
        for y in range(H - 1, H + spire):
            t.leaf(tx, y, tz, t.pick(leaves, accent, accent_p), force=True)
        for ox, oz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            t.leaf(tx + ox, H - 1, tz + oz, t.pick(leaves, accent, accent_p))
    return [sp]


def twin_conifer(t: Tree, *, height: int = 36, spread: float = 1.3, **kw) -> list:
    """Two conifers sharing one root plate, the second a little shorter."""
    a = t.rng.random() * 6.283
    out = []
    for i, (sg, hf) in enumerate(((1, 1.0), (-1, t.rng.uniform(0.72, 0.86)))):
        base = polar(a, spread * sg * t.fit)
        lv = polar(a, 1.6 * sg * t.fit)
        out += conifer(t, height=int(height * hf), base_xz=base, lean_vec=lv, **kw)
    return out


def pine(t: Tree, *, wood: str, leaves, accent=None, accent_p: float = 0.0, height: int = 30,
         trunk_r=(0.9, 0.45), flare: float = 0.7, lean: float = 2.0, crown_base: float = 0.55,
         pads: int = 7, pad_r=(2.6, 3.6), pad_t: int = 1, reach: float = 0.2, wiggle: float = 0.4,
         upper_wood: str | None = None, dome: float = 0.7) -> list:
    """Scots / umbrella / pinyon pines: long bare bole and flat foliage tufts at the top."""
    rng = t.rng
    H = height
    sp = t.trunk(H - 2, trunk_r[0], trunk_r[1], wood, lean=_lean(t, lean), flare=flare, wiggle=wiggle,
                 wiggle_freq=0.22)
    if upper_wood:
        t.retint(wood, upper_wood, int(H * crown_base * 0.8))
    a0 = rng.random() * 6.283
    for i in range(pads):
        a = a0 + i * 2.39996
        yy = H * lerp(crown_base, 0.97, (i + 0.5) / pads)
        s = spine_at(sp, yy - 2)
        L = H * reach * t.fit * rng.uniform(0.6, 1.2) * (1.15 - 0.6 * (i / pads))
        end = (s[1] + math.cos(a) * L, yy, s[2] + math.sin(a) * L)
        t.limb((s[1], s[0], s[2]), end, 0.55, 0.45, upper_wood or wood,
               ctrl=(lerp(s[1], end[0], 0.6), end[1] - 0.5, lerp(s[2], end[2], 0.6)))
        r = rng.uniform(*pad_r) * t.fit * (1.1 - 0.35 * i / pads)
        t.pad((end[0], end[1] + 0.5, end[2]), r, pad_t, leaves, accent, accent_p, dome=dome)
    _, cx, cz, _ = sp[-1]
    t.pad((cx, H - 1, cz), pad_r[1] * 0.85, pad_t + 1, leaves, accent, accent_p, dome=0.8)
    return [sp]


# ======================================================================================
# Palms
# ======================================================================================

def palm(t: Tree, *, wood: str = "jungle", ring_wood: str = "stripped_jungle", leaves=f"{NS}:palm_frond_leaves",
         accent=None, accent_p: float = 0.0, height: int = 22, stems: int = 1, lean: float = 4.0,
         lean_pow: float = 1.8, fronds: int = 8, frond_len: float = 6.0, rise: float = 0.45,
         droop: float = 1.0, coconut: float = 0.6, ring_every: int = 3, base_r: float = 0.9,
         spread: float = 2.0, shaft=None, vines: float = 0.0) -> list:
    rng = t.rng
    H = height
    a0 = rng.random() * 6.283
    tops = []
    for s in range(stems):
        if stems == 1:
            ang, base, h = a0, (0.0, 0.0), H
        else:
            ang = a0 + s * 6.283 / stems + rng.uniform(-0.3, 0.3)
            base = polar(ang, spread * 0.5 * t.fit)
            h = int(H * (1.0 if s == 0 else rng.uniform(0.7, 0.92)))
        cells = []
        for y in range(0, h + 1):
            u = y / h
            dx, dz = polar(ang, lean * u ** lean_pow)
            x, z = base[0] + dx, base[1] + dz
            near_top = y >= h - 2
            blk = wood if (near_top or y % ring_every) else ring_wood
            if y <= 1 and base_r > 0.6:
                t.disc(x, y, z, base_r, wood, TRUNK)
            else:
                t.log(int(round(x)), y, int(round(z)), blk, "y", TRUNK)
            cells.append((int(round(x)), y, int(round(z))))
        for y in range(-t.ground, 0):
            t.bark(cells[0][0], y, cells[0][2], wood, TRUNK)
        tx, ty, tz = cells[-1]
        tops.append((tx, ty, tz))
        if shaft:
            for y in range(ty - 3, ty):
                for ox, oz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    t.leaf(tx + ox, y, tz + oz, shaft)
        for ox, oz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            t.leaf(tx + ox, ty + 1, tz + oz, t.pick(leaves, accent, accent_p), force=True)
        t.leaf(tx, ty + 2, tz, t.pick(leaves, accent, accent_p), force=True)
        fa = rng.random() * 6.283
        for f in range(fronds):
            a = fa + f * 6.283 / fronds + rng.uniform(-0.22, 0.22)
            L = frond_len * t.fit * rng.uniform(0.82, 1.15)
            prev = None
            st = 1
            while st <= int(L) + 1:
                u = st / (L + 1)
                yy = ty + 1.4 + rise * L * u * (1 - u) * 2.2 - droop * L * 0.55 * u * u
                fx, fz = tx + math.cos(a) * st, tz + math.sin(a) * st
                cell = (int(round(fx)), int(round(yy)), int(round(fz)))
                if prev and abs(cell[1] - prev[1]) > 1:
                    for yfill in range(min(cell[1], prev[1]) + 1, max(cell[1], prev[1])):
                        t.leaf(cell[0], yfill, cell[2], t.pick(leaves, accent, accent_p), force=True)
                t.leaf(*cell, t.pick(leaves, accent, accent_p), force=True)
                if 1 < st < L:
                    px, pz = -math.sin(a), math.cos(a)
                    drop = 1 if u > 0.35 else 0
                    for sg in (-1, 1):
                        t.leaf(int(round(fx + px * sg)), cell[1] - drop, int(round(fz + pz * sg)),
                               t.pick(leaves, accent, accent_p))
                prev = cell
                st += 1
            if vines and rng.random() < vines and prev:
                t.strand(prev[0], prev[1] - 1, prev[2], rng.randint(2, 5), "minecraft:vine", leafy=False)
        if coconut and wood == "jungle":
            for y in (ty - 1, ty):
                for name, (ox, oz), _bit, cdir in (("n", (0, -1), 0, 0), ("e", (1, 0), 0, 1),
                                                   ("s", (0, 1), 0, 2), ("w", (-1, 0), 0, 3)):
                    if rng.random() < coconut * 0.5 and t.empty(tx + ox, y, tz + oz):
                        t.put(tx + ox, y, tz + oz, "minecraft:cocoa", {"direction": NBTInt(cdir), "age": NBTInt(2)}, DECOR)
    return tops


# ======================================================================================
# Savanna parasols, baobabs
# ======================================================================================

def parasol(t: Tree, *, wood: str = "acacia", leaves="minecraft:acacia_leaves", accent=None, accent_p: float = 0.0,
            height: int = 22, trunk_frac: float = 0.42, trunk_r=(0.8, 0.5), limbs: int = 3, spread: float = 0.55,
            pad_r=(4.0, 5.5), pad_t: int = 1, layers: int = 2, lean: float = 1.5, sub: int = 1,
            dome: float = 0.5, cloudy: bool = False, trunks: int = 1, rise=(0.72, 0.95)) -> list:
    """Acacias, umbrella thorns, marulas, dragon's blood: diagonal limbs ending in flat pads."""
    rng = t.rng
    H = height
    spines = []
    a_t = rng.random() * 6.283
    for k in range(trunks):
        base = (0.0, 0.0) if trunks == 1 else polar(a_t + k * 6.283 / trunks, 0.8)
        lv = _lean(t, lean) if trunks == 1 else polar(a_t + k * 6.283 / trunks, lean + 1.5)
        th = int(H * trunk_frac * (1.0 if k == 0 else rng.uniform(0.8, 0.95)))
        spines.append(t.trunk(th, trunk_r[0], trunk_r[1], wood, base=base, lean=lv, flare=0.6, wiggle=0.35))
    for sp in spines:
        top = sp[-1]
        a0 = rng.random() * 6.283
        n = limbs if len(spines) == 1 else max(2, limbs - 1)
        for i in range(n):
            a = a0 + i * 6.283 / n + rng.uniform(-0.35, 0.35)
            dist = H * spread * t.fit * rng.uniform(0.32, 0.52)
            ey = H * rng.uniform(*rise)
            end = (top[1] + math.cos(a) * dist, ey, top[2] + math.sin(a) * dist)
            start = (top[1], top[0], top[2])
            ctrl = (lerp(start[0], end[0], 0.4), lerp(start[1], end[1], 0.7), lerp(start[2], end[2], 0.4))
            pts = t.limb(start, end, max(0.5, trunk_r[1] * 0.95), 0.45, wood, ctrl=ctrl)
            r = rng.uniform(*pad_r) * t.fit
            if cloudy:
                t.cloud((end[0], end[1] + 1, end[2]), r, leaves, accent, accent_p, squash=0.5)
            else:
                t.pad((end[0], end[1] + 1, end[2]), r, pad_t, leaves, accent, accent_p, dome=dome)
                if layers > 1:
                    t.pad((end[0], end[1] + 2 + pad_t, end[2]), r * 0.58, 1, leaves, accent, accent_p, dome=0.3)
            for _ in range(sub):
                p = pts[int(len(pts) * rng.uniform(0.45, 0.7))]
                sa = a + rng.choice((-1, 1)) * rng.uniform(0.7, 1.3)
                q = (p[0] + math.cos(sa) * dist * 0.45, p[1] + rng.uniform(1.0, 3.0), p[2] + math.sin(sa) * dist * 0.45)
                t.limb(p, q, 0.45, 0.45, wood)
                if cloudy:
                    t.cloud((q[0], q[1] + 1, q[2]), r * 0.6, leaves, accent, accent_p, squash=0.5)
                else:
                    t.pad((q[0], q[1] + 1, q[2]), r * 0.62, pad_t, leaves, accent, accent_p, dome=dome)
    return spines


def baobab(t: Tree, *, wood: str = "acacia", leaves="minecraft:oak_leaves", accent=None, accent_p: float = 0.0,
           height: int = 22, r0: float = 3.0, r_top: float = 1.3, bulge: float = 0.35, trunk_frac: float = 0.66,
           branches: int = 8, br_len=(4.0, 7.0), tuft: float = 2.3, fork: float = 0.6) -> list:
    rng = t.rng
    H = height
    th = int(H * trunk_frac)
    sp = []
    for y in range(0, th + 1):
        u = y / th
        r = lerp(r0, r_top, smooth((u - 0.5) / 0.5)) * (1 + bulge * math.sin(math.pi * min(u, 0.55) / 0.55) * 0.4)
        t.disc(0, y, 0, r, wood, TRUNK)
        sp.append((y, 0.0, 0.0, r))
    for y in range(-t.ground, 0):
        t.disc(0, y, 0, r0 - 0.4, wood, TRUNK)
    t.wood = wood
    a0 = rng.random() * 6.283
    for i in range(branches):
        a = a0 + i * 6.283 / branches + rng.uniform(-0.25, 0.25)
        y0 = th - rng.uniform(0, 2.5)
        start = (math.cos(a) * r_top * 0.6, y0, math.sin(a) * r_top * 0.6)
        L = rng.uniform(*br_len) * t.fit
        end = (math.cos(a) * (r_top + L), y0 + L * rng.uniform(0.55, 0.95), math.sin(a) * (r_top + L))
        pts = t.limb(start, end, 0.95, 0.5, wood, ctrl=(start[0] + math.cos(a) * L * 0.4, end[1] - 1, start[2] + math.sin(a) * L * 0.4))
        t.cloud((end[0], end[1] + 0.8, end[2]), tuft * rng.uniform(0.85, 1.2), leaves, accent, accent_p, squash=0.6)
        if rng.random() < fork:
            p = pts[len(pts) // 2]
            sa = a + rng.choice((-0.8, 0.8))
            q = (p[0] + math.cos(sa) * L * 0.55, p[1] + L * 0.5, p[2] + math.sin(sa) * L * 0.55)
            t.limb(p, q, 0.45, 0.45, wood)
            t.cloud((q[0], q[1] + 0.6, q[2]), tuft * 0.75, leaves, accent, accent_p, squash=0.6)
    return [sp]


# ======================================================================================
# Rainforest emergents, banyans, strangler figs, mangroves
# ======================================================================================

def emergent(t: Tree, *, wood: str = "jungle", leaves="minecraft:jungle_leaves", accent=None, accent_p: float = 0.0,
             height: int = 44, trunk_r=(1.6, 0.8), buttress: int = 6, b_reach: float = 5.5, b_h: float = 6.0,
             crown_w: float = 0.36, crown_y: float = 0.86, limbs: int = 8, mid: int = 3, flat: float = 0.5,
             puff: float = 0.38, lean: float = 1.0) -> list:
    """Kapok / mahogany / rainforest giants: plank buttresses and a high umbrella crown."""
    rng = t.rng
    H = height
    sp = t.trunk(int(H * 0.9), trunk_r[0], trunk_r[1], wood, lean=_lean(t, lean), flare=0.5, wiggle=0.2)
    if buttress:
        t.roots(buttress, b_reach, b_h, wood, base_r=trunk_r[0])
    crown(t, sp, wood, leaves, accent, accent_p, H, shape="umbrella", crown_w=crown_w, crown_h=0.12,
          crown_y=crown_y, limbs=limbs, fork=(0.7, 0.84), limb_r=0.9, puff=puff, sub=1, squash=flat)
    for j in range(mid):
        s = spine_at(sp, H * rng.uniform(0.42, 0.62))
        a = rng.random() * 6.283
        L = H * rng.uniform(0.16, 0.26) * t.fit
        end = (s[1] + math.cos(a) * L, s[0] + L * 0.45, s[2] + math.sin(a) * L)
        t.limb((s[1], s[0], s[2]), end, 0.6, 0.45, wood)
        t.cloud(end, H * 0.1 * t.fit, leaves, accent, accent_p, squash=0.55)
    return [sp]


def banyan(t: Tree, *, wood: str = "jungle", leaves="minecraft:jungle_leaves", accent=None, accent_p: float = 0.0,
           height: int = 28, trunk_r=(1.8, 1.0), limbs: int = 6, reach: float = 0.5, limb_y=(0.38, 0.52),
           prop_every: int = 3, prop_p: float = 0.75, squash: float = 0.55, puff: float = 0.17) -> list:
    """Banyans: a massive trunk, horizontal limbs and pillar-like prop roots dropping to the soil."""
    rng = t.rng
    H = height
    sp = t.trunk(int(H * 0.62), trunk_r[0], trunk_r[1], wood, flare=1.2, wiggle=0.3)
    a0 = rng.random() * 6.283
    for i in range(limbs):
        a = a0 + i * 6.283 / limbs + rng.uniform(-0.25, 0.25)
        s = spine_at(sp, H * rng.uniform(*limb_y))
        start = (s[1], s[0], s[2])
        L = H * reach * t.fit * rng.uniform(0.75, 1.0)
        end = (s[1] + math.cos(a) * L, s[0] + H * rng.uniform(0.08, 0.18), s[2] + math.sin(a) * L)
        pts = t.limb(start, end, 1.0, 0.55, wood, ctrl=(lerp(start[0], end[0], 0.5), end[1] + 1.5, lerp(start[2], end[2], 0.5)))
        step = max(2, int(prop_every * 2.6))
        for k in range(step, len(pts), step):
            p = pts[k]
            if math.hypot(p[0] - s[1], p[2] - s[2]) < 3.5 or rng.random() > prop_p:
                continue
            x, z = int(round(p[0])), int(round(p[2]))
            for y in range(-t.ground, int(round(p[1]))):
                t.bark(x, y, z, wood, TRUNK)
        t.cloud((end[0], end[1] + 1.5, end[2]), H * puff * t.fit * rng.uniform(0.9, 1.2), leaves, accent, accent_p,
                squash=squash)
        mid = pts[len(pts) // 2]
        t.cloud((mid[0], mid[1] + 2.5, mid[2]), H * puff * t.fit * 0.9, leaves, accent, accent_p, squash=squash)
    top = sp[-1]
    t.cloud((top[1], top[0] + 2, top[2]), H * puff * t.fit * 1.25, leaves, accent, accent_p, squash=squash)
    return [sp]


def strangler(t: Tree, *, wood: str = "jungle", leaves="minecraft:jungle_leaves", accent=None, accent_p: float = 0.0,
              height: int = 36, core_r: float = 1.9, strands: int = 7, twist: float = 0.12, **cw) -> list:
    """Strangler fig: a hollow lattice of root strands where a host tree rotted away."""
    rng = t.rng
    H = height
    th = int(H * 0.66)
    phases = [rng.random() * 6 for _ in range(strands)]
    for s in range(strands):
        a0 = s * 6.283 / strands
        prev = None
        for y in range(-t.ground, th + 1):
            yy = max(0, y)
            a = a0 + twist * yy * (1 if s % 2 == 0 else -1) + 0.25 * math.sin(yy * 0.35 + phases[s])
            r = core_r + 0.35 * math.sin(yy * 0.22 + phases[s]) + (1.8 * (3 - yy) / 3 if yy < 3 else 0)
            x, z = polar(a, r)
            c = (int(round(x)), y, int(round(z)))
            t.bark(*c, wood, TRUNK)
            if prev and (abs(prev[0] - c[0]) > 1 or abs(prev[2] - c[2]) > 1):
                t.bark(prev[0], y, c[2], wood, TRUNK)
            prev = c
    for y in range(4, th, 5):
        for s in range(strands):
            if rng.random() < 0.5:
                a = s * 6.283 / strands + twist * y
                p0 = polar(a, core_r)
                p1 = polar(a + 6.283 / strands, core_r)
                t.limb((p0[0], y, p0[1]), (p1[0], y + 1, p1[1]), 0.45, 0.45, wood, prio=TRUNK)
    sp = t.trunk(int(H * 0.82), 1.3, 0.6, wood, y0=th, flare=0.0)
    t.wood = wood
    full = [(y, 0.0, 0.0, core_r) for y in range(0, th)] + sp
    crown(t, full, wood, leaves, accent, accent_p, H, **cw)
    return [full]


def mangrove(t: Tree, *, wood: str = "mangrove", leaves="minecraft:mangrove_leaves", accent=None, accent_p: float = 0.0,
             height: int = 26, lift: int = 5, roots: int = 9, root_reach: float = 5.5, trunk_r=(0.9, 0.5),
             stems: int = 1, **cw) -> list:
    """Mangroves: the trunk stands on an arching cage of roots."""
    rng = t.rng
    H = height
    spines = []
    a_t = rng.random() * 6.283
    for k in range(stems):
        base = (0.0, 0.0) if stems == 1 else polar(a_t + k * 6.283 / stems, 1.6)
        lv = _lean(t, 1.5) if stems == 1 else polar(a_t + k * 6.283 / stems, 2.5)
        sp = t.trunk(int(H * 0.7), trunk_r[0], trunk_r[1], wood, base=base, lean=lv, y0=lift, flare=0.0)
        spines.append(sp)
        a0 = rng.random() * 6.283
        n = roots if stems == 1 else max(5, roots - 2)
        for i in range(n):
            a = a0 + i * 6.283 / n + rng.uniform(-0.3, 0.3)
            hy = lift + rng.uniform(-1.0, 3.0)
            s = spine_at(sp, hy)
            p0 = (s[1], s[0], s[2])
            R = root_reach * t.fit * rng.uniform(0.7, 1.15)
            p1 = (base[0] + math.cos(a) * R, -1, base[1] + math.sin(a) * R)
            ctrl = (lerp(p0[0], p1[0], 0.75), p0[1] + 1.2, lerp(p0[2], p1[2], 0.75))
            cells = t.path(p0, p1, "minecraft:mangrove_roots", ctrl=ctrl, prio=TRUNK)
            last = cells[-1]
            for y in range(-t.ground, last[1]):
                t.put(last[0], y, last[2], "minecraft:muddy_mangrove_roots", {"pillar_axis": "y"}, TRUNK)
    t.wood = wood
    for sp in spines:
        crown(t, sp, wood, leaves, accent, accent_p, H, scale=1.0 if stems == 1 else 0.8, **cw)
    return spines


# ======================================================================================
# Gnarled windswept trees, snags
# ======================================================================================

def gnarled(t: Tree, *, wood: str, leaves, accent=None, accent_p: float = 0.0, height: int = 24, r0: float = 1.0,
            segs: int = 5, wind: float = 0.0, dead_wood: str | None = None, dead: float = 0.0, pads: int = 6,
            pad_r=(2.4, 3.4), pad_t: int = 1, branchiness: float = 0.7, cloudy: bool = False,
            kink: float = 0.55) -> list:
    """Junipers, bristlecones, ironwoods, wind-bent spruces: a twisting trunk with tufted foliage.

    The trunk is a random walk pulled back toward its root, so it zig-zags without toppling;
    ``wind`` bends it into an arc and sends most branches and foliage downwind (flag trees).
    """
    rng = t.rng
    H = height
    wa = rng.random() * 6.283
    wdir = (math.cos(wa), math.sin(wa))
    for y in range(-t.ground, 1):
        t.disc(0, y, 0, max(0.5, r0), wood, TRUNK)
    seg_len = H / segs
    p = (0.0, 0.0, 0.0)
    drift = [0.0, 0.0]
    r = r0
    tips = []
    twigs = []
    max_drift = H * 0.16 * t.fit
    for s_i in range(segs):
        u = (s_i + 1) / segs
        for k in (0, 1):
            drift[k] += rng.uniform(-kink, kink) * seg_len * 0.55 - drift[k] * 0.35
        m = math.hypot(*drift)
        if m > max_drift:
            drift = [d * max_drift / m for d in drift]
        bend = wind * H * 0.2 * t.fit * u ** 1.6
        q = (drift[0] + wdir[0] * bend, p[1] + seg_len * rng.uniform(0.88, 1.12), drift[1] + wdir[1] * bend)
        blk = dead_wood if (dead_wood and rng.random() < dead) else wood
        pts = t.limb(p, q, r, max(0.45, r * 0.8), blk, prio=TRUNK)
        twigs += pts[len(pts) // 3:]
        if s_i > 0 and rng.random() < branchiness:
            for _ in range(1 if rng.random() < 0.6 else 2):
                if wind and rng.random() < 0.75:
                    a = wa + rng.uniform(-1.1, 1.1)
                else:
                    a = rng.random() * 6.283
                BL = rng.uniform(3.0, 6.0) * t.fit * (1.0 - 0.3 * u) * (1.3 if wind else 1.0)
                b = (p[0] + math.cos(a) * BL, p[1] + rng.uniform(0.5, 2.5), p[2] + math.sin(a) * BL)
                ctrl = ((p[0] + b[0]) / 2, max(p[1], b[1]) + 0.8, (p[2] + b[2]) / 2)
                bpts = t.limb(p, b, max(0.45, r * 0.55), 0.45, blk, ctrl=ctrl)
                tips.append(b)
                twigs += bpts[len(bpts) // 2:]
        p = q
        r = max(0.45, r * 0.82)
    tips.append(p)
    # extra twigs with tufts until the crown has enough pads
    for _ in range(max(0, pads - len(tips))):
        if not twigs:
            break
        base = twigs[rng.randrange(len(twigs))]
        if base[1] < H * 0.35:
            continue
        a = wa + rng.uniform(-1.3, 1.3) if wind and rng.random() < 0.7 else rng.random() * 6.283
        L = rng.uniform(1.8, 3.2) * t.fit
        b = (base[0] + math.cos(a) * L, base[1] + rng.uniform(0.3, 1.6), base[2] + math.sin(a) * L)
        t.limb(base, b, 0.45, 0.45, wood)
        tips.append(b)
    for i, tp in enumerate(tips):
        rr = rng.uniform(*pad_r) * t.fit * (1.15 if i == len(tips) - 1 else 1.0)
        shift = rr * 0.35 if wind else 0.0
        c = (tp[0] + wdir[0] * shift, tp[1] + 0.6, tp[2] + wdir[1] * shift)
        if cloudy:
            t.cloud(c, rr, leaves, accent, accent_p, squash=0.62)
        else:
            t.pad(c, rr, pad_t, leaves, accent, accent_p, dome=0.65)
    return []


def snag(t: Tree, *, wood: str, dead_wood: str, height: int = 26, trunk_r=(1.2, 0.7), branches: int = 5,
         hollow: bool = False, tufts: int = 0, leaves=None, flare: float = 0.9, strip: float = 0.35,
         broken: int = 3) -> list:
    """Dead and broken giants: bare limbs, stripped bark, a shattered top."""
    rng = t.rng
    H = height
    sp = t.trunk(H, trunk_r[0], trunk_r[1], wood, flare=flare, wiggle=0.3, lean=_lean(t, 1.0))
    # stripped patches
    for (x, y, z), (b, s, p) in list(t.cells.items()):
        if p == TRUNK and y > 2 and rng.random() < strip * (0.4 + y / H):
            t.cells[(x, y, z)] = (b.replace("minecraft:", "minecraft:stripped_") if "stripped" not in b else b, s, p)
    # shattered top
    top_y = sp[-1][0]
    for (x, y, z) in list(t.cells):
        if y > top_y - broken and rng.random() < (y - (top_y - broken)) / broken * 0.8:
            t.drop(x, y, z)
    if hollow:
        _hollow_base(t, sp, 4)
    for i in range(branches):
        s = spine_at(sp, H * rng.uniform(0.35, 0.85))
        a = rng.random() * 6.283
        L = rng.uniform(3, 7) * t.fit * (0.5 if rng.random() < 0.35 else 1.0)
        end = (s[1] + math.cos(a) * L, s[0] + L * rng.uniform(0.2, 0.8), s[2] + math.sin(a) * L)
        t.limb((s[1], s[0], s[2]), end, 0.6, 0.45, dead_wood)
        if tufts and leaves and i < tufts:
            t.cloud(end, rng.uniform(1.6, 2.4), leaves, squash=0.6)
    return [sp]


# ======================================================================================
# Giant mushrooms, Joshua trees
# ======================================================================================

CAP_ALL = 14
CAP_PORES = 0


def _cap(t: Tree, block: str, x, y, z, bits=CAP_ALL, prio=LEAF):
    t.put(x, y, z, block, {"huge_mushroom_bits": NBTInt(bits)}, prio)


def mushroom(t: Tree, *, height: int = 26, stem_r=(1.3, 0.8), cap: str = "dome", cap_r: float = 7.0,
             cap_block: str = "minecraft:red_mushroom_block", lean: float = 2.5, glow: int = 6, spots: float = 0.0,
             tiers: int = 3, stems: int = 1, gills: bool = True) -> list:
    rng = t.rng
    H = height
    tops = []
    a_t = rng.random() * 6.283
    for k in range(stems):
        base = (0.0, 0.0) if stems == 1 else polar(a_t + k * 3.1416, 1.2)
        lv = _lean(t, lean) if stems == 1 else polar(a_t + k * 3.1416, lean + 2.5)
        h = H if k == 0 else int(H * 0.72)
        sp = t.trunk(h, stem_r[0], stem_r[1], MUSHROOM_STEM, base=base, lean=lv, flare=0.7, wiggle=0.2)
        tops.append((sp, h))
    for sp, h in tops:
        _, cx, cz, _ = sp[-1]
        R = cap_r * t.fit * (1.0 if sp is tops[0][0] else 0.75)
        if cap == "dome":
            Ry = R * 0.62
            for x in range(int(cx - R - 1), int(cx + R + 2)):
                for z in range(int(cz - R - 1), int(cz + R + 2)):
                    d = math.hypot(x - cx, z - cz) / R
                    if d > 1.0:
                        continue
                    ytop = h - 1 + Ry * math.sqrt(max(0.0, 1 - d * d))
                    ybot = ytop - (1.6 if d < 0.85 else 2.6)
                    for y in range(int(math.floor(ybot)), int(round(ytop)) + 1):
                        spot = spots and y >= ytop - 0.6 and rng.random() < spots
                        if spot:
                            t.put(x, y, z, "minecraft:mushroom_stem", {"huge_mushroom_bits": NBTInt(15)}, LEAF)
                        else:
                            _cap(t, cap_block, x, y, z)
                    if gills and 0.25 < d < 0.92:
                        _cap(t, cap_block, x, int(math.floor(ybot)) - 0, z, CAP_PORES, DECOR + 1)
        elif cap == "flat":
            for x in range(int(cx - R - 1), int(cx + R + 2)):
                for z in range(int(cz - R - 1), int(cz + R + 2)):
                    d = math.hypot(x - cx, z - cz) / R
                    if d > 1.0 or (d > 0.85 and rng.random() < 0.3):
                        continue
                    y = h + (1 if d > 0.82 else 0)
                    _cap(t, cap_block, x, y, z)
                    if d < 0.35:
                        _cap(t, cap_block, x, y + 1, z)
        elif cap == "tiered":
            for i in range(tiers):
                yy = int(h - (tiers - 1 - i) * (h * 0.16))
                s = spine_at(sp, yy)
                rr = R * (1.0 - 0.22 * i)
                for x in range(int(s[1] - rr - 1), int(s[1] + rr + 2)):
                    for z in range(int(s[2] - rr - 1), int(s[2] + rr + 2)):
                        d = math.hypot(x - s[1], z - s[2]) / rr
                        if d > 1.0 or d < 0.15:
                            continue
                        _cap(t, cap_block, x, yy + (1 if d > 0.8 else 0), z)
            for y in range(h, h + 3):
                _cap(t, cap_block, int(round(cx)), y, int(round(cz)))
        elif cap == "morel":
            for y in range(int(h * 0.55), h + 4):
                u = (y - h * 0.55) / (h * 0.45 + 4)
                rr = R * 0.55 * math.sin(math.pi * min(1.0, 0.18 + u * 0.9))
                s = spine_at(sp, min(y, h))
                for x in range(int(s[1] - rr - 1), int(s[1] + rr + 2)):
                    for z in range(int(s[2] - rr - 1), int(s[2] + rr + 2)):
                        d = math.hypot(x - s[1], z - s[2])
                        if rr - 1.3 <= d <= rr:
                            if (x * 3 + y * 2 + z * 5) % 7 == 0:
                                continue  # honeycomb pits
                            _cap(t, cap_block, x, y, z)
        if glow:
            n = 0
            cand = [(x, y, z) for (x, y, z), (b, s, p) in t.cells.items() if "mushroom_block" in b]
            rng.shuffle(cand)
            for (x, y, z) in cand:
                if n >= glow:
                    break
                if t.empty(x, y - 1, z) and math.hypot(x - cx, z - cz) < R * 0.75:
                    t.put(x, y - 1, z, "minecraft:shroomlight", None, DECOR + 1)
                    n += 1
    return [tp[0] for tp in tops]


def yucca(t: Tree, *, wood: str = "spruce", leaves="minecraft:azalea_leaves", accent=None, accent_p: float = 0.0,
          height: int = 18, trunk_r=(0.9, 0.5), depth: int = 3, spread: float = 0.6, tuft: float = 1.5) -> list:
    """Joshua trees: a shaggy trunk forking again and again into spiky tufts."""
    rng = t.rng
    H = height
    sp = t.trunk(int(H * 0.38), trunk_r[0], trunk_r[1], wood, flare=0.6, wiggle=0.3)
    top = sp[-1]

    def grow(p, a, el, L, lvl):
        q = (p[0] + math.cos(a) * math.cos(el) * L, p[1] + math.sin(el) * L, p[2] + math.sin(a) * math.cos(el) * L)
        t.limb(p, q, 0.5 if lvl else 0.62, 0.45, wood)
        if lvl >= depth:
            t.ellipsoid(q, tuft, tuft * 1.1, tuft, leaves, accent, accent_p, edge=0.1)
            for ox, oy, oz in ((2, 0, 0), (-2, 0, 0), (0, 0, 2), (0, 0, -2), (0, 2, 0)):
                t.leaf(int(round(q[0])) + ox, int(round(q[1])) + oy, int(round(q[2])) + oz, leaves)
            return
        n = 2 if rng.random() < 0.6 else 3
        for i in range(n):
            na = a + (i - (n - 1) / 2) * spread * 2.2 + rng.uniform(-0.4, 0.4)
            grow(q, na, max(0.5, el - rng.uniform(0.0, 0.35)), L * 0.8, lvl + 1)

    a0 = rng.random() * 6.283
    for i in range(3):
        grow((top[1], top[0], top[2]), a0 + i * 2.1, 1.0, H * 0.2 * t.fit, 1)
    return [sp]
