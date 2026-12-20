# Larson's Medieval Mod (2026) — Minecraft Bedrock Edition

A complete, standalone **Minecraft Bedrock Edition 26.70 (`1.26.70`)** Add-On packaged as a standard **`.mcaddon`** file — **no experimental toggles required**.

## Installation

1. Locate [`Larsons-Medieval-Mod-2026.mcaddon`](./Larsons-Medieval-Mod-2026.mcaddon).
2. **Double-click** (Windows / macOS) or **Open with Minecraft** (iOS / Android) to import both the **Behavior Pack** and **Resource Pack** automatically.
3. Create a new world (or edit an existing world):
   - Under **Behavior Packs**, activate **Larson's Medieval Mod (Behavior Pack)** — the linked Resource Pack activates automatically.
   - *(Optional)* Click the gear icon next to the Behavior Pack to customize **Pack Settings** (`Days per Season`, `Show Season HUD`, `Show Dynamic Weapon Scaling Readout`, `Generate Medieval Structures`).
   - **No Experimental Toggles are needed** — achievements and normal Bedrock worlds remain cleanly supported.
4. Enter the world! You will automatically receive the **Medieval Codex** (also craftable from a Book + Iron Ingot) with an in-game guide and structure locator.

---

## Features

### 1. Medieval Structures & Treasure Hoards
Generated deterministically across Overworld regions (with cobblestone/deepslate foundation skirts so buildings sit cleanly on slopes) and discoverable via the **Medieval Wayfinder** or **Medieval Codex**:
- **Castles** (`27×22×27`) — Four corner watchtowers, crenulated battlements, courtyard, throne hall, loot chests, and heavily armored Zombie/Skeleton & Orc garrisons.
- **Fortified Keeps** (`17×20×17`) — Multi-story stone stronghold with armory and roof watchpost.
- **Wizard Towers** (`13×26×13`) — Deepslate arcane spire with enchanting library, glowing Citrine/Quartz crystals, and resident Wizards.
- **Underground Dungeons** — Mossy crypt entrance connected via ladder shaft to a subterranean vault (`21×10×21`) packed with loot chests and armored defenders.
- **Medieval Villages** — Half-timbered medieval hamlets featuring a Town Square, Tavern, Blacksmith, Houses, and Seasonal Crop Farm populated with Villagers and an Iron Golem.
- **Dragon Treasure Hoards** (`17×12×17`) — Scorched deepslate lairs heaped with gold, emerald, ruby, sapphire, and crystal clusters, plus high-tier loot chests guarded by an Overworld Dragon.

### 2. In-Depth Weapons System & Dynamic Target Scaling
Craftable across **Iron, Bronze, Emerald, Diamond, Ruby, and Sapphire** tiers (plus legendary **Dragonbane Greatsword** and 3 elemental **Arcane Staves**):
- **Warhammers** — `+18%` bonus damage per armor piece worn by the target (up to `+72%`) and `+35%` vs Skeletons & Golems, plus brief stagger slowness.
- **Battleaxes** — `+40%` vs Orcs, Wild Boars/Beasts & Illagers; `+15%` Shield Split vs lightly armored foes.
- **Halberds** — Extended **4.5-block** piercing reach (`minecraft:piercing_weapon`), `+50%` vs Dragons, `+35%` vs heavy/large foes.
- **Daggers** — Fast swings with `+60%` Backstab bonus, `+40%` vs Wizards/Casters, and `+25%` vs unarmored targets.
- **Greatswords** — `+35%` vs Bosses & Heavy foes + sweeping AoE cleave hitting up to 3 nearby enemies (`Dragonbane Greatsword` deals `+75%` vs Dragons/Bosses).
- **Arcane Staves (Citrine, Sapphire, Ruby)** — Right-click to launch elemental bolts/fireballs + `+45%` melee damage vs Undead & Wizards.
- **Material Affinities** — Ruby scorches Undead, Sapphire breaks Dragon/Wizard wards, Emerald slays Orcs/Illagers, Bronze pierces Beasts & Armor.

### 3. New Mobs & Armored Fortress Garrisons
- **Overworld Dragon** — Custom 3D flying boss with **120 HP**, boss bar, **no regeneration towers**, fiery breath projectiles, and treasure-hoard guarding tether. Drops **Dragon Scales** used to forge the Dragonbane Greatsword.
- **Wild Boars** — Hostile tusked pigs roaming forests, plains, and taigas; drop porkchops, leather, and Boar Tusks.
- **Orcs** — Brutal 34 HP green warriors spawning with custom battleaxes/warhammers in wilderness and castles.
- **Wizards** — 28 HP arcane spellcasters inhabiting Wizard Towers & dark forests with ranged Arcane Bolts and defensive blink-teleportation.
- **Armored Castle & Tower Undead** — Zombies and Skeletons spawning inside or near Castles, Keeps, Wizard Towers, and Dungeons spawn heavily armored (~82% natural spawn chance, 100% on structure garrisons) with medieval armor and weapons.

### 4. New Ores, Alloys, Tools & Armor
- **Ruby Ore & Deepslate Ruby Ore** (`Y -56 to 28`) — High-tier tools, weapons, and full-set **Fire Resistance** armor.
- **Sapphire Ore & Deepslate Sapphire Ore** (`Y -48 to 40`) — High-enchantability tools, weapons, and full-set **Water Breathing** armor.
- **More Common Emeralds** — Emerald Ore now generates across **all Overworld biomes** (`Y -48 to 96`), with full **Emerald Tools, Weapons, and Armor** (full set grants Speed).
- **Bronze Alloy (Copper + Iron)** — Combine **2 Copper + 1 Iron** (ingots or raw ore) into **Raw Bronze Blend**, then smelt into **Bronze Ingots**:
  - **Bronze Armor** matches **Diamond Armor** protection (`20` total) and durability (`363 / 528 / 495 / 429`), with low-HP Resistance set bonus.
  - **Bronze Tools** match **Iron Tools** (`250` durability, mining speed `6`, iron harvest tier).

### 5. New Geode Variations
- **Quartz Geodes** — Underground calcite/tuff/smooth-basalt geodes containing **Block of Quartz Crystal** and regenerating **Budding Quartz** blocks that grow Small → Medium → Large Buds → Quartz Clusters.
- **Citrine Geodes** — Golden subterranean geodes with **Block of Citrine**, regenerating **Budding Citrine**, luminous **Citrine Clusters**, and craftable **Citrine Lanterns** (light level 15).

### 6. Dynamic Seasons & Seasonal Crops
- Automatic 4-season cycle (**Spring → Summer → Autumn → Winter**, configurable days per season) with seasonal announcements, weather shaping, ambient particles, and **Season Sundial** item.
- **4 Seasonal Crops** (obtain seeds from tall grass/ferns or Medieval Village farms; right-click mature crops to harvest & replant):
  - **Spring**: Strawberries → *Strawberry Pie* (Regeneration)
  - **Summer**: Golden Corn → *Roasted Corn*
  - **Autumn**: Turnips → *Medieval Turnip Stew* (Regeneration + Absorption)
  - **Winter**: Frostberries → *Frostberry Tart* (Speed + Resistance)
- **Medieval Greenhouses** — Place Glass overhead to boost off-season crop growth indoors!

---

## Development & Rebuilding

All packs live under [`packs/BP/`](./packs/BP/) and [`packs/RP/`](./packs/RP/) with reproducible Python generators under [`tools/`](./tools/).

```bash
# Validate all JSON schemas, 1.26.70 rules, NBT structures, JS syntax, textures & lang
python3 tools/validate_addon.py

# Rebuild Larsons-Medieval-Mod-2026.mcaddon
python3 tools/build_mcaddon.py
```