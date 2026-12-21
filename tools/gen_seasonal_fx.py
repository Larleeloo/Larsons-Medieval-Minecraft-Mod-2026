#!/usr/bin/env python3
"""Generate the Dynamic Seasons weather & atmosphere resources for Larson's Medieval Mod.

Outputs (all reproducible, no experimental toggles needed):
  RP/textures/larsons_medieval/particles/seasonal_particles.png
      32x32 hand-placed pixel-art atlas: 4 autumn leaves, 4 snowflakes,
      4 spring blossom petals and 4 wind-streak swooshes.
  RP/particles/*.json
      winter_snowfall        - wide snowfall curtain around each player (winter rain -> snow)
      winter_snowfall_near   - dense close-up flakes so snow reads clearly on screen
      seasonal_wind_gust     - autumn / blizzard wind streaks with tumbling leaves
      autumn_falling_leaves  - leaves drifting down from canopies, landing and fading
      spring_blossom_petals  - blossom petals drifting on spring breezes
  RP/fogs/*.json
      winter_snowfall_fog / winter_blizzard_fog - snow haze pushed by script with /fog

The script side lives in BP/scripts/season_weather.js and passes wind direction,
strength and particle counts to these effects through MolangVariableMap.
"""

import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"

PARTICLE_TEX_DIR = RP / "textures" / NS / "particles"
PARTICLE_DIR = RP / "particles"
FOG_DIR = RP / "fogs"
ATLAS_REF = f"textures/{NS}/particles/seasonal_particles"

for d in (PARTICLE_TEX_DIR, PARTICLE_DIR, FOG_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# PIXEL-ART SPRITES (hue-shifted ramps, same 0..5 tone convention as the block art)
# ==============================================================================
def blit(atlas: Image.Image, pattern: list[str], cmap: dict, ox: int, oy: int) -> None:
    px = atlas.load()
    for y, row in enumerate(pattern):
        for x, ch in enumerate(row):
            if ch in cmap:
                c = cmap[ch]
                px[ox + x, oy + y] = c if len(c) == 4 else (*c, 255)


# Autumn leaf ramps (golden maple matches the Golden Autumn Leaves block palette)
GOLDEN = {"0": (96, 30, 14), "1": (152, 54, 18), "2": (204, 98, 22), "3": (236, 152, 30), "4": (252, 202, 56), "5": (255, 240, 134)}
RUSSET = {"0": (74, 22, 12), "1": (124, 40, 16), "2": (172, 66, 22), "3": (214, 102, 34), "4": (240, 146, 58), "5": (255, 196, 112)}
CRIMSON = {"0": (72, 10, 20), "1": (128, 20, 30), "2": (178, 34, 38), "3": (216, 62, 46), "4": (244, 112, 70), "5": (255, 172, 118)}
UMBER = {"0": (58, 34, 18), "1": (96, 58, 28), "2": (136, 88, 40), "3": (174, 124, 58), "4": (206, 164, 92), "5": (234, 204, 138)}

LEAF_MAPLE = [
    "...5....",
    "4..4..4.",
    "44.54.44",
    ".445443.",
    "4445433.",
    ".3433322",
    "...1....",
    "...1....",
]
LEAF_OAK = [
    "......44",
    "....4543",
    "...45432",
    "..44432.",
    ".34432..",
    ".3332...",
    ".22.....",
    "1.......",
]
LEAF_STAR = [
    "...4....",
    "..454...",
    "44454433",
    ".344432.",
    "..3432..",
    ".32.22..",
    ".2...1..",
    "........",
]
LEAF_ROUND = [
    "........",
    "...443..",
    "..45432.",
    ".44432..",
    ".3432...",
    "..22....",
    ".1......",
    "........",
]

# Snowflakes: frost-white with cold blue edges, alpha-softened
SNOW = {
    "a": (255, 255, 255, 255),
    "b": (232, 242, 255, 235),
    "c": (190, 214, 245, 190),
    "d": (150, 184, 228, 120),
}
FLAKE_STAR = [
    "........",
    "...c....",
    ".d.b.d..",
    "..bab...",
    "cbaaabc.",
    "..bab...",
    ".d.b.d..",
    "...c....",
]
FLAKE_CROSS = [
    "........",
    "........",
    "...c....",
    "..cac...",
    "...c....",
    "........",
    "........",
    "........",
]
FLAKE_PUFF = [
    "........",
    "........",
    "..dbd...",
    "..bab...",
    "..dbd...",
    "........",
    "........",
    "........",
]
FLAKE_DUST = [
    "........",
    "........",
    "........",
    "...ab...",
    "...bc...",
    "........",
    "........",
    "........",
]

# Spring blossom petals
PINK = {"0": (150, 54, 96), "1": (196, 88, 132), "2": (228, 132, 170), "3": (246, 180, 206), "4": (255, 222, 234), "5": (255, 246, 250)}
WHITE = {"0": (150, 132, 150), "1": (196, 182, 196), "2": (226, 216, 226), "3": (244, 238, 242), "4": (255, 250, 252), "5": (255, 255, 255)}
PETAL_A = [
    "........",
    "...34...",
    "..3454..",
    "..2344..",
    "...23...",
    "....1...",
    "........",
    "........",
]
PETAL_B = [
    "........",
    "........",
    ".2344...",
    ".23454..",
    "..1234..",
    "........",
    "........",
    "........",
]
PETAL_C = [
    "........",
    "....4...",
    "...454..",
    "..3443..",
    "..232...",
    "........",
    "........",
    "........",
]

# Wind swooshes (16x4): white with feathered alpha so they read as moving air
WIND = {
    "w": (255, 255, 255, 235),
    "v": (248, 250, 255, 160),
    "u": (242, 246, 255, 95),
    "t": (236, 242, 255, 40),
}
STREAK_LONG = [
    "................",
    "..ttuuvvvvvuut..",
    "tuuvvwwwwwwwwvut",
    "...ttuuuuuutt...",
]
STREAK_SHORT = [
    "................",
    "....tuuvvut.....",
    "..tuvwwwwwvvut..",
    "................",
]
STREAK_THIN = [
    "................",
    "................",
    "ttuuvvwwwwvvuutt",
    "................",
]
STREAK_CURL = [
    "...........vwv..",
    "ttuuvvwwwwwv..w.",
    "..........w..vw.",
    "...........wwv..",
]


def gen_atlas() -> None:
    atlas = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    # Row 0: autumn leaves
    blit(atlas, LEAF_MAPLE, GOLDEN, 0, 0)
    blit(atlas, LEAF_OAK, RUSSET, 8, 0)
    blit(atlas, LEAF_STAR, CRIMSON, 16, 0)
    blit(atlas, LEAF_ROUND, UMBER, 24, 0)
    # Row 1: snowflakes
    blit(atlas, FLAKE_STAR, SNOW, 0, 8)
    blit(atlas, FLAKE_CROSS, SNOW, 8, 8)
    blit(atlas, FLAKE_PUFF, SNOW, 16, 8)
    blit(atlas, FLAKE_DUST, SNOW, 24, 8)
    # Row 2: spring petals
    blit(atlas, PETAL_A, PINK, 0, 16)
    blit(atlas, PETAL_B, PINK, 8, 16)
    blit(atlas, PETAL_C, WHITE, 16, 16)
    blit(atlas, PETAL_A, WHITE, 24, 16)
    # Rows 3: wind streaks (2 per 4-pixel strip)
    blit(atlas, STREAK_LONG, WIND, 0, 24)
    blit(atlas, STREAK_SHORT, WIND, 16, 24)
    blit(atlas, STREAK_THIN, WIND, 0, 28)
    blit(atlas, STREAK_CURL, WIND, 16, 28)
    atlas.save(PARTICLE_TEX_DIR / "seasonal_particles.png")


# ==============================================================================
# PARTICLE EFFECTS
# ==============================================================================
FADE_IN_OUT = "math.clamp(math.min(v.particle_age * 2.5, (v.particle_lifetime - v.particle_age) * 2.0), 0, 1)"


def particle(identifier: str, components: dict, material: str = "particles_alpha") -> dict:
    return {
        "format_version": "1.10.0",
        "particle_effect": {
            "description": {
                "identifier": f"{NS}:{identifier}",
                "basic_render_parameters": {"material": material, "texture": ATLAS_REF},
            },
            "components": components,
        },
    }


def snowfall(identifier: str, count_var: str, radius_var: str) -> dict:
    """Winter precipitation. Spawned per player above their head; flakes melt on contact with any
    block so they never fall through roofs. v.wind_x / v.wind_z is a unit wind vector, v.wind_str 0..1."""
    return particle(
        identifier,
        {
            "minecraft:emitter_rate_instant": {"num_particles": count_var},
            "minecraft:emitter_lifetime_once": {"active_time": 0},
            "minecraft:emitter_shape_box": {
                "offset": [0, 0, 0],
                "half_dimensions": [radius_var, 3, radius_var],
                "direction": [0, -1, 0],
            },
            "minecraft:particle_lifetime_expression": {"max_lifetime": "math.random(4.5, 7.0)"},
            "minecraft:particle_initial_speed": "1.2 + v.particle_random_2 * 1.2",
            "minecraft:particle_initial_spin": {
                "rotation": "math.random(0, 360)",
                "rotation_rate": "math.random(-45, 45)",
            },
            "minecraft:particle_motion_dynamic": {
                "linear_acceleration": [
                    "v.wind_x * (0.4 + v.wind_str * 3.2) + math.sin(v.particle_age * 110 + v.particle_random_3 * 360) * 0.9",
                    "-2.3 - v.wind_str * 0.9",
                    "v.wind_z * (0.4 + v.wind_str * 3.2) + math.cos(v.particle_age * 95 + v.particle_random_4 * 360) * 0.9",
                ],
                "linear_drag_coefficient": 1.0,
            },
            "minecraft:particle_motion_collision": {
                "collision_radius": 0.05,
                "expire_on_contact": True,
            },
            "minecraft:particle_appearance_billboard": {
                "size": ["0.06 + v.particle_random_1 * 0.08", "0.06 + v.particle_random_1 * 0.08"],
                "facing_camera_mode": "lookat_xyz",
                "uv": {
                    "texture_width": 32,
                    "texture_height": 32,
                    "uv": ["math.floor(v.particle_random_2 * 4) * 8", 8],
                    "uv_size": [8, 8],
                },
            },
            "minecraft:particle_appearance_lighting": {},
            "minecraft:particle_appearance_tinting": {"color": [1, 1, 1, FADE_IN_OUT]},
        },
        material="particles_blend",
    )


def wind_gust() -> dict:
    """Wind streaks racing downwind, with a share (v.leaf_ratio) of tumbling autumn leaves."""
    is_leaf = "v.particle_random_4 < v.leaf_ratio"
    streak_len = "(1.0 + v.particle_random_1 * 0.8)"
    return particle(
        "seasonal_wind_gust",
        {
            "minecraft:emitter_rate_instant": {"num_particles": "v.gust_count"},
            "minecraft:emitter_lifetime_once": {"active_time": 0},
            "minecraft:emitter_shape_box": {
                "offset": [0, 0, 0],
                "half_dimensions": [8, 2.5, 8],
                "direction": ["v.wind_x", "math.random(-0.05, 0.08)", "v.wind_z"],
            },
            "minecraft:particle_lifetime_expression": {
                "max_lifetime": f"{is_leaf} ? math.random(2.5, 4.0) : math.random(0.9, 1.7)"
            },
            "minecraft:particle_initial_speed": f"{is_leaf} ? (2.5 + v.wind_str * 3.0) : (6.0 + v.wind_str * 7.0)",
            "minecraft:particle_initial_spin": {
                "rotation": f"{is_leaf} ? math.random(0, 360) : 0",
                "rotation_rate": f"{is_leaf} ? math.random(-220, 220) : 0",
            },
            "minecraft:particle_motion_dynamic": {
                "linear_acceleration": [
                    f"{is_leaf} ? (v.wind_x * (2.0 + v.wind_str * 2.4) + math.cos(v.particle_age * 420 + v.particle_random_3 * 360) * 2.2) : 0",
                    f"{is_leaf} ? (-1.2 + math.sin(v.particle_age * 520 + v.particle_random_2 * 360) * 2.4) : math.sin(v.particle_age * 300 + v.particle_random_3 * 360) * 0.6",
                    f"{is_leaf} ? (v.wind_z * (2.0 + v.wind_str * 2.4) + math.sin(v.particle_age * 380 + v.particle_random_1 * 360) * 2.2) : 0",
                ],
                "linear_drag_coefficient": f"{is_leaf} ? 0.8 : 0",
            },
            "minecraft:particle_motion_collision": {
                "collision_radius": 0.05,
                "expire_on_contact": True,
            },
            "minecraft:particle_appearance_billboard": {
                "size": [
                    f"{is_leaf} ? 0.13 : {streak_len}",
                    f"{is_leaf} ? 0.13 : {streak_len} * 0.25",
                ],
                "facing_camera_mode": "lookat_xyz",
                "uv": {
                    "texture_width": 32,
                    "texture_height": 32,
                    "uv": [
                        f"{is_leaf} ? math.floor(v.particle_random_1 * 4) * 8 : math.floor(v.particle_random_2 * 2) * 16",
                        f"{is_leaf} ? 0 : (v.particle_random_3 < 0.5 ? 24 : 28)",
                    ],
                    "uv_size": [f"{is_leaf} ? 8 : 16", f"{is_leaf} ? 8 : 4"],
                },
            },
            "minecraft:particle_appearance_lighting": {},
            "minecraft:particle_appearance_tinting": {
                "color": [
                    1,
                    1,
                    1,
                    f"{is_leaf} ? math.clamp((v.particle_lifetime - v.particle_age) * 2.0, 0, 1) : "
                    "math.clamp(math.min(v.particle_age * 4.0, (v.particle_lifetime - v.particle_age) * 3.0), 0, 1) * (0.35 + v.wind_str * 0.35)",
                ]
            },
        },
        material="particles_blend",
    )


def drifting_flora(identifier: str, uv_row: int, count_var: str, half_x: float, half_y: float, fall: float,
                   lifetime: tuple[float, float], size: tuple[float, float]) -> dict:
    """Leaves / petals that flutter down with the wind, settle on the ground and fade away."""
    return particle(
        identifier,
        {
            "minecraft:emitter_rate_instant": {"num_particles": count_var},
            "minecraft:emitter_lifetime_once": {"active_time": 0},
            "minecraft:emitter_shape_box": {
                "offset": [0, 0, 0],
                "half_dimensions": [half_x, half_y, half_x],
                "direction": [0, -1, 0],
            },
            "minecraft:particle_lifetime_expression": {
                "max_lifetime": f"math.random({lifetime[0]}, {lifetime[1]})"
            },
            "minecraft:particle_initial_speed": 0.3,
            "minecraft:particle_initial_spin": {
                "rotation": "math.random(0, 360)",
                "rotation_rate": "math.random(-120, 120)",
            },
            "minecraft:particle_motion_dynamic": {
                "linear_acceleration": [
                    "v.wind_x * (0.6 + v.wind_str * 2.0) + math.cos(v.particle_age * (180 + v.particle_random_3 * 160)) * 1.4",
                    f"-{fall} + math.sin(v.particle_age * (240 + v.particle_random_4 * 120)) * 0.6",
                    "v.wind_z * (0.6 + v.wind_str * 2.0) + math.sin(v.particle_age * (180 + v.particle_random_3 * 160)) * 1.4",
                ],
                "linear_drag_coefficient": 1.2,
                "rotation_drag_coefficient": 0.45,
            },
            "minecraft:particle_motion_collision": {
                "collision_drag": 12,
                "collision_radius": 0.06,
                "coefficient_of_restitution": 0,
                "expire_on_contact": False,
            },
            "minecraft:particle_appearance_billboard": {
                "size": [f"{size[0]} + v.particle_random_1 * {size[1] - size[0]}",
                         f"{size[0]} + v.particle_random_1 * {size[1] - size[0]}"],
                "facing_camera_mode": "lookat_xyz",
                "uv": {
                    "texture_width": 32,
                    "texture_height": 32,
                    "uv": ["math.floor(v.particle_random_2 * 4) * 8", uv_row],
                    "uv_size": [8, 8],
                },
            },
            "minecraft:particle_appearance_lighting": {},
            "minecraft:particle_appearance_tinting": {
                "color": [1, 1, 1, "math.clamp(math.min(v.particle_age * 3.0, (v.particle_lifetime - v.particle_age) * 1.2), 0, 1)"]
            },
        },
        material="particles_alpha",
    )


def gen_particles() -> list[str]:
    effects = {
        "winter_snowfall": snowfall("winter_snowfall", "v.snow_count", "v.snow_radius"),
        "winter_snowfall_near": snowfall("winter_snowfall_near", "v.snow_count", "v.snow_radius"),
        "seasonal_wind_gust": wind_gust(),
        "autumn_falling_leaves": drifting_flora(
            "autumn_falling_leaves", 0, "v.leaf_count", 1.6, 0.2, 1.0, (6.0, 9.0), (0.11, 0.17)
        ),
        "spring_blossom_petals": drifting_flora(
            "spring_blossom_petals", 16, "v.petal_count", 9.0, 2.5, 0.7, (5.0, 8.0), (0.08, 0.13)
        ),
    }
    for name, data in effects.items():
        (PARTICLE_DIR / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return [f"{NS}:{n}" for n in effects]


# ==============================================================================
# FOG (pushed per player with /fog while snow falls outdoors)
# ==============================================================================
def fog(identifier: str, air: dict) -> dict:
    return {
        "format_version": "1.16.100",
        "minecraft:fog_settings": {
            "description": {"identifier": f"{NS}:{identifier}"},
            "distance": {"air": air, "weather": dict(air)},
        },
    }


def gen_fogs() -> list[str]:
    fogs = {
        "winter_snowfall_fog": fog(
            "winter_snowfall_fog",
            {"fog_start": 0.12, "fog_end": 0.72, "fog_color": "#C9D3DE", "render_distance_type": "render"},
        ),
        "winter_blizzard_fog": fog(
            "winter_blizzard_fog",
            {"fog_start": 1.0, "fog_end": 30.0, "fog_color": "#DCE3EA", "render_distance_type": "fixed"},
        ),
    }
    for name, data in fogs.items():
        (FOG_DIR / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return [f"{NS}:{n}" for n in fogs]


def main() -> None:
    gen_atlas()
    parts = gen_particles()
    fogs = gen_fogs()
    print(f"Generated seasonal particle atlas, {len(parts)} particle effects and {len(fogs)} fog settings.")


if __name__ == "__main__":
    main()
