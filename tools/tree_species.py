#!/usr/bin/env python3
"""Species catalog and biome forests for Larson's tall custom trees.

* ``SPECIES`` maps a species key to its recipe: architect, growth parameters and decoration
  passes. The 16 original hand-built trees live in ``gen_trees.py`` and are referenced here
  by key with ``arch="legacy"``.
* ``FORESTS`` lists every Overworld surface biome group: its biome filter, how many trees a
  chunk gets and which species grow there (at least 6 per biome).
"""

from __future__ import annotations

from tree_kit import NS

OAK = "minecraft:oak_leaves"
BIRCH = "minecraft:birch_leaves"
SPRUCE = "minecraft:spruce_leaves"
JUNGLE = "minecraft:jungle_leaves"
ACACIA = "minecraft:acacia_leaves"
DARK = "minecraft:dark_oak_leaves"
CHERRY = "minecraft:cherry_leaves"
MANGROVE = "minecraft:mangrove_leaves"
PALE = "minecraft:pale_oak_leaves"
AZALEA = "minecraft:azalea_leaves"
AZALEA_F = "minecraft:azalea_leaves_flowered"
ORANGE = "minecraft:orange_poplar_leaves"
RED = "minecraft:red_poplar_leaves"
YELLOW = "minecraft:yellow_poplar_leaves"
GOLD = f"{NS}:golden_autumn_leaves"
FROST = f"{NS}:frost_pine_leaves"
SHADOW = f"{NS}:shadowwood_leaves"
WILLOW = f"{NS}:elder_willow_leaves"
PALM = f"{NS}:palm_frond_leaves"
WISTERIA = f"{NS}:wisteria_blossom_leaves"
MOON = f"{NS}:moonpetal_blossom_leaves"

RED_CAP = "minecraft:red_mushroom_block"
BROWN_CAP = "minecraft:brown_mushroom_block"


def S(title: str, arch: str, deco=(), ground: int = 2, seed: int | None = None, **params) -> dict:
    return {"title": title, "arch": arch, "deco": list(deco), "ground": ground, "seed": seed, "params": params}


SPECIES: dict[str, dict] = {
    # ------------------------------------------------------------- the original 16 (gen_trees.py)
    "sovereign_oak": S("Sovereign Oak", "legacy"),
    "cathedral_oak": S("Cathedral Oak", "legacy"),
    "silver_birch": S("Silver Birch Spire", "legacy"),
    "shadowwood": S("Shadowwood Titan", "legacy"),
    "autumn_poplar": S("Autumn Poplar Spire", "legacy"),
    "elder_pale": S("Elder Pale Oak", "legacy", deco=[("creaking", 6)]),
    "titan_redwood": S("Titan Redwood", "legacy"),
    "frostspire_pine": S("Frostspire Pine", "legacy"),
    "jungle_titan": S("Rainforest Titan", "legacy", deco=[("cocoa", 0.05), ("vines_wood", 0.03, (2, 6))]),
    "elder_willow": S("Elder Willow", "legacy"),
    "umbrella_acacia": S("Umbrella Acacia", "legacy"),
    "oasis_palm": S("Oasis Palm", "legacy"),
    "badlands_ironwood": S("Badlands Ironwood", "legacy"),
    "imperial_cherry": S("Imperial Sakura", "legacy"),
    "highland_pine": S("Highland Pine", "legacy"),
    "giant_mycelium": S("Ancient Fungal Spire", "legacy"),

    # ------------------------------------------------------------- plains, meadows, oak forests
    "kingsward_elm": S("Kingsward Elm", "broadleaf", wood="oak", leaves=OAK, accent=AZALEA, accent_p=0.15,
                       height=36, trunk_r=(1.6, 0.7), shape="vase", crown_w=0.4, crown_h=0.22, crown_y=0.74,
                       limbs=8, fork=(0.32, 0.5), puff=0.4, sub=2, roots=5, root_reach=2.5),
    "wayfarers_linden": S("Wayfarer's Linden", "broadleaf", wood="oak", leaves=OAK, accent=YELLOW, accent_p=0.08,
                          height=32, trunk_r=(1.5, 0.65), shape="oval", crown_w=0.36, crown_h=0.38, crown_y=0.62,
                          limbs=9, fork=(0.3, 0.62), puff=0.42),
    "hedgeknight_hawthorn": S("Hedgeknight Hawthorn", "broadleaf", wood="dark_oak", leaves=OAK, accent=MOON,
                              accent_p=0.35, height=24, trunk_r=(1.0, 0.5), lean=2.5, wiggle=0.6, shape="wide",
                              crown_w=0.55, crown_h=0.22, crown_y=0.6, limbs=7, fork=(0.3, 0.5), puff=0.38),
    "twinned_crown_oak": S("Twinned Crown Oak", "broadleaf", wood="oak", leaves=OAK, accent=GOLD, accent_p=0.12,
                           height=34, twin=0.9, trunk_r=(1.0, 0.5), shape="dome", crown_w=0.36, crown_h=0.28,
                           crown_y=0.68, limbs=7, fork=(0.45, 0.7), puff=0.45),
    "crimson_maple": S("Crimson Maple", "broadleaf", wood="oak", leaves=RED, accent=ORANGE, accent_p=0.3,
                       height=30, shape="dome", crown_w=0.4, crown_h=0.32, crown_y=0.64, limbs=8, puff=0.45),
    "shepherds_ash": S("Shepherd's Ash", "broadleaf", wood="oak", leaves=BIRCH, accent=OAK, accent_p=0.3,
                       height=36, shape="oval", crown_w=0.3, crown_h=0.34, crown_y=0.66, limbs=7,
                       fork=(0.4, 0.7), puff=0.38, edge=0.45),
    "golden_larch": S("Golden Larch", "conifer", wood="spruce", leaves=YELLOW, accent=[GOLD, SPRUCE], accent_p=0.4,
                      height=34, radius=6.0, profile="cone", tier=3, sparse=0.3, branches=6, base=0.22),
    "rowan": S("Rowan of the Fells", "broadleaf", wood="oak", leaves=OAK, accent=RED, accent_p=0.18, height=26,
               trunks=3, twin=0.45, trunk_r=(0.8, 0.45), shape="oval", crown_w=0.34, crown_h=0.3, crown_y=0.66,
               limbs=6, puff=0.42),
    "grand_beech": S("Grand Beech", "broadleaf", wood="pale_oak", leaves=OAK, accent=GOLD, accent_p=0.12,
                     height=38, trunk_r=(1.5, 0.7), flare=1.4, roots=5, root_reach=3.5, shape="dome",
                     crown_w=0.42, crown_h=0.3, crown_y=0.68, limbs=9, puff=0.42, ground=3),
    "elderheart_oak": S("Elderheart Oak", "broadleaf", wood="oak", leaves=OAK, accent=AZALEA, accent_p=0.2,
                        height=40, trunk_r=(2.4, 1.0), flare=1.6, roots=7, root_reach=4.0, root_h=3.0,
                        shape="wide", crown_w=0.4, crown_h=0.25, crown_y=0.62, limbs=9, fork=(0.35, 0.55),
                        limb_r=1.4, puff=0.4, sub=3, ground=3,
                        deco=[("moss", 0.45), ("vines_wood", 0.03, (2, 6)), ("shelf", 0.04, 1, 12),
                              ("mushrooms", 0.06)]),
    "chestnut_tower": S("Chestnut Tower", "broadleaf", wood="dark_oak", leaves=OAK, accent=DARK, accent_p=0.3,
                        height=38, trunk_r=(1.7, 0.7), shape="oval", crown_w=0.3, crown_h=0.36, crown_y=0.62,
                        limbs=9, puff=0.4, ground=3),
    "hornbeam": S("Hornbeam Column", "broadleaf", wood="acacia", leaves=OAK, accent=AZALEA, accent_p=0.25,
                  height=34, trunk_r=(1.1, 0.5), shape="column", crown_w=0.2, crown_h=0.4, crown_y=0.6,
                  limbs=9, fork=(0.25, 0.85), puff=0.42),
    "blossom_apple": S("Blossom Apple", "broadleaf", wood="oak", leaves=OAK, accent=[AZALEA_F, MOON], accent_p=0.35,
                       height=26, lean=1.5, wiggle=0.5, shape="wide", crown_w=0.48, crown_h=0.28, crown_y=0.62,
                       limbs=7, puff=0.45),
    "wisteria_arbor": S("Wisteria Arbor", "broadleaf", wood="dark_oak", leaves=OAK, accent=WISTERIA, accent_p=0.45,
                        height=28, lean=2.0, wiggle=0.6, shape="wide", crown_w=0.46, crown_h=0.24, crown_y=0.7,
                        limbs=8, puff=0.42, deco=[("curtains", WISTERIA, 0.35, (3, 8))]),
    "magnolia": S("Moonpetal Magnolia", "broadleaf", wood="pale_oak", leaves=MOON, accent=[AZALEA_F, OAK],
                  accent_p=0.35, height=24, trunks=3, twin=0.5, trunk_r=(0.8, 0.45), shape="dome",
                  crown_w=0.42, crown_h=0.3, crown_y=0.64, limbs=6, puff=0.45),

    # ------------------------------------------------------------- birch woods
    "paperbark_twin": S("Paperbark Twin", "broadleaf", wood="birch", leaves=BIRCH, accent=OAK, accent_p=0.15,
                        height=34, twin=0.6, trunk_r=(0.8, 0.5), flare=0.4, shape="oval", crown_w=0.26,
                        crown_h=0.32, crown_y=0.7, limbs=6, puff=0.38),
    "weeping_birch": S("Weeping Birch", "broadleaf", wood="birch", leaves=BIRCH, accent=GOLD, accent_p=0.06,
                       height=32, trunk_r=(0.9, 0.5), flare=0.4, shape="oval", crown_w=0.3, crown_h=0.3,
                       crown_y=0.72, limbs=7, puff=0.38, deco=[("curtains", BIRCH, 0.3, (3, 7))]),
    "old_growth_birch": S("Old-Growth Birch", "broadleaf", wood="birch", leaves=BIRCH, accent=GOLD, accent_p=0.08,
                          height=46, trunk_r=(1.3, 0.6), flare=0.6, shape="column", crown_w=0.16, crown_h=0.3,
                          crown_y=0.74, limbs=8, fork=(0.55, 0.9), puff=0.42, ground=3),
    "golden_birch": S("Golden Birch", "broadleaf", wood="birch", leaves=BIRCH, accent=[YELLOW, GOLD], accent_p=0.45,
                      height=34, trunk_r=(0.9, 0.5), flare=0.4, shape="oval", crown_w=0.28, crown_h=0.32,
                      crown_y=0.68, limbs=7, puff=0.4),
    "aspen": S("Quaking Aspen", "broadleaf", wood="birch", leaves=BIRCH, accent=YELLOW, accent_p=0.2, height=38,
               trunk_r=(0.7, 0.45), flare=0.3, shape="column", crown_w=0.14, crown_h=0.36, crown_y=0.7,
               limbs=8, puff=0.45),

    # ------------------------------------------------------------- dark forest
    "gloomcap_oak": S("Gloomcap Oak", "broadleaf", wood="dark_oak", leaves=DARK, accent=SHADOW, accent_p=0.25,
                      height=32, trunk_r=(1.8, 0.9), roots=6, root_reach=3.5, shape="umbrella", crown_w=0.5,
                      crown_h=0.16, crown_y=0.78, limbs=9, puff=0.38, squash=0.5,
                      deco=[("vines_leaves", 0.03, (2, 6))]),
    "hollow_elder": S("Hollow Elder", "broadleaf", wood="dark_oak", leaves=DARK, accent=AZALEA, accent_p=0.2,
                      height=36, trunk_r=(2.6, 1.0), flare=1.8, roots=6, root_reach=3.5, hollow=6, shape="dome",
                      crown_w=0.44, crown_h=0.26, crown_y=0.68, limbs=8, puff=0.42, ground=3,
                      deco=[("moss", 0.5), ("lichen", 0.03, 1, 20), ("vines_wood", 0.03, (2, 5))]),
    "twisted_darkwood": S("Twisted Darkwood", "gnarled", wood="dark_oak", leaves=SHADOW, accent=DARK, accent_p=0.4,
                          height=30, r0=1.4, segs=6, kink=0.9, pads=13, pad_r=(3.0, 4.4), cloudy=True,
                          branchiness=0.9, deco=[("vines_leaves", 0.05, (2, 7))]),
    "lanternwood": S("Lanternwood", "broadleaf", wood="dark_oak", leaves=DARK, accent=SHADOW, accent_p=0.2,
                     height=30, trunk_r=(1.4, 0.7), roots=5, shape="wide", crown_w=0.44, crown_h=0.24,
                     crown_y=0.68, limbs=8, puff=0.4, deco=[("lanterns", 7, 0.5), ("lichen", 0.02, 1, 16)]),
    "ravens_roost": S("Raven's Roost", "snag", wood="dark_oak", dead_wood="stripped_dark_oak", height=34,
                      trunk_r=(1.4, 0.6), branches=7, tufts=3, leaves=SHADOW,
                      deco=[("shelf", 0.05, 1, 20), ("lichen", 0.03, 1, 30)]),
    "mossbeard_oak": S("Mossbeard Oak", "broadleaf", wood="oak", leaves=DARK, accent=AZALEA, accent_p=0.3,
                       height=30, trunk_r=(1.5, 0.7), roots=5, shape="wide", crown_w=0.44, crown_h=0.24,
                       crown_y=0.66, limbs=8, puff=0.4,
                       deco=[("vines_leaves", 0.18, (3, 9)), ("moss", 0.6), ("vines_wood", 0.04, (2, 6))]),

    # ------------------------------------------------------------- pale garden
    "ghostwillow": S("Ghostwillow", "broadleaf", wood="pale_oak", leaves=PALE, height=26, trunk_r=(1.3, 0.6),
                     lean=1.5, wiggle=0.5, shape="wide", crown_w=0.48, crown_h=0.24, crown_y=0.7, limbs=8,
                     puff=0.4, deco=[("curtains", PALE, 0.3, (3, 8)), ("pale_moss", 0.15, (2, 5)), ("creaking", 5)]),
    "wraith_spire": S("Wraith Spire", "conifer", wood="pale_oak", leaves=PALE, height=38, radius=4.5,
                      profile="spire", tier=4, tier_depth=0.6, jag=0.6, sparse=0.2, base=0.3,
                      deco=[("pale_moss", 0.2, (2, 6))]),
    "ashen_twin": S("Ashen Twin", "broadleaf", wood="pale_oak", leaves=PALE, height=32, twin=0.8,
                    trunk_r=(1.1, 0.55), shape="oval", crown_w=0.3, crown_h=0.32, crown_y=0.66, limbs=7,
                    puff=0.4, deco=[("pale_moss", 0.25, (2, 6)), ("creaking", 7)]),
    "bonewhite_snag": S("Bonewhite Snag", "snag", wood="pale_oak", dead_wood="stripped_pale_oak", height=30,
                        trunk_r=(1.5, 0.7), branches=7, tufts=3, leaves=PALE,
                        deco=[("pale_moss", 0.4, (2, 5)), ("creaking", 8)]),
    "pale_weeper": S("Pale Weeper", "broadleaf", wood="pale_oak", leaves=PALE, height=30, trunk_r=(1.6, 0.8),
                     roots=5, shape="umbrella", crown_w=0.5, crown_h=0.2, crown_y=0.72, limbs=9, puff=0.38,
                     squash=0.55, deco=[("pale_moss", 0.45, (3, 8))]),

    # ------------------------------------------------------------- dappled autumn forest
    "amber_poplar_spire": S("Amber Poplar Spire", "broadleaf", wood="poplar", leaves=YELLOW, accent=GOLD,
                            accent_p=0.2, height=38, trunk_r=(0.9, 0.45), flare=0.5, shape="column",
                            crown_w=0.15, crown_h=0.4, crown_y=0.62, limbs=9, fork=(0.25, 0.9), puff=0.42,
                            deco=[("shelf", 0.03, 1, 12)]),
    "ember_poplar": S("Ember Poplar", "broadleaf", wood="poplar", leaves=RED, accent=ORANGE, accent_p=0.25,
                      height=34, trunk_r=(1.0, 0.5), shape="oval", crown_w=0.24, crown_h=0.36, crown_y=0.64,
                      limbs=8, puff=0.42, deco=[("shelf", 0.03, 1, 12)]),
    "russet_beech": S("Russet Beech", "broadleaf", wood="pale_oak", leaves=ORANGE, accent=[RED, GOLD], accent_p=0.3,
                      height=34, trunk_r=(1.4, 0.65), flare=1.3, roots=5, shape="dome", crown_w=0.42,
                      crown_h=0.3, crown_y=0.66, limbs=9, puff=0.42, deco=[("shelf", 0.04, 1, 10)]),
    "harvest_oak": S("Harvest Oak", "broadleaf", wood="oak", leaves=OAK, accent=[ORANGE, GOLD, RED], accent_p=0.45,
                     height=30, trunk_r=(1.6, 0.7), roots=5, shape="dome", crown_w=0.46, crown_h=0.28,
                     crown_y=0.64, limbs=8, puff=0.44, deco=[("shelf", 0.04, 1, 10), ("mushrooms", 0.05)]),

    # ------------------------------------------------------------- taiga & old growth
    "norway_spruce": S("Norway Spruce", "conifer", wood="spruce", leaves=SPRUCE, height=38, radius=6.6,
                       profile="cone", tier=3, skirt=0.8, branches=8, base=0.12, jag=0.7,
                       deco=[("curtains", SPRUCE, 0.06, (1, 3))]),
    "silver_fir": S("Silver Fir", "conifer", wood="spruce", leaves=SPRUCE, accent=FROST, accent_p=0.25, height=40,
                    trunk_r=(1.3, 0.5), radius=6.2, profile="spire", tier=2, branches=7, base=0.16, skirt=0.7),
    "douglas_fir": S("Douglas Fir", "conifer", wood="spruce", leaves=SPRUCE, accent=AZALEA, accent_p=0.15,
                     height=46, trunk_r=(1.5, 0.6), radius=6.8, profile="cone", tier=3, base=0.36, roots=5,
                     ground=3),
    "twin_spruce": S("Twin Spruce", "twin_conifer", wood="spruce", leaves=SPRUCE, height=36, radius=5.2,
                     profile="cone", tier=3, branches=6, base=0.2),
    "scots_pine": S("Scots Pine", "pine", wood="spruce", upper_wood="stripped_acacia", leaves=SPRUCE, accent=AZALEA,
                    accent_p=0.2, height=34, crown_base=0.6, pads=8, pad_r=(2.6, 3.6)),
    "giant_sequoia": S("Giant Sequoia", "conifer", wood="mangrove", leaves=SPRUCE, accent=AZALEA, accent_p=0.1,
                       height=54, trunk_r=(3.2, 1.2), flare=1.5, roots=8, root_reach=4.0, root_h=4.0, radius=7.5,
                       profile="column", base=0.45, tier=4, jag=0.5, branches=8, ground=3),
    "coast_redwood": S("Coast Redwood", "conifer", wood="mangrove", leaves=SPRUCE, height=58, trunk_r=(2.2, 0.8),
                       flare=1.2, roots=6, radius=5.0, profile="column", base=0.5, tier=3, ground=3),
    "mossy_elder_pine": S("Mossy Elder Pine", "conifer", wood="spruce", leaves=SPRUCE, accent=AZALEA, accent_p=0.15,
                          height=42, trunk_r=(1.8, 0.7), roots=6, radius=6.0, profile="cone", base=0.3, ground=3,
                          deco=[("moss", 0.6), ("vines_wood", 0.05, (2, 7)), ("vines_leaves", 0.03, (2, 5)),
                                ("shelf", 0.03, 1, 14)]),
    "broken_crown_giant": S("Broken-Crown Giant", "conifer", wood="spruce", leaves=SPRUCE, height=48,
                            trunk_r=(2.4, 1.0), roots=7, radius=6.5, profile="cone", base=0.3, bare_top=9,
                            top_wood="stripped_spruce", ground=3, deco=[("shelf", 0.04, 1, 16), ("moss", 0.3)]),
    "grand_fir": S("Grand Fir", "conifer", wood="spruce", leaves=SPRUCE, accent=FROST, accent_p=0.12, height=50,
                   trunk_r=(1.6, 0.6), radius=7.2, profile="spire", tier=3, base=0.24, skirt=0.7, ground=3),

    # ------------------------------------------------------------- snow & ice
    "snowcap_fir": S("Snowcap Fir", "conifer", wood="spruce", leaves=SPRUCE, accent=FROST, accent_p=0.4, height=36,
                     radius=6.0, profile="spire", tier=3, skirt=0.8, base=0.14, deco=[("snow", 0.85)]),
    "ice_crown_spruce": S("Ice-Crown Spruce", "conifer", wood="spruce", leaves=FROST, accent=SPRUCE, accent_p=0.35,
                          height=40, radius=6.2, profile="cone", tier=2, base=0.16, deco=[("snow", 0.9)]),
    "hoarfrost_birch": S("Hoarfrost Birch", "broadleaf", wood="birch", leaves=FROST, accent=BIRCH, accent_p=0.45,
                         height=32, trunk_r=(0.9, 0.5), flare=0.4, shape="oval", crown_w=0.26, crown_h=0.32,
                         crown_y=0.68, limbs=7, puff=0.4, deco=[("snow", 0.6)]),
    "frozen_snag": S("Frozen Snag", "snag", wood="spruce", dead_wood="stripped_spruce", height=28,
                     trunk_r=(1.2, 0.6), branches=5, deco=[("snow", 0.8)]),
    "wind_bent_spruce": S("Wind-Bent Spruce", "gnarled", wood="spruce", leaves=SPRUCE, accent=FROST, accent_p=0.3,
                          height=26, r0=1.3, segs=5, wind=1.5, pads=13, pad_r=(2.8, 3.9), pad_t=2,
                          branchiness=0.95),

    # ------------------------------------------------------------- windswept highlands
    "crag_cedar": S("Crag Cedar", "pine", wood="spruce", leaves=SPRUCE, accent=AZALEA, accent_p=0.3, height=32,
                    crown_base=0.35, pads=9, pad_r=(3.5, 5.0), reach=0.28, dome=0.35),
    "bristlecone": S("Ancient Bristlecone", "gnarled", wood="spruce", dead_wood="stripped_pale_oak", dead=0.5,
                     leaves=SPRUCE, accent=AZALEA, accent_p=0.3, height=24, r0=1.6, segs=5, kink=0.9, pads=9,
                     pad_r=(2.6, 3.6), branchiness=0.85),
    "mountain_hemlock": S("Mountain Hemlock", "conifer", wood="spruce", leaves=SPRUCE, accent=DARK, accent_p=0.2,
                          height=36, radius=5.2, profile="spire", tier=2, skirt=0.9, spire=4, base=0.16),
    "old_juniper": S("Old Juniper", "gnarled", wood="spruce", leaves=SPRUCE, accent=AZALEA, accent_p=0.4, height=22,
                     r0=1.4, segs=5, wind=0.6, kink=0.8, pads=13, pad_r=(2.6, 3.6), cloudy=True,
                     branchiness=0.9),

    # ------------------------------------------------------------- rainforest
    "kapok": S("Kapok Emergent", "emergent", wood="jungle", leaves=JUNGLE, accent=OAK, accent_p=0.15, height=50,
               trunk_r=(1.8, 0.9), buttress=7, b_reach=6.5, b_h=7.0, crown_w=0.38, crown_y=0.88, limbs=9,
               flat=0.45, ground=3,
               deco=[("vines_leaves", 0.06, (3, 9)), ("vines_wood", 0.02, (3, 8)), ("cocoa", 0.03), ("moss", 0.3)]),
    "strangler_fig": S("Strangler Fig", "strangler", wood="jungle", leaves=JUNGLE, accent=AZALEA, accent_p=0.25,
                       height=38, core_r=2.0, strands=8, shape="dome", crown_w=0.4, crown_h=0.24, crown_y=0.82,
                       limbs=7, fork=(0.7, 0.8), puff=0.42,
                       deco=[("vines_leaves", 0.08, (3, 9)), ("vines_wood", 0.03, (2, 6))]),
    "banyan": S("Banyan Hall", "banyan", wood="jungle", leaves=JUNGLE, accent=OAK, accent_p=0.2, height=30,
                limbs=7, reach=0.55, deco=[("vines_leaves", 0.05, (2, 7)), ("hanging_roots", 0.12)]),
    "cacao_emergent": S("Cacao Emergent", "emergent", wood="jungle", leaves=JUNGLE, accent=PALM, accent_p=0.15,
                        height=40, trunk_r=(1.3, 0.7), buttress=5, crown_w=0.34, limbs=8,
                        deco=[("cocoa", 0.12), ("vines_leaves", 0.06, (2, 8))]),
    "mahogany_spire": S("Mahogany Spire", "broadleaf", wood="jungle", leaves=JUNGLE, accent=DARK, accent_p=0.25,
                        height=44, trunk_r=(1.5, 0.7), roots=6, root_reach=4.5, root_h=4.0, shape="oval",
                        crown_w=0.26, crown_h=0.3, crown_y=0.74, limbs=9, fork=(0.55, 0.85), puff=0.4, ground=3,
                        deco=[("vines_leaves", 0.07, (3, 9)), ("cocoa", 0.04)]),
    "liana_palm": S("Liana Palm", "palm", wood="jungle", leaves=JUNGLE, accent=PALM, accent_p=0.4, height=26,
                    fronds=9, frond_len=6.5, vines=0.6, lean=3.0),

    # ------------------------------------------------------------- wetlands
    "bald_cypress": S("Bald Cypress", "conifer", wood="spruce", leaves=OAK, accent=SPRUCE, accent_p=0.4, height=34,
                      trunk_r=(1.4, 0.6), flare=2.0, flare_h=3.0, roots=8, root_reach=3.5, radius=5.0,
                      profile="flat_top", base=0.4, sparse=0.25, deco=[("vines_leaves", 0.2, (2, 6))]),
    "tupelo": S("Water Tupelo", "broadleaf", wood="oak", leaves=OAK, accent=RED, accent_p=0.1, height=30,
                trunk_r=(1.3, 0.55), flare=2.2, flare_h=3.5, shape="oval", crown_w=0.28, crown_h=0.32,
                crown_y=0.68, limbs=7, puff=0.4, deco=[("vines_leaves", 0.06, (2, 6))]),
    "black_willow": S("Black Willow", "broadleaf", wood="dark_oak", leaves=WILLOW, accent=OAK, accent_p=0.3,
                      height=28, lean=3.0, wiggle=0.5, shape="wide", crown_w=0.46, crown_h=0.24, crown_y=0.68,
                      limbs=8, puff=0.42, deco=[("curtains", WILLOW, 0.35, (3, 8))]),
    "hollow_swamp_snag": S("Hollow Swamp Snag", "snag", wood="oak", dead_wood="stripped_oak", hollow=True,
                           height=24, trunk_r=(1.6, 0.9), branches=4, tufts=2, leaves=WILLOW,
                           deco=[("vines_wood", 0.08, (2, 6)), ("shelf", 0.06, 1, 14), ("moss", 0.4)]),
    "mangrove_titan": S("Mangrove Titan", "mangrove", height=32, lift=6, roots=10, root_reach=6.5,
                        trunk_r=(1.2, 0.6), leaves=MANGROVE, accent=WILLOW, accent_p=0.15, shape="dome",
                        crown_w=0.4, crown_h=0.25, crown_y=0.72, limbs=8, puff=0.4,
                        deco=[("propagules", 0.12), ("moss", 0.3), ("vines_leaves", 0.05, (2, 6))]),
    "red_mangrove_arch": S("Red Mangrove Arch", "mangrove", height=26, stems=3, lift=4, roots=8, root_reach=5.0,
                           trunk_r=(0.8, 0.45), leaves=MANGROVE, shape="dome", crown_w=0.32, crown_h=0.26,
                           crown_y=0.72, limbs=6, puff=0.42, deco=[("propagules", 0.14), ("moss", 0.25)]),

    # ------------------------------------------------------------- savanna & desert
    "baobab": S("Great Baobab", "baobab", wood="acacia", leaves=OAK, accent=ACACIA, accent_p=0.3, height=24,
                r0=3.4, branches=9, ground=3),
    "marula": S("Marula", "parasol", wood="acacia", leaves=OAK, accent=ACACIA, accent_p=0.4, height=26,
                trunk_frac=0.4, limbs=4, spread=0.6, pad_r=(4.0, 5.5), cloudy=True),
    "twin_parasol": S("Twin Parasol Acacia", "parasol", wood="acacia", leaves=ACACIA, height=26, trunks=2, limbs=3),
    "thorn_acacia": S("Umbrella Thorn", "parasol", wood="acacia", leaves=ACACIA, height=24, trunk_frac=0.5,
                      limbs=4, spread=0.75, pad_r=(5.5, 7.5), layers=1, dome=0.2),
    "fever_tree": S("Fever Tree", "parasol", wood="stripped_birch", leaves=ACACIA, accent=YELLOW, accent_p=0.12,
                    height=30, trunk_frac=0.55, limbs=4, rise=(0.8, 1.0), spread=0.4, pad_r=(3.0, 4.0)),
    "dragons_blood": S("Dragon's Blood Tree", "parasol", wood="stripped_pale_oak", leaves=AZALEA, height=22,
                       trunk_frac=0.45, trunk_r=(1.4, 1.0), limbs=10, spread=0.45, rise=(0.85, 1.0),
                       pad_r=(3.0, 4.0), pad_t=2, layers=1, dome=0.8),
    "date_palm_cluster": S("Date Palm Cluster", "palm", stems=4, height=22, lean=2.5, fronds=9, frond_len=5.5,
                           leaves=PALM, accent=ACACIA, accent_p=0.2),
    "joshua_yucca": S("Joshua Yucca", "yucca", wood="spruce", leaves=AZALEA, height=18),
    "desert_ironwood": S("Desert Ironwood", "gnarled", wood="acacia", leaves=ACACIA, accent=AZALEA, accent_p=0.25,
                         height=20, r0=1.2, segs=4, kink=0.7, pads=11, pad_r=(2.8, 3.8), cloudy=True,
                         branchiness=0.9),
    "dead_acacia": S("Sunbleached Acacia", "snag", wood="acacia", dead_wood="stripped_acacia", height=18,
                     trunk_r=(0.9, 0.5), branches=6, broken=2),
    "twin_palms": S("Twin Palms", "palm", stems=2, height=24, lean=5.0, spread=2.5, leaves=PALM),
    "coconut_palm": S("Leaning Coconut Palm", "palm", height=24, lean=7.0, lean_pow=1.5, fronds=10,
                      frond_len=6.5, coconut=0.9, droop=1.2, leaves=PALM, accent=JUNGLE, accent_p=0.2),
    "sea_grape": S("Sea Grape", "broadleaf", wood="acacia", leaves=JUNGLE, accent=OAK, accent_p=0.3, height=18,
                   trunks=3, twin=0.6, trunk_r=(0.7, 0.45), shape="wide", crown_w=0.5, crown_h=0.3, crown_y=0.62,
                   limbs=6, puff=0.45),
    "royal_palm": S("Royal Palm", "palm", wood="stripped_birch", ring_wood="stripped_birch", shaft=JUNGLE,
                    leaves=PALM, height=30, lean=0.8, fronds=10, frond_len=6.0, coconut=0.0),

    # ------------------------------------------------------------- badlands
    "pinyon_pine": S("Pinyon Pine", "pine", wood="spruce", leaves=SPRUCE, accent=ACACIA, accent_p=0.2, height=22,
                     crown_base=0.4, pads=6, pad_r=(2.6, 3.4), dome=0.9, lean=1.0, reach=0.18),
    "red_rock_cypress": S("Red Rock Cypress", "conifer", wood="mangrove", leaves=SPRUCE, accent=FROST, accent_p=0.3,
                          height=30, radius=3.5, profile="ovoid", tier=2, jag=0.4, base=0.1),
    "mesquite": S("Mesquite", "parasol", wood="dark_oak", leaves=ACACIA, accent=OAK, accent_p=0.3, height=20,
                  trunks=3, limbs=3, spread=0.6, pad_r=(2.5, 3.5), cloudy=True),
    "mesa_snag": S("Canyon Snag", "snag", wood="acacia", dead_wood="stripped_acacia", height=22, trunk_r=(1.0, 0.5),
                   branches=5),

    # ------------------------------------------------------------- cherry groves
    "weeping_sakura": S("Weeping Sakura", "broadleaf", wood="cherry", leaves=CHERRY, accent=MOON, accent_p=0.08,
                        height=28, shape="wide", crown_w=0.44, crown_h=0.26, crown_y=0.72, limbs=8, puff=0.42,
                        deco=[("curtains", CHERRY, 0.35, (3, 9))]),
    "pagoda_sakura": S("Pagoda Sakura", "conifer", wood="cherry", leaves=CHERRY, accent=AZALEA_F, accent_p=0.1,
                       height=30, radius=7.0, profile="cone", tier=4, tier_depth=0.75, jag=0.3, base=0.35,
                       skirt=0.2),
    "twin_sakura": S("Twin Sakura", "broadleaf", wood="cherry", leaves=CHERRY, accent=AZALEA_F, accent_p=0.15,
                     height=30, twin=0.9, shape="dome", crown_w=0.38, crown_h=0.28, crown_y=0.68, limbs=7,
                     puff=0.45),
    "plum_blossom": S("Plum Blossom", "broadleaf", wood="dark_oak", leaves=MOON, accent=CHERRY, accent_p=0.3,
                      height=24, lean=2.5, wiggle=0.6, shape="wide", crown_w=0.5, crown_h=0.26, crown_y=0.62,
                      limbs=7, puff=0.42),
    "moonlit_sakura": S("Moonlit Sakura", "broadleaf", wood="cherry", leaves=CHERRY, accent=MOON, accent_p=0.25,
                        height=32, shape="dome", crown_w=0.42, crown_h=0.28, crown_y=0.66, limbs=8, puff=0.44,
                        deco=[("lanterns", 5, 0.5)]),

    # ------------------------------------------------------------- mushroom fields
    "crimson_cap_titan": S("Crimson Cap Titan", "mushroom", height=30, cap="dome", cap_r=8.0, cap_block=RED_CAP,
                           spots=0.12, glow=6),
    "brown_shelf_giant": S("Brown Shelf Giant", "mushroom", height=26, cap="flat", cap_r=9.0, cap_block=BROWN_CAP,
                           glow=4),
    "glowcap": S("Glowcap", "mushroom", height=24, cap="dome", cap_r=6.0, cap_block=RED_CAP, glow=16),
    "twin_caps": S("Twin Caps", "mushroom", height=26, cap="dome", cap_r=6.0, cap_block=RED_CAP, stems=2, spots=0.08),
    "morel_tower": S("Morel Tower", "mushroom", height=26, cap="morel", cap_r=8.0, cap_block=BROWN_CAP, glow=0),
    "shelfcap_spire": S("Shelfcap Spire", "mushroom", height=30, cap="tiered", cap_r=7.0, cap_block=BROWN_CAP,
                        tiers=4, glow=5),

    # ------------------------------------------------------------- above lush caves
    "lushheart_azalea": S("Lushheart Azalea", "broadleaf", wood="oak", leaves=AZALEA, accent=AZALEA_F, accent_p=0.4,
                          height=28, trunk_r=(1.7, 0.8), lean=2.0, wiggle=0.6, roots=7, root_reach=4.5, root_h=3.0,
                          shape="dome", crown_w=0.48, crown_h=0.28, crown_y=0.64, limbs=9, puff=0.42, ground=3,
                          deco=[("moss", 0.6), ("spore_blossoms", 0.1), ("glow_berries", 0.35, (2, 6)),
                                ("hanging_roots", 0.1)]),
    "glowberry_arbor": S("Glowberry Arbor", "broadleaf", wood="oak", leaves=AZALEA, accent=AZALEA_F, accent_p=0.2,
                         height=25, twin=0.8, trunk_r=(1.0, 0.55), shape="wide", crown_w=0.46, crown_h=0.24,
                         crown_y=0.7, limbs=8, puff=0.38,
                         deco=[("glow_berries", 0.7, (3, 8)), ("moss", 0.5)]),
    "rootbound_azalea": S("Rootbound Azalea", "gnarled", wood="oak", leaves=AZALEA_F, accent=AZALEA, accent_p=0.5,
                          height=21, r0=1.7, segs=5, kink=0.85, pads=13, pad_r=(2.8, 4.0), cloudy=True,
                          branchiness=0.9, ground=3,
                          deco=[("moss", 0.5), ("spore_blossoms", 0.08), ("hanging_roots", 0.4)]),
}


# ======================================================================================
# Forests: which species grow where, and how densely
# ======================================================================================

def tag(t: str) -> dict:
    return {"test": "has_biome_tag", "operator": "==", "value": t}


def no(t: str) -> dict:
    return {"test": "has_biome_tag", "operator": "!=", "value": t}


def F(key: str, title: str, biome_filter: list, per_chunk: float, species: list, *, wet: bool = False,
      bees: float = 0.0, snowy: bool = False, steep: int = 6, tries: int | None = None,
      above_cave: bool = False) -> dict:
    """``above_cave``: the filter names a cave biome and the trees mark it on the surface overhead."""
    return {"key": key, "title": title, "filter": biome_filter, "per_chunk": per_chunk, "species": species,
            "wet": wet, "bees": bees, "snowy": snowy, "steep": steep, "tries": tries, "above_cave": above_cave}


FORESTS = [
    F("plains", "Plains & Sunflower Plains", [tag("plains")], 0.09,
      [("sovereign_oak", 3), ("kingsward_elm", 2), ("wayfarers_linden", 2), ("hedgeknight_hawthorn", 2),
       ("twinned_crown_oak", 2), ("crimson_maple", 1), ("shepherds_ash", 2)], bees=0.25),
    F("meadow", "Meadow", [tag("meadow")], 0.07,
      [("silver_birch", 2), ("wayfarers_linden", 2), ("golden_larch", 2), ("rowan", 2), ("kingsward_elm", 1),
       ("sovereign_oak", 1)], bees=0.6, steep=7),
    F("forest", "Forest & Wooded Hills", [{"any_of": [tag("oak_forest"), {"all_of": [
        tag("forest"), tag("hills"), no("birch"), no("taiga"), no("roofed"), no("extreme_hills")]}]}], 0.95,
      [("cathedral_oak", 3), ("grand_beech", 2), ("elderheart_oak", 1), ("twinned_crown_oak", 2),
       ("chestnut_tower", 2), ("hornbeam", 2), ("kingsward_elm", 1)], bees=0.04),
    F("flower_forest", "Flower Forest", [tag("flower_forest")], 0.8,
      [("cathedral_oak", 2), ("blossom_apple", 3), ("hedgeknight_hawthorn", 2), ("wisteria_arbor", 2),
       ("magnolia", 2), ("wayfarers_linden", 1), ("silver_birch", 1)], bees=0.12),
    F("birch", "Birch Forests", [tag("birch")], 1.6,
      [("silver_birch", 3), ("paperbark_twin", 2), ("weeping_birch", 2), ("old_growth_birch", 2),
       ("golden_birch", 1), ("aspen", 2)], bees=0.04),
    F("dark_forest", "Dark Forest", [tag("roofed")], 1.9,
      [("shadowwood", 3), ("gloomcap_oak", 3), ("hollow_elder", 1), ("twisted_darkwood", 2), ("lanternwood", 1),
       ("ravens_roost", 1), ("mossbeard_oak", 2), ("crimson_cap_titan", 1), ("brown_shelf_giant", 1)]),
    F("pale_garden", "Pale Garden", [tag("pale_garden")], 1.3,
      [("elder_pale", 3), ("ghostwillow", 2), ("wraith_spire", 2), ("ashen_twin", 2), ("bonewhite_snag", 1),
       ("pale_weeper", 2)]),
    F("dappled_forest", "Dappled Forest", [tag("dappled_forest")], 1.0,
      [("autumn_poplar", 3), ("crimson_maple", 2), ("amber_poplar_spire", 2), ("ember_poplar", 2),
       ("russet_beech", 2), ("harvest_oak", 2), ("golden_birch", 1)]),
    F("taiga", "Taiga", [tag("taiga"), no("mega"), no("cold")], 1.5,
      [("titan_redwood", 2), ("norway_spruce", 3), ("silver_fir", 2), ("douglas_fir", 2), ("golden_larch", 1),
       ("twin_spruce", 2), ("scots_pine", 2), ("highland_pine", 1)]),
    F("old_growth_taiga", "Old Growth Taiga", [tag("taiga"), tag("mega")], 1.2,
      [("titan_redwood", 3), ("giant_sequoia", 2), ("coast_redwood", 2), ("mossy_elder_pine", 2),
       ("broken_crown_giant", 1), ("grand_fir", 2), ("douglas_fir", 2)]),
    F("snowy_taiga", "Snowy Taiga & Grove", [{"any_of": [{"all_of": [tag("taiga"), tag("cold")]},
                                                         tag("grove")]}], 1.3,
      [("frostspire_pine", 3), ("snowcap_fir", 3), ("ice_crown_spruce", 2), ("hoarfrost_birch", 1),
       ("golden_larch", 1), ("silver_fir", 2), ("twin_spruce", 2)], snowy=True, steep=7),
    F("snowy_plains", "Snowy Plains, Ice Spikes & Cold Shores", [{"any_of": [
        {"all_of": [tag("frozen"), no("ocean"), no("river"), no("mountains")]},
        {"all_of": [tag("beach"), tag("cold")]}]}], 0.06,
      [("frostspire_pine", 3), ("snowcap_fir", 2), ("ice_crown_spruce", 2), ("hoarfrost_birch", 2),
       ("frozen_snag", 1), ("wind_bent_spruce", 2)], snowy=True),
    F("snowy_peaks", "Snowy Slopes & Frozen Peaks", [tag("frozen"), tag("mountains")], 0.05,
      [("frostspire_pine", 3), ("snowcap_fir", 2), ("ice_crown_spruce", 1), ("hoarfrost_birch", 1),
       ("frozen_snag", 1), ("wind_bent_spruce", 3)], snowy=True, steep=8),
    F("windswept_forest", "Windswept Forest", [tag("extreme_hills"), tag("forest")], 0.9,
      [("highland_pine", 3), ("crag_cedar", 2), ("scots_pine", 2), ("mountain_hemlock", 2), ("bristlecone", 1),
       ("old_juniper", 1), ("wind_bent_spruce", 1)], steep=8),
    F("windswept", "Windswept Hills, Stony Peaks & Stony Shores", [{"any_of": [
        {"all_of": [tag("extreme_hills"), no("forest")]},
        {"all_of": [tag("beach"), tag("stone")]},
        {"all_of": [tag("mountains"), no("frozen"), no("cold"), no("meadow"),
                    no("cherry_grove")]}]}], 0.14,
      [("highland_pine", 3), ("crag_cedar", 2), ("bristlecone", 2), ("scots_pine", 1), ("mountain_hemlock", 1),
       ("old_juniper", 2), ("wind_bent_spruce", 2)], steep=8),
    F("jungle", "Jungle", [tag("jungle"), no("edge"), no("bamboo")], 1.2,
      [("jungle_titan", 3), ("kapok", 2), ("strangler_fig", 2), ("banyan", 1), ("cacao_emergent", 2),
       ("mahogany_spire", 2), ("liana_palm", 1)], steep=7),
    F("jungle_edge", "Sparse Jungle & Bamboo Jungle", [{"any_of": [
        {"all_of": [tag("jungle"), tag("edge")]}, {"all_of": [tag("jungle"), tag("bamboo")]}]}], 0.45,
      [("jungle_titan", 2), ("kapok", 1), ("strangler_fig", 1), ("banyan", 2), ("cacao_emergent", 2),
       ("mahogany_spire", 1), ("liana_palm", 3)], steep=7),
    F("swamp", "Swamp", [tag("swamp")], 0.9,
      [("elder_willow", 3), ("bald_cypress", 3), ("tupelo", 2), ("mossbeard_oak", 2), ("black_willow", 2),
       ("hollow_swamp_snag", 1)], wet=True),
    F("mangrove_swamp", "Mangrove Swamp", [tag("mangrove_swamp")], 2.4,
      [("elder_willow", 2), ("mangrove_titan", 3), ("red_mangrove_arch", 3), ("bald_cypress", 2), ("tupelo", 1),
       ("mossbeard_oak", 1)], wet=True),
    F("savanna", "Savanna", [tag("savanna")], 0.3,
      [("umbrella_acacia", 3), ("baobab", 2), ("marula", 2), ("twin_parasol", 2), ("thorn_acacia", 2),
       ("fever_tree", 1), ("dragons_blood", 1)], steep=7),
    F("desert", "Desert", [tag("desert")], 0.03,
      [("oasis_palm", 3), ("date_palm_cluster", 2), ("joshua_yucca", 2), ("dragons_blood", 1),
       ("desert_ironwood", 1), ("dead_acacia", 1), ("twin_palms", 2)]),
    F("beach", "Beach", [tag("beach"), tag("warm")], 0.12,
      [("oasis_palm", 2), ("coconut_palm", 3), ("twin_palms", 2), ("sea_grape", 1), ("royal_palm", 2),
       ("date_palm_cluster", 1)]),
    F("badlands", "Badlands", [tag("mesa"), {"any_of": [no("stone"), no("plateau")]}], 0.05,
      [("badlands_ironwood", 3), ("old_juniper", 2), ("pinyon_pine", 2), ("red_rock_cypress", 2), ("mesquite", 2),
       ("mesa_snag", 1), ("desert_ironwood", 1)], steep=8),
    F("wooded_badlands", "Wooded Badlands", [tag("mesa"), tag("stone"), tag("plateau")], 0.8,
      [("badlands_ironwood", 3), ("old_juniper", 2), ("pinyon_pine", 3), ("red_rock_cypress", 2), ("mesquite", 1),
       ("mesa_snag", 1), ("bristlecone", 1)], steep=8),
    F("cherry_grove", "Cherry Grove", [tag("cherry_grove")], 0.9,
      [("imperial_cherry", 3), ("weeping_sakura", 2), ("pagoda_sakura", 2), ("twin_sakura", 2), ("plum_blossom", 1),
       ("moonlit_sakura", 1), ("wisteria_arbor", 1)], bees=0.12, steep=8),
    F("mushroom_fields", "Mushroom Fields", [tag("mooshroom_island")], 0.45,
      [("giant_mycelium", 3), ("crimson_cap_titan", 2), ("brown_shelf_giant", 2), ("glowcap", 2), ("twin_caps", 1),
       ("morel_tower", 1), ("shelfcap_spire", 1)]),
    # Not a surface biome: azalea giants that grow in any biome to show a lush cave lies below
    F("lush_caves", "Above Lush Caves", [tag("lush_caves")], 0.06,
      [("lushheart_azalea", 3), ("glowberry_arbor", 2), ("rootbound_azalea", 2)], steep=7, tries=1,
      above_cave=True),
]
