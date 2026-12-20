#!/usr/bin/env python3
"""Generate all custom items, armor sets, attachables, tools, medieval weapons,
arcane staves, seasonal seeds/foods, utility items, item_texture.json, and recipes
for Larson's Medieval Mod (Bedrock 1.26.70)."""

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


item_textures: dict[str, dict] = {}
lang_entries: dict[str, str] = {}


def reg_item_tex(item_name: str, rel_tex: str | None = None) -> str:
    key = f"{NS}:{item_name}"
    item_textures[key] = {"textures": f"textures/{NS}/items/{rel_tex or item_name}"}
    return key


def write_item(item_name: str, display_name: str, menu_category: dict, components: dict, tex_rel: str | None = None) -> None:
    icon_key = reg_item_tex(item_name, tex_rel)
    comp = {"minecraft:icon": icon_key}
    comp.update(components)
    data = {
        "format_version": FMT,
        "minecraft:item": {
            "description": {
                "identifier": f"{NS}:{item_name}",
                "menu_category": menu_category,
            },
            "components": comp,
        },
    }
    write_json(BP / "items" / f"{item_name}.json", data)
    lang_entries[f"item.{NS}:{item_name}"] = display_name


def write_shaped_recipe(rec_id: str, pattern: list[str], key: dict[str, str],
                        result_item: str, count: int = 1, unlock_items: list[str] | None = None) -> None:
    key_obj = {k: {"item": v} for k, v in key.items()}
    if unlock_items is None:
        unlock_items = list(dict.fromkeys(key.values()))
    data = {
        "format_version": FMT,
        "minecraft:recipe_shaped": {
            "description": {"identifier": f"{NS}:{rec_id}"},
            "tags": ["crafting_table"],
            "pattern": pattern,
            "key": key_obj,
            "unlock": [{"item": u} for u in unlock_items],
            "result": {"item": result_item, "count": count},
        },
    }
    write_json(BP / "recipes" / f"{rec_id}.json", data)


def write_shapeless_recipe(rec_id: str, ingredients: list[tuple[str, int]],
                           result_item: str, count: int = 1, unlock_items: list[str] | None = None) -> None:
    ing_list = []
    for item_id, cnt in ingredients:
        for _ in range(cnt):
            ing_list.append({"item": item_id})
    if unlock_items is None:
        unlock_items = list(dict.fromkeys(i for i, _ in ingredients))
    data = {
        "format_version": FMT,
        "minecraft:recipe_shapeless": {
            "description": {"identifier": f"{NS}:{rec_id}"},
            "tags": ["crafting_table"],
            "ingredients": ing_list,
            "unlock": [{"item": u} for u in unlock_items],
            "result": {"item": result_item, "count": count},
        },
    }
    write_json(BP / "recipes" / f"{rec_id}.json", data)


def write_furnace_recipe(rec_id: str, input_item: str, output_item: str, tags: list[str]) -> None:
    data = {
        "format_version": FMT,
        "minecraft:recipe_furnace": {
            "description": {"identifier": f"{NS}:{rec_id}"},
            "tags": tags,
            "input": input_item,
            "output": output_item,
        },
    }
    write_json(BP / "recipes" / f"{rec_id}.json", data)


def build_materials_and_drops() -> None:
    materials = [
        ("ruby", "Ruby", "items", None, "uncommon"),
        ("sapphire", "Sapphire", "items", None, "uncommon"),
        ("raw_bronze_blend", "Raw Bronze Blend", "items", None, "common"),
        ("bronze_ingot", "Bronze Ingot", "items", None, "common"),
        ("quartz_crystal", "Quartz Crystal", "items", None, "common"),
        ("citrine_shard", "Citrine Crystal", "items", None, "uncommon"),
        ("dragon_scale", "Dragon Scale", "items", None, "rare"),
        ("boar_tusk", "Boar Tusk", "items", None, "common"),
    ]
    for item_id, name, cat, grp, rarity in materials:
        mc = {"category": cat}
        if grp:
            mc["group"] = grp
        write_item(
            item_id,
            name,
            mc,
            {
                "minecraft:max_stack_size": 64,
                "minecraft:rarity": rarity,
            },
        )

    # Bronze alloying from copper + iron (both ingots and raw ore supported!)
    write_shapeless_recipe(
        "raw_bronze_blend_from_ingots",
        [("minecraft:copper_ingot", 2), ("minecraft:iron_ingot", 1)],
        f"{NS}:raw_bronze_blend",
        count=3,
    )
    write_shapeless_recipe(
        "raw_bronze_blend_from_raw",
        [("minecraft:raw_copper", 2), ("minecraft:raw_iron", 1)],
        f"{NS}:raw_bronze_blend",
        count=3,
    )
    write_furnace_recipe(
        "bronze_ingot_smelt",
        f"{NS}:raw_bronze_blend",
        f"{NS}:bronze_ingot",
        ["furnace", "blast_furnace"],
    )

    # Storage blocks <-> Gems/Ingots + Geode crystal blocks + Citrine Lantern
    block_pairs = [
        ("ruby_block", f"{NS}:ruby", 9),
        ("sapphire_block", f"{NS}:sapphire", 9),
        ("bronze_block", f"{NS}:bronze_ingot", 9),
    ]
    for blk, item_id, cnt in block_pairs:
        write_shaped_recipe(f"{blk}_craft", ["###", "###", "###"], {"#": item_id}, f"{NS}:{blk}", 1, [item_id])
        write_shapeless_recipe(f"{blk}_unpack", [(f"{NS}:{blk}", 1)], item_id, cnt, [f"{NS}:{blk}"])

    # Crystal blocks (2x2)
    write_shaped_recipe(
        "citrine_block_craft",
        ["##", "##"],
        {"#": f"{NS}:citrine_shard"},
        f"{NS}:citrine_block",
        1,
        [f"{NS}:citrine_shard"],
    )
    write_shaped_recipe(
        "quartz_crystal_block_craft",
        ["##", "##"],
        {"#": f"{NS}:quartz_crystal"},
        f"{NS}:quartz_crystal_block",
        1,
        [f"{NS}:quartz_crystal"],
    )
    # Citrine Lantern
    write_shaped_recipe(
        "citrine_lantern_craft",
        ["BBB", "BCB", "BBB"],
        {"B": f"{NS}:bronze_ingot", "C": f"{NS}:citrine_shard"},
        f"{NS}:citrine_lantern",
        2,
        [f"{NS}:citrine_shard"],
    )


def build_armor_sets() -> None:
    # Exact spec compliance:
    # Bronze armor = Diamond level (3, 8, 6, 3 = 20 armor; durability 363, 528, 495, 429)
    # Emerald armor = strong mid-high (3, 7, 5, 3 = 18 armor; enchantability 18)
    # Ruby armor = high tier crimson (3, 8, 6, 3 = 20 armor; high durability; set bonus)
    # Sapphire armor = high tier azure (3, 8, 6, 3 = 20 armor; high durability & enchantability 22; set bonus)
    armor_tiers = {
        "bronze": {
            "label": "Bronze",
            "material": f"{NS}:bronze_ingot",
            "prot": {"helmet": 3, "chestplate": 8, "leggings": 6, "boots": 3},
            "dur": {"helmet": 363, "chestplate": 528, "leggings": 495, "boots": 429},
            "ench": 10,
            "rarity": "uncommon",
        },
        "emerald": {
            "label": "Emerald",
            "material": "minecraft:emerald",
            "prot": {"helmet": 3, "chestplate": 7, "leggings": 5, "boots": 3},
            "dur": {"helmet": 290, "chestplate": 420, "leggings": 390, "boots": 340},
            "ench": 18,
            "rarity": "uncommon",
        },
        "ruby": {
            "label": "Ruby",
            "material": f"{NS}:ruby",
            "prot": {"helmet": 3, "chestplate": 8, "leggings": 6, "boots": 3},
            "dur": {"helmet": 410, "chestplate": 590, "leggings": 555, "boots": 480},
            "ench": 16,
            "rarity": "rare",
        },
        "sapphire": {
            "label": "Sapphire",
            "material": f"{NS}:sapphire",
            "prot": {"helmet": 3, "chestplate": 8, "leggings": 6, "boots": 3},
            "dur": {"helmet": 420, "chestplate": 600, "leggings": 565, "boots": 490},
            "ench": 22,
            "rarity": "rare",
        },
    }

    piece_meta = [
        ("helmet", "Helmet", "minecraft:itemGroup.name.helmet", "armor_head", "slot.armor.head",
         "helmet", "v.helmet_layer_visible = false;", 1, ["###", "# #"]),
        ("chestplate", "Chestplate", "minecraft:itemGroup.name.chestplate", "armor_torso", "slot.armor.chest",
         "chestplate", "v.chest_layer_visible = false;", 1, ["# #", "###", "###"]),
        ("leggings", "Leggings", "minecraft:itemGroup.name.leggings", "armor_legs", "slot.armor.legs",
         "leggings", "v.leg_layer_visible = false;", 2, ["###", "# #", "# #"]),
        ("boots", "Boots", "minecraft:itemGroup.name.boots", "armor_feet", "slot.armor.feet",
         "boots", "v.boot_layer_visible = false;", 1, ["# #", "# #"]),
    ]

    for tier_id, cfg in armor_tiers.items():
        for piece, p_label, group, ench_slot, wear_slot, geo_part, parent_setup, layer_num, pattern in piece_meta:
            item_name = f"{tier_id}_{piece}"
            write_item(
                item_name,
                f"{cfg['label']} {p_label}",
                {"category": "equipment", "group": group},
                {
                    "minecraft:max_stack_size": 1,
                    "minecraft:rarity": cfg["rarity"],
                    "minecraft:enchantable": {"slot": ench_slot, "value": cfg["ench"]},
                    "minecraft:wearable": {
                        "slot": wear_slot,
                        "protection": cfg["prot"][piece],
                    },
                    "minecraft:durability": {
                        "damage_chance": {"min": 60, "max": 100},
                        "max_durability": cfg["dur"][piece],
                    },
                    "minecraft:repairable": {
                        "repair_items": [
                            {
                                "items": [cfg["material"]],
                                "repair_amount": "q.max_durability * 0.25",
                            }
                        ]
                    },
                    "minecraft:tags": {
                        "tags": ["minecraft:is_armor", "minecraft:trimmable_armors"]
                    },
                },
            )

            # Attachable JSON for worn 3D armor rendering
            attachable = {
                "format_version": "1.8.0",
                "minecraft:attachable": {
                    "description": {
                        "identifier": f"{NS}:{item_name}",
                        "materials": {
                            "default": "armor",
                            "enchanted": "armor_enchanted",
                        },
                        "textures": {
                            "default": f"textures/{NS}/models/armor/{tier_id}_{layer_num}",
                            "enchanted": "textures/misc/enchanted_actor_glint",
                        },
                        "geometry": {
                            "default": f"geometry.humanoid.armor.{geo_part}",
                        },
                        "scripts": {
                            "parent_setup": parent_setup,
                        },
                        "render_controllers": ["controller.render.armor"],
                    }
                },
            }
            write_json(RP / "attachables" / f"{item_name}.json", attachable)

            # Crafting recipe
            write_shaped_recipe(
                f"{item_name}_craft",
                pattern,
                {"#": cfg["material"]},
                f"{NS}:{item_name}",
                1,
                [cfg["material"]],
            )


def build_tools() -> None:
    # Exact spec compliance:
    # Bronze tools = Iron level (durability 250, speed 6, iron_tier!)
    tool_tiers = {
        "bronze": {
            "label": "Bronze",
            "material": f"{NS}:bronze_ingot",
            "dur": 250,
            "speed": 6,
            "ench": 14,
            "tier_tag": "minecraft:iron_tier",
            "dmg_base": 4,
            "rarity": "common",
        },
        "emerald": {
            "label": "Emerald",
            "material": "minecraft:emerald",
            "dur": 900,
            "speed": 7,
            "ench": 18,
            "tier_tag": "minecraft:diamond_tier",
            "dmg_base": 5,
            "rarity": "uncommon",
        },
        "ruby": {
            "label": "Ruby",
            "material": f"{NS}:ruby",
            "dur": 1650,
            "speed": 9,
            "ench": 16,
            "tier_tag": "minecraft:diamond_tier",
            "dmg_base": 6,
            "rarity": "rare",
        },
        "sapphire": {
            "label": "Sapphire",
            "material": f"{NS}:sapphire",
            "dur": 1750,
            "speed": 9,
            "ench": 22,
            "tier_tag": "minecraft:diamond_tier",
            "dmg_base": 6,
            "rarity": "rare",
        },
    }

    for tier_id, cfg in tool_tiers.items():
        mat = cfg["material"]
        # Pickaxe
        write_item(
            f"{tier_id}_pickaxe",
            f"{cfg['label']} Pickaxe",
            {"category": "equipment", "group": "minecraft:itemGroup.name.pickaxe"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": cfg["dmg_base"],
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "pickaxe", "value": cfg["ench"]},
                "minecraft:digger": {
                    "use_efficiency": True,
                    "destroy_speeds": [
                        {
                            "block": {
                                "tags": "q.any_tag('stone', 'metal', 'diamond_pick_diggable', 'iron_pick_diggable', 'stone_pick_diggable', 'minecraft:is_pickaxe_item_destructible')"
                            },
                            "speed": cfg["speed"],
                        }
                    ],
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_tool", "minecraft:is_pickaxe", cfg["tier_tag"]]
                },
            },
        )
        write_shaped_recipe(f"{tier_id}_pickaxe_craft", ["###", " S ", " S "], {"#": mat, "S": "minecraft:stick"}, f"{NS}:{tier_id}_pickaxe", 1, [mat])

        # Axe
        write_item(
            f"{tier_id}_axe",
            f"{cfg['label']} Axe",
            {"category": "equipment", "group": "minecraft:itemGroup.name.axe"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": cfg["dmg_base"] + 2,
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "axe", "value": cfg["ench"]},
                "minecraft:digger": {
                    "use_efficiency": True,
                    "destroy_speeds": [
                        {
                            "block": {
                                "tags": "q.any_tag('wood', 'log', 'pumpkin', 'minecraft:is_axe_item_destructible')"
                            },
                            "speed": cfg["speed"],
                        }
                    ],
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_tool", "minecraft:is_axe", cfg["tier_tag"]]
                },
            },
        )
        write_shaped_recipe(f"{tier_id}_axe_craft", ["##", "#S", " S"], {"#": mat, "S": "minecraft:stick"}, f"{NS}:{tier_id}_axe", 1, [mat])

        # Shovel
        write_item(
            f"{tier_id}_shovel",
            f"{cfg['label']} Shovel",
            {"category": "equipment", "group": "minecraft:itemGroup.name.shovel"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": max(2, cfg["dmg_base"] - 1),
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "shovel", "value": cfg["ench"]},
                "minecraft:digger": {
                    "use_efficiency": True,
                    "destroy_speeds": [
                        {
                            "block": {
                                "tags": "q.any_tag('dirt', 'sand', 'gravel', 'grass', 'snow', 'minecraft:is_shovel_item_destructible')"
                            },
                            "speed": cfg["speed"],
                        }
                    ],
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_tool", "minecraft:is_shovel", cfg["tier_tag"]]
                },
            },
        )
        write_shaped_recipe(f"{tier_id}_shovel_craft", ["#", "S", "S"], {"#": mat, "S": "minecraft:stick"}, f"{NS}:{tier_id}_shovel", 1, [mat])

        # Hoe
        write_item(
            f"{tier_id}_hoe",
            f"{cfg['label']} Hoe",
            {"category": "equipment", "group": "minecraft:itemGroup.name.hoe"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": max(2, cfg["dmg_base"] - 1),
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "hoe", "value": cfg["ench"]},
                "minecraft:digger": {
                    "use_efficiency": True,
                    "destroy_speeds": [
                        {
                            "block": {
                                "tags": "q.any_tag('minecraft:is_hoe_item_destructible')"
                            },
                            "speed": cfg["speed"],
                        }
                    ],
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_tool", "minecraft:is_hoe", cfg["tier_tag"]]
                },
            },
        )
        write_shaped_recipe(f"{tier_id}_hoe_craft", ["##", " S", " S"], {"#": mat, "S": "minecraft:stick"}, f"{NS}:{tier_id}_hoe", 1, [mat])


def build_medieval_weapons() -> None:
    # Material stats for weapon matrix
    # (Iron, Bronze, Emerald, Diamond, Ruby, Sapphire)
    weapon_tiers = {
        "iron": {"label": "Iron", "material": "minecraft:iron_ingot", "dur": 280, "dmg_mod": 0, "ench": 14, "rarity": "common"},
        "bronze": {"label": "Bronze", "material": f"{NS}:bronze_ingot", "dur": 340, "dmg_mod": 0, "ench": 14, "rarity": "common"},
        "emerald": {"label": "Emerald", "material": "minecraft:emerald", "dur": 950, "dmg_mod": 1, "ench": 18, "rarity": "uncommon"},
        "diamond": {"label": "Diamond", "material": "minecraft:diamond", "dur": 1561, "dmg_mod": 2, "ench": 10, "rarity": "uncommon"},
        "ruby": {"label": "Ruby", "material": f"{NS}:ruby", "dur": 1750, "dmg_mod": 3, "ench": 16, "rarity": "rare"},
        "sapphire": {"label": "Sapphire", "material": f"{NS}:sapphire", "dur": 1800, "dmg_mod": 3, "ench": 22, "rarity": "rare"},
    }

    # 1. Custom Material Swords (Bronze, Emerald, Ruby, Sapphire)
    for tid in ["bronze", "emerald", "ruby", "sapphire"]:
        cfg = weapon_tiers[tid]
        mat = cfg["material"]
        write_item(
            f"{tid}_sword",
            f"{cfg['label']} Sword",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 6 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "sword", "value": cfg["ench"]},
                "minecraft:swing_duration": {"value": 0.25},
                "minecraft:digger": {
                    "use_efficiency": True,
                    "destroy_speeds": [
                        {"block": "minecraft:web", "speed": 15},
                        {"block": "minecraft:bamboo", "speed": 10},
                    ],
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_sword", f"{NS}:weapon_sword", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(f"{tid}_sword_craft", ["#", "#", "S"], {"#": mat, "S": "minecraft:stick"}, f"{NS}:{tid}_sword", 1, [mat])

    # 2. Battleaxes (Heavy Cleave — strong vs Orcs, Beasts, Illagers)
    for tid, cfg in weapon_tiers.items():
        mat = cfg["material"]
        write_item(
            f"{tid}_battleaxe",
            f"{cfg['label']} Battleaxe",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 8 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": int(cfg["dur"] * 1.15)},
                "minecraft:enchantable": {"slot": "axe", "value": cfg["ench"]},
                "minecraft:swing_duration": {"value": 0.48},
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_axe", f"{NS}:weapon_battleaxe", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(
            f"{tid}_battleaxe_craft",
            ["###", "#S#", " S "],
            {"#": mat, "S": "minecraft:stick"},
            f"{NS}:{tid}_battleaxe",
            1,
            [mat],
        )

    # 3. Warhammers (Armor-Crushing Blunt — huge scaling vs Armored Mobs & Skeletons!)
    for tid, cfg in weapon_tiers.items():
        mat = cfg["material"]
        write_item(
            f"{tid}_warhammer",
            f"{cfg['label']} Warhammer",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 7 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": int(cfg["dur"] * 1.2)},
                "minecraft:enchantable": {"slot": "sword", "value": cfg["ench"]},
                "minecraft:swing_duration": {"value": 0.55},
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": [f"{NS}:weapon_warhammer", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(
            f"{tid}_warhammer_craft",
            ["###", "###", " S "],
            {"#": mat, "S": "minecraft:stick"},
            f"{NS}:{tid}_warhammer",
            1,
            [mat],
        )

    # 4. Halberds (Long-reach Piercing Polearm using Bedrock 1.21.130+ minecraft:piercing_weapon — strong vs Dragons & Large Monsters!)
    for tid, cfg in weapon_tiers.items():
        mat = cfg["material"]
        write_item(
            f"{tid}_halberd",
            f"{cfg['label']} Halberd",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 6 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": cfg["dur"]},
                "minecraft:enchantable": {"slot": "sword", "value": cfg["ench"]},
                "minecraft:swing_duration": {"value": 0.42},
                "minecraft:piercing_weapon": {
                    "reach": {"min": 0.0, "max": 4.5},
                    "creative_reach": {"min": 0.0, "max": 5.5},
                    "hitbox_margin": 0.25,
                },
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": [f"{NS}:weapon_halberd", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(
            f"{tid}_halberd_craft",
            [" ##", " S#", "S  "],
            {"#": mat, "S": "minecraft:stick"},
            f"{NS}:{tid}_halberd",
            1,
            [mat],
        )

    # 5. Daggers (Fast Assassin Blade — huge Backstab & Anti-Caster bonus!)
    for tid, cfg in weapon_tiers.items():
        mat = cfg["material"]
        write_item(
            f"{tid}_dagger",
            f"{cfg['label']} Dagger",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 4 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": int(cfg["dur"] * 0.8)},
                "minecraft:enchantable": {"slot": "sword", "value": cfg["ench"] + 2},
                "minecraft:swing_duration": {"value": 0.14},
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_sword", f"{NS}:weapon_dagger", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(
            f"{tid}_dagger_craft",
            [" #", "S "],
            {"#": mat, "S": "minecraft:stick"},
            f"{NS}:{tid}_dagger",
            1,
            [mat],
        )

    # 6. Greatswords (Two-Handed Sweep — strong vs Bosses, Dragons & High-HP Monsters + AoE Cleave!)
    for tid, cfg in weapon_tiers.items():
        mat = cfg["material"]
        write_item(
            f"{tid}_greatsword",
            f"{cfg['label']} Greatsword",
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": cfg["rarity"],
                "minecraft:damage": 8 + cfg["dmg_mod"],
                "minecraft:durability": {"max_durability": int(cfg["dur"] * 1.25)},
                "minecraft:enchantable": {"slot": "sword", "value": cfg["ench"]},
                "minecraft:swing_duration": {"value": 0.5},
                "minecraft:repairable": {
                    "repair_items": [{"items": [mat], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": ["minecraft:is_sword", f"{NS}:weapon_greatsword", f"{NS}:mat_{tid}"]
                },
            },
        )
        write_shaped_recipe(
            f"{tid}_greatsword_craft",
            [" # ", "###", " S "],
            {"#": mat, "S": "minecraft:stick"},
            f"{NS}:{tid}_greatsword",
            1,
            [mat],
        )

    # 7. Legendary Dragonbane Greatsword (Crafted from Dragon Scales + Ruby + Sapphire!)
    write_item(
        "dragonbane_greatsword",
        "Dragonbane Greatsword",
        {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
        {
            "minecraft:max_stack_size": 1,
            "minecraft:hand_equipped": True,
            "minecraft:rarity": "epic",
            "minecraft:glint": True,
            "minecraft:fire_resistant": {"value": True},
            "minecraft:damage": 13,
            "minecraft:durability": {"max_durability": 2400},
            "minecraft:enchantable": {"slot": "sword", "value": 24},
            "minecraft:swing_duration": {"value": 0.42},
            "minecraft:repairable": {
                "repair_items": [{"items": [f"{NS}:dragon_scale"], "repair_amount": "q.max_durability * 0.35"}]
            },
            "minecraft:tags": {
                "tags": ["minecraft:is_sword", f"{NS}:weapon_greatsword", f"{NS}:weapon_dragonbane"]
            },
        },
    )
    write_shaped_recipe(
        "dragonbane_greatsword_craft",
        [" D ", "RDS", " B "],
        {
            "D": f"{NS}:dragon_scale",
            "R": f"{NS}:ruby",
            "S": f"{NS}:sapphire",
            "B": f"{NS}:bronze_ingot",
        },
        f"{NS}:dragonbane_greatsword",
        1,
        [f"{NS}:dragon_scale"],
    )

    # 8. Arcane Staves (Melee + Ranged Spellcasting via Custom Component v2!)
    staves = [
        ("citrine_staff", "Citrine Sun Staff", f"{NS}:citrine_shard", "radiant", 7, 450, "rare"),
        ("sapphire_staff", "Sapphire Frost Staff", f"{NS}:sapphire", "frost", 8, 650, "rare"),
        ("ruby_staff", "Ruby Ember Staff", f"{NS}:ruby", "fire", 8, 650, "rare"),
    ]
    for sid, label, gem, element, dmg, dur, rarity in staves:
        write_item(
            sid,
            label,
            {"category": "equipment", "group": "minecraft:itemGroup.name.sword"},
            {
                "minecraft:max_stack_size": 1,
                "minecraft:hand_equipped": True,
                "minecraft:rarity": rarity,
                "minecraft:glint": True,
                "minecraft:damage": dmg,
                "minecraft:durability": {"max_durability": dur},
                "minecraft:enchantable": {"slot": "sword", "value": 24},
                "minecraft:cooldown": {"category": "arcane_staff", "duration": 1.6, "type": "use"},
                "minecraft:interact_button": "Cast Spell",
                "minecraft:repairable": {
                    "repair_items": [{"items": [gem], "repair_amount": "q.max_durability * 0.25"}]
                },
                "minecraft:tags": {
                    "tags": [f"{NS}:weapon_staff", f"{NS}:staff_{element}"]
                },
                f"{NS}:arcane_staff": {
                    "element": element,
                    "base_damage": dmg + 2,
                },
            },
        )
        write_shaped_recipe(
            f"{sid}_craft",
            [" G ", " Q ", " S "],
            {"G": gem, "Q": f"{NS}:quartz_crystal", "S": "minecraft:stick"},
            f"{NS}:{sid}",
            1,
            [gem],
        )


def build_seasonal_items_and_utilities() -> None:
    # Seeds (place their respective seasonal crop blocks onto farmland!)
    seeds = [
        ("strawberry_seeds", "Strawberry Seeds", f"{NS}:strawberry_crop", f"{NS}:strawberry"),
        ("corn_seeds", "Corn Kernels", f"{NS}:corn_crop", f"{NS}:corn"),
        ("turnip_seeds", "Turnip Seeds", f"{NS}:turnip_crop", f"{NS}:turnip"),
        ("frostberry_seeds", "Frostberry Seeds", f"{NS}:frostberry_crop", f"{NS}:frostberry"),
    ]
    for sid, label, crop_blk, crop_item in seeds:
        write_item(
            sid,
            label,
            {"category": "nature", "group": "minecraft:itemGroup.name.seed"},
            {
                "minecraft:max_stack_size": 64,
                "minecraft:compostable": {"composting_chance": 30},
                "minecraft:block_placer": {
                    "block": crop_blk,
                    "use_on": ["minecraft:farmland"],
                },
            },
        )
        # Craft seeds from harvested crop
        write_shapeless_recipe(f"{sid}_from_crop", [(crop_item, 1)], f"{NS}:{sid}", count=2, unlock_items=[crop_item])

    # Seasonal Foods
    foods = [
        ("strawberry", "Strawberry", 4, 0.5, 1.2, 64, None, "common", None),
        ("strawberry_pie", "Strawberry Pie", 8, 0.7, 1.6, 64, None, "uncommon", "spring_vitality"),
        ("corn", "Golden Corn", 3, 0.4, 1.4, 64, None, "common", None),
        ("roasted_corn", "Roasted Corn", 7, 0.8, 1.5, 64, None, "common", None),
        ("turnip", "Turnip", 3, 0.5, 1.4, 64, None, "common", None),
        ("turnip_stew", "Medieval Turnip Stew", 10, 0.9, 1.8, 16, "minecraft:bowl", "uncommon", "autumn_warmth"),
        ("frostberry", "Frostberry", 4, 0.6, 1.2, 64, None, "uncommon", "winter_vigor"),
        ("frostberry_tart", "Frostberry Tart", 9, 0.8, 1.6, 64, None, "rare", "winter_vigor"),
    ]
    for fid, label, nutr, sat, use_dur, stack, converts_to, rarity, buff in foods:
        food_comp = {"nutrition": nutr, "saturation_modifier": sat}
        if converts_to:
            food_comp["using_converts_to"] = converts_to
        comps = {
            "minecraft:max_stack_size": stack,
            "minecraft:rarity": rarity,
            "minecraft:food": food_comp,
            "minecraft:use_modifiers": {"use_duration": use_dur, "movement_modifier": 0.35},
            "minecraft:use_animation": "eat",
            "minecraft:compostable": {"composting_chance": 65},
        }
        if buff:
            comps[f"{NS}:seasonal_food_buff"] = {"buff": buff}
        write_item(fid, label, {"category": "equipment", "group": "minecraft:itemGroup.name.miscFood"}, comps)

    # Food recipes
    write_furnace_recipe("roasted_corn_cook", f"{NS}:corn", f"{NS}:roasted_corn", ["furnace", "smoker", "campfire", "soul_campfire"])
    write_shapeless_recipe(
        "strawberry_pie_craft",
        [(f"{NS}:strawberry", 2), ("minecraft:sugar", 1), ("minecraft:wheat", 1)],
        f"{NS}:strawberry_pie",
        1,
        [f"{NS}:strawberry"],
    )
    write_shapeless_recipe(
        "turnip_stew_craft",
        [(f"{NS}:turnip", 2), ("minecraft:carrot", 1), ("minecraft:bowl", 1)],
        f"{NS}:turnip_stew",
        1,
        [f"{NS}:turnip"],
    )
    write_shapeless_recipe(
        "frostberry_tart_craft",
        [(f"{NS}:frostberry", 2), ("minecraft:sugar", 1), ("minecraft:wheat", 1)],
        f"{NS}:frostberry_tart",
        1,
        [f"{NS}:frostberry"],
    )

    # Utility items (Medieval Codex, Season Sundial, Wayfinder Compass)
    write_item(
        "medieval_codex",
        "Medieval Codex",
        {"category": "items"},
        {
            "minecraft:max_stack_size": 1,
            "minecraft:rarity": "uncommon",
            "minecraft:glint": True,
            "minecraft:interact_button": "Read Codex",
            f"{NS}:utility_item": {"action": "codex"},
        },
    )
    write_shapeless_recipe(
        "medieval_codex_craft",
        [("minecraft:book", 1), ("minecraft:leather", 1)],
        f"{NS}:medieval_codex",
        1,
        ["minecraft:book"],
    )

    write_item(
        "season_sundial",
        "Season Sundial",
        {"category": "items"},
        {
            "minecraft:max_stack_size": 1,
            "minecraft:rarity": "uncommon",
            "minecraft:interact_button": "Check Season",
            f"{NS}:utility_item": {"action": "sundial"},
        },
    )
    write_shaped_recipe(
        "season_sundial_craft",
        [" B ", "BCB", " Q "],
        {"B": f"{NS}:bronze_ingot", "C": f"{NS}:citrine_shard", "Q": f"{NS}:quartz_crystal"},
        f"{NS}:season_sundial",
        1,
        [f"{NS}:bronze_ingot"],
    )

    write_item(
        "wayfinder_compass",
        "Medieval Wayfinder",
        {"category": "items"},
        {
            "minecraft:max_stack_size": 1,
            "minecraft:rarity": "rare",
            "minecraft:glint": True,
            "minecraft:interact_button": "Locate Structures",
            f"{NS}:utility_item": {"action": "wayfinder"},
        },
    )
    write_shaped_recipe(
        "wayfinder_compass_craft",
        [" B ", "BSB", " R "],
        {"B": f"{NS}:bronze_ingot", "S": f"{NS}:sapphire", "R": "minecraft:redstone"},
        f"{NS}:wayfinder_compass",
        1,
        [f"{NS}:bronze_ingot"],
    )


def main() -> None:
    build_materials_and_drops()
    build_armor_sets()
    build_tools()
    build_medieval_weapons()
    build_seasonal_items_and_utilities()

    write_json(
        RP / "textures" / "item_texture.json",
        {
            "resource_pack_name": "larsons_medieval_rp",
            "texture_name": "atlas.items",
            "texture_data": item_textures,
        },
    )
    # Persist generated item lang keys for final lang assembly
    write_json(ROOT / "tools" / "_item_lang.json", lang_entries)
    print(f"Generated {len(list((BP / 'items').glob('*.json')))} items, "
          f"{len(list((RP / 'attachables').glob('*.json')))} armor attachables, "
          f"{len(list((BP / 'recipes').glob('*.json')))} recipes.")


if __name__ == "__main__":
    main()
