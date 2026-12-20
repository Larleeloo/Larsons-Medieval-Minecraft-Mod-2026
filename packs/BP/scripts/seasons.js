import { world, system, EquipmentSlot, GameMode, WeatherType, ItemStack } from "@minecraft/server";

export const NS = "larsons_medieval";

export const SEASONS = [
  {
    id: "spring",
    name: "Spring",
    color: "§a",
    icon: "✿",
    particle: "minecraft:villager_happy",
    crops: "Strawberries, Wheat, Carrots, Potatoes",
    flavor: "Blossoms bloom and spring rains nourish young sprouts.",
    weather: { clear: 0.55, rain: 0.40, thunder: 0.05 },
  },
  {
    id: "summer",
    name: "Summer",
    color: "§e",
    icon: "☀",
    particle: "minecraft:basic_flame_particle",
    crops: "Golden Corn, Melons, Sugar Cane",
    flavor: "Long warm days ripen golden corn and summer harvests.",
    weather: { clear: 0.78, rain: 0.12, thunder: 0.10 },
  },
  {
    id: "autumn",
    name: "Autumn",
    color: "§6",
    icon: "🍂",
    particle: "minecraft:falling_dust_top_snow_particle",
    crops: "Turnips, Pumpkins, Beetroots, Wheat",
    flavor: "Crisp winds sweep across the kingdom as autumn harvests peak.",
    weather: { clear: 0.50, rain: 0.42, thunder: 0.08 },
  },
  {
    id: "winter",
    name: "Winter",
    color: "§b",
    icon: "❄",
    particle: "minecraft:snowflake_particle",
    crops: "Frostberries, Hardy Turnips (use Glass Greenhouses for other crops!)",
    flavor: "Frost settles over the realm; only hardy winter crops thrive outdoors.",
    weather: { clear: 0.35, rain: 0.55, thunder: 0.10 },
  },
];

const SEED_BY_SEASON = {
  spring: `${NS}:strawberry_seeds`,
  summer: `${NS}:corn_seeds`,
  autumn: `${NS}:turnip_seeds`,
  winter: `${NS}:frostberry_seeds`,
};

const VANILLA_CROP_SEASONS = {
  "minecraft:wheat": ["spring", "autumn"],
  "minecraft:carrots": ["spring", "autumn"],
  "minecraft:potatoes": ["spring", "summer"],
  "minecraft:beetroot": ["autumn", "spring"],
  "minecraft:pumpkin_stem": ["autumn", "summer"],
  "minecraft:melon_stem": ["summer"],
};

export function getPackSetting(name, fallback) {
  try {
    if (typeof world.getPackSettings === "function") {
      const settings = world.getPackSettings();
      if (settings && settings[name] !== undefined) {
        return settings[name];
      }
    }
  } catch {
    // Fallback cleanly if pack settings unavailable
  }
  return fallback;
}

export function getSeasonInfo() {
  const daysPerSeason = Math.max(1, Number(getPackSetting(`${NS}:days_per_season`, 7)) || 7);
  const totalDay = Math.max(0, world.getDay());
  const seasonIndex = Math.floor(totalDay / daysPerSeason) % 4;
  const dayInSeason = (totalDay % daysPerSeason) + 1;
  const year = Math.floor(totalDay / (daysPerSeason * 4)) + 1;
  return {
    season: SEASONS[seasonIndex],
    seasonIndex,
    dayInSeason,
    daysPerSeason,
    year,
    totalDay,
  };
}

/**
 * Checks whether a crop is sheltered under glass (medieval greenhouse)
 * so players can cultivate off-season crops indoors during Winter or Summer!
 */
export function hasGreenhouseCover(block) {
  try {
    for (let dy = 1; dy <= 8; dy++) {
      const above = block.offset({ x: 0, y: dy, z: 0 });
      if (!above) break;
      const id = above.typeId;
      if (id.includes("glass")) return true;
      if (!above.isAir && !id.includes("torch") && !id.includes("lantern")) {
        return false;
      }
    }
  } catch {
    // Ignore unloaded edge
  }
  return false;
}

function getCropSeasonMultiplier(block, params) {
  const { season } = getSeasonInfo();
  const preferred = params?.preferred_season ?? "spring";
  const tolerant = Array.isArray(params?.tolerant_seasons) ? params.tolerant_seasons : [];
  const dormant = Array.isArray(params?.dormant_seasons) ? params.dormant_seasons : [];

  if (season.id === preferred) return 1.85;
  if (hasGreenhouseCover(block)) return 1.35;
  if (tolerant.includes(season.id)) return 1.0;
  if (dormant.includes(season.id)) return 0.12;
  return 0.6;
}

function calculateFarmlandSpeed(crop) {
  let speed = 1.0;
  for (let dx = -1; dx <= 1; dx++) {
    for (let dz = -1; dz <= 1; dz++) {
      try {
        const below = crop.offset({ x: dx, y: -1, z: dz });
        if (below?.typeId !== "minecraft:farmland") continue;
        let mod = 1.0;
        const moisture = below.permutation.getState("moisturized_amount") ?? 0;
        if (moisture > 0) mod += 2.0;
        if (dx !== 0 || dz !== 0) mod *= 0.25;
        speed += mod;
      } catch {
        // Ignore chunk boundary
      }
    }
  }
  return speed;
}

export function registerSeasonComponents(initEvent) {
  // Custom Block Component: Seasonal Crop Growth + Bone Meal + Mature Right-Click Harvest
  initEvent.blockComponentRegistry.registerCustomComponent(`${NS}:seasonal_crop`, {
    onRandomTick({ block }, { params }) {
      const stateName = params?.growth_state ?? `${NS}:growth`;
      const maxGrowth = params?.max_growth ?? 5;
      const minLight = params?.min_light_level ?? 8;

      const currentGrowth = block.permutation.getState(stateName);
      if (typeof currentGrowth !== "number" || currentGrowth >= maxGrowth) return;

      try {
        const light = typeof block.getLightLevel === "function" ? block.getLightLevel() : 12;
        if (light < minLight) return;
      } catch {
        // Some contexts may omit light level; continue safely
      }

      const seasonMult = getCropSeasonMultiplier(block, params);
      const farmlandSpeed = calculateFarmlandSpeed(block);
      const effectiveSpeed = Math.max(0.15, farmlandSpeed * seasonMult);
      const chanceRange = Math.max(1, Math.floor(20 / effectiveSpeed));

      if (Math.floor(Math.random() * (chanceRange + 1)) === 0) {
        try {
          block.setPermutation(block.permutation.withState(stateName, currentGrowth + 1));
        } catch {
          // Ignore if block changed
        }
      }
    },

    onPlayerInteract({ block, player, dimension }, { params }) {
      if (!player) return;
      const stateName = params?.growth_state ?? `${NS}:growth`;
      const maxGrowth = params?.max_growth ?? 5;
      const currentGrowth = block.permutation.getState(stateName);
      if (typeof currentGrowth !== "number") return;

      const equip = player.getComponent("minecraft:equippable");
      const mainhand = equip?.getEquipment(EquipmentSlot.Mainhand);

      // Bone Meal Fertilization
      if (mainhand?.typeId === "minecraft:bone_meal" && currentGrowth < maxGrowth) {
        const seasonMult = getCropSeasonMultiplier(block, params);
        const isCreative = player.getGameMode() === GameMode.Creative;
        let boost;
        if (isCreative) {
          boost = maxGrowth - currentGrowth;
        } else if (seasonMult >= 1.3) {
          boost = 2 + Math.floor(Math.random() * 2);
        } else if (seasonMult >= 0.5) {
          boost = 1 + Math.floor(Math.random() * 2);
        } else {
          boost = 1;
          player.onScreenDisplay.setActionBar("§7Off-season crop grows slowly (build a Glass Greenhouse to boost!)");
        }
        const nextStage = Math.min(maxGrowth, currentGrowth + boost);
        block.setPermutation(block.permutation.withState(stateName, nextStage));
        try {
          dimension.spawnParticle("minecraft:crop_growth_emitter", {
            x: block.x + 0.5,
            y: block.y + 0.4,
            z: block.z + 0.5,
          });
          dimension.playSound("item.bone_meal.use", block.location);
        } catch {
          // Safe fallback
        }
        if (!isCreative) {
          if (mainhand.amount > 1) {
            mainhand.amount -= 1;
            equip.setEquipment(EquipmentSlot.Mainhand, mainhand);
          } else {
            equip.setEquipment(EquipmentSlot.Mainhand, undefined);
          }
        }
        return;
      }

      // Convenient right-click harvest when fully mature!
      if (currentGrowth >= maxGrowth) {
        const harvestMap = {
          [`${NS}:strawberry_crop`]: { crop: `${NS}:strawberry`, seed: `${NS}:strawberry_seeds` },
          [`${NS}:corn_crop`]: { crop: `${NS}:corn`, seed: `${NS}:corn_seeds` },
          [`${NS}:turnip_crop`]: { crop: `${NS}:turnip`, seed: `${NS}:turnip_seeds` },
          [`${NS}:frostberry_crop`]: { crop: `${NS}:frostberry`, seed: `${NS}:frostberry_seeds` },
        };
        const dropInfo = harvestMap[block.typeId];
        if (!dropInfo) return;
        const count = 2 + Math.floor(Math.random() * 2);
        const pos = { x: block.x + 0.5, y: block.y + 0.4, z: block.z + 0.5 };
        dimension.spawnItem(new ItemStack(dropInfo.crop, count), pos);
        if (Math.random() < 0.65) {
          dimension.spawnItem(new ItemStack(dropInfo.seed, 1), pos);
        }
        block.setPermutation(block.permutation.withState(stateName, 1));
        try {
          dimension.playSound("block.sweet_berry_bush.pick", pos);
        } catch {
          // Fallback
        }
      }
    },
  });

  // Custom Item Component: Seasonal Food Buffs
  initEvent.itemComponentRegistry.registerCustomComponent(`${NS}:seasonal_food_buff`, {
    onConsume({ source }, { params }) {
      if (!source) return;
      const buff = params?.buff;
      try {
        if (buff === "spring_vitality") {
          source.addEffect("regeneration", 160, { amplifier: 0, showParticles: true });
        } else if (buff === "autumn_warmth") {
          source.addEffect("regeneration", 200, { amplifier: 0, showParticles: true });
          source.addEffect("absorption", 300, { amplifier: 0, showParticles: false });
        } else if (buff === "winter_vigor") {
          source.addEffect("speed", 240, { amplifier: 0, showParticles: true });
          source.addEffect("resistance", 240, { amplifier: 0, showParticles: false });
        }
      } catch {
        // Ignore invalid entity state
      }
    },
  });
}

export function initSeasonSystems() {
  let lastSeasonId = world.getDynamicProperty(`${NS}:last_season`) ?? getSeasonInfo().season.id;
  let weatherCooldown = 0;

  // Breaking tall grass / ferns drops seasonal crop seeds!
  world.afterEvents.playerBreakBlock.subscribe((ev) => {
    const brokenId = ev.brokenBlockPermutation.type.id;
    if (
      brokenId !== "minecraft:short_grass" &&
      brokenId !== "minecraft:tall_grass" &&
      brokenId !== "minecraft:tallgrass" &&
      brokenId !== "minecraft:fern" &&
      brokenId !== "minecraft:large_fern"
    ) {
      return;
    }
    if (Math.random() < 0.14) {
      const { season } = getSeasonInfo();
      const seedId = SEED_BY_SEASON[season.id] ?? `${NS}:strawberry_seeds`;
      try {
        ev.dimension.spawnItem(new ItemStack(seedId, 1), {
          x: ev.block.x + 0.5,
          y: ev.block.y + 0.3,
          z: ev.block.z + 0.5,
        });
      } catch {
        // Ignore
      }
    }
  });

  // Main Seasonal Tick (every 100 ticks = 5 seconds)
  system.runInterval(() => {
    const info = getSeasonInfo();
    const { season, dayInSeason, daysPerSeason, year } = info;
    const overworld = world.getDimension("overworld");

    // 1. Detect Season Transition
    if (season.id !== lastSeasonId) {
      lastSeasonId = season.id;
      world.setDynamicProperty(`${NS}:last_season`, season.id);
      for (const player of world.getAllPlayers()) {
        try {
          player.onScreenDisplay.setTitle(`${season.color}${season.icon} ${season.name}`, {
            subtitle: `§7Year ${year} — ${season.flavor}`,
            fadeInDuration: 15,
            stayDuration: 70,
            fadeOutDuration: 20,
          });
          player.playSound("random.levelup", { volume: 0.5, pitch: 1.15 });
        } catch {
          // Ignore
        }
      }
    }

    // 2. Subtle Seasonal Weather Shaping (~every 4 minutes)
    weatherCooldown++;
    if (weatherCooldown >= 48) {
      weatherCooldown = 0;
      const roll = Math.random();
      try {
        if (roll < season.weather.clear) {
          overworld.setWeather(WeatherType.Clear, 4800);
        } else if (roll < season.weather.clear + season.weather.rain) {
          overworld.setWeather(WeatherType.Rain, 3600);
        } else {
          overworld.setWeather(WeatherType.Thunder, 2400);
        }
      } catch {
        // Ignore if weather locked
      }
    }

    // 3. Per-player ambient seasonal particles, optional HUD, & vanilla crop boosts
    const showHud = getPackSetting(`${NS}:show_season_hud`, false) === true;
    for (const player of world.getAllPlayers()) {
      if (player.dimension.id !== "minecraft:overworld") continue;

      if (showHud) {
        try {
          player.onScreenDisplay.setActionBar(
            `${season.color}${season.icon} ${season.name} §7| Day ${dayInSeason}/${daysPerSeason} (Year ${year})`
          );
        } catch {
          // Ignore
        }
      }

      // Ambient outdoor seasonal particles (lightweight, 2 particles per 5s)
      const loc = player.location;
      if (loc.y > 55) {
        for (let i = 0; i < 2; i++) {
          const px = loc.x + (Math.random() - 0.5) * 14;
          const py = loc.y + 1.5 + Math.random() * 4;
          const pz = loc.z + (Math.random() - 0.5) * 14;
          try {
            overworld.spawnParticle(season.particle, { x: px, y: py, z: pz });
          } catch {
            // Particle may not exist on all clients; ignore safely
          }
        }
      }

      // Boost 1 random nearby in-season vanilla crop to tie vanilla farming into seasons!
      try {
        const cx = Math.floor(loc.x + (Math.random() - 0.5) * 16);
        const cy = Math.floor(loc.y + (Math.random() - 0.5) * 4);
        const cz = Math.floor(loc.z + (Math.random() - 0.5) * 16);
        const blk = overworld.getBlock({ x: cx, y: cy, z: cz });
        if (blk && VANILLA_CROP_SEASONS[blk.typeId]?.includes(season.id)) {
          const growth = blk.permutation.getState("growth");
          if (typeof growth === "number" && growth < 7) {
            blk.setPermutation(blk.permutation.withState("growth", growth + 1));
          }
        }
      } catch {
        // Ignore unloaded chunks
      }
    }
  }, 100);
}
