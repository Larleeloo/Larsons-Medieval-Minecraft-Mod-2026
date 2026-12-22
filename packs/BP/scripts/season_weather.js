import { world, system, WeatherType, MolangVariableMap } from "@minecraft/server";
import { NS, getSeasonInfo, getPackSetting } from "./seasons.js";
import { belowTrees, canopyAbove, skyTop } from "./forests.js";

/**
 * Dynamic Seasonal Weather & Atmosphere
 *
 *  Spring - frequent spring showers & thunderstorms, petals on the breeze, winter snow thaws away.
 *  Summer - long golden days (stretched daylight), rare short storms, fireflies on warm nights.
 *  Autumn - gusting wind streaks that carry tumbling leaves, leaves drifting down from canopies.
 *  Winter - every rain becomes snowfall (and every thunderstorm a blizzard) in EVERY biome:
 *           mod-drawn snow curtains + snow haze fog, snow cover builds up and ponds freeze over.
 *
 * The mod drives the Overworld weather as a series of "spells" (clear / rain / thunder) rolled
 * from per-season tables. In winter the vanilla weather is held clear while the mod draws snow
 * itself, because vanilla only snows in cold biomes.
 */

// ---------------------------------------------------------------------------
// Seasonal weather tables: weight = chance a new spell is that kind, secs = [min, max] length
// In winter, "rain" is drawn as snowfall and "thunder" as a blizzard.
// ---------------------------------------------------------------------------
const WEATHER_TABLES = {
  spring: [
    { kind: "clear", weight: 0.45, secs: [120, 270] },
    { kind: "rain", weight: 0.46, secs: [160, 360] },
    { kind: "thunder", weight: 0.09, secs: [90, 180] },
  ],
  summer: [
    { kind: "clear", weight: 0.8, secs: [240, 480] },
    { kind: "rain", weight: 0.1, secs: [90, 180] },
    { kind: "thunder", weight: 0.1, secs: [60, 150] },
  ],
  autumn: [
    { kind: "clear", weight: 0.58, secs: [180, 360] },
    { kind: "rain", weight: 0.34, secs: [120, 300] },
    { kind: "thunder", weight: 0.08, secs: [90, 180] },
  ],
  winter: [
    { kind: "clear", weight: 0.45, secs: [150, 330] },
    { kind: "rain", weight: 0.43, secs: [180, 420] },
    { kind: "thunder", weight: 0.12, secs: [90, 240] },
  ],
};

const WEATHER_LABELS = {
  spring: { clear: "§aClear Spring Skies", rain: "§9Spring Showers", thunder: "§9Spring Thunderstorm" },
  summer: { clear: "§eSunny & Warm", rain: "§9Summer Rain", thunder: "§eSummer Storm" },
  autumn: { clear: "§6Crisp & Windy", rain: "§6Wind-Driven Rain", thunder: "§6Autumn Gale" },
  winter: { clear: "§bCold & Clear", rain: "§fSnowfall", thunder: "§fBlizzard" },
};

const WEATHER_ANNOUNCE = {
  spring: { rain: "§9☂ Spring showers roll across the kingdom...", thunder: "§9⛈ A spring thunderstorm rumbles overhead!" },
  summer: { rain: "§e☂ A brief summer rain cools the land.", thunder: "§e⛈ A summer storm breaks the heat!" },
  autumn: { rain: "§6☂ Cold autumn rain sweeps in on the wind.", thunder: "§6⛈ An autumn gale howls across the realm!" },
  winter: { rain: "§b❄ Snow begins to fall across the realm...", thunder: "§f❄ A howling blizzard sweeps across the realm!" },
};

const P_KIND = `${NS}:wx_kind`;
const P_LEFT = `${NS}:wx_left`;
const FOG_TAG = "larsons_season_fog";
const FOG_SNOW = `${NS}:winter_snowfall_fog`;
const FOG_BLIZZARD = `${NS}:winter_blizzard_fog`;

const DIRECTOR_INTERVAL = 20; // ticks
const FX_INTERVAL = 10; // ticks
const DAYLIGHT_INTERVAL = 10; // ticks

// Current weather spell. left = remaining ticks, or -1 when held indefinitely (doWeatherCycle off)
let spell = { kind: "clear", left: 0 };
let ownWeatherChange = { type: undefined, tick: -100 };
let lastWeatherSeason;

const wind = { angle: Math.random() * Math.PI * 2, strength: 0.3, gustTicks: 0, nextGust: 120 };
const fogState = new Map();
const lastGustSound = new Map();

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function overworld() {
  return world.getDimension("overworld");
}

function weatherEnabled() {
  return getPackSetting(`${NS}:seasonal_weather`, true) !== false;
}

function snowCoverEnabled() {
  return getPackSetting(`${NS}:winter_snow_cover`, true) !== false;
}

function gameRule(name, fallback = true) {
  try {
    const val = world.gameRules[name];
    return typeof val === "boolean" ? val : fallback;
  } catch {
    return fallback;
  }
}

function randRange(min, max) {
  return min + Math.random() * (max - min);
}

function isWet() {
  return spell.kind === "rain" || spell.kind === "thunder";
}

function isWinterSnowing(seasonId) {
  return seasonId === "winter" && isWet() && weatherEnabled();
}

function isDaytime(tod) {
  return tod < 12500 || tod > 23200;
}

/** Short weather name for the Codex & Season Sundial. */
export function getWeatherLabel() {
  const { season } = getSeasonInfo();
  if (!weatherEnabled()) return "§7Vanilla Weather";
  return WEATHER_LABELS[season.id]?.[spell.kind] ?? "§7Unknown";
}

// ---------------------------------------------------------------------------
// Weather director
// ---------------------------------------------------------------------------
function rollSpell(seasonId) {
  const table = WEATHER_TABLES[seasonId] ?? WEATHER_TABLES.spring;
  let roll = Math.random();
  let pick = table[table.length - 1];
  for (const entry of table) {
    if (roll < entry.weight) {
      pick = entry;
      break;
    }
    roll -= entry.weight;
  }
  return { kind: pick.kind, left: Math.round(randRange(pick.secs[0], pick.secs[1]) * 20) };
}

function vanillaWeatherFor(kind, seasonId) {
  // Vanilla rain only turns to snow in cold biomes, so winter precipitation is drawn by the mod.
  if (seasonId === "winter") return WeatherType.Clear;
  if (kind === "thunder") return WeatherType.Thunder;
  if (kind === "rain") return WeatherType.Rain;
  return WeatherType.Clear;
}

function applySpell(seasonId) {
  const type = vanillaWeatherFor(spell.kind, seasonId);
  // Hand vanilla a timer longer than the spell so it never flips the weather on its own first.
  const duration = spell.left > 0 ? Math.min(spell.left + 1200, 48000) : 48000;
  ownWeatherChange = { type, tick: system.currentTick };
  try {
    overworld().setWeather(type, duration);
  } catch {
    // Weather may be unavailable while the world is still loading
  }
}

function persistSpell() {
  try {
    world.setDynamicProperty(P_KIND, spell.kind);
    world.setDynamicProperty(P_LEFT, spell.left);
  } catch {
    // Ignore
  }
}

function announceSpell(seasonId, previousKind) {
  if (!isWet() || previousKind === spell.kind) return;
  const msg = WEATHER_ANNOUNCE[seasonId]?.[spell.kind];
  if (!msg) return;
  for (const player of world.getAllPlayers()) {
    if (player.dimension.id !== "minecraft:overworld") continue;
    try {
      player.onScreenDisplay.setActionBar(msg);
    } catch {
      // Ignore
    }
  }
}

function setSpell(kind, leftTicks, seasonId, announce = true) {
  const previous = spell.kind;
  spell = { kind, left: leftTicks };
  applySpell(seasonId);
  persistSpell();
  if (announce) announceSpell(seasonId, previous);
}

function directorTick() {
  const { season } = getSeasonInfo();

  if (!weatherEnabled()) {
    lastWeatherSeason = season.id;
    return;
  }

  // Season change: rain <-> snow conversion happens immediately.
  if (season.id !== lastWeatherSeason) {
    const previousSeason = lastWeatherSeason;
    lastWeatherSeason = season.id;
    if (previousSeason !== undefined) {
      applySpell(season.id);
      announceSpell(season.id, "clear");
    }
  }

  if (spell.left < 0) {
    // Held weather (doWeatherCycle was off). Resume the seasonal cycle once it is back on.
    if (gameRule("doWeatherCycle")) spell.left = 0;
    else return;
  }

  if (!gameRule("doWeatherCycle")) return;

  spell.left -= DIRECTOR_INTERVAL;
  if (spell.left <= 0) {
    const next = rollSpell(season.id);
    setSpell(next.kind, next.left, season.id);
  } else if (system.currentTick % 100 < DIRECTOR_INTERVAL) {
    persistSpell();
  }
}

function adoptExternalWeather(kind, durationTicks) {
  const { season } = getSeasonInfo();
  const cycle = gameRule("doWeatherCycle");
  const left = cycle ? Math.max(1200, Math.min(Number(durationTicks) || 6000, 12000)) : -1;
  setSpell(kind, left, season.id);
}

function kindFromWeatherType(type) {
  if (type === WeatherType.Thunder) return "thunder";
  if (type === WeatherType.Rain) return "rain";
  return "clear";
}

function initWeatherDirector() {
  const storedKind = world.getDynamicProperty(P_KIND);
  const storedLeft = world.getDynamicProperty(P_LEFT);
  const { season } = getSeasonInfo();
  lastWeatherSeason = season.id;

  if (typeof storedKind === "string" && typeof storedLeft === "number") {
    spell = { kind: storedKind, left: storedLeft };
  } else {
    spell = rollSpell(season.id);
  }

  if (weatherEnabled() && (gameRule("doWeatherCycle") || season.id === "winter")) {
    applySpell(season.id);
  }
  persistSpell();

  // Player commands (/weather) and any other weather change are adopted as the current spell.
  // In winter rain & thunder are cancelled and become mod-drawn snowfall / blizzards instead.
  world.beforeEvents.weatherChange.subscribe((ev) => {
    if (!weatherEnabled()) return;
    if (ev.newWeather === ownWeatherChange.type && system.currentTick - ownWeatherChange.tick <= 3) return;
    const kind = kindFromWeatherType(ev.newWeather);
    const duration = ev.duration;
    if (lastWeatherSeason === "winter" && kind !== "clear") {
      ev.cancel = true;
    }
    system.run(() => adoptExternalWeather(kind, duration));
  });

  // Admin / map-maker control: /scriptevent larsons_medieval:weather <clear|rain|thunder|snow|blizzard> [seconds]
  system.afterEvents.scriptEventReceive.subscribe((ev) => {
    if (ev.id !== `${NS}:weather`) return;
    const [rawKind, rawSecs] = String(ev.message ?? "").trim().toLowerCase().split(/\s+/);
    const aliases = { clear: "clear", sun: "clear", rain: "rain", snow: "rain", thunder: "thunder", storm: "thunder", blizzard: "thunder" };
    const kind = aliases[rawKind];
    if (!kind) return;
    const secs = Number(rawSecs);
    const left = Number.isFinite(secs) && secs > 0 ? Math.round(secs * 20) : rollSpell(getSeasonInfo().season.id).left;
    setSpell(kind, left, getSeasonInfo().season.id);
  });

  system.runInterval(directorTick, DIRECTOR_INTERVAL);
}

// ---------------------------------------------------------------------------
// Wind
// ---------------------------------------------------------------------------
function windTick(seasonId) {
  wind.angle += (Math.random() - 0.5) * 0.08;
  if (wind.gustTicks > 0) {
    wind.gustTicks -= FX_INTERVAL;
  } else {
    wind.nextGust -= FX_INTERVAL;
    if (wind.nextGust <= 0) {
      wind.gustTicks = Math.round(randRange(50, 130));
      wind.nextGust = Math.round(randRange(160, 520));
      wind.angle += (Math.random() - 0.5) * 0.6;
    }
  }

  let base = 0.15;
  if (seasonId === "autumn") base = isWet() ? 0.62 : 0.45;
  else if (seasonId === "winter") base = spell.kind === "thunder" ? 0.85 : isWet() ? 0.3 : 0.2;
  else if (seasonId === "spring") base = isWet() ? 0.3 : 0.2;
  const target = Math.min(1, base + (wind.gustTicks > 0 ? 0.45 : 0));
  wind.strength += (target - wind.strength) * 0.35;
}

function windVars(extra) {
  const vars = new MolangVariableMap();
  vars.setFloat("variable.wind_x", Math.cos(wind.angle));
  vars.setFloat("variable.wind_z", Math.sin(wind.angle));
  vars.setFloat("variable.wind_str", wind.strength);
  for (const key in extra) {
    vars.setFloat(`variable.${key}`, extra[key]);
  }
  return vars;
}

function spawnFor(player, effect, location, extra) {
  try {
    player.spawnParticle(effect, location, windVars(extra));
  } catch {
    // Particle may fail in unloaded / out-of-bounds locations
  }
}

function setFog(player, fogId) {
  const current = fogState.get(player.id);
  if (current === fogId) return;
  if (current === undefined || current !== "") {
    try {
      player.runCommand(`fog @s remove ${FOG_TAG}`);
    } catch {
      // Nothing to remove
    }
  }
  if (fogId) {
    try {
      player.runCommand(`fog @s push ${fogId} ${FOG_TAG}`);
    } catch {
      // Ignore
    }
  }
  fogState.set(player.id, fogId);
}

// ---------------------------------------------------------------------------
// Per-player seasonal atmosphere
// ---------------------------------------------------------------------------
const EVERGREEN_LEAVES = ["spruce", "frost_pine", "azalea", "mangrove", "jungle", "palm", "redwood", "highland"];

function isDeciduousLeaf(id) {
  if (!id.includes("leaves")) return false;
  return !EVERGREEN_LEAVES.some((k) => id.includes(k));
}

function isLushGround(id) {
  return (
    id.includes("grass") ||
    id.includes("leaves") ||
    id.includes("fern") ||
    id.includes("flower") ||
    id.includes("bush") ||
    id.includes("tulip") ||
    id.includes("poppy") ||
    id.includes("dandelion") ||
    id.includes("moss")
  );
}

/** Looks down a column with one of the forests.js finders; unloaded columns have nothing in them. */
function look(find, dim, x, z) {
  try {
    return find(dim, x, z);
  } catch {
    return undefined;
  }
}

function winterSnowFx(player, head, top, exposure) {
  const blizzard = spell.kind === "thunder";
  const wx = Math.cos(wind.angle);
  const wz = Math.sin(wind.angle);
  // Spawn upwind so the drifting flakes pass through the player's view
  const drift = 2.4 * (0.4 + wind.strength * 3.2);
  const roofed = exposure.roofHeight > 0;
  const wideY = roofed ? Math.max(head.y + 7, top.y + 4) : head.y + 7;

  spawnFor(
    player,
    `${NS}:winter_snowfall`,
    { x: head.x - wx * drift, y: wideY, z: head.z - wz * drift },
    { snow_count: blizzard ? 48 : 22, snow_radius: 14 }
  );
  if (!roofed) {
    spawnFor(
      player,
      `${NS}:winter_snowfall_near`,
      { x: head.x - wx * drift * 0.5, y: head.y + 4.5, z: head.z - wz * drift * 0.5 },
      { snow_count: blizzard ? 24 : 10, snow_radius: 5 }
    );
  }
  if (blizzard && exposure.outdoors) {
    spawnFor(
      player,
      `${NS}:seasonal_wind_gust`,
      { x: head.x - wx * 7, y: head.y + 0.5, z: head.z - wz * 7 },
      { gust_count: Math.round(3 + wind.strength * 6), leaf_ratio: 0 }
    );
  }
  setFog(player, blizzard ? FOG_BLIZZARD : FOG_SNOW);
}

function autumnWindFx(player, dim, head, exposure) {
  if (!exposure.outdoors) return;
  const wx = Math.cos(wind.angle);
  const wz = Math.sin(wind.angle);
  spawnFor(
    player,
    `${NS}:seasonal_wind_gust`,
    { x: head.x - wx * 6, y: head.y + 0.4 + Math.random(), z: head.z - wz * 6 },
    { gust_count: Math.round(1 + wind.strength * 7), leaf_ratio: 0.22 }
  );

  // Leaves drifting down from nearby canopies. The giants are far taller than a leaf can be seen to
  // fall, so from high crowns it joins the player's view a few blocks up.
  let nearTrees = false;
  for (let i = 0; i < 2; i++) {
    const x = head.x + (Math.random() - 0.5) * 20;
    const z = head.z + (Math.random() - 0.5) * 20;
    const leaf = canopyAbove(dim, { x, y: head.y, z });
    if (!leaf || !isDeciduousLeaf(leaf.typeId)) continue;
    nearTrees = true;
    spawnFor(
      player,
      `${NS}:autumn_falling_leaves`,
      { x, y: Math.min(leaf.y - 0.3, head.y + 4 + Math.random() * 7), z },
      { leaf_count: 2 + Math.floor(Math.random() * 3) }
    );
  }

  // Rustling canopies & a soft rush of air when a strong gust arrives
  if (wind.gustTicks > 0 && wind.strength > 0.7) {
    const now = system.currentTick;
    const last = lastGustSound.get(player.id) ?? -10000;
    if (now - last > 600) {
      lastGustSound.set(player.id, now);
      try {
        player.playSound("elytra.loop", { volume: 0.12, pitch: 0.55 });
        if (nearTrees) player.playSound("block.poplar_leaves.ambient", { volume: 0.7, pitch: 0.9 });
      } catch {
        // Ignore
      }
    }
  }
}

function springFx(player, head, exposure, tod) {
  if (isWet() || exposure.roofHeight > 0 || !isDaytime(tod) || Math.random() < 0.5) return;
  const wx = Math.cos(wind.angle);
  const wz = Math.sin(wind.angle);
  spawnFor(
    player,
    `${NS}:spring_blossom_petals`,
    { x: head.x - wx * 3, y: head.y + 4, z: head.z - wz * 3 },
    { petal_count: 2 + Math.floor(Math.random() * 2) }
  );
}

function summerFx(player, dim, head, exposure, tod) {
  if (isDaytime(tod) || !exposure.outdoors || isWet() || Math.random() < 0.4) return;
  const x = head.x + (Math.random() - 0.5) * 20;
  const z = head.z + (Math.random() - 0.5) * 20;
  const ground = look(belowTrees, dim, x, z);
  if (!ground || Math.abs(ground.y - head.y) > 8 || !isLushGround(ground.typeId)) return;
  try {
    player.spawnParticle("minecraft:firefly_particle", { x, y: ground.y + 1.2 + Math.random() * 2, z });
  } catch {
    // Ignore
  }
}

function atmosphereTick() {
  const { season } = getSeasonInfo();
  windTick(season.id);
  const snowing = isWinterSnowing(season.id);
  let tod = 6000;
  try {
    tod = world.getTimeOfDay();
  } catch {
    // Ignore
  }

  for (const player of world.getAllPlayers()) {
    try {
      if (!player.isValid) continue;
      const dim = player.dimension;
      if (dim.id !== "minecraft:overworld") {
        setFog(player, "");
        continue;
      }
      const head = player.getHeadLocation();
      let sky = 15;
      try {
        sky = dim.getSkyLightLevel({ x: Math.floor(head.x), y: Math.floor(head.y), z: Math.floor(head.z) });
      } catch {
        // Keep default
      }
      // Exposure: what roof (if any) is overhead. Under a tree you are still outdoors.
      const top = look(belowTrees, dim, head.x, head.z);
      const roofHeight = top ? top.y - Math.floor(head.y) : -1;
      const sealed = sky <= 0 || roofHeight > 12;
      if (sealed) {
        // Caves & sealed rooms: no weather visuals
        setFog(player, "");
        continue;
      }
      const exposure = { roofHeight, outdoors: roofHeight <= 0 };

      if (snowing) {
        winterSnowFx(player, head, top, exposure);
      } else {
        setFog(player, "");
      }

      if (season.id === "autumn") autumnWindFx(player, dim, head, exposure);
      else if (season.id === "spring") springFx(player, head, exposure, tod);
      else if (season.id === "summer") summerFx(player, dim, head, exposure, tod);
    } catch {
      // A player may leave mid-tick
    }
  }
}

// ---------------------------------------------------------------------------
// Winter snow cover, frozen ponds & the spring thaw
// ---------------------------------------------------------------------------
const SNOW_SURFACES = [
  "grass_block", "dirt", "podzol", "mycelium", "stone", "deepslate", "sand", "gravel", "clay", "moss_block",
  "leaves", "_log", "_wood", "planks", "cobblestone", "bricks", "terracotta", "minecraft:snow", "mud", "tuff",
  "andesite", "granite", "diorite", "calcite", "hay_block", "_block", "concrete", "wool",
];
const NO_SNOW = [
  "slab", "stairs", "wall", "fence", "button", "pressure_plate", "pointed", "glass", "ice", "carpet", "door",
  "sign", "torch", "lantern", "snow_layer", "powder_snow", "redstone", "rail", "lever", "sapling", "path",
  "cutter", "grindstone", "farmland", "crop", "bed", "chest", "barrel", "anvil", "campfire", "candle", "bell",
  "chain", "bars", "pane", "skull", "head", "pot", "frame", "banner", "hopper", "cauldron", "slime_block",
  "honey_block", "magma", "soul", "scaffolding", "leaf_litter", "dripleaf", "bud", "cluster", "amethyst_block",
  "budding", "lectern", "table", "stand",
];

// Approximate natural snow lines (vanilla temperature drops with height) for temperate highland biomes
const NATURAL_SNOWLINE = {
  "minecraft:extreme_hills": 94,
  "minecraft:extreme_hills_edge": 94,
  "minecraft:extreme_hills_mutated": 94,
  "minecraft:extreme_hills_plus_trees": 94,
  "minecraft:extreme_hills_plus_trees_mutated": 94,
  "minecraft:stone_beach": 94,
  "minecraft:taiga": 124,
  "minecraft:taiga_hills": 124,
  "minecraft:taiga_mutated": 124,
  "minecraft:redwood_taiga_mutated": 124,
  "minecraft:mega_taiga": 154,
  "minecraft:mega_taiga_hills": 154,
  "minecraft:redwood_taiga_hills_mutated": 154,
  "minecraft:meadow": 154,
  "minecraft:cherry_grove": 154,
};

function canHoldSnow(id) {
  if (NO_SNOW.some((k) => id.includes(k))) return false;
  return SNOW_SURFACES.some((k) => id.includes(k));
}

function biomeAt(dim, loc) {
  try {
    return dim.getBiome(loc);
  } catch {
    return undefined;
  }
}

/** True where vanilla itself keeps snow & ice all year, so the thaw leaves it alone. */
function isNaturallySnowy(dim, loc) {
  const biome = biomeAt(dim, loc);
  if (!biome) return true; // unknown -> be conservative
  let tags = [];
  try {
    tags = biome.getTags();
  } catch {
    // Ignore
  }
  if (tags.includes("frozen")) return true;
  if (tags.includes("cold") && !tags.includes("ocean")) return true;
  const line = NATURAL_SNOWLINE[biome.id];
  return line !== undefined && loc.y >= line;
}

function horizontalNeighbors(block) {
  const out = [];
  for (const fn of ["north", "south", "east", "west"]) {
    try {
      const n = block[fn]();
      if (n) out.push(n);
    } catch {
      // Unloaded neighbor
    }
  }
  return out;
}

function tryFreeze(dim, water) {
  try {
    if (water.permutation.getState("liquid_depth") !== 0) return;
    const biome = biomeAt(dim, water.location);
    if (biome) {
      let tags = [];
      try {
        tags = biome.getTags();
      } catch {
        // Ignore
      }
      if (tags.includes("ocean")) return; // keep the seas sailable
    }
    // Ice creeps inward from the shoreline (or from existing ice)
    const shore = horizontalNeighbors(water).some(
      (n) => n.typeId !== "minecraft:water" && n.typeId !== "minecraft:flowing_water"
    );
    if (shore) water.setType("minecraft:ice");
  } catch {
    // Ignore
  }
}

function trySnow(top, maxHeight) {
  try {
    const id = top.typeId;
    if (id === "minecraft:snow_layer") {
      const h = top.permutation.getState("height");
      if (typeof h === "number" && h < maxHeight) {
        top.setPermutation(top.permutation.withState("height", h + 1));
      }
      return;
    }
    if (!canHoldSnow(id)) return;
    const above = top.above();
    if (above && above.isAir) above.setType("minecraft:snow_layer");
  } catch {
    // Ignore
  }
}

function tryThaw(dim, top) {
  try {
    const id = top.typeId;
    if (id === "minecraft:snow_layer") {
      if (isNaturallySnowy(dim, top.location)) return;
      const h = top.permutation.getState("height");
      if (typeof h === "number" && h > 0) top.setPermutation(top.permutation.withState("height", h - 1));
      else top.setType("minecraft:air");
    } else if (id === "minecraft:ice") {
      if (isNaturallySnowy(dim, top.location)) return;
      const below = top.below();
      const isWater = (b) => b?.typeId === "minecraft:water" || b?.typeId === "minecraft:flowing_water";
      const touchesWater = isWater(below) || horizontalNeighbors(top).some(isWater);
      if (touchesWater) top.setType("minecraft:water");
    }
  } catch {
    // Ignore
  }
}

function groundTick() {
  if (!weatherEnabled() || !snowCoverEnabled()) return;
  const { season } = getSeasonInfo();
  const winter = season.id === "winter";
  const snowing = isWinterSnowing(season.id);
  const blizzard = snowing && spell.kind === "thunder";

  let attempts;
  if (winter) attempts = blizzard ? 7 : snowing ? 4 : 1;
  else if (season.id === "spring") attempts = isWet() ? 8 : 5;
  else attempts = 2;

  for (const player of world.getAllPlayers()) {
    try {
      if (!player.isValid || player.dimension.id !== "minecraft:overworld") continue;
      const dim = player.dimension;
      const loc = player.location;
      for (let i = 0; i < attempts; i++) {
        const x = loc.x + (Math.random() - 0.5) * 48;
        const z = loc.z + (Math.random() - 0.5) * 48;
        // Snow settles on the treetops and sifts down to the forest floor
        const top = look(skyTop, dim, x, z);
        const floor = look(belowTrees, dim, x, z);
        for (const surface of top?.y === floor?.y ? [top] : [top, floor]) {
          if (!surface || Math.abs(surface.y - loc.y) > 64) continue;
          if (winter) {
            if (surface.typeId === "minecraft:water") tryFreeze(dim, surface);
            else if (snowing) trySnow(surface, blizzard ? 2 : 1);
          } else {
            tryThaw(dim, surface);
          }
        }
      }
    } catch {
      // Ignore
    }
  }
}

// ---------------------------------------------------------------------------
// Long summer days: the sun crawls slower across the summer sky
// ---------------------------------------------------------------------------
let daylightCarry = 0;
let daylightMode = "abs"; // "abs" (rewind world time), "tod" (fallback), "off"

function rewindDaylight(ticks) {
  const tod = world.getTimeOfDay();
  const day = world.getDay();
  const abs = world.getAbsoluteTime();
  if (daylightMode === "abs") {
    world.setAbsoluteTime(abs - ticks);
    if (world.getDay() === day && Math.abs(world.getTimeOfDay() - (tod - ticks)) <= 2) return;
    world.setAbsoluteTime(abs);
    daylightMode = "tod";
  }
  if (daylightMode === "tod") {
    world.setTimeOfDay(tod - ticks);
    if (world.getDay() !== day) {
      // Never let the stretched summer day disturb the season calendar
      world.setAbsoluteTime(abs);
      world.setTimeOfDay(tod);
      daylightMode = "off";
    }
  }
}

function daylightTick() {
  if (daylightMode === "off") return;
  const { season } = getSeasonInfo();
  if (season.id !== "summer" || !gameRule("doDayLightCycle")) {
    daylightCarry = 0;
    return;
  }
  const pct = Math.max(100, Math.min(300, Number(getPackSetting(`${NS}:summer_day_length`, 150)) || 150));
  if (pct <= 100) return;
  let tod;
  try {
    tod = world.getTimeOfDay();
  } catch {
    return;
  }
  // Only while the sun is up and well inside the day, so the day counter never changes.
  if (tod < 300 || tod > 11700) return;
  daylightCarry += DAYLIGHT_INTERVAL * (1 - 100 / pct);
  const rewind = Math.floor(daylightCarry);
  if (rewind <= 0) return;
  daylightCarry -= rewind;
  try {
    rewindDaylight(rewind);
  } catch {
    daylightMode = "off";
  }
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------
export function initSeasonWeather() {
  initWeatherDirector();

  world.afterEvents.playerLeave.subscribe((ev) => {
    fogState.delete(ev.playerId);
    lastGustSound.delete(ev.playerId);
  });
  world.afterEvents.playerSpawn.subscribe((ev) => {
    // Re-sync fog after respawn / rejoin
    fogState.delete(ev.player.id);
  });

  system.runInterval(atmosphereTick, FX_INTERVAL);
  system.runInterval(groundTick, 20);
  system.runInterval(daylightTick, DAYLIGHT_INTERVAL);
}
