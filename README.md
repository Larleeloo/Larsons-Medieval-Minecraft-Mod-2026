# Larson's Medieval Mod (2026) — Minecraft Bedrock Edition

A complete, standalone **Minecraft Bedrock Edition 26.70 (`1.26.70`)** Add-On packaged as a standard **`.mcaddon`** file — **no experimental toggles required**.

## Installation

1. Locate [`Larsons-Medieval-Mod-2026.mcaddon`](./Larsons-Medieval-Mod-2026.mcaddon).
2. **Double-click** (Windows / macOS) or **Open with Minecraft** (iOS / Android) to import both the **Behavior Pack** and **Resource Pack** automatically.
3. Create a new world (or edit an existing world):
   - Under **Behavior Packs**, activate **Larson's Medieval Mod (Behavior Pack)** — the linked Resource Pack activates automatically.
   - *(Optional)* Click the gear icon next to the Behavior Pack to customize **Pack Settings** (`Days per Season`, `Show Season HUD`, `Seasonal Weather`, `Winter Snow Cover & Frozen Ponds`, `Summer Daylight Length`, `Show Dynamic Weapon Scaling Readout`, `Generate Medieval Structures`).
   - **No Experimental Toggles are needed** — achievements and normal Bedrock worlds remain cleanly supported.
4. Enter the world! You will automatically receive the **Medieval Codex** (also craftable from a Book + Iron Ingot) with an in-game guide and structure locator.

---

## Features

### 1. Grand Medieval Structures & Connected Villages
Generated deterministically across Overworld regions (with deep stone/cobblestone foundation skirts and solid interior staircases — zero floating ladders) and discoverable via the **Medieval Wayfinder** or **Medieval Codex**:
- **Grand Medieval Castles** (`41×34×41`) — Twin barbican gatehouse with portcullis, 4 towering spire corner keeps, crenellated curtain walls, courtyard fountain, stables, smithy, vaulted Royal Great Hall & Throne Room with stained glass, chandeliers, second-floor Royal Treasury, and heavily armored Zombie/Skeleton & Orc garrisons.
- **Fortified Citadel Keeps** (`25×30×25`) — Buttressed Norman stone citadel with arched forebuilding entry, 4 stair-linked interior floors (Guardhouse, Feast Hall with brick hearth, Lord's War Room, and roof Watch Belfry).
- **Grand Wizard Towers** (`19×38×19`) — Flying-buttressed deepslate arcane spire with 4 spiral-stair floors (Alchemy Atrium, Grand Library, Crystal Conservatory with Budding Quartz/Citrine, and Celestial Observatory) topped by a towering conical spire.
- **Sprawling Catacomb Dungeons** — Overgrown Gothic Mausoleum (`13×12×13`) connected via a **solid stone spiral staircase shaft** directly into a 4-wing subterranean catacomb (`31×13×31`: Royal Crypt, Flooded Cistern, Iron-Barred Vault, and Arcane Reliquary).
- **Connected Medieval Villages** — Level-terraced towns linked by paved cobblestone/gravel streets & streetlamps featuring a **3-tier Fountain Town Square** (`17×13×17`), **2-story Tudor Tavern** (`19×16×15`), **Blacksmith Forge** (`17×13×13`), **Giant-Sailed Windmill** (`15×25×15`), **2-story Half-Timbered Houses** (`13×14×13`), and a **Seasonal Farm with built-in Glass Medieval Greenhouse** (`15×10×15`).
- **Grand Dragon Lairs & Treasure Hoards** (`29×19×29`) — Scorched obsidian-ribbed ruined amphitheaters piled high with gold, emerald, ruby, sapphire, bronze, and crystal clusters plus 5 hoard chests guarded by an Overworld Dragon.

### 2. Tall Custom Biome Trees (All 66 Overworld Surface Biomes!)
16 bespoke towering custom tree species (`21–31` blocks tall) generate natively across **every single Overworld surface biome** (zero experimental toggles), accented by **5 custom pixel-art biome leaf blocks** (*Golden Autumn Leaves, Frost Pine Leaves, Shadowwood Leaves, Elder Willow Leaves, Palm Frond Leaves*):
- **Plains & Meadows**: Sovereign Oak | **Forests & Flower Forests**: Cathedral Oak | **Birch Forests**: Silver Birch Spire
- **Dark Forests**: Shadowwood Titan (with bough lanterns) | **Dappled Forests**: Golden Autumn Poplar | **Pale Gardens**: Elder Pale Oak
- **Taigas & Mega Taigas**: 30-block Titan Redwood | **Cold Taigas, Groves, Snowy Slopes & Ice Plains**: Snow-Dusted Frostspire Pine
- **Jungles & Bamboo Jungles**: 31-block Rainforest Titan | **Swamps & Mangrove Swamps**: Weeping Elder Willow
- **Savannas**: Colossal Umbrella Acacia | **Deserts & Beaches**: Curved Oasis Palm | **Badlands / Mesas**: Gnarled Badlands Ironwood
- **Cherry Groves**: Imperial Sakura Titan | **Extreme Hills & Stony Peaks**: Windswept Highland Pine | **Mushroom Islands**: Giant Mycelium Spire

### 3. In-Depth Weapons System, Elemental Staves & Dynamic Target Scaling
Craftable across **Iron, Bronze, Emerald, Diamond, Ruby, and Sapphire** tiers (plus legendary **Dragonbane Greatsword** and 3 elemental **Arcane Staves**):
- **Warhammers** — `+18%` bonus damage per armor piece worn by the target (up to `+72%`) and `+35%` vs Skeletons & Golems, plus brief stagger slowness.
- **Battleaxes** — `+40%` vs Orcs, Wild Boars/Beasts & Illagers; `+15%` Shield Split vs lightly armored foes.
- **Halberds** — Extended **4.5-block** piercing reach (`minecraft:piercing_weapon`), `+50%` vs Dragons, `+35%` vs heavy/large foes.
- **Daggers** — Fast swings with `+60%` Backstab bonus, `+40%` vs Wizards/Casters, and `+25%` vs unarmored targets.
- **Greatswords** — `+35%` vs Bosses & Heavy foes + sweeping AoE cleave hitting up to 3 nearby enemies (`Dragonbane Greatsword` deals `+75%` vs Dragons/Bosses).
- **Elemental Arcane Staves (Right-Click to Cast + Point-Blank Support)**:
  - **Ruby Ember Staff**: Launches fiery orbs with particle trails, ignite, and a 3.6-block fiery AoE scorch.
  - **Sapphire Frost Staff**: Launches frost bolts inflicting Slowness III + Weakness and a 3.4-block frost nova.
  - **Citrine Sun Staff**: Launches radiant bolts dealing bonus Smite to Undead/Wizards and healing the caster 1 heart on hit.
- **Custom 3D Staff Models** — Each staff is held as a full 3D pixel-art model (not a flat sprite), with emissive gems that glow in the dark and animated magic. They stand upright at your side in third person and rise into view in first person. ([preview](./docs/staff_models_preview.png))
  - **Ruby Ember Staff**: Obsidian dragon talons on a gilded claw cradle a blazing ruby under a flickering ember crown. Ebony shaft, crimson leather grip.
  - **Sapphire Frost Staff**: A silver crescent moon cradles a floating sapphire frost-star that slowly spins and bobs, with glowing icicles below. Oak shaft, blue leather grip, silver bands.
  - **Citrine Sun Staff**: A turning golden sunburst halo with radiant rays circles a pulsing citrine orb. Oak shaft, crimson grip, gold bands.
- **Material Affinities** — Ruby scorches Undead, Sapphire breaks Dragon/Wizard wards, Emerald slays Orcs/Illagers, Bronze pierces Beasts & Armor.

### 4. New Mobs & Armored Fortress Garrisons
- **Overworld Dragon** — Custom 3D flying boss with **120 HP**, boss bar, **no regeneration towers**, fiery breath projectiles, and treasure-hoard guarding tether. Drops **Dragon Scales** used to forge the Dragonbane Greatsword.
- **Wild Boars** — Hostile tusked pigs roaming forests, plains, and taigas; drop porkchops, leather, and Boar Tusks.
- **Orcs** — Brutal 34 HP green warriors spawning with custom battleaxes/warhammers in Overworld wilderness and castles.
- **Wizards** — 28 HP arcane spellcasters inhabiting Wizard Towers & dark forests with ranged Arcane Bolts and defensive blink-teleportation.
- **Armored Castle & Tower Undead** — Zombies and Skeletons spawning inside or near Castles, Keeps, Wizard Towers, and Catacomb Dungeons spawn heavily armored (~82% natural spawn chance, 100% on structure garrisons).

### 5. New Ores, Alloys, Geodes & Handcrafted Pixel Art
- **Handcrafted Hue-Shifted Pixel Art** — Every custom block, ore, gem block, biome leaf, crop stage, weapon, staff (with 3D held models), tool, 3D armor set, custom mob, and pack crest features bespoke, vibrant pixel art.
- **Ruby & Sapphire Ores** (`Y -56 to 28` / `Y -48 to 40`) + **Common Emeralds** across all Overworld biomes (`Y -48 to 96`).
- **Bronze Alloy (2 Copper + 1 Iron → Raw Bronze Blend → Bronze Ingot)** — **Diamond-grade Armor** (`20` armor, `363–528` durability) & **Iron-grade Tools**.
- **Quartz Geodes & Citrine Geodes** — Underground crystal chambers with regenerating **Budding Quartz/Citrine** blocks and craftable **Citrine Lanterns** (light 15).

### 6. Dynamic Seasons, Seasonal Weather & Seasonal Crops
- Automatic 4-season cycle (**Spring → Summer → Autumn → Winter**, configurable days per season) with seasonal announcements, a **Season Sundial** item, and a seasonal weather system that reshapes the whole Overworld:
  - **Spring — Rainy Season**: spring showers & thunderstorms roll in far more often (~60% of the time vs ~8% in summer), pixel-art blossom petals drift on the breeze, and winter's snow & ice thaw away around you.
  - **Summer — Long Days**: the sun crawls across the sky so daylight lasts **50% longer** (adjustable 100–200% in Pack Settings), storms are rare and short, and fireflies glow over grass & leaves on warm nights.
  - **Autumn — Windy Season**: a shifting wind with gusts sends pixel-art wind streaks and tumbling leaves racing across the land, leaves flutter down from deciduous canopies, and strong gusts rustle the trees.
  - **Winter — Snow Everywhere**: every rain becomes **snowfall** and every thunderstorm a **blizzard** in **every biome** (deserts, jungles and plains included), with wind-driven snow curtains and snow haze fog. Snow piles up on the ground and trees, ponds & rivers freeze from the shoreline in, and it all melts again in spring (naturally snowy biomes keep their snow).
  - `/weather` commands are respected (in winter they become snow), `doWeatherCycle` / `doDaylightCycle` game rules are honored, and map makers can force weather with `/scriptevent larsons_medieval:weather <clear|rain|thunder|snow|blizzard> [seconds]`.
- **4 Seasonal Crops** (obtain seeds from tall grass/ferns or Medieval Village farms; right-click mature crops to harvest & replant):
  - **Spring**: Strawberries → *Strawberry Pie* (Regeneration)
  - **Summer**: Golden Corn → *Roasted Corn*
  - **Autumn**: Turnips → *Medieval Turnip Stew* (Regeneration + Absorption)
  - **Winter**: Frostberries → *Frostberry Tart* (Speed + Resistance)
- **Medieval Greenhouses** — Place Glass overhead (or use the built-in village Glass Greenhouses!) to boost off-season crop growth indoors.

---

## Development & Rebuilding

All packs live under [`packs/BP/`](./packs/BP/) and [`packs/RP/`](./packs/RP/) with reproducible Python generators under [`tools/`](./tools/).

```bash
# Validate all JSON schemas, 1.26.70 rules, NBT structures, JS syntax, textures & lang
python3 tools/validate_addon.py

# Regenerate the seasonal weather particles, particle atlas & snow fogs
python3 tools/gen_seasonal_fx.py

# Regenerate the 3D staff models (geometry, textures, attachables, animations)
python3 tools/gen_staff_models.py

# Render docs/staff_models_preview.png (close-ups, third & first person) from the pack files
python3 tools/preview_staves.py docs/staff_models_preview.png

# Rebuild Larsons-Medieval-Mod-2026.mcaddon
python3 tools/build_mcaddon.py
```