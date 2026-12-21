"""Chest loot tables for the jigsaw structures (written next to the existing ones)."""
import json

from .core import BP, NS

L = NS + ":"


def _e(name, weight, lo=1, hi=1, extra=None):
    e = {"type": "item", "name": name if ":" in name else "minecraft:" + name, "weight": weight}
    fns = []
    if hi > 1:
        fns.append({"function": "set_count", "count": {"min": lo, "max": hi}})
    if extra:
        fns.extend(extra)
    if fns:
        e["functions"] = fns
    return e


ENCH = [{"function": "enchant_randomly"}]

TABLES = {
    "town_house": [(2, 5), [
        _e("bread", 8, 1, 4), _e("apple", 6, 1, 3), _e(L + "strawberry", 5, 1, 4), _e(L + "roasted_corn", 4, 1, 3),
        _e(L + "turnip_seeds", 4, 2, 4), _e(L + "corn_seeds", 4, 2, 4), _e("emerald", 4, 1, 3), _e("candle", 3, 1, 2),
        _e("book", 3), _e("paper", 3, 1, 4), _e("wheat", 6, 2, 6), _e("stick", 4, 2, 6), _e("torch", 4, 2, 5),
        _e(L + "strawberry_pie", 2), _e(L + "turnip_stew", 2), _e("iron_ingot", 2, 1, 2), _e("string", 3, 1, 3),
    ]],
    "tavern_loot": [(3, 6), [
        _e("bread", 6, 2, 5), _e("cooked_beef", 5, 1, 3), _e("cooked_chicken", 5, 1, 3), _e("baked_potato", 5, 2, 5),
        _e("pumpkin_pie", 3, 1, 2), _e("honey_bottle", 4, 1, 3), _e("glass_bottle", 4, 1, 4), _e("emerald", 5, 1, 4),
        _e("gold_nugget", 5, 2, 8), _e(L + "strawberry_pie", 3), _e(L + "frostberry_tart", 2), _e(L + "turnip_stew", 3),
        _e("potion", 2), _e(L + "season_sundial", 1),
    ]],
    "town_church": [(3, 6), [
        _e("candle", 6, 1, 4), _e("book", 5, 1, 3), _e("paper", 4, 2, 6), _e("glass_bottle", 4, 1, 3),
        _e("redstone", 3, 2, 6), _e("lapis_lazuli", 4, 2, 6), _e("gold_ingot", 4, 1, 3), _e("emerald", 4, 1, 4),
        _e("golden_apple", 2), _e("experience_bottle", 3, 1, 3), _e("enchanted_book", 2, 1, 1, ENCH),
        _e(L + "quartz_crystal", 3, 1, 3), _e(L + "citrine_shard", 2, 1, 3),
    ]],
    "town_hall": [(4, 7), [
        _e("emerald", 8, 2, 6), _e("gold_ingot", 6, 1, 4), _e("iron_ingot", 6, 2, 5), _e("paper", 5, 2, 8),
        _e("empty_map", 3), _e("book", 4, 1, 3), _e("writable_book", 2), _e("diamond", 1), _e(L + "ruby", 2, 1, 2),
        _e(L + "sapphire", 2, 1, 2), _e(L + "bronze_ingot", 5, 2, 6), _e(L + "wayfinder_compass", 2),
        _e(L + "medieval_codex", 1), _e("name_tag", 2),
    ]],
    "town_tower": [(3, 6), [
        _e("arrow", 8, 4, 12), _e("bow", 3, 1, 1, ENCH), _e("crossbow", 2), _e("iron_ingot", 5, 1, 4),
        _e("bread", 5, 1, 3), _e("torch", 5, 2, 6), _e("shield", 2), _e(L + "iron_dagger", 3), _e(L + "iron_halberd", 2),
        _e(L + "bronze_sword", 3), _e("spyglass", 2), _e("emerald", 3, 1, 3),
    ]],
    "brigand_loot": [(4, 8), [
        _e("arrow", 8, 4, 16), _e("crossbow", 3, 1, 1, ENCH), _e("iron_ingot", 6, 2, 6), _e("gold_ingot", 4, 1, 4),
        _e("emerald", 6, 2, 7), _e("gold_nugget", 5, 3, 10), _e("saddle", 2), _e("lead", 3), _e("leather", 5, 2, 6),
        _e("cooked_porkchop", 4, 1, 4), _e(L + "iron_battleaxe", 2, 1, 1, ENCH), _e(L + "iron_dagger", 3),
        _e(L + "bronze_halberd", 3), _e(L + "ruby", 2, 1, 3), _e("diamond", 1, 1, 2), _e("goat_horn", 1),
        _e("experience_bottle", 2, 1, 4),
    ]],
    "monastery_loot": [(3, 7), [
        _e("book", 7, 1, 4), _e("paper", 6, 2, 8), _e("ink_sac", 4, 1, 4), _e("feather", 4, 1, 4), _e("candle", 5, 1, 4),
        _e("honey_bottle", 4, 1, 3), _e("bread", 5, 1, 4), _e("glass_bottle", 3, 1, 4), _e("glistering_melon_slice", 3),
        _e("golden_carrot", 3, 1, 3), _e("enchanted_book", 3, 1, 1, ENCH), _e("experience_bottle", 4, 2, 5),
        _e(L + "quartz_crystal", 4, 1, 4), _e(L + "citrine_staff", 1), _e(L + "medieval_codex", 2),
    ]],
    "hamlet_loot": [(3, 6), [
        _e("cod", 6, 2, 6), _e("salmon", 5, 1, 4), _e("fishing_rod", 3, 1, 1, ENCH), _e("string", 5, 2, 6),
        _e("slime_ball", 4, 1, 4), _e("mangrove_propagule", 3, 1, 3), _e("mushroom_stew", 3), _e("brown_mushroom", 4, 1, 4),
        _e("glass_bottle", 4, 1, 4), _e("potion", 2), _e("emerald", 4, 1, 3), _e(L + "frostberry", 3, 1, 4),
        _e("waterlily", 3, 1, 4), _e("nautilus_shell", 1),
    ]],
    "tourney_loot": [(3, 6), [
        _e("golden_apple", 2), _e("iron_horse_armor", 3), _e("golden_horse_armor", 2), _e("diamond_horse_armor", 1),
        _e("saddle", 4), _e("lead", 3), _e("shield", 4), _e("emerald", 6, 2, 6), _e("gold_ingot", 5, 1, 4),
        _e(L + "iron_greatsword", 2, 1, 1, ENCH), _e(L + "iron_halberd", 3), _e(L + "bronze_greatsword", 3),
        _e("cooked_beef", 4, 1, 4), _e("cake", 1), _e("lead", 3, 1, 2),
    ]],
    "mining_loot": [(4, 8), [
        _e("iron_ingot", 7, 2, 6), _e("gold_ingot", 6, 2, 6), _e("raw_gold", 5, 2, 8), _e("raw_iron", 6, 2, 8),
        _e("coal", 7, 4, 12), _e("redstone", 5, 4, 10), _e("diamond", 2, 1, 2), _e("emerald", 3, 1, 4),
        _e("rail", 5, 4, 12), _e("golden_rail", 2, 2, 6), _e("iron_pickaxe", 3, 1, 1, ENCH), _e("tnt", 2, 1, 3),
        _e(L + "ruby", 3, 1, 3), _e(L + "sapphire", 3, 1, 3), _e(L + "bronze_pickaxe", 3), _e(L + "raw_bronze_blend", 4, 2, 6),
        _e("torch", 5, 4, 12),
    ]],
}


def write_loot_tables():
    out = BP / "loot_tables" / NS / "chests"
    out.mkdir(parents=True, exist_ok=True)
    for name, ((lo, hi), entries) in TABLES.items():
        data = {"pools": [{"rolls": {"min": lo, "max": hi}, "entries": entries}]}
        (out / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
    return list(TABLES)
