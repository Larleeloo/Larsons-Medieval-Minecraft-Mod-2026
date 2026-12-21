#!/usr/bin/env python3
"""Generate all custom blocks, block models, block loot tables, terrain_texture.json,
and native Overworld ore & geode features/feature_rules for Larson's Medieval Mod (Bedrock 1.26.70)."""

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


terrain_textures: dict[str, dict] = {}


def reg_terrain(key: str, rel_tex: str) -> str:
    full_key = f"{NS}:{key}"
    terrain_textures[full_key] = {"textures": f"textures/{NS}/blocks/{rel_tex}"}
    return full_key


def make_pickaxe_loot(item_id: str, min_count: int = 1, max_count: int = 1,
                      tiers: list[str] | None = None, bonus_item: str | None = None) -> dict:
    if tiers is None:
        tiers = ["minecraft:iron_tier", "minecraft:diamond_tier", "minecraft:netherite_tier"]
    pool = {
        "rolls": 1,
        "conditions": [
            {
                "condition": "match_tool",
                "minecraft:match_tool_filter_all": [
                    "minecraft:is_tool",
                    "minecraft:is_pickaxe"
                ],
                "minecraft:match_tool_filter_any": tiers
            }
        ],
        "entries": [
            {
                "type": "item",
                "name": item_id,
                "functions": (
                    [{"function": "set_count", "count": {"min": min_count, "max": max_count}}]
                    if min_count != 1 or max_count != 1
                    else []
                )
            }
        ]
    }
    if not pool["entries"][0]["functions"]:
        del pool["entries"][0]["functions"]
    pools = [pool]
    if bonus_item:
        pools.append({
            "rolls": 1,
            "conditions": pool["conditions"],
            "entries": [
                {
                    "type": "item",
                    "name": bonus_item,
                    "functions": [{"function": "set_count", "count": {"min": 1, "max": 2}}]
                }
            ]
        })
    return {"pools": pools}


def make_solid_block(
    name: str,
    hardness: float,
    explosion_res: float,
    map_color: str,
    sound: str,
    category: str,
    group: str,
    tier_tag: str = "minecraft:iron_tier_destructible",
    loot_rel: str | None = None,
    light_emission: int = 0,
    extra_components: dict | None = None,
    tex_name: str | None = None,
) -> None:
    tex_key = reg_terrain(name, tex_name or name)
    tier_molang = (
        "q.all_tags('minecraft:is_tool', 'minecraft:is_pickaxe') && "
        "q.any_tag('minecraft:iron_tier', 'minecraft:diamond_tier', 'minecraft:netherite_tier')"
        if tier_tag == "minecraft:iron_tier_destructible"
        else "q.all_tags('minecraft:is_tool', 'minecraft:is_pickaxe')"
    )
    components = {
        "minecraft:geometry": "minecraft:geometry.full_block",
        "minecraft:material_instances": {
            "*": {
                "texture": tex_key,
                "render_method": "opaque",
                "ambient_occlusion": 1.0,
                "face_dimming": True,
            }
        },
        "minecraft:destructible_by_mining": {
            "base_time_to_destroy": round(hardness * 2.5, 2),
            "item_specific_speeds": [
                {
                    "destroy_speed": hardness,
                    "item": {"tags": tier_molang},
                }
            ],
        },
        "minecraft:destructible_by_explosion": {
            "explosion_resistance": explosion_res
        },
        "minecraft:tags": [
            "minecraft:is_pickaxe_item_destructible",
            tier_tag,
        ],
        "minecraft:map_color": map_color,
        "minecraft:sound": {"sound": sound},
    }
    if light_emission > 0:
        components["minecraft:light_emission"] = light_emission
    if loot_rel is not None:
        components["minecraft:loot"] = loot_rel
    if extra_components:
        components.update(extra_components)

    block_json = {
        "format_version": FMT,
        "minecraft:block": {
            "description": {
                "identifier": f"{NS}:{name}",
                "menu_category": {
                    "category": category,
                    "group": group,
                },
            },
            "components": components,
        },
    }
    write_json(BP / "blocks" / f"{name}.json", block_json)


def build_ores_and_storage_blocks() -> None:
    # Ruby & Sapphire Ores (Stone and Deepslate)
    ore_defs = [
        ("ruby_ore", 3.0, 3.0, "#b81d3a", "stone", f"{NS}:ruby"),
        ("deepslate_ruby_ore", 4.5, 3.0, "#8c162c", "deepslate", f"{NS}:ruby"),
        ("sapphire_ore", 3.0, 3.0, "#1d5eb8", "stone", f"{NS}:sapphire"),
        ("deepslate_sapphire_ore", 4.5, 3.0, "#144285", "deepslate", f"{NS}:sapphire"),
    ]
    for name, hard, exp_res, color, snd, drop_item in ore_defs:
        loot_rel = f"loot_tables/{NS}/blocks/{name}.json"
        write_json(BP / loot_rel, make_pickaxe_loot(drop_item, 1, 2))
        make_solid_block(
            name=name,
            hardness=hard,
            explosion_res=exp_res,
            map_color=color,
            sound=snd,
            category="nature",
            group="minecraft:itemGroup.name.ore",
            tier_tag="minecraft:iron_tier_destructible",
            loot_rel=loot_rel,
        )

    # Storage & Geode Solid Blocks
    storage_defs = [
        ("ruby_block", 5.0, 6.0, "#c81d3d", "metal", "construction", "minecraft:itemGroup.name.ore", 0, None),
        ("sapphire_block", 5.0, 6.0, "#1e66cc", "metal", "construction", "minecraft:itemGroup.name.ore", 0, None),
        ("bronze_block", 5.0, 6.0, "#b57435", "metal", "construction", "minecraft:itemGroup.name.copper", 0, None),
        ("quartz_crystal_block", 1.8, 2.0, "#ece7df", "amethyst_block", "nature", "minecraft:itemGroup.name.stone", 2, None),
        ("citrine_block", 1.8, 2.0, "#e8a528", "amethyst_block", "nature", "minecraft:itemGroup.name.stone", 4, None),
        ("citrine_lantern", 2.0, 3.5, "#ffd052", "lantern", "items", "minecraft:itemGroup.name.lantern", 15, None),
    ]
    for name, hard, exp_res, color, snd, cat, grp, light, extra in storage_defs:
        loot_rel = f"loot_tables/{NS}/blocks/{name}.json"
        tiers = (
            ["minecraft:wooden_tier", "minecraft:stone_tier", "minecraft:iron_tier", "minecraft:diamond_tier", "minecraft:netherite_tier"]
            if hard <= 2.0
            else ["minecraft:iron_tier", "minecraft:diamond_tier", "minecraft:netherite_tier"]
        )
        write_json(BP / loot_rel, make_pickaxe_loot(f"{NS}:{name}", 1, 1, tiers=tiers))
        make_solid_block(
            name=name,
            hardness=hard,
            explosion_res=exp_res,
            map_color=color,
            sound=snd,
            category=cat,
            group=grp,
            tier_tag="minecraft:stone_tier_destructible" if hard <= 2.0 else "minecraft:iron_tier_destructible",
            loot_rel=loot_rel,
            light_emission=light,
            extra_components=extra,
        )

    # Empty loot table for budding blocks (like vanilla budding_amethyst)
    empty_loot = f"loot_tables/{NS}/blocks/empty.json"
    write_json(BP / empty_loot, {"pools": []})

    budding_defs = [
        (
            "budding_quartz",
            "#dfd9cf",
            3,
            [
                f"{NS}:small_quartz_bud",
                f"{NS}:medium_quartz_bud",
                f"{NS}:large_quartz_bud",
                f"{NS}:quartz_cluster",
            ],
        ),
        (
            "budding_citrine",
            "#de931b",
            5,
            [
                f"{NS}:small_citrine_bud",
                f"{NS}:medium_citrine_bud",
                f"{NS}:large_citrine_bud",
                f"{NS}:citrine_cluster",
            ],
        ),
    ]
    for name, color, light, stages in budding_defs:
        make_solid_block(
            name=name,
            hardness=1.8,
            explosion_res=1.5,
            map_color=color,
            sound="amethyst_block",
            category="nature",
            group="minecraft:itemGroup.name.stone",
            tier_tag="minecraft:stone_tier_destructible",
            loot_rel=empty_loot,
            light_emission=light,
            extra_components={
                "minecraft:movable": {"movement_type": "popped"},
                f"{NS}:crystal_budding": {"stages": stages},
            },
        )


def build_crystal_models_and_blocks() -> None:
    # 4 cross-plane crystal models sized by growth stage
    crystal_specs = [
        ("crystal_small", 6, 6),
        ("crystal_medium", 10, 9),
        ("crystal_large", 12, 12),
        ("crystal_cluster", 14, 15),
    ]
    for geo_name, width, height in crystal_specs:
        half = width / 2.0
        geo = {
            "format_version": FMT,
            "minecraft:geometry": [
                {
                    "description": {
                        "identifier": f"geometry.{NS}.{geo_name}",
                        "texture_width": 16,
                        "texture_height": 16,
                        "visible_bounds_width": 2,
                        "visible_bounds_height": 2,
                        "visible_bounds_offset": [0, 0.5, 0],
                    },
                    "bones": [
                        {
                            "name": "crystal",
                            "pivot": [0, 0, 0],
                            "cubes": [
                                {
                                    "origin": [-half, 0, 0],
                                    "size": [width, height, 0],
                                    "rotation": [0, 45, 0],
                                    "pivot": [0, 0, 0],
                                    "uv": {
                                        "north": {"uv": [0, 0], "uv_size": [16, 16]},
                                        "south": {"uv": [0, 0], "uv_size": [16, 16]},
                                    },
                                },
                                {
                                    "origin": [-half, 0, 0],
                                    "size": [width, height, 0],
                                    "rotation": [0, -45, 0],
                                    "pivot": [0, 0, 0],
                                    "uv": {
                                        "north": {"uv": [0, 0], "uv_size": [16, 16]},
                                        "south": {"uv": [0, 0], "uv_size": [16, 16]},
                                    },
                                },
                            ],
                        }
                    ],
                }
            ],
        }
        write_json(RP / "models" / "blocks" / f"{geo_name}.geo.json", geo)

    # Quartz & Citrine crystal buds & clusters
    face_rotations = [
        ("up", [0, 0, 0]),
        ("down", [180, 0, 0]),
        ("north", [-90, 0, 0]),
        ("south", [90, 0, 0]),
        ("west", [0, 0, 90]),
        ("east", [0, 0, -90]),
    ]

    families = [
        (
            "quartz",
            "#f5f2eb",
            [
                ("small_quartz_bud", "crystal_small", 1, False),
                ("medium_quartz_bud", "crystal_medium", 2, False),
                ("large_quartz_bud", "crystal_large", 4, True),
                ("quartz_cluster", "crystal_cluster", 6, True),
            ],
            "minecraft:quartz",
            f"{NS}:quartz_crystal",
        ),
        (
            "citrine",
            "#ffbe3b",
            [
                ("small_citrine_bud", "crystal_small", 2, False),
                ("medium_citrine_bud", "crystal_medium", 4, False),
                ("large_citrine_bud", "crystal_large", 6, True),
                ("citrine_cluster", "crystal_cluster", 9, True),
            ],
            f"{NS}:citrine_shard",
            None,
        ),
    ]

    for fam, color, stages, primary_drop, bonus_drop in families:
        for block_name, geo_name, light, has_collision in stages:
            tex_key = reg_terrain(block_name, block_name)
            is_cluster = block_name.endswith("_cluster")
            loot_rel = f"loot_tables/{NS}/blocks/{block_name}.json"
            if is_cluster:
                write_json(
                    BP / loot_rel,
                    {
                        "pools": [
                            {
                                "rolls": 1,
                                "entries": [
                                    {
                                        "type": "item",
                                        "name": primary_drop,
                                        "functions": [
                                            {"function": "set_count", "count": {"min": 3, "max": 5}}
                                        ],
                                    }
                                ],
                            }
                        ]
                        + (
                            [
                                {
                                    "rolls": 1,
                                    "entries": [
                                        {
                                            "type": "item",
                                            "name": bonus_drop,
                                            "functions": [
                                                {"function": "set_count", "count": {"min": 1, "max": 2}}
                                            ],
                                        }
                                    ],
                                }
                            ]
                            if bonus_drop
                            else []
                        )
                    },
                )
            else:
                # Buds drop 1 crystal shard when broken
                write_json(
                    BP / loot_rel,
                    {
                        "pools": [
                            {
                                "rolls": 1,
                                "entries": [
                                    {"type": "item", "name": bonus_drop or primary_drop}
                                ],
                            }
                        ]
                    },
                )

            collision_val = (
                [{"min": [3, 0, 3], "max": [13, 12, 13]}] if has_collision else False
            )

            permutations = [
                {
                    "condition": f"q.block_state('minecraft:block_face') == '{face}'",
                    "components": {
                        "minecraft:transformation": {
                            "rotation": rot,
                        }
                    },
                }
                for face, rot in face_rotations
            ]

            block_json = {
                "format_version": FMT,
                "minecraft:block": {
                    "description": {
                        "identifier": f"{NS}:{block_name}",
                        "menu_category": {
                            "category": "nature",
                            "group": "minecraft:itemGroup.name.stone",
                        },
                        "traits": {
                            "minecraft:placement_position": {
                                "enabled_states": ["minecraft:block_face"]
                            }
                        },
                    },
                    "components": {
                        "minecraft:geometry": f"geometry.{NS}.{geo_name}",
                        "minecraft:material_instances": {
                            "*": {
                                "texture": tex_key,
                                "render_method": "alpha_test",
                                "ambient_occlusion": 0.0,
                                "face_dimming": False,
                            }
                        },
                        "minecraft:collision_box": collision_val,
                        "minecraft:selection_box": {
                            "origin": [-5, 0, -5],
                            "size": [10, 12 if has_collision else 8, 10],
                        },
                        "minecraft:destructible_by_mining": {
                            "base_time_to_destroy": 1.2 if is_cluster else 0.8
                        },
                        "minecraft:destructible_by_explosion": {
                            "explosion_resistance": 1.5
                        },
                        "minecraft:light_emission": light,
                        "minecraft:light_dampening": 0,
                        "minecraft:tags": ["minecraft:is_pickaxe_item_destructible"],
                        "minecraft:sound": {"sound": "amethyst_cluster"},
                        "minecraft:map_color": color,
                        "minecraft:movable": {"movement_type": "popped"},
                        "minecraft:connection_rule": {"accepts_connections_from": "none"},
                        "minecraft:loot": loot_rel,
                    },
                    "permutations": permutations,
                },
            }
            write_json(BP / "blocks" / f"{block_name}.json", block_json)


def build_seasonal_crops() -> None:
    # Crop 4-plane model (lowered 1px to sit flush on farmland)
    crop_geo = {
        "format_version": FMT,
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": f"geometry.{NS}.crop",
                    "texture_width": 16,
                    "texture_height": 16,
                },
                "bones": [
                    {
                        "name": "crop",
                        "pivot": [0, 0, 0],
                        "cubes": [
                            {
                                "origin": [-8, -1, -4],
                                "size": [16, 16, 0],
                                "uv": {
                                    "north": {"uv": [0, 0], "uv_size": [16, 16]},
                                    "south": {"uv": [0, 0], "uv_size": [16, 16]},
                                },
                            },
                            {
                                "origin": [-8, -1, 4],
                                "size": [16, 16, 0],
                                "uv": {
                                    "north": {"uv": [0, 0], "uv_size": [16, 16]},
                                    "south": {"uv": [0, 0], "uv_size": [16, 16]},
                                },
                            },
                            {
                                "origin": [4, -1, -8],
                                "size": [0, 16, 16],
                                "uv": {
                                    "east": {"uv": [0, 0], "uv_size": [16, 16]},
                                    "west": {"uv": [0, 0], "uv_size": [16, 16]},
                                },
                            },
                            {
                                "origin": [-4, -1, -8],
                                "size": [0, 16, 16],
                                "uv": {
                                    "east": {"uv": [0, 0], "uv_size": [16, 16]},
                                    "west": {"uv": [0, 0], "uv_size": [16, 16]},
                                },
                            },
                        ],
                    }
                ],
            }
        ],
    }
    write_json(RP / "models" / "blocks" / "crop.geo.json", crop_geo)

    crop_defs = [
        {
            "id": "strawberry_crop",
            "seed": f"{NS}:strawberry_seeds",
            "harvest": f"{NS}:strawberry",
            "preferred": "spring",
            "tolerant": ["summer"],
            "dormant": ["winter"],
            "light": 0,
            "color": "#3d8b40",
        },
        {
            "id": "corn_crop",
            "seed": f"{NS}:corn_seeds",
            "harvest": f"{NS}:corn",
            "preferred": "summer",
            "tolerant": ["spring", "autumn"],
            "dormant": ["winter"],
            "light": 0,
            "color": "#c9a832",
        },
        {
            "id": "turnip_crop",
            "seed": f"{NS}:turnip_seeds",
            "harvest": f"{NS}:turnip",
            "preferred": "autumn",
            "tolerant": ["spring", "winter"],
            "dormant": [],
            "light": 0,
            "color": "#8a5a8c",
        },
        {
            "id": "frostberry_crop",
            "seed": f"{NS}:frostberry_seeds",
            "harvest": f"{NS}:frostberry",
            "preferred": "winter",
            "tolerant": ["autumn", "spring"],
            "dormant": ["summer"],
            "light": 4,
            "color": "#5cbbe6",
        },
    ]

    for crop in crop_defs:
        cid = crop["id"]
        young_loot = f"loot_tables/{NS}/blocks/{cid}_young.json"
        mature_loot = f"loot_tables/{NS}/blocks/{cid}_mature.json"
        write_json(
            BP / young_loot,
            {
                "pools": [
                    {"rolls": 1, "entries": [{"type": "item", "name": crop["seed"]}]}
                ]
            },
        )
        write_json(
            BP / mature_loot,
            {
                "pools": [
                    {
                        "rolls": 1,
                        "entries": [
                            {
                                "type": "item",
                                "name": crop["harvest"],
                                "functions": [
                                    {"function": "set_count", "count": {"min": 2, "max": 4}}
                                ],
                            }
                        ],
                    },
                    {
                        "rolls": 1,
                        "entries": [
                            {
                                "type": "item",
                                "name": crop["seed"],
                                "functions": [
                                    {"function": "set_count", "count": {"min": 1, "max": 3}}
                                ],
                            }
                        ],
                    },
                ]
            },
        )

        stage_textures = []
        for stage in range(6):
            stage_textures.append(reg_terrain(f"{cid}_{stage}", f"{cid}_{stage}"))

        permutations = []
        for stage in range(6):
            perm_comps = {
                "minecraft:material_instances": {
                    "*": {
                        "texture": stage_textures[stage],
                        "render_method": "alpha_test_single_sided",
                        "ambient_occlusion": 0.0,
                        "face_dimming": False,
                    }
                },
                "minecraft:loot": mature_loot if stage == 5 else young_loot,
                "minecraft:selection_box": {
                    "origin": [-7, 0, -7],
                    "size": [14, max(3, int((stage + 1) * 2.5)), 14],
                },
            }
            if stage == 5 and crop["light"] > 0:
                perm_comps["minecraft:light_emission"] = crop["light"]
            permutations.append(
                {
                    "condition": f"q.block_state('{NS}:growth') == {stage}",
                    "components": perm_comps,
                }
            )

        block_json = {
            "format_version": FMT,
            "minecraft:block": {
                "description": {
                    "identifier": f"{NS}:{cid}",
                    "menu_category": {
                        "category": "none",
                        "is_hidden_in_commands": False,
                    },
                    "states": {
                        f"{NS}:growth": {"values": {"min": 0, "max": 5}}
                    },
                },
                "components": {
                    "minecraft:tags": ["minecraft:crop"],
                    "minecraft:collision_box": False,
                    "minecraft:destruction_particles": {"particle_count": 32},
                    "minecraft:geometry": f"geometry.{NS}.crop",
                    "minecraft:material_instances": {
                        "*": {
                            "texture": stage_textures[0],
                            "render_method": "alpha_test_single_sided",
                            "ambient_occlusion": 0.0,
                            "face_dimming": False,
                        }
                    },
                    "minecraft:placement_filter": {
                        "conditions": [
                            {
                                "allowed_faces": ["up"],
                                "block_filter": ["minecraft:farmland"],
                            }
                        ]
                    },
                    "minecraft:precipitation_interactions": {
                        "precipitation_behavior": "none"
                    },
                    "minecraft:liquid_detection": {
                        "detection_rules": [
                            {
                                "liquid_type": "water",
                                "on_liquid_touches": "popped",
                            }
                        ]
                    },
                    "minecraft:movable": {"movement_type": "popped"},
                    "minecraft:connection_rule": {
                        "accepts_connections_from": "none"
                    },
                    "minecraft:destructible_by_mining": {
                        "base_time_to_destroy": 0.0
                    },
                    "minecraft:light_dampening": 0,
                    "minecraft:sound": {"sound": "grass"},
                    "minecraft:map_color": crop["color"],
                    "minecraft:loot": young_loot,
                    f"{NS}:seasonal_crop": {
                        "growth_state": f"{NS}:growth",
                        "max_growth": 5,
                        "preferred_season": crop["preferred"],
                        "tolerant_seasons": crop["tolerant"],
                        "dormant_seasons": crop["dormant"],
                        "min_light_level": 8,
                    },
                },
                "permutations": permutations,
            },
        }
        write_json(BP / "blocks" / f"{cid}.json", block_json)


def build_biome_leaf_blocks() -> None:
    leaf_defs = [
        ("golden_autumn_leaves", "#d89328", "minecraft:apple"),
        ("frost_pine_leaves", "#86bcc7", "minecraft:spruce_sapling"),
        ("shadowwood_leaves", "#253e52", "minecraft:dark_oak_sapling"),
        ("elder_willow_leaves", "#4d7d42", "minecraft:oak_sapling"),
        ("palm_frond_leaves", "#6ca632", "minecraft:jungle_sapling"),
        ("wisteria_blossom_leaves", "#a07ed6", "minecraft:flowering_azalea"),
        ("moonpetal_blossom_leaves", "#e4e4f0", "minecraft:cherry_sapling"),
    ]
    for name, color, bonus_drop in leaf_defs:
        tex_key = reg_terrain(name, name)
        loot_rel = f"loot_tables/{NS}/blocks/{name}.json"
        write_json(
            BP / loot_rel,
            {
                "pools": [
                    {
                        "rolls": 1,
                        "conditions": [
                            {
                                "condition": "match_tool",
                                "item": "minecraft:shears",
                            }
                        ],
                        "entries": [
                            {"type": "item", "name": f"{NS}:{name}"}
                        ],
                    },
                    {
                        "rolls": 1,
                        "entries": [
                            {"type": "empty", "weight": 68},
                            {"type": "item", "name": "minecraft:stick", "weight": 22},
                            {"type": "item", "name": bonus_drop, "weight": 10},
                        ],
                    },
                ]
            },
        )
        block_json = {
            "format_version": FMT,
            "minecraft:block": {
                "description": {
                    "identifier": f"{NS}:{name}",
                    "menu_category": {
                        "category": "nature",
                        "group": "minecraft:itemGroup.name.leaves",
                    },
                },
                "components": {
                    "minecraft:geometry": "minecraft:geometry.full_block",
                    "minecraft:material_instances": {
                        "*": {
                            "texture": tex_key,
                            "render_method": "alpha_test",
                            "ambient_occlusion": 1.0,
                            "face_dimming": True,
                        }
                    },
                    "minecraft:destructible_by_mining": {
                        "base_time_to_destroy": 0.3,
                        "item_specific_speeds": [
                            {
                                "destroy_speed": 0.05,
                                "item": {
                                    "tags": "q.any_tag('minecraft:is_hoe', 'minecraft:is_shears')"
                                },
                            }
                        ],
                    },
                    "minecraft:destructible_by_explosion": {
                        "explosion_resistance": 0.2
                    },
                    "minecraft:flammable": {
                        "catch_chance_modifier": 30,
                        "destroy_chance_modifier": 60,
                    },
                    "minecraft:light_dampening": 1,
                    "minecraft:tags": ["minecraft:is_hoe_item_destructible"],
                    "minecraft:sound": {"sound": "grass"},
                    "minecraft:map_color": color,
                    "minecraft:loot": loot_rel,
                },
            },
        }
        write_json(BP / "blocks" / f"{name}.json", block_json)


def build_worldgen_features() -> None:
    overworld_filter = [
        {
            "any_of": [
                {"test": "has_biome_tag", "operator": "==", "value": "overworld"},
                {"test": "has_biome_tag", "operator": "==", "value": "overworld_generation"},
            ]
        }
    ]

    # 1. Ruby Ore Feature + Rule
    write_json(
        BP / "features" / "ruby_ore_feature.json",
        {
            "format_version": "1.20.30",
            "minecraft:ore_feature": {
                "description": {"identifier": f"{NS}:ruby_ore_feature"},
                "count": 6,
                "replace_rules": [
                    {
                        "places_block": f"{NS}:ruby_ore",
                        "may_replace": ["minecraft:stone", "minecraft:andesite", "minecraft:diorite", "minecraft:granite"],
                    },
                    {
                        "places_block": f"{NS}:deepslate_ruby_ore",
                        "may_replace": ["minecraft:deepslate", "minecraft:tuff"],
                    },
                ],
            },
        },
    )
    write_json(
        BP / "feature_rules" / "overworld_ruby_ore_rule.json",
        {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_ruby_ore_rule",
                    "places_feature": f"{NS}:ruby_ore_feature",
                },
                "conditions": {
                    "placement_pass": "underground_pass",
                    "minecraft:biome_filter": overworld_filter,
                },
                "distribution": {
                    "iterations": 7,
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": {"distribution": "triangle", "extent": [-56, 28]},
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        },
    )

    # 2. Sapphire Ore Feature + Rule
    write_json(
        BP / "features" / "sapphire_ore_feature.json",
        {
            "format_version": "1.20.30",
            "minecraft:ore_feature": {
                "description": {"identifier": f"{NS}:sapphire_ore_feature"},
                "count": 6,
                "replace_rules": [
                    {
                        "places_block": f"{NS}:sapphire_ore",
                        "may_replace": ["minecraft:stone", "minecraft:andesite", "minecraft:diorite", "minecraft:granite"],
                    },
                    {
                        "places_block": f"{NS}:deepslate_sapphire_ore",
                        "may_replace": ["minecraft:deepslate", "minecraft:tuff"],
                    },
                ],
            },
        },
    )
    write_json(
        BP / "feature_rules" / "overworld_sapphire_ore_rule.json",
        {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_sapphire_ore_rule",
                    "places_feature": f"{NS}:sapphire_ore_feature",
                },
                "conditions": {
                    "placement_pass": "underground_pass",
                    "minecraft:biome_filter": overworld_filter,
                },
                "distribution": {
                    "iterations": 7,
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": {"distribution": "triangle", "extent": [-48, 40]},
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        },
    )

    # 3. More Common Emeralds Feature + Rule (across ALL Overworld biomes!)
    write_json(
        BP / "features" / "common_emerald_ore_feature.json",
        {
            "format_version": "1.20.30",
            "minecraft:ore_feature": {
                "description": {"identifier": f"{NS}:common_emerald_ore_feature"},
                "count": 5,
                "replace_rules": [
                    {
                        "places_block": "minecraft:emerald_ore",
                        "may_replace": ["minecraft:stone", "minecraft:andesite", "minecraft:diorite", "minecraft:granite"],
                    },
                    {
                        "places_block": "minecraft:deepslate_emerald_ore",
                        "may_replace": ["minecraft:deepslate", "minecraft:tuff"],
                    },
                ],
            },
        },
    )
    write_json(
        BP / "feature_rules" / "overworld_common_emerald_ore_rule.json",
        {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_common_emerald_ore_rule",
                    "places_feature": f"{NS}:common_emerald_ore_feature",
                },
                "conditions": {
                    "placement_pass": "underground_pass",
                    "minecraft:biome_filter": overworld_filter,
                },
                "distribution": {
                    "iterations": 10,
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": {"distribution": "triangle", "extent": [-48, 96]},
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        },
    )

    # 4. Quartz Geode Feature + Rule
    write_json(
        BP / "features" / "quartz_geode_feature.json",
        {
            "format_version": "1.20.30",
            "minecraft:geode_feature": {
                "description": {"identifier": f"{NS}:quartz_geode_feature"},
                "filler": "minecraft:air",
                "inner_layer": f"{NS}:quartz_crystal_block",
                "alternate_inner_layer": f"{NS}:budding_quartz",
                "middle_layer": "minecraft:diorite",
                "outer_layer": "minecraft:tuff",
                "inner_placements": [
                    f"{NS}:small_quartz_bud",
                    f"{NS}:medium_quartz_bud",
                    f"{NS}:large_quartz_bud",
                    f"{NS}:quartz_cluster",
                ],
                "min_outer_wall_distance": 4,
                "max_outer_wall_distance": 6,
                "min_distribution_points": 3,
                "max_distribution_points": 4,
                "min_point_offset": 1,
                "max_point_offset": 3,
                "max_radius": 16,
                "crack_point_offset": 2,
                "generate_crack_chance": 0.95,
                "base_crack_size": 2.0,
                "noise_multiplier": 0.05,
                "use_potential_placements_chance": 0.35,
                "use_alternate_layer0_chance": 0.14,
                "placements_require_layer0_alternate": True,
                "invalid_blocks_threshold": 1,
            },
        },
    )
    write_json(
        BP / "feature_rules" / "overworld_quartz_geode_rule.json",
        {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_quartz_geode_rule",
                    "places_feature": f"{NS}:quartz_geode_feature",
                },
                "conditions": {
                    "placement_pass": "underground_pass",
                    "minecraft:biome_filter": overworld_filter,
                },
                "distribution": {
                    "iterations": 1,
                    "scatter_chance": {"numerator": 1, "denominator": 22},
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": {"distribution": "uniform", "extent": [-44, 30]},
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        },
    )

    # 5. Citrine Geode Feature + Rule
    write_json(
        BP / "features" / "citrine_geode_feature.json",
        {
            "format_version": "1.20.30",
            "minecraft:geode_feature": {
                "description": {"identifier": f"{NS}:citrine_geode_feature"},
                "filler": "minecraft:air",
                "inner_layer": f"{NS}:citrine_block",
                "alternate_inner_layer": f"{NS}:budding_citrine",
                "middle_layer": "minecraft:dripstone_block",
                "outer_layer": "minecraft:smooth_basalt",
                "inner_placements": [
                    f"{NS}:small_citrine_bud",
                    f"{NS}:medium_citrine_bud",
                    f"{NS}:large_citrine_bud",
                    f"{NS}:citrine_cluster",
                ],
                "min_outer_wall_distance": 4,
                "max_outer_wall_distance": 6,
                "min_distribution_points": 3,
                "max_distribution_points": 4,
                "min_point_offset": 1,
                "max_point_offset": 3,
                "max_radius": 16,
                "crack_point_offset": 2,
                "generate_crack_chance": 0.95,
                "base_crack_size": 2.0,
                "noise_multiplier": 0.05,
                "use_potential_placements_chance": 0.35,
                "use_alternate_layer0_chance": 0.14,
                "placements_require_layer0_alternate": True,
                "invalid_blocks_threshold": 1,
            },
        },
    )
    write_json(
        BP / "feature_rules" / "overworld_citrine_geode_rule.json",
        {
            "format_version": "1.13.0",
            "minecraft:feature_rules": {
                "description": {
                    "identifier": f"{NS}:overworld_citrine_geode_rule",
                    "places_feature": f"{NS}:citrine_geode_feature",
                },
                "conditions": {
                    "placement_pass": "underground_pass",
                    "minecraft:biome_filter": overworld_filter,
                },
                "distribution": {
                    "iterations": 1,
                    "scatter_chance": {"numerator": 1, "denominator": 22},
                    "coordinate_eval_order": "zyx",
                    "x": {"distribution": "uniform", "extent": [0, 16]},
                    "y": {"distribution": "uniform", "extent": [-52, 24]},
                    "z": {"distribution": "uniform", "extent": [0, 16]},
                },
            },
        },
    )


def main() -> None:
    build_ores_and_storage_blocks()
    build_crystal_models_and_blocks()
    build_seasonal_crops()
    build_biome_leaf_blocks()
    build_worldgen_features()

    write_json(
        RP / "textures" / "terrain_texture.json",
        {
            "resource_pack_name": "larsons_medieval_rp",
            "texture_name": "atlas.terrain",
            "padding": 8,
            "num_mip_levels": 4,
            "texture_data": terrain_textures,
        },
    )
    print(f"Generated {len(list((BP / 'blocks').glob('*.json')))} blocks, "
          f"{len(list((BP / 'features').glob('*.json')))} features, "
          f"{len(list((BP / 'feature_rules').glob('*.json')))} feature rules, "
          f"{len(terrain_textures)} terrain textures.")


if __name__ == "__main__":
    main()
