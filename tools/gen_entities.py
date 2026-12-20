#!/usr/bin/env python3
"""Generate all custom mobs, projectiles, spawn rules, entity loot tables,
3D Bedrock .geo.json models, animations, animation controllers, render controllers,
and client entity definitions for Larson's Medieval Mod (Bedrock 1.26.70)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BP = ROOT / "packs" / "BP"
RP = ROOT / "packs" / "RP"
NS = "larsons_medieval"
FMT = "1.26.70"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def build_render_controllers() -> None:
    write_json(
        RP / "render_controllers" / f"{NS}.render_controllers.json",
        {
            "format_version": "1.10.0",
            "render_controllers": {
                f"controller.render.{NS}.entity": {
                    "geometry": "Geometry.default",
                    "materials": [{"*": "Material.default"}],
                    "textures": ["Texture.default"],
                },
                f"controller.render.{NS}.emissive": {
                    "geometry": "Geometry.default",
                    "materials": [{"*": "Material.default"}],
                    "textures": ["Texture.default"],
                    "ignore_lighting": True,
                },
            },
        },
    )


def build_models() -> None:
    # 1. OVERWORLD DRAGON (128x128 UV)
    # Proportions: fierce medium-large Overworld dragon (~4.5 blocks wingspan, 2.2 blocks tall)
    dragon_geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.overworld_dragon",
                    "texture_width": 128,
                    "texture_height": 128,
                    "visible_bounds_width": 8,
                    "visible_bounds_height": 5,
                    "visible_bounds_offset": [0, 1.5, 0],
                },
                "bones": [
                    {
                        "name": "root",
                        "pivot": [0, 0, 0],
                    },
                    {
                        "name": "body",
                        "parent": "root",
                        "pivot": [0, 18, 0],
                        "cubes": [
                            {"origin": [-8, 12, -14], "size": [16, 12, 28], "uv": [0, 0]},
                            # Dorsal ridge spines
                            {"origin": [-1.5, 24, -10], "size": [3, 4, 6], "uv": [0, 40]},
                            {"origin": [-1.5, 24, -1], "size": [3, 5, 6], "uv": [0, 40]},
                            {"origin": [-1.5, 24, 8], "size": [3, 4, 5], "uv": [0, 40]},
                        ],
                    },
                    {
                        "name": "neck",
                        "parent": "body",
                        "pivot": [0, 20, -13],
                        "cubes": [
                            {"origin": [-4, 17, -25], "size": [8, 8, 13], "uv": [60, 0]},
                            {"origin": [-1, 25, -23], "size": [2, 3, 9], "uv": [0, 40]},
                        ],
                    },
                    {
                        "name": "head",
                        "parent": "neck",
                        "pivot": [0, 22, -25],
                        "cubes": [
                            # Cranium
                            {"origin": [-5, 18, -35], "size": [10, 9, 11], "uv": [60, 22]},
                            # Upper snout
                            {"origin": [-3.5, 19, -43], "size": [7, 5, 9], "uv": [60, 42]},
                            # Horns
                            {"origin": [-5, 26, -30], "size": [2, 3, 10], "rotation": [18, -10, 0], "pivot": [-4, 26, -29], "uv": [96, 0]},
                            {"origin": [3, 26, -30], "size": [2, 3, 10], "rotation": [18, 10, 0], "pivot": [4, 26, -29], "uv": [96, 0]},
                        ],
                    },
                    {
                        "name": "jaw",
                        "parent": "head",
                        "pivot": [0, 19, -34],
                        "cubes": [
                            {"origin": [-3, 16.5, -42], "size": [6, 2.5, 9], "uv": [92, 42]},
                        ],
                    },
                    {
                        "name": "wing_left",
                        "parent": "body",
                        "pivot": [8, 22, -6],
                        "cubes": [
                            {"origin": [8, 20, -10], "size": [24, 3, 4], "uv": [0, 56]},
                            {"origin": [8, 21, -6], "size": [24, 1, 18], "uv": [0, 64]},
                        ],
                    },
                    {
                        "name": "wing_left_tip",
                        "parent": "wing_left",
                        "pivot": [32, 21, -8],
                        "cubes": [
                            {"origin": [32, 20.5, -10], "size": [22, 2, 3], "uv": [0, 84]},
                            {"origin": [32, 21, -7], "size": [22, 1, 16], "uv": [0, 90]},
                        ],
                    },
                    {
                        "name": "wing_right",
                        "parent": "body",
                        "pivot": [-8, 22, -6],
                        "cubes": [
                            {"origin": [-32, 20, -10], "size": [24, 3, 4], "uv": [0, 56], "mirror": True},
                            {"origin": [-32, 21, -6], "size": [24, 1, 18], "uv": [0, 64], "mirror": True},
                        ],
                    },
                    {
                        "name": "wing_right_tip",
                        "parent": "wing_right",
                        "pivot": [-32, 21, -8],
                        "cubes": [
                            {"origin": [-54, 20.5, -10], "size": [22, 2, 3], "uv": [0, 84], "mirror": True},
                            {"origin": [-54, 21, -7], "size": [22, 1, 16], "uv": [0, 90], "mirror": True},
                        ],
                    },
                    {
                        "name": "tail1",
                        "parent": "body",
                        "pivot": [0, 18, 14],
                        "cubes": [
                            {"origin": [-4.5, 14, 14], "size": [9, 8, 14], "uv": [56, 56]},
                            {"origin": [-1, 22, 16], "size": [2, 3, 10], "uv": [0, 40]},
                        ],
                    },
                    {
                        "name": "tail2",
                        "parent": "tail1",
                        "pivot": [0, 17, 28],
                        "cubes": [
                            {"origin": [-3, 14.5, 28], "size": [6, 6, 14], "uv": [56, 80]},
                            {"origin": [-1, 20.5, 31], "size": [2, 3, 9], "uv": [0, 40]},
                        ],
                    },
                    {
                        "name": "tail3",
                        "parent": "tail2",
                        "pivot": [0, 17, 42],
                        "cubes": [
                            {"origin": [-2, 15, 42], "size": [4, 4, 12], "uv": [88, 80]},
                            {"origin": [-4, 16, 48], "size": [8, 2, 6], "uv": [88, 98]},
                        ],
                    },
                    {
                        "name": "leg_fl",
                        "parent": "body",
                        "pivot": [7, 14, -8],
                        "cubes": [
                            {"origin": [5, 0, -11], "size": [5, 14, 6], "uv": [102, 16]},
                        ],
                    },
                    {
                        "name": "leg_fr",
                        "parent": "body",
                        "pivot": [-7, 14, -8],
                        "cubes": [
                            {"origin": [-10, 0, -11], "size": [5, 14, 6], "uv": [102, 16], "mirror": True},
                        ],
                    },
                    {
                        "name": "leg_bl",
                        "parent": "body",
                        "pivot": [7, 14, 9],
                        "cubes": [
                            {"origin": [5, 0, 6], "size": [6, 14, 7], "uv": [100, 56]},
                        ],
                    },
                    {
                        "name": "leg_br",
                        "parent": "body",
                        "pivot": [-7, 14, 9],
                        "cubes": [
                            {"origin": [-11, 0, 6], "size": [6, 14, 7], "uv": [100, 56], "mirror": True},
                        ],
                    },
                ],
            }
        ],
    }
    write_json(RP / "models" / "entity" / "overworld_dragon.geo.json", dragon_geo)

    # 2. WILD BOAR (64x64 UV)
    boar_geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.boar",
                    "texture_width": 64,
                    "texture_height": 64,
                    "visible_bounds_width": 3,
                    "visible_bounds_height": 2,
                    "visible_bounds_offset": [0, 0.75, 0],
                },
                "bones": [
                    {
                        "name": "body",
                        "pivot": [0, 11, 0],
                        "cubes": [
                            # Thick barrel torso
                            {"origin": [-5.5, 6, -8.5], "size": [11, 9, 17], "uv": [0, 0]},
                            # Bristled ridgeback mane
                            {"origin": [-1.5, 15, -7.5], "size": [3, 2.5, 12], "uv": [0, 26]},
                            # Curly short tail
                            {"origin": [-1, 11, 8.5], "size": [2, 3, 2], "rotation": [25, 0, 0], "pivot": [0, 12, 8.5], "uv": [40, 0]},
                        ],
                    },
                    {
                        "name": "head",
                        "parent": "body",
                        "pivot": [0, 11, -8],
                        "cubes": [
                            # Head block
                            {"origin": [-4.5, 7, -15], "size": [9, 8, 8], "uv": [30, 26]},
                            # Snout
                            {"origin": [-2.5, 7.5, -18], "size": [5, 4, 3], "uv": [0, 42]},
                            # Curved ivory tusks!
                            {"origin": [-4, 8, -19.5], "size": [1.5, 4, 1.5], "rotation": [25, 0, -15], "pivot": [-3.2, 8.5, -18], "uv": [20, 42]},
                            {"origin": [2.5, 8, -19.5], "size": [1.5, 4, 1.5], "rotation": [25, 0, 15], "pivot": [3.2, 8.5, -18], "uv": [20, 42]},
                            # Ears
                            {"origin": [-5.5, 13, -12], "size": [2, 3, 3], "rotation": [0, 0, -20], "pivot": [-4.5, 14, -10.5], "uv": [40, 8]},
                            {"origin": [3.5, 13, -12], "size": [2, 3, 3], "rotation": [0, 0, 20], "pivot": [4.5, 14, -10.5], "uv": [40, 8]},
                        ],
                    },
                    {
                        "name": "leg0",
                        "parent": "body",
                        "pivot": [-3.5, 6, -5.5],
                        "cubes": [{"origin": [-5, 0, -7], "size": [3, 6, 3], "uv": [0, 50]}],
                    },
                    {
                        "name": "leg1",
                        "parent": "body",
                        "pivot": [3.5, 6, -5.5],
                        "cubes": [{"origin": [2, 0, -7], "size": [3, 6, 3], "uv": [0, 50], "mirror": True}],
                    },
                    {
                        "name": "leg2",
                        "parent": "body",
                        "pivot": [-3.5, 6, 5.5],
                        "cubes": [{"origin": [-5, 0, 4], "size": [3, 6, 3], "uv": [14, 50]}],
                    },
                    {
                        "name": "leg3",
                        "parent": "body",
                        "pivot": [3.5, 6, 5.5],
                        "cubes": [{"origin": [2, 0, 4], "size": [3, 6, 3], "uv": [14, 50], "mirror": True}],
                    },
                ],
            }
        ],
    }
    write_json(RP / "models" / "entity" / "boar.geo.json", boar_geo)

    # 3. ORC WARRIOR (64x64 UV)
    orc_geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.orc",
                    "texture_width": 64,
                    "texture_height": 64,
                    "visible_bounds_width": 3,
                    "visible_bounds_height": 3,
                    "visible_bounds_offset": [0, 1.2, 0],
                },
                "bones": [
                    {"name": "root", "pivot": [0, 0, 0]},
                    {
                        "name": "body",
                        "parent": "root",
                        "pivot": [0, 26, 0],
                        "cubes": [
                            # Broad muscular armored torso
                            {"origin": [-5.5, 13, -3.5], "size": [11, 13, 7], "uv": [0, 18]},
                            # Iron belt & war kilt
                            {"origin": [-5.7, 11, -3.7], "size": [11.4, 3, 7.4], "uv": [0, 38]},
                        ],
                    },
                    {
                        "name": "head",
                        "parent": "body",
                        "pivot": [0, 26, 0],
                        "cubes": [
                            {"origin": [-4.5, 26, -4.5], "size": [9, 9, 9], "uv": [0, 0]},
                            # Heavy brow
                            {"origin": [-4.7, 31.5, -5.2], "size": [9.4, 2, 2], "uv": [36, 0]},
                            # Protruding lower jaw tusks
                            {"origin": [-3.2, 26.5, -5.5], "size": [1.2, 2.5, 1.2], "uv": [36, 6]},
                            {"origin": [2.0, 26.5, -5.5], "size": [1.2, 2.5, 1.2], "uv": [36, 6]},
                            # Pointed ears
                            {"origin": [-6.5, 29, -1], "size": [2, 2, 2], "uv": [44, 6]},
                            {"origin": [4.5, 29, -1], "size": [2, 2, 2], "uv": [44, 6]},
                        ],
                    },
                    {
                        "name": "rightArm",
                        "parent": "body",
                        "pivot": [-7.5, 24, 0],
                        "cubes": [
                            {"origin": [-10, 13, -2.5], "size": [4.5, 13, 5], "uv": [36, 18]},
                            # Iron pauldron
                            {"origin": [-10.5, 22, -3], "size": [5.5, 4.5, 6], "uv": [36, 36]},
                        ],
                    },
                    {
                        "name": "rightItem",
                        "parent": "rightArm",
                        "pivot": [-8, 14, 1],
                    },
                    {
                        "name": "leftArm",
                        "parent": "body",
                        "pivot": [7.5, 24, 0],
                        "cubes": [
                            {"origin": [5.5, 13, -2.5], "size": [4.5, 13, 5], "uv": [36, 18], "mirror": True},
                            {"origin": [5, 22, -3], "size": [5.5, 4.5, 6], "uv": [36, 36], "mirror": True},
                        ],
                    },
                    {
                        "name": "rightLeg",
                        "parent": "root",
                        "pivot": [-2.7, 13, 0],
                        "cubes": [{"origin": [-5, 0, -2.5], "size": [4.5, 13, 5], "uv": [0, 48]}],
                    },
                    {
                        "name": "leftLeg",
                        "parent": "root",
                        "pivot": [2.7, 13, 0],
                        "cubes": [{"origin": [0.5, 0, -2.5], "size": [4.5, 13, 5], "uv": [0, 48], "mirror": True}],
                    },
                ],
            }
        ],
    }
    write_json(RP / "models" / "entity" / "orc.geo.json", orc_geo)

    # 4. MEDIEVAL WIZARD (64x64 UV)
    wizard_geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.wizard",
                    "texture_width": 64,
                    "texture_height": 64,
                    "visible_bounds_width": 3,
                    "visible_bounds_height": 3.5,
                    "visible_bounds_offset": [0, 1.4, 0],
                },
                "bones": [
                    {"name": "root", "pivot": [0, 0, 0]},
                    {
                        "name": "body",
                        "parent": "root",
                        "pivot": [0, 24, 0],
                        "cubes": [
                            # Flowing arcane robe
                            {"origin": [-4.5, 5, -3], "size": [9, 19, 6], "uv": [0, 18]},
                            # Cloak mantle over shoulders
                            {"origin": [-5, 20, -3.5], "size": [10, 4, 7], "uv": [30, 18]},
                        ],
                    },
                    {
                        "name": "head",
                        "parent": "body",
                        "pivot": [0, 24, 0],
                        "cubes": [
                            {"origin": [-4, 24, -4], "size": [8, 8, 8], "uv": [0, 0]},
                            # Long silver beard
                            {"origin": [-3, 18, -4.3], "size": [6, 6.5, 1.5], "uv": [32, 0]},
                            # Pointed wizard hat brim
                            {"origin": [-6.5, 31.5, -6.5], "size": [13, 1.5, 13], "uv": [0, 44]},
                            # Hat cone base
                            {"origin": [-4, 33, -4], "size": [8, 4.5, 8], "uv": [32, 30]},
                            # Hat cone mid (tilted slightly back)
                            {"origin": [-2.7, 37, -2.5], "size": [5.4, 4.5, 5.4], "rotation": [-12, 0, 0], "pivot": [0, 37, 0], "uv": [36, 44]},
                            # Hat tip
                            {"origin": [-1.5, 41, -1], "size": [3, 4, 3], "rotation": [-24, 0, 0], "pivot": [0, 41, 0.5], "uv": [52, 44]},
                        ],
                    },
                    {
                        "name": "rightArm",
                        "parent": "body",
                        "pivot": [-5.5, 22, 0],
                        "cubes": [
                            {"origin": [-8, 12, -2], "size": [3.5, 12, 4], "uv": [48, 0]},
                            # Built-in Wizard Staff with glowing crystal tip!
                            {"origin": [-7, 2, -6], "size": [1.5, 24, 1.5], "rotation": [12, 0, 0], "pivot": [-6.25, 14, -3], "uv": [56, 20]},
                            {"origin": [-8, 25, -4], "size": [3.5, 3.5, 3.5], "uv": [48, 54]},
                        ],
                    },
                    {
                        "name": "leftArm",
                        "parent": "body",
                        "pivot": [5.5, 22, 0],
                        "cubes": [
                            {"origin": [4.5, 12, -2], "size": [3.5, 12, 4], "uv": [48, 0], "mirror": True},
                        ],
                    },
                    {
                        "name": "rightLeg",
                        "parent": "root",
                        "pivot": [-2, 6, 0],
                        "cubes": [{"origin": [-3.8, 0, -2], "size": [3.6, 6, 4], "uv": [0, 54]}],
                    },
                    {
                        "name": "leftLeg",
                        "parent": "root",
                        "pivot": [2, 6, 0],
                        "cubes": [{"origin": [0.2, 0, -2], "size": [3.6, 6, 4], "uv": [0, 54], "mirror": True}],
                    },
                ],
            }
        ],
    }
    write_json(RP / "models" / "entity" / "wizard.geo.json", wizard_geo)

    # 5. PROJECTILE ORB (32x32 UV — shared by Dragon Fireball & Arcane Bolt)
    orb_geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.projectile_orb",
                    "texture_width": 32,
                    "texture_height": 32,
                    "visible_bounds_width": 2,
                    "visible_bounds_height": 2,
                    "visible_bounds_offset": [0, 0.25, 0],
                },
                "bones": [
                    {
                        "name": "orb",
                        "pivot": [0, 4, 0],
                        "cubes": [
                            {"origin": [-3, 1, -3], "size": [6, 6, 6], "uv": [0, 0]},
                            {"origin": [-2, 0, -2], "size": [4, 8, 4], "uv": [0, 14]},
                            {"origin": [-4, 2, -2], "size": [8, 4, 4], "uv": [0, 14]},
                        ],
                    }
                ],
            }
        ],
    }
    write_json(RP / "models" / "entity" / "projectile_orb.geo.json", orb_geo)


def build_animations() -> None:
    write_json(
        RP / "animations" / f"{NS}_mobs.animation.json",
        {
            "format_version": "1.8.0",
            "animations": {
                f"animation.{NS}.dragon.fly": {
                    "loop": True,
                    "bones": {
                        "wing_left": {"rotation": [0, 0, "math.sin(q.life_time * 320) * 32"]},
                        "wing_left_tip": {"rotation": [0, 0, "math.sin(q.life_time * 320 - 45) * 24"]},
                        "wing_right": {"rotation": [0, 0, "-math.sin(q.life_time * 320) * 32"]},
                        "wing_right_tip": {"rotation": [0, 0, "-math.sin(q.life_time * 320 - 45) * 24"]},
                        "tail1": {"rotation": ["math.sin(q.life_time * 180) * 6", "math.cos(q.life_time * 160) * 10", 0]},
                        "tail2": {"rotation": ["math.sin(q.life_time * 180 - 40) * 8", "math.cos(q.life_time * 160 - 40) * 12", 0]},
                        "tail3": {"rotation": ["math.sin(q.life_time * 180 - 80) * 10", "math.cos(q.life_time * 160 - 80) * 14", 0]},
                        "jaw": {"rotation": ["math.abs(math.sin(q.life_time * 120)) * 12", 0, 0]},
                    },
                },
                f"animation.{NS}.dragon.look": {
                    "loop": True,
                    "bones": {
                        "head": {
                            "rotation": ["q.target_x_rotation * 0.6", "q.target_y_rotation * 0.6", 0]
                        }
                    },
                },
                f"animation.{NS}.boar.walk": {
                    "loop": True,
                    "bones": {
                        "leg0": {"rotation": ["math.cos(q.modified_distance_moved * 38.17) * 55 * q.modified_move_speed", 0, 0]},
                        "leg1": {"rotation": ["-math.cos(q.modified_distance_moved * 38.17) * 55 * q.modified_move_speed", 0, 0]},
                        "leg2": {"rotation": ["-math.cos(q.modified_distance_moved * 38.17) * 55 * q.modified_move_speed", 0, 0]},
                        "leg3": {"rotation": ["math.cos(q.modified_distance_moved * 38.17) * 55 * q.modified_move_speed", 0, 0]},
                        "head": {"rotation": ["q.target_x_rotation", "q.target_y_rotation", 0]},
                    },
                },
                f"animation.{NS}.humanoid.walk": {
                    "loop": True,
                    "bones": {
                        "head": {"rotation": ["q.target_x_rotation", "q.target_y_rotation", 0]},
                        "rightLeg": {"rotation": ["math.cos(q.modified_distance_moved * 38.17) * 50 * q.modified_move_speed", 0, 0]},
                        "leftLeg": {"rotation": ["-math.cos(q.modified_distance_moved * 38.17) * 50 * q.modified_move_speed", 0, 0]},
                        "rightArm": {"rotation": ["-math.cos(q.modified_distance_moved * 38.17) * 40 * q.modified_move_speed", 0, 0]},
                        "leftArm": {"rotation": ["math.cos(q.modified_distance_moved * 38.17) * 40 * q.modified_move_speed", 0, 0]},
                    },
                },
                f"animation.{NS}.humanoid.attack": {
                    "loop": True,
                    "bones": {
                        "rightArm": {
                            "rotation": ["-math.sin(variable.attack_time * 180) * 90", 0, 0]
                        }
                    },
                },
                f"animation.{NS}.wizard.cast": {
                    "loop": True,
                    "bones": {
                        "rightArm": {"rotation": ["-35 - math.sin(q.life_time * 240) * 12", 0, 5]},
                        "leftArm": {"rotation": ["-20 + math.sin(q.life_time * 200) * 8", 0, -8]},
                    },
                },
                f"animation.{NS}.orb.spin": {
                    "loop": True,
                    "bones": {
                        "orb": {"rotation": ["q.life_time * 260", "q.life_time * 360", 0]}
                    },
                },
            },
        },
    )


def build_bp_and_rp_entities() -> None:
    # --- Loot Tables ---
    write_json(
        BP / "loot_tables" / NS / "entities" / "overworld_dragon.json",
        {
            "pools": [
                {
                    "rolls": 1,
                    "entries": [
                        {
                            "type": "item",
                            "name": f"{NS}:dragon_scale",
                            "functions": [{"function": "set_count", "count": {"min": 3, "max": 6}}],
                        }
                    ],
                },
                {
                    "rolls": {"min": 2, "max": 3},
                    "entries": [
                        {"type": "item", "name": f"{NS}:ruby", "weight": 3, "functions": [{"function": "set_count", "count": {"min": 2, "max": 4}}]},
                        {"type": "item", "name": f"{NS}:sapphire", "weight": 3, "functions": [{"function": "set_count", "count": {"min": 2, "max": 4}}]},
                        {"type": "item", "name": "minecraft:gold_ingot", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 6, "max": 14}}]},
                        {"type": "item", "name": "minecraft:emerald", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 4, "max": 9}}]},
                    ],
                },
            ]
        },
    )

    write_json(
        BP / "loot_tables" / NS / "entities" / "boar.json",
        {
            "pools": [
                {
                    "rolls": 1,
                    "entries": [
                        {
                            "type": "item",
                            "name": "minecraft:porkchop",
                            "functions": [{"function": "set_count", "count": {"min": 2, "max": 4}}],
                        }
                    ],
                },
                {
                    "rolls": 1,
                    "entries": [
                        {
                            "type": "item",
                            "name": "minecraft:leather",
                            "functions": [{"function": "set_count", "count": {"min": 1, "max": 2}}],
                        }
                    ],
                },
                {
                    "rolls": 1,
                    "entries": [
                        {"type": "item", "name": f"{NS}:boar_tusk", "weight": 3},
                        {"type": "empty", "weight": 2},
                    ],
                },
            ]
        },
    )

    write_json(
        BP / "loot_tables" / NS / "entities" / "orc.json",
        {
            "pools": [
                {
                    "rolls": 1,
                    "entries": [
                        {"type": "item", "name": f"{NS}:bronze_ingot", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                        {"type": "item", "name": "minecraft:iron_ingot", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 1, "max": 2}}]},
                        {"type": "item", "name": "minecraft:emerald", "weight": 3, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                    ],
                },
                {
                    "rolls": 1,
                    "entries": [
                        {"type": "item", "name": f"{NS}:iron_battleaxe", "weight": 2},
                        {"type": "item", "name": f"{NS}:bronze_warhammer", "weight": 2},
                        {"type": "empty", "weight": 12},
                    ],
                },
            ]
        },
    )

    write_json(
        BP / "loot_tables" / NS / "entities" / "orc_gear.json",
        {
            "pools": [
                {
                    "rolls": 1,
                    "entries": [
                        {"type": "item", "name": f"{NS}:iron_battleaxe", "weight": 4},
                        {"type": "item", "name": f"{NS}:bronze_battleaxe", "weight": 4},
                        {"type": "item", "name": f"{NS}:bronze_warhammer", "weight": 3},
                        {"type": "item", "name": f"{NS}:iron_greatsword", "weight": 2},
                    ],
                }
            ]
        },
    )

    write_json(
        BP / "loot_tables" / NS / "entities" / "wizard.json",
        {
            "pools": [
                {
                    "rolls": {"min": 1, "max": 2},
                    "entries": [
                        {"type": "item", "name": f"{NS}:citrine_shard", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                        {"type": "item", "name": f"{NS}:quartz_crystal", "weight": 5, "functions": [{"function": "set_count", "count": {"min": 1, "max": 3}}]},
                        {"type": "item", "name": f"{NS}:sapphire", "weight": 2},
                        {"type": "item", "name": f"{NS}:ruby", "weight": 2},
                        {"type": "item", "name": "minecraft:glowstone_dust", "weight": 4, "functions": [{"function": "set_count", "count": {"min": 2, "max": 4}}]},
                    ],
                },
                {
                    "rolls": 1,
                    "entries": [
                        {"type": "item", "name": f"{NS}:citrine_staff", "weight": 1},
                        {"type": "item", "name": f"{NS}:sapphire_staff", "weight": 1},
                        {"type": "empty", "weight": 10},
                    ],
                },
            ]
        },
    )

    # --- 1. PROJECTILE: DRAGON FIREBALL ---
    write_json(
        BP / "entities" / "dragon_fireball.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:dragon_fireball",
                    "is_spawnable": False,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:type_family": {"family": ["projectile"]},
                    "minecraft:collision_box": {"width": 0.45, "height": 0.45},
                    "minecraft:damage_sensor": {
                        "triggers": [{"deals_damage": "no"}]
                    },
                    "minecraft:projectile": {
                        "on_hit": {
                            "impact_damage": {
                                "damage": {"min": 7, "max": 10},
                                "knockback": True,
                            },
                            "remove_on_hit": {},
                        },
                        "power": 1.45,
                        "gravity": 0.015,
                        "inertia": 1.0,
                        "anchor": "eye_height",
                        "offset": [0, -0.2, 0],
                        "catch_fire": True,
                        "on_fire_time": 4,
                        "reflect_on_hurt": True,
                        "lifetime": {"min": 8.0, "max": 10.0},
                        "particle": "flame",
                    },
                    "minecraft:physics": {"has_gravity": False, "has_collision": True},
                    "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                },
            },
        },
    )

    # --- 2. PROJECTILE: ARCANE BOLT ---
    write_json(
        BP / "entities" / "arcane_bolt.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:arcane_bolt",
                    "is_spawnable": False,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:type_family": {"family": ["projectile"]},
                    "minecraft:collision_box": {"width": 0.35, "height": 0.35},
                    "minecraft:damage_sensor": {
                        "triggers": [{"deals_damage": "no"}]
                    },
                    "minecraft:projectile": {
                        "on_hit": {
                            "impact_damage": {
                                "damage": {"min": 5, "max": 7},
                                "knockback": True,
                            },
                            "remove_on_hit": {},
                        },
                        "power": 1.6,
                        "gravity": 0.01,
                        "inertia": 1.0,
                        "anchor": "eye_height",
                        "offset": [0, -0.1, 0],
                        "lifetime": {"min": 6.0, "max": 8.0},
                        "particle": "crit",
                    },
                    "minecraft:physics": {"has_gravity": False, "has_collision": True},
                    "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                },
            },
        },
    )

    # --- 3. OVERWORLD DRAGON (120 HP, no regen towers, guards treasure hoards!) ---
    write_json(
        BP / "entities" / "overworld_dragon.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:overworld_dragon",
                    "is_spawnable": True,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:is_hidden_when_invisible": {},
                    "minecraft:type_family": {
                        "family": ["dragon", "overworld_dragon", "boss", "monster", "mob"]
                    },
                    "minecraft:health": {"value": 120, "max": 120},
                    "minecraft:boss": {
                        "should_darken_sky": False,
                        "hud_range": 48,
                        "name": "Overworld Dragon",
                    },
                    "minecraft:collision_box": {"width": 2.6, "height": 2.2},
                    "minecraft:fire_immune": {},
                    "minecraft:knockback_resistance": {"value": 0.75},
                    "minecraft:can_fly": {},
                    "minecraft:movement": {"value": 0.34},
                    "minecraft:flying_speed": {"value": 0.42},
                    "minecraft:navigation.hover": {
                        "can_path_over_water": True,
                        "can_sink": False,
                        "can_pass_doors": False,
                        "can_path_from_air": True,
                        "avoid_water": True,
                        "avoid_damage_blocks": True,
                        "avoid_sun": False,
                    },
                    "minecraft:movement.hover": {},
                    "minecraft:jump.static": {},
                    "minecraft:follow_range": {"value": 42, "max": 48},
                    "minecraft:attack": {"damage": 9},
                    "minecraft:shooter": {"def": f"{NS}:dragon_fireball"},
                    "minecraft:loot": {"table": f"loot_tables/{NS}/entities/overworld_dragon.json"},
                    "minecraft:experience_reward": {"on_death": "query.last_hit_by_player ? 120 : 0"},
                    "minecraft:persistent": {},
                    "minecraft:damage_sensor": {
                        "triggers": [
                            {"cause": "fall", "deals_damage": "no"},
                            {"cause": "fire", "deals_damage": "no"},
                            {"cause": "fire_tick", "deals_damage": "no"},
                            {"cause": "lava", "deals_damage": "no"},
                        ]
                    },
                    "minecraft:behavior.hurt_by_target": {"priority": 1},
                    "minecraft:behavior.nearest_attackable_target": {
                        "priority": 2,
                        "reselect_targets": True,
                        "must_see": False,
                        "scan_interval": 10,
                        "entity_types": [
                            {
                                "filters": {
                                    "any_of": [
                                        {"test": "is_family", "subject": "other", "value": "player"},
                                        {"test": "is_family", "subject": "other", "value": "irongolem"},
                                    ]
                                },
                                "max_dist": 40,
                            }
                        ],
                    },
                    "minecraft:behavior.ranged_attack": {
                        "priority": 3,
                        "attack_interval": {"min": 2.4, "max": 3.8},
                        "attack_range": {"min": 6.0, "max": 30.0},
                        "in_range_movement_mode": "follow_target",
                        "speed_multiplier": 1.15,
                    },
                    "minecraft:behavior.melee_attack": {
                        "priority": 4,
                        "speed_multiplier": 1.25,
                        "track_target": True,
                    },
                    "minecraft:behavior.random_hover": {
                        "priority": 6,
                        "xz_dist": 18,
                        "y_dist": 8,
                        "y_offset": 3,
                        "interval": 1,
                        "hover_height": {"min": 4, "max": 14},
                    },
                    "minecraft:behavior.look_at_player": {
                        "priority": 7,
                        "look_distance": 24,
                    },
                    "minecraft:physics": {"has_gravity": False},
                    "minecraft:pushable": {"is_pushable": True, "is_pushable_by_piston": True},
                    "minecraft:conditional_bandwidth_optimization": {},
                },
            },
        },
    )

    # --- 4. WILD BOAR (Hostile Pig!) ---
    write_json(
        BP / "entities" / "boar.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:boar",
                    "is_spawnable": True,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:is_hidden_when_invisible": {},
                    "minecraft:type_family": {
                        "family": ["boar", "beast", "monster", "mob"]
                    },
                    "minecraft:health": {"value": 20, "max": 20},
                    "minecraft:collision_box": {"width": 1.0, "height": 0.95},
                    "minecraft:movement": {"value": 0.28},
                    "minecraft:navigation.walk": {
                        "can_path_over_water": True,
                        "avoid_water": True,
                        "avoid_damage_blocks": True,
                    },
                    "minecraft:movement.basic": {},
                    "minecraft:jump.static": {},
                    "minecraft:can_climb": {},
                    "minecraft:knockback_resistance": {"value": 0.35},
                    "minecraft:follow_range": {"value": 18, "max": 24},
                    "minecraft:attack": {"damage": 5},
                    "minecraft:loot": {"table": f"loot_tables/{NS}/entities/boar.json"},
                    "minecraft:experience_reward": {"on_death": "query.last_hit_by_player ? 6 : 0"},
                    "minecraft:despawn": {"despawn_from_distance": {}},
                    "minecraft:behavior.float": {"priority": 0},
                    "minecraft:behavior.hurt_by_target": {"priority": 1, "alert_same_type": True},
                    "minecraft:behavior.nearest_attackable_target": {
                        "priority": 2,
                        "must_see": True,
                        "scan_interval": 10,
                        "entity_types": [
                            {
                                "filters": {"test": "is_family", "subject": "other", "value": "player"},
                                "max_dist": 14,
                            }
                        ],
                    },
                    "minecraft:behavior.melee_attack": {
                        "priority": 3,
                        "speed_multiplier": 1.38,
                        "track_target": True,
                    },
                    "minecraft:behavior.random_stroll": {"priority": 5, "speed_multiplier": 0.85},
                    "minecraft:behavior.look_at_player": {"priority": 6, "look_distance": 10},
                    "minecraft:behavior.random_look_around": {"priority": 7},
                    "minecraft:physics": {},
                    "minecraft:pushable": {"is_pushable": True, "is_pushable_by_piston": True},
                    "minecraft:conditional_bandwidth_optimization": {},
                },
            },
        },
    )

    # --- 5. ORC ---
    write_json(
        BP / "entities" / "orc.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:orc",
                    "is_spawnable": True,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:is_hidden_when_invisible": {},
                    "minecraft:type_family": {
                        "family": ["orc", "monster", "mob"]
                    },
                    "minecraft:health": {"value": 34, "max": 34},
                    "minecraft:collision_box": {"width": 0.85, "height": 2.1},
                    "minecraft:movement": {"value": 0.27},
                    "minecraft:navigation.walk": {
                        "can_path_over_water": True,
                        "can_open_doors": True,
                        "avoid_water": True,
                        "avoid_damage_blocks": True,
                    },
                    "minecraft:annotation.open_door": {},
                    "minecraft:movement.basic": {},
                    "minecraft:jump.static": {},
                    "minecraft:can_climb": {},
                    "minecraft:knockback_resistance": {"value": 0.4},
                    "minecraft:follow_range": {"value": 28, "max": 32},
                    "minecraft:attack": {"damage": 7},
                    "minecraft:equipment": {"table": f"loot_tables/{NS}/entities/orc_gear.json"},
                    "minecraft:loot": {"table": f"loot_tables/{NS}/entities/orc.json"},
                    "minecraft:experience_reward": {"on_death": "query.last_hit_by_player ? 12 : 0"},
                    "minecraft:despawn": {"despawn_from_distance": {}},
                    "minecraft:behavior.float": {"priority": 0},
                    "minecraft:behavior.hurt_by_target": {"priority": 1, "alert_same_type": True},
                    "minecraft:behavior.nearest_attackable_target": {
                        "priority": 2,
                        "reselect_targets": True,
                        "must_see": True,
                        "scan_interval": 10,
                        "entity_types": [
                            {
                                "filters": {
                                    "any_of": [
                                        {"test": "is_family", "subject": "other", "value": "player"},
                                        {"test": "is_family", "subject": "other", "value": "villager"},
                                        {"test": "is_family", "subject": "other", "value": "irongolem"},
                                    ]
                                },
                                "max_dist": 24,
                            }
                        ],
                    },
                    "minecraft:behavior.melee_attack": {
                        "priority": 3,
                        "speed_multiplier": 1.18,
                        "track_target": True,
                    },
                    "minecraft:behavior.random_stroll": {"priority": 5, "speed_multiplier": 0.85},
                    "minecraft:behavior.look_at_player": {"priority": 6, "look_distance": 12},
                    "minecraft:behavior.random_look_around": {"priority": 7},
                    "minecraft:physics": {},
                    "minecraft:pushable": {"is_pushable": True, "is_pushable_by_piston": True},
                    "minecraft:conditional_bandwidth_optimization": {},
                },
            },
        },
    )

    # --- 6. WIZARD ---
    write_json(
        BP / "entities" / "wizard.json",
        {
            "format_version": FMT,
            "minecraft:entity": {
                "description": {
                    "identifier": f"{NS}:wizard",
                    "is_spawnable": True,
                    "is_summonable": True,
                    "is_experimental": False,
                },
                "components": {
                    "minecraft:is_hidden_when_invisible": {},
                    "minecraft:type_family": {
                        "family": ["wizard", "spellcaster", "monster", "mob"]
                    },
                    "minecraft:health": {"value": 28, "max": 28},
                    "minecraft:collision_box": {"width": 0.7, "height": 2.2},
                    "minecraft:movement": {"value": 0.26},
                    "minecraft:navigation.walk": {
                        "can_path_over_water": True,
                        "can_open_doors": True,
                        "avoid_water": True,
                        "avoid_damage_blocks": True,
                    },
                    "minecraft:annotation.open_door": {},
                    "minecraft:movement.basic": {},
                    "minecraft:jump.static": {},
                    "minecraft:can_climb": {},
                    "minecraft:follow_range": {"value": 26, "max": 32},
                    "minecraft:shooter": {"def": f"{NS}:arcane_bolt"},
                    "minecraft:loot": {"table": f"loot_tables/{NS}/entities/wizard.json"},
                    "minecraft:experience_reward": {"on_death": "query.last_hit_by_player ? 14 : 0"},
                    "minecraft:despawn": {"despawn_from_distance": {}},
                    "minecraft:behavior.float": {"priority": 0},
                    "minecraft:behavior.hurt_by_target": {"priority": 1},
                    "minecraft:behavior.nearest_attackable_target": {
                        "priority": 2,
                        "reselect_targets": True,
                        "must_see": True,
                        "scan_interval": 10,
                        "entity_types": [
                            {
                                "filters": {
                                    "any_of": [
                                        {"test": "is_family", "subject": "other", "value": "player"},
                                        {"test": "is_family", "subject": "other", "value": "irongolem"},
                                    ]
                                },
                                "max_dist": 22,
                            }
                        ],
                    },
                    "minecraft:behavior.ranged_attack": {
                        "priority": 3,
                        "attack_interval": {"min": 1.6, "max": 2.6},
                        "attack_range": {"min": 3.0, "max": 18.0},
                        "in_range_movement_mode": "hold_position",
                        "speed_multiplier": 1.0,
                        "swing": True,
                    },
                    "minecraft:behavior.avoid_mob_type": {
                        "priority": 4,
                        "entity_types": [
                            {
                                "filters": {"test": "is_family", "subject": "other", "value": "player"},
                                "max_dist": 4,
                                "walk_speed_multiplier": 1.1,
                                "sprint_speed_multiplier": 1.2,
                            }
                        ],
                    },
                    "minecraft:behavior.random_stroll": {"priority": 5, "speed_multiplier": 0.8},
                    "minecraft:behavior.look_at_player": {"priority": 6, "look_distance": 14},
                    "minecraft:behavior.random_look_around": {"priority": 7},
                    "minecraft:physics": {},
                    "minecraft:pushable": {"is_pushable": True, "is_pushable_by_piston": True},
                    "minecraft:conditional_bandwidth_optimization": {},
                },
            },
        },
    )

    # --- RP Client Entity Definitions ---
    rp_entities = [
        (
            "overworld_dragon",
            f"textures/{NS}/entity/overworld_dragon",
            f"geometry.{NS}.overworld_dragon",
            {"fly": f"animation.{NS}.dragon.fly", "look": f"animation.{NS}.dragon.look"},
            ["fly", "look"],
            f"controller.render.{NS}.entity",
            {"base_color": "#5e1018", "overlay_color": "#e8a832"},
        ),
        (
            "boar",
            f"textures/{NS}/entity/boar",
            f"geometry.{NS}.boar",
            {"walk": f"animation.{NS}.boar.walk"},
            ["walk"],
            f"controller.render.{NS}.entity",
            {"base_color": "#5c3b28", "overlay_color": "#e6dcc8"},
        ),
        (
            "orc",
            f"textures/{NS}/entity/orc",
            f"geometry.{NS}.orc",
            {"walk": f"animation.{NS}.humanoid.walk", "attack": f"animation.{NS}.humanoid.attack"},
            ["walk", "attack"],
            f"controller.render.{NS}.entity",
            {"base_color": "#446e34", "overlay_color": "#6b543b"},
        ),
        (
            "wizard",
            f"textures/{NS}/entity/wizard",
            f"geometry.{NS}.wizard",
            {"walk": f"animation.{NS}.humanoid.walk", "cast": f"animation.{NS}.wizard.cast"},
            ["walk", {"cast": "q.has_target"}],
            f"controller.render.{NS}.entity",
            {"base_color": "#28367a", "overlay_color": "#f0c848"},
        ),
        (
            "dragon_fireball",
            f"textures/{NS}/entity/dragon_fireball",
            f"geometry.{NS}.projectile_orb",
            {"spin": f"animation.{NS}.orb.spin"},
            ["spin"],
            f"controller.render.{NS}.emissive",
            None,
        ),
        (
            "arcane_bolt",
            f"textures/{NS}/entity/arcane_bolt",
            f"geometry.{NS}.projectile_orb",
            {"spin": f"animation.{NS}.orb.spin"},
            ["spin"],
            f"controller.render.{NS}.emissive",
            None,
        ),
    ]

    for eid, tex, geo, anims, anim_scripts, rc, egg in rp_entities:
        desc = {
            "identifier": f"{NS}:{eid}",
            "materials": {"default": "entity_alphatest"},
            "textures": {"default": tex},
            "geometry": {"default": geo},
            "animations": anims,
            "scripts": {"animate": anim_scripts},
            "render_controllers": [rc],
        }
        if egg:
            desc["spawn_egg"] = egg
        write_json(
            RP / "entity" / f"{eid}.entity.json",
            {
                "format_version": "1.10.0",
                "minecraft:client_entity": {"description": desc},
            },
        )


def build_spawn_rules() -> None:
    # 1. Boars (daytime/surface hostile pigs in forests, taigas, plains, savannas)
    write_json(
        BP / "spawn_rules" / "boar.json",
        {
            "format_version": "1.8.0",
            "minecraft:spawn_rules": {
                "description": {
                    "identifier": f"{NS}:boar",
                    "population_control": "monster",
                },
                "conditions": [
                    {
                        "minecraft:spawns_on_surface": {},
                        "minecraft:weight": {"default": 36},
                        "minecraft:herd": {"min_size": 1, "max_size": 3},
                        "minecraft:density_limit": {"surface": 4},
                        "minecraft:biome_filter": {
                            "any_of": [
                                {"test": "has_biome_tag", "operator": "==", "value": "forest"},
                                {"test": "has_biome_tag", "operator": "==", "value": "taiga"},
                                {"test": "has_biome_tag", "operator": "==", "value": "plains"},
                                {"test": "has_biome_tag", "operator": "==", "value": "savanna"},
                                {"test": "has_biome_tag", "operator": "==", "value": "roofed"},
                            ]
                        },
                    }
                ],
            },
        },
    )

    # 2. Orcs (hostile warriors at night & dark caves across Overworld)
    write_json(
        BP / "spawn_rules" / "orc.json",
        {
            "format_version": "1.8.0",
            "minecraft:spawn_rules": {
                "description": {
                    "identifier": f"{NS}:orc",
                    "population_control": "monster",
                },
                "conditions": [
                    {
                        "minecraft:spawns_on_surface": {},
                        "minecraft:spawns_underground": {},
                        "minecraft:brightness_filter": {
                            "min": 0,
                            "max": 7,
                            "adjust_for_weather": True,
                        },
                        "minecraft:difficulty_filter": {"min": "easy", "max": "hard"},
                        "minecraft:weight": {"default": 32},
                        "minecraft:herd": {"min_size": 1, "max_size": 3},
                        "minecraft:density_limit": {"surface": 4, "underground": 4},
                        "minecraft:biome_filter": {
                            "any_of": [
                                {"test": "has_biome_tag", "operator": "==", "value": "overworld"},
                                {"test": "has_biome_tag", "operator": "==", "value": "monster"},
                            ]
                        },
                    }
                ],
            },
        },
    )

    # 3. Wizards (rare arcane casters at night in forests, swamps, mountains, taigas; plus Wizard Towers!)
    write_json(
        BP / "spawn_rules" / "wizard.json",
        {
            "format_version": "1.8.0",
            "minecraft:spawn_rules": {
                "description": {
                    "identifier": f"{NS}:wizard",
                    "population_control": "monster",
                },
                "conditions": [
                    {
                        "minecraft:spawns_on_surface": {},
                        "minecraft:brightness_filter": {
                            "min": 0,
                            "max": 7,
                            "adjust_for_weather": True,
                        },
                        "minecraft:difficulty_filter": {"min": "easy", "max": "hard"},
                        "minecraft:weight": {"default": 12},
                        "minecraft:herd": {"min_size": 1, "max": 1},
                        "minecraft:density_limit": {"surface": 2},
                        "minecraft:biome_filter": {
                            "any_of": [
                                {"test": "has_biome_tag", "operator": "==", "value": "roofed"},
                                {"test": "has_biome_tag", "operator": "==", "value": "swamp"},
                                {"test": "has_biome_tag", "operator": "==", "value": "taiga"},
                                {"test": "has_biome_tag", "operator": "==", "value": "extreme_hills"},
                                {"test": "has_biome_tag", "operator": "==", "value": "forest"},
                            ]
                        },
                    }
                ],
            },
        },
    )

    # 4. Overworld Dragon (very rare wild spawn in mountain peaks/hills; primary source is Dragon Treasure Hoard structures!)
    write_json(
        BP / "spawn_rules" / "overworld_dragon.json",
        {
            "format_version": "1.8.0",
            "minecraft:spawn_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_dragon",
                    "population_control": "monster",
                },
                "conditions": [
                    {
                        "minecraft:spawns_on_surface": {},
                        "minecraft:height_filter": {"min": 92, "max": 256},
                        "minecraft:difficulty_filter": {"min": "easy", "max": "hard"},
                        "minecraft:weight": {"default": 2},
                        "minecraft:herd": {"min_size": 1, "max": 1},
                        "minecraft:density_limit": {"surface": 1},
                        "minecraft:biome_filter": {
                            "any_of": [
                                {"test": "has_biome_tag", "operator": "==", "value": "extreme_hills"},
                                {"test": "has_biome_tag", "operator": "==", "value": "mountains"},
                                {"test": "has_biome_tag", "operator": "==", "value": "mesa"},
                            ]
                        },
                    }
                ],
            },
        },
    )


def main() -> None:
    build_render_controllers()
    build_models()
    build_animations()
    build_bp_and_rp_entities()
    build_spawn_rules()
    print(f"Generated {len(list((BP / 'entities').glob('*.json')))} BP entities, "
          f"{len(list((RP / 'entity').glob('*.json')))} RP entities, "
          f"{len(list((RP / 'models' / 'entity').glob('*.json')))} entity models, "
          f"{len(list((BP / 'spawn_rules').glob('*.json')))} spawn rules.")


if __name__ == "__main__":
    main()
