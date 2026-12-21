"""Regional building palettes.  Every town piece is generated once per style."""
from .core import MC, NS


def m(name):
    return name if ":" in name else MC + name


def _s(**kw):
    out = {}
    for k, v in kw.items():
        if isinstance(v, str) and k not in ("name", "roof_kind", "label", "wool", "wool2", "banner",
                                            "bed", "leaves_kind"):
            out[k] = m(v)
        elif isinstance(v, list) and v and isinstance(v[0], tuple):
            out[k] = [(m(b), w) for b, w in v]
        else:
            out[k] = v
    return out


STYLES = {
    # Plains / meadow: the mod's signature look - stone ground floors, dark oak
    # timber frames, white plaster, spruce gable roofs and brick chimneys.
    "heartland": _s(
        name="heartland", label="Heartland",
        ground=[("cobblestone", 5), ("mossy_cobblestone", 2), ("stone_bricks", 3)],
        plinth="stone_bricks", frame="dark_oak_log", beam="dark_oak_log",
        infill=[("white_terracotta", 6), ("calcite", 3)],
        floor="spruce_planks", floor2="oak_planks",
        roof="spruce_stairs", roof_block="spruce_planks", roof_slab="spruce_slab", roof_kind="gable",
        trim="dark_oak_stairs", trim_block="dark_oak_planks", trim_slab="dark_oak_slab",
        door="spruce_door", trapdoor="spruce_trapdoor", fence="dark_oak_fence", gate="dark_oak_fence_gate",
        window="glass_pane", chimney="brick_block",
        path="grass_path", edge=[("cobblestone", 3), ("gravel", 1), ("mossy_cobblestone", 1)],
        plaza=[("stone_bricks", 4), ("cobblestone", 3), ("polished_andesite", 2), ("mossy_stone_bricks", 1)],
        stone="stone_bricks", stone_stairs="stone_brick_stairs", stone_slab="stone_brick_slab",
        stone_wall="cobblestone_wall", stone_accent="chiseled_stone_bricks", pillar="stone_bricks",
        log="oak_log", leaves="oak_leaves", wool="red", wool2="yellow", banner="red", bed="red",
        crops=["wheat", "carrots", "potatoes", f"{NS}:strawberry_crop", f"{NS}:corn_crop"],
        animals=["sheep", "cow", "pig", "chicken"], step="stone_bricks",
    ),
    # Taiga / snowy plains: spruce log frames, cobble and andesite, dark oak roofs.
    "timber": _s(
        name="timber", label="Northern Timber",
        ground=[("cobblestone", 4), ("andesite", 2), ("mossy_cobblestone", 2), ("stone", 1)],
        plinth="cobblestone", frame="spruce_log", beam="stripped_spruce_log",
        infill=[("spruce_planks", 5), ("stripped_spruce_log", 1)],
        floor="spruce_planks", floor2="dark_oak_planks",
        roof="dark_oak_stairs", roof_block="dark_oak_planks", roof_slab="dark_oak_slab", roof_kind="steep",
        trim="spruce_stairs", trim_block="stripped_spruce_log", trim_slab="spruce_slab",
        door="spruce_door", trapdoor="spruce_trapdoor", fence="spruce_fence", gate="spruce_fence_gate",
        window="glass_pane", chimney="cobblestone",
        path="grass_path", edge=[("cobblestone", 3), ("coarse_dirt", 2), ("gravel", 1)],
        plaza=[("cobblestone", 4), ("andesite", 2), ("polished_andesite", 2), ("mossy_cobblestone", 1)],
        stone="cobblestone", stone_stairs="stone_stairs", stone_slab="cobblestone_slab",
        stone_wall="mossy_cobblestone_wall", stone_accent="polished_andesite", pillar="stripped_spruce_log",
        log="spruce_log", leaves=f"{NS}:frost_pine_leaves", wool="blue", wool2="white", banner="blue", bed="blue",
        crops=["potatoes", "beetroot", "carrots", f"{NS}:frostberry_crop", f"{NS}:turnip_crop"],
        animals=["sheep", "cow", "chicken", "pig"], step="cobblestone",
    ),
    # Desert: sandstone courtyard houses with flat terraces and wool awnings.
    "sandstone": _s(
        name="sandstone", label="Sandstone",
        ground=[("sandstone", 5), ("cut_sandstone", 2), ("smooth_sandstone", 2)],
        plinth="cut_sandstone", frame="cut_sandstone", beam="stripped_acacia_log",
        infill=[("smooth_sandstone", 5), ("sandstone", 2)],
        floor="smooth_sandstone", floor2="acacia_planks",
        roof="smooth_sandstone_stairs", roof_block="smooth_sandstone", roof_slab="smooth_sandstone_slab",
        roof_kind="flat",
        trim="sandstone_stairs", trim_block="chiseled_sandstone", trim_slab="cut_sandstone_slab",
        door="acacia_door", trapdoor="trapdoor", fence="acacia_fence", gate="acacia_fence_gate",
        window="acacia_fence", chimney="cut_sandstone",
        path="smooth_sandstone", edge=[("sandstone", 3), ("cut_sandstone", 2)],
        plaza=[("cut_sandstone", 4), ("smooth_sandstone", 3), ("chiseled_sandstone", 1)],
        stone="cut_sandstone", stone_stairs="sandstone_stairs", stone_slab="cut_sandstone_slab",
        stone_wall="sandstone_wall", stone_accent="chiseled_sandstone", pillar="cut_sandstone",
        log="acacia_log", leaves=f"{NS}:palm_frond_leaves", wool="orange", wool2="cyan", banner="orange",
        bed="orange",
        crops=["wheat", f"{NS}:corn_crop", "beetroot", "carrots"],
        animals=["chicken", "sheep", "cow"], step="cut_sandstone",
    ),
    # Savanna: sun-baked mud brick and terracotta, acacia beams, hay thatch.
    "savanna": _s(
        name="savanna", label="Savanna",
        ground=[("mud_bricks", 5), ("packed_mud", 2), ("hardened_clay", 2)],
        plinth="mud_bricks", frame="acacia_log", beam="stripped_acacia_log",
        infill=[("orange_terracotta", 4), ("hardened_clay", 2), ("white_terracotta", 1)],
        floor="acacia_planks", floor2="packed_mud",
        roof="dark_oak_stairs", roof_block="hay_block", roof_slab="dark_oak_slab", roof_kind="thatch",
        trim="acacia_stairs", trim_block="acacia_planks", trim_slab="acacia_slab",
        door="acacia_door", trapdoor="trapdoor", fence="acacia_fence", gate="acacia_fence_gate",
        window="acacia_fence", chimney="mud_bricks",
        path="grass_path", edge=[("coarse_dirt", 3), ("packed_mud", 2), ("gravel", 1)],
        plaza=[("mud_bricks", 4), ("packed_mud", 3), ("hardened_clay", 2)],
        stone="mud_bricks", stone_stairs="mud_brick_stairs", stone_slab="mud_brick_slab",
        stone_wall="mud_brick_wall", stone_accent="chiseled_sandstone", pillar="stripped_acacia_log",
        log="acacia_log", leaves="acacia_leaves", wool="yellow", wool2="green", banner="yellow", bed="yellow",
        crops=["wheat", f"{NS}:corn_crop", "carrots", "potatoes"],
        animals=["cow", "sheep", "chicken"], step="mud_bricks",
    ),
}
