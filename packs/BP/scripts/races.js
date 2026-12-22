import { world, system, Difficulty, EntityDamageCause, GameMode, ItemStack } from "@minecraft/server";
import { ActionFormData } from "@minecraft/server-ui";
import { NS } from "./seasons.js";
import { RACE_STRONGHOLDS } from "./race_sites.js";

// ============================================================================
// Races of the Realm: stronghold garrisons, named boss guardians, the races'
// special abilities and the codex chapter.
//
// Every race stronghold (tools/gen_race_strongholds.py) carries invisible
// race_marker entities named "lmrace:<race>:<count>", "lmboss:<race>" or
// "lmsite:<race>". Site markers are recorded the moment the stronghold
// generates; garrison and boss markers wake when a player comes near, so the
// defenders appear in a loaded, ticking area instead of at the edge of the map.
// ============================================================================

const MARKER_ID = `${NS}:race_marker`;
const GARRISON_EVENT = `${NS}:become_garrison`;
const GUARDIAN_EVENT = `${NS}:become_guardian`; // boss bar with the guardian's own name
const SITES_PROP = `${NS}:race_strongholds_v1`;
const VISITED_PROP = `${NS}:race_visited_v1`;
const BOSS_PROP = `${NS}:race_boss`;
const SITE_KEY_PROP = `${NS}:race_site`;
const GARRISON_TAG = "lm_race_garrison";
const WRONGED_TAG = "lm_wronged_"; // + race, on players: that people attacks them (protect_behavior() in tools/gen_races.py)
const ANGER_TICKS = 600; // after the last blow
const BOSS_TAG = "lm_race_boss";
const ENRAGED_TAG = "lm_race_enraged";

const WAKE_RANGE = 56; // garrison markers wake inside this radius around a player
const DISCOVER_RANGE = 40; // entering this radius of a stronghold "visits" it
const ABILITY_RANGE = 24; // race abilities only run near players
const MAX_SITES = 300;
const LONG_EFFECT = 20000000; // ticks: effectively permanent

const id = (race) => `${NS}:${race}`;

// ---------------------------------------------------------------------------
// Race lore for the codex, discovery titles and ability notes
// ---------------------------------------------------------------------------
export const RACE_INFO = {
  goblin: {
    name: "Goblins",
    color: "§2",
    attitude: "Hostile",
    lands: "Every land after dark and every cave. Warrens stand in forests, taigas, plains and birch woods",
    lore: "Cackling green raiders who hunt in packs of warriors and archers. Battleaxes bite deep into their orcish hides.",
    ability: "War Horn: a wounded goblin may blow its horn and whip the nearby pack into a frenzy (Speed and Strength).",
    drops: "String, gunpowder, bones, arrows, iron, copper and the odd emerald.",
    arrival: "War-drums thud beneath the mound...",
  },
  dark_elf: {
    name: "Dark Elves",
    color: "§5",
    attitude: "Hostile",
    lands: "Forests, taigas and frozen plains by night, and deep caves. Citadels stand in dark, pale and dappled woods and taigas",
    lore: "Violet-eyed assassins and sorceresses. Their blades and shadow bolts leave you blind and weak.",
    ability: "Shadow Step: assassins vanish and reappear right behind you, sorceresses slip away to cast again.",
    drops: "Ender Pearls, Shadow Essence, obsidian, amethyst and diamonds.",
    arrival: "Violet witchfire burns on the spires.",
  },
  high_elf: {
    name: "High Elves",
    color: "§e",
    attitude: "Friendly, until wronged",
    lands: "Plains, meadows, cherry groves, birch and flower forests",
    lore: "Noble archers and wardens in white and gold. They shoot monsters on sight and trade enchanted books, lapis, golden apples and even a Citrine Sun Staff.",
    ability: "Elven Blessing: a calm High Elf heals a badly wounded adventurer with Regeneration.",
    drops: "Lapis, books and golden apples. The Spire's vaults hold Eyes of Ender and arcane staves.",
    arrival: "Silver horns announce your arrival.",
  },
  wood_elf: {
    name: "Wood Elves",
    color: "§a",
    attitude: "Friendly, until wronged",
    lands: "Forests, birch woods, jungles and taigas",
    lore: "Rangers of the great trees who guard the woods against monsters and trade bows, arrows and saplings.",
    ability: "Woodland Stride: a calm Wood Elf shows you the hidden paths (Speed).",
    drops: "Arrows, leather, apples and bows. Canopy chests hide Ender Pearls.",
    arrival: "Watchful eyes peer down from the canopy.",
  },
  druid: {
    name: "Druids",
    color: "§2",
    attitude: "Friendly, until wronged",
    lands: "Forests, flower forests, meadows, taigas and swamps",
    lore: "Keepers of the old stones who trade seasonal seeds and tend the folk of the realm.",
    ability: "Healing Grove and Entangling Roots: druids mend wounded allies and root anyone who attacks them.",
    drops: "Bone meal, seeds, glow berries and slime. Their barrows hold pearls and golden apples.",
    arrival: "The standing stones hum with old magic.",
  },
  vampire: {
    name: "Vampires",
    color: "§4",
    attitude: "Hostile",
    lands: "Every land but the deserts by night. Manors stand in dark forests, taigas, pale gardens and mountains",
    lore: "Pale nobles who burn in sunlight. Their touch brings Weakness.",
    ability: "Life Drain (every bite heals them), Night Hunger (stronger after dusk) and Mist Form (they vanish when badly hurt).",
    drops: "Ender Pearls, Shadow Essence, gold, ghast tears and rare Totems of Undying.",
    arrival: "The manor's windows glow blood-red.",
  },
  centaur: {
    name: "Centaurs",
    color: "§6",
    attitude: "Friendly, until wronged",
    lands: "Plains, savannas and meadows",
    lore: "Proud outrider archers of the open grasslands. They trade saddles, horse armour and bronze gear.",
    ability: "Outriders: swift, hard-hitting archers that ride down monsters and anyone who wrongs them.",
    drops: "Arrows, leather, wheat, saddles and leads.",
    arrival: "Hoofbeats circle the striped pavilions.",
  },
  minotaur: {
    name: "Minotaurs",
    color: "§c",
    attitude: "Hostile",
    lands: "Savannas, badlands, plains and hills. Labyrinths also lie in deserts",
    lore: "Towering bull-headed berserkers. Asterion, Lord of the Labyrinth, waits at the heart of the maze.",
    ability: "Bull Charge: it lowers its horns and rams you across the room. Dodge, and it may stun itself on a wall!",
    drops: "Diamonds, gold, iron, beef and leather.",
    arrival: "Something huge snorts inside the maze.",
  },
  gargoyle: {
    name: "Living Gargoyles",
    color: "§7",
    attitude: "Hostile",
    lands: "Mountains, hills, badlands and caves. Cathedrals also stand in meadows and dark forests",
    lore: "Statues by day, winged hunters by night. A petrified gargoyle shrugs off most blows.",
    ability: "Stone Skin and Dive: tough as rock while petrified, and at night it dives on prey from above.",
    drops: "Obsidian, flint, quartz, amethyst and diamonds. The cathedral hides Flint and Steel.",
    arrival: "Stone wings shift on the broken spire.",
  },
  giant_snake: {
    name: "Giant Serpents",
    color: "§a",
    attitude: "Hostile",
    lands: "Jungles, swamps, mangroves, savannas and deserts",
    lore: "Pythons, cobras, vipers and ancient serpents, each with its own venom or crushing bite.",
    ability: "Constrict: a serpent's bite can coil around you and hold you in place.",
    drops: "Leather, spider eyes, slime, string and emeralds.",
    arrival: "Scales whisper across the temple stones.",
  },
  harpy: {
    name: "Harpies",
    color: "§9",
    attitude: "Hostile",
    lands: "Mountains, hills, stony peaks and meadows",
    lore: "Shrieking winged hunters that nest on stone pinnacles.",
    ability: "Screech and Swoop: a piercing cry that saps your strength, then a diving strike from above.",
    drops: "Feathers, phantom membrane and gold.",
    arrival: "Shrieks echo between the pinnacles.",
  },
  treant: {
    name: "Treants",
    color: "§2",
    attitude: "Friendly, but protective",
    lands: "Forests, dark forests, taigas, jungles and cherry groves",
    lore: "Walking trees that guard the old groves. Eldroot the Heartwood rules the Heartgrove.",
    ability: "Grove Wrath: fell trees near a treant and it warns you once... then it roots you and slams you away.",
    drops: "Logs, saplings, apples and golden apples.",
    arrival: "The ancient grove is listening.",
  },
  dartatzal: {
    name: "Dartatzal",
    color: "§c",
    attitude: "Hostile",
    lands: "The Nether: wastes, basalt deltas, soul sand valleys and crimson forests",
    lore: "Scaled dragon-folk blademasters who rule forge-citadels of blackstone and magma.",
    ability: "Dragonfire: they breathe a fan of fireballs, and fight harder when wounded (Ember Rage).",
    drops: "Blaze Rods, Ember Scales, blaze powder, magma cream and netherite scrap.",
    arrival: "Forge-fires roar inside the dragon-folk citadel.",
  },
  neanae: {
    name: "Neanae",
    color: "§d",
    attitude: "Friendly, until wronged",
    lands: "The Nether: crimson and warped forests and nether wastes",
    lore: "Horned, tailed people with skin of every colour. Their spear-wardens hunt Dartatzal and hoglins and trade Nether goods.",
    ability: "Flame Ward: a calm Neanae smothers your flames and grants Fire Resistance.",
    drops: "Gold, quartz, nether wart and glowstone. Temple chests hold Blaze Rods.",
    arrival: "Horned wardens tend the patchwork temple.",
  },
  frost_wyrm: {
    name: "Frost Wyrm",
    color: "§b",
    attitude: "Boss",
    lands: "Frozen and jagged peaks, snowy slopes, ice plains and groves",
    lore: "A great white dragon coiled inside a crown of ice spikes.",
    ability: "Frost Breath and Frost Nova: freezing blasts that slow everything nearby. It enrages at half health.",
    drops: "Wyrm Heart, Eyes of Ender, diamonds and Dragon Scales.",
    arrival: "Frost crackles on the dragon's breath.",
  },
  void_drake: {
    name: "Void Drake",
    color: "§5",
    attitude: "Boss",
    lands: "Stony and jagged peaks, hills and badlands, on a floating island",
    lore: "A violet drake that blinks through space around its floating island and portal ring.",
    ability: "Void Orbs, Void Pull (it lifts you into the air and lets you fall) and Blink: it folds through space to strike from a new side.",
    drops: "Wyrm Heart, Eyes of Ender, Ender Pearls, obsidian and crying obsidian.",
    arrival: "The island hums with void energy.",
  },
  infernal_wyrm: {
    name: "Infernal Wyrm",
    color: "§6",
    attitude: "Boss",
    lands: "The Nether: basalt deltas, soul sand valleys and nether wastes",
    lore: "The greatest wyrm of all, brooding in a lava-filled volcanic caldera.",
    ability: "Infernal Fireballs and Eruption: it rains fire from the sky and sets the air ablaze.",
    drops: "Wyrm Heart, Eyes of Ender, Blaze Rods, netherite scrap and gold blocks.",
    arrival: "The caldera rumbles with a great beast's breath.",
  },
};

const RACE_ORDER = [
  "goblin", "dark_elf", "high_elf", "wood_elf", "druid", "vampire", "centaur", "minotaur", "gargoyle",
  "giant_snake", "harpy", "treant", "dartatzal", "neanae", "frost_wyrm", "void_drake", "infernal_wyrm",
];

// Named guardians, woken by "lmboss" markers
const BOSSES = {
  minotaur: {
    name: "Asterion, Lord of the Labyrinth",
    color: "§c",
    subtitle: "§7The Labyrinth Lord lowers his horns!",
    sound: "mob.ravager.roar",
    boost: 9, // health_boost amplifier: +4 HP per level
    resist: false,
    bonus: [["minecraft:diamond", 3], ["minecraft:golden_apple", 1], ["minecraft:experience_bottle", 6]],
  },
  treant: {
    name: "Eldroot the Heartwood",
    color: "§2",
    subtitle: "§7The eldest treant watches over the Heartgrove.",
    sound: "mob.creaking.activate",
    boost: 9,
    resist: true,
    bonus: [["minecraft:golden_apple", 2], ["minecraft:oak_sapling", 4], ["minecraft:experience_bottle", 4]],
  },
  frost_wyrm: {
    name: "Hrimfang the Frost Wyrm",
    color: "§b",
    subtitle: "§7The air turns to ice around you!",
    sound: "mob.enderdragon.growl",
    boost: 14,
    resist: true,
    bonus: [["minecraft:ender_eye", 2], ["minecraft:diamond", 2], ["minecraft:experience_bottle", 10]],
  },
  void_drake: {
    name: "Nyxareth the Void Drake",
    color: "§5",
    subtitle: "§7Space folds around the floating sanctum!",
    sound: "mob.enderdragon.growl",
    boost: 14,
    resist: true,
    bonus: [["minecraft:ender_eye", 3], ["minecraft:ender_pearl", 4], ["minecraft:experience_bottle", 10]],
  },
  infernal_wyrm: {
    name: "Pyraxis the Infernal Wyrm",
    color: "§6",
    subtitle: "§7The caldera erupts!",
    sound: "mob.enderdragon.growl",
    boost: 14,
    resist: true,
    bonus: [["minecraft:ender_eye", 2], ["minecraft:blaze_rod", 4], ["minecraft:experience_bottle", 10]],
  },
};

const FRIENDLY_TYPES = new Set(
  ["high_elf", "wood_elf", "druid", "centaur", "treant", "neanae"].map(id)
);
const HOSTILE_RACES = new Set(RACE_ORDER.filter((race) => !FRIENDLY_TYPES.has(id(race))));
const RACE_PROJECTILES = new Set(
  ["shadow_bolt", "thorn_bolt", "frost_breath", "void_orb", "ember_breath"].map(id)
);
const LOG_RE = /(_log|_wood)$/;
const PASSABLE_RE =
  /(short_grass|tall_grass|fern|flower|tulip|orchid|allium|bluet|daisy|poppy|dandelion|lily_of_the_valley|torchflower|snow_layer|vine|deadbush|sapling|carpet|leaf_litter|pink_petals|wildflowers|glow_lichen|dry_grass)$/;

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------
function dimKey(dim) {
  const did = dim?.id;
  if (did === "minecraft:overworld") return "overworld";
  if (did === "minecraft:nether") return "nether";
  return undefined;
}

function hdist(a, b) {
  return Math.hypot(a.x - b.x, a.z - b.z);
}

function dist3(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
}

function towards(from, to) {
  const dx = to.x - from.x;
  const dz = to.z - from.z;
  const l = Math.hypot(dx, dz) || 1;
  return { x: dx / l, z: dz / l };
}

function fx(dim, particle, loc) {
  try {
    dim.spawnParticle(particle, loc);
  } catch {
    // Outside the world or unloaded
  }
}

function ring(dim, particle, center, radius, points, dy = 0.3) {
  for (let i = 0; i < points; i++) {
    const a = (i / points) * Math.PI * 2;
    fx(dim, particle, { x: center.x + Math.cos(a) * radius, y: center.y + dy, z: center.z + Math.sin(a) * radius });
  }
}

function sfx(dim, sound, loc, volume = 1, pitch = 1) {
  try {
    dim.playSound(sound, loc, { volume, pitch });
  } catch {
    // Ignore
  }
}

function actionBar(player, text) {
  try {
    player.onScreenDisplay.setActionBar(text);
  } catch {
    // Ignore
  }
}

function inPlay(player) {
  try {
    const mode = player.getGameMode();
    return mode !== GameMode.Creative && mode !== GameMode.Spectator;
  } catch {
    return false;
  }
}

function effect(entity, type, ticks, amplifier = 0, showParticles = true) {
  try {
    entity.addEffect(type, ticks, { amplifier, showParticles });
  } catch {
    // Ignore
  }
}

function healthOf(entity) {
  try {
    return entity.getComponent("minecraft:health");
  } catch {
    return undefined;
  }
}

function isPeaceful() {
  try {
    return world.getDifficulty() === Difficulty.Peaceful;
  } catch {
    return false;
  }
}

function isDaylight() {
  const t = world.getTimeOfDay();
  return t < 12500 || t > 23500;
}

function passable(block) {
  if (!block) return false;
  return block.isAir || PASSABLE_RE.test(block.typeId);
}

function standable(dim, x, y, z) {
  try {
    const feet = dim.getBlock({ x, y, z });
    const head = dim.getBlock({ x, y: y + 1, z });
    const floor = dim.getBlock({ x, y: y - 1, z });
    return passable(feet) && passable(head) && floor && !floor.isAir && !floor.isLiquid && !passable(floor);
  } catch {
    return false;
  }
}

/** A free standing spot at (x, ~y, z), trying one block up and down. */
function standSpot(dim, x, y, z) {
  const bx = Math.floor(x);
  const bz = Math.floor(z);
  const by = Math.floor(y);
  for (const dy of [0, 1, -1]) {
    if (standable(dim, bx, by + dy, bz)) return { x: bx + 0.5, y: by + dy, z: bz + 0.5 };
  }
  return undefined;
}

// Offsets around a post, nearest first
const NEARBY = [];
for (let x = -4; x <= 4; x++) for (let z = -4; z <= 4; z++) for (let y = -2; y <= 3; y++) NEARBY.push([x, y, z]);
NEARBY.sort((a, b) => a[0] ** 2 + a[2] ** 2 + 3 * a[1] ** 2 - (b[0] ** 2 + b[2] ** 2 + 3 * b[1] ** 2));

/** True when a body reaching `side` blocks around (x, z) and `tall` blocks up stands free on solid ground. */
function roomy(dim, x, y, z, side, tall) {
  try {
    if (!standable(dim, x, y, z)) return false;
    for (let dx = -side; dx <= side; dx++)
      for (let dz = -side; dz <= side; dz++)
        for (let dy = 0; dy < tall; dy++) if (!passable(dim.getBlock({ x: x + dx, y: y + dy, z: z + dz }))) return false;
    return true;
  } catch {
    return false;
  }
}

/** Steps a freshly woken mob out of any wall, tree or hoard its body would be stuck in. */
function giveRoom(mob) {
  try {
    const { extent } = mob.getAABB();
    const side = Math.ceil(extent.x - 0.5);
    const tall = Math.ceil(extent.y * 2 - 0.2);
    const [bx, by, bz] = [Math.floor(mob.location.x), Math.floor(mob.location.y), Math.floor(mob.location.z)];
    for (const [dx, dy, dz] of NEARBY) {
      if (!roomy(mob.dimension, bx + dx, by + dy, bz + dz, side, tall)) continue;
      if (dx || dy || dz) mob.teleport({ x: bx + dx + 0.5, y: by + dy, z: bz + dz + 0.5 });
      return;
    }
  } catch {
    // Not loaded yet: it stays at its post
  }
}

function canSee(mob, player) {
  try {
    const from = mob.getHeadLocation();
    const to = player.getHeadLocation();
    const d = { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z };
    const len = Math.hypot(d.x, d.y, d.z);
    if (len < 1.5) return true;
    const dir = { x: d.x / len, y: d.y / len, z: d.z / len };
    const hit = mob.dimension.getBlockFromRay(from, dir, {
      maxDistance: len,
      includeLiquidBlocks: false,
      includePassableBlocks: false,
    });
    return !hit;
  } catch {
    return false;
  }
}

// Per-entity ability cooldowns. A mob seen for the first time waits a moment
// before its first ability, so a whole garrison never acts on the same tick.
const cooldowns = new Map();

function ready(entity, key, now) {
  const k = `${entity.id}|${key}`;
  const t = cooldowns.get(k);
  if (t === undefined) {
    cooldowns.set(k, now + 30 + Math.floor(Math.random() * 60));
    return false;
  }
  return now >= t;
}

function cool(entity, key, now, ticks) {
  cooldowns.set(`${entity.id}|${key}`, now + ticks + Math.floor(Math.random() * ticks * 0.3));
}

/** Player-side cooldowns (blessings) fire straight away the first time. */
function playerReady(player, key, now) {
  const t = cooldowns.get(`${player.id}|${key}`);
  return t === undefined || now >= t;
}

// ---------------------------------------------------------------------------
// Stronghold registry (world dynamic property) and per-player visits
// ---------------------------------------------------------------------------
let sites = []; // { r: race, d: "overworld" | "nether", x, y, z, v: visited, c: conquered }
const visitedCache = new Map(); // player.id -> Set of site keys

function siteKey(s) {
  return `${s.r}@${s.d}:${s.x},${s.z}`;
}

function loadSites() {
  const raw = world.getDynamicProperty(SITES_PROP);
  if (typeof raw !== "string" || raw.length === 0) return;
  try {
    const list = JSON.parse(raw);
    if (Array.isArray(list)) {
      sites = list.filter((s) => s && RACE_INFO[s.r] && (s.d === "overworld" || s.d === "nether"));
    }
  } catch {
    sites = [];
  }
}

function saveSites() {
  let out = sites.slice(-MAX_SITES);
  sites = out;
  try {
    world.setDynamicProperty(SITES_PROP, JSON.stringify(out));
  } catch {
    out = out.slice(-Math.floor(MAX_SITES / 2));
    sites = out;
    try {
      world.setDynamicProperty(SITES_PROP, JSON.stringify(out));
    } catch {
      // Ignore
    }
  }
}

function nearestSite(race, dk, loc, radius) {
  let best;
  let bestD = radius;
  for (const s of sites) {
    if (s.d !== dk || (race && s.r !== race)) continue;
    const d = hdist(s, loc);
    if (d <= bestD) {
      best = s;
      bestD = d;
    }
  }
  return best;
}

function registerSite(race, dk, loc) {
  const existing = nearestSite(race, dk, loc, 48);
  if (existing) return existing;
  const site = { r: race, d: dk, x: Math.round(loc.x), y: Math.round(loc.y), z: Math.round(loc.z), v: 0, c: 0 };
  sites.push(site);
  saveSites();
  return site;
}

function markConquered(key) {
  for (const s of sites) {
    if (siteKey(s) === key) {
      s.c = 1;
      saveSites();
      return;
    }
  }
}

function getVisited(player) {
  let set = visitedCache.get(player.id);
  if (set) return set;
  set = new Set();
  try {
    const raw = player.getDynamicProperty(VISITED_PROP);
    if (typeof raw === "string") for (const k of JSON.parse(raw)) set.add(k);
  } catch {
    // Start fresh
  }
  visitedCache.set(player.id, set);
  return set;
}

function saveVisited(player, set) {
  try {
    player.setDynamicProperty(VISITED_PROP, JSON.stringify(Array.from(set).slice(-200)));
  } catch {
    // Ignore
  }
}

/** True when a recorded race stronghold lies within `radius` blocks (overworld). */
export function isNearRaceStronghold(location, radius = 64) {
  return Boolean(nearestSite(undefined, "overworld", location, radius));
}

/** Nearest known stronghold of each race in a dimension, closest first. */
export function getNearestRaceStrongholds(location, dimensionId, maxDist = 6000) {
  const dk = dimKey({ id: dimensionId });
  const best = new Map();
  for (const s of sites) {
    if (s.d !== dk) continue;
    const dist = Math.round(hdist(s, location));
    if (dist > maxDist) continue;
    const cur = best.get(s.r);
    if (!cur || dist < cur.dist) {
      best.set(s.r, {
        race: s.r,
        label: RACE_STRONGHOLDS[s.r]?.title ?? RACE_INFO[s.r].name,
        color: RACE_INFO[s.r].color,
        x: s.x,
        z: s.z,
        dist,
        status: s.c ? "§6[Conquered]" : s.v ? "§a[Visited]" : "§7[Rumoured]",
      });
    }
  }
  return Array.from(best.values()).sort((a, b) => a.dist - b.dist);
}

function bearing(from, to) {
  const angle = (Math.atan2(to.z - from.z, to.x - from.x) * 180) / Math.PI;
  const dirs = ["E", "SE", "S", "SW", "W", "NW", "N", "NE"];
  return dirs[Math.round(((angle + 360) % 360) / 45) % 8];
}

/** Wayfinder lines for the race strongholds in the player's dimension. */
export function describeRaceStrongholds(player, limit = 8) {
  const list = getNearestRaceStrongholds(player.location, player.dimension.id).slice(0, limit);
  return list.map(
    (s) =>
      `${s.color}${s.label}§7: §f~${s.dist}m ${bearing(player.location, s)} §8(X:${s.x}, Z:${s.z}) ${s.status}`
  );
}

// ---------------------------------------------------------------------------
// Markers: sites, garrisons and bosses
// ---------------------------------------------------------------------------
function parseMarker(name) {
  const parts = (name ?? "").split(":");
  const race = parts[1];
  if (!RACE_INFO[race]) return undefined;
  if (parts[0] === "lmsite") return { kind: "site", race };
  if (parts[0] === "lmboss") return { kind: "boss", race };
  if (parts[0] === "lmrace") {
    const n = parseInt(parts[2], 10);
    return { kind: "garrison", race, count: Math.max(1, Math.min(4, Number.isFinite(n) ? n : 1)) };
  }
  return undefined;
}

function safeRemove(entity) {
  try {
    if (entity.isValid) entity.remove();
  } catch {
    // Already gone
  }
}

const SPREAD = [
  [1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1], [2, 0], [0, 2], [-2, 0], [0, -2],
];

function spreadSpot(dim, base, i) {
  for (let k = 0; k < SPREAD.length; k++) {
    const [ox, oz] = SPREAD[(i * 3 + k) % SPREAD.length];
    const spot = standSpot(dim, base.x + ox, base.y, base.z + oz);
    if (spot) return spot;
  }
  return base;
}

function enlist(mob) {
  try {
    mob.triggerEvent(GARRISON_EVENT);
    mob.addTag(GARRISON_TAG);
  } catch {
    // Ignore
  }
  // Run the garrison event again once the spawn event has surely settled
  system.runTimeout(() => {
    try {
      if (mob.isValid) mob.triggerEvent(GARRISON_EVENT);
    } catch {
      // Ignore
    }
  }, 4);
}

function spawnGarrison(marker, race, count) {
  const dim = marker.dimension;
  const base = marker.location;
  for (let i = 0; i < count; i++) {
    const loc = i === 0 ? base : spreadSpot(dim, base, i);
    try {
      const mob = dim.spawnEntity(id(race), loc, { initialPersistence: true });
      giveRoom(mob);
      enlist(mob);
    } catch {
      // Spawn refused (unloaded chunk): the marker is gone either way
    }
  }
}

function spawnBoss(marker, race) {
  const b = BOSSES[race];
  if (!b) {
    spawnGarrison(marker, race, 1);
    return;
  }
  const dim = marker.dimension;
  let boss;
  try {
    boss = dim.spawnEntity(id(race), marker.location, { initialPersistence: true });
  } catch {
    return;
  }
  giveRoom(boss);
  enlist(boss);
  try {
    if (HOSTILE_RACES.has(race)) boss.triggerEvent(GUARDIAN_EVENT);
    boss.nameTag = b.name;
    boss.addTag(BOSS_TAG);
    boss.setDynamicProperty(BOSS_PROP, race);
    const site = nearestSite(race, dimKey(dim), marker.location, 80);
    if (site) boss.setDynamicProperty(SITE_KEY_PROP, siteKey(site));
    boss.addEffect("health_boost", LONG_EFFECT, { amplifier: b.boost, showParticles: false });
    if (b.resist) boss.addEffect("resistance", LONG_EFFECT, { amplifier: 0, showParticles: false });
  } catch {
    // Ignore
  }
  system.runTimeout(() => {
    try {
      if (boss.isValid) healthOf(boss)?.resetToMaxValue();
    } catch {
      // Ignore
    }
  }, 2);
}

function exposedToSky(entity) {
  try {
    const loc = entity.location;
    const top = entity.dimension.getTopmostBlock({ x: Math.floor(loc.x), z: Math.floor(loc.z) });
    return !top || top.location.y < Math.floor(loc.y);
  } catch {
    return false;
  }
}

/** Handles one marker; returns true when it spawned something. */
function handleMarker(marker) {
  if (!marker.isValid) return false;
  const info = parseMarker(marker.nameTag);
  const dk = dimKey(marker.dimension);
  if (!info || !dk) {
    safeRemove(marker);
    return false;
  }
  if (info.kind === "site") {
    registerSite(info.race, dk, marker.location);
    safeRemove(marker);
    return false;
  }
  // In Peaceful the hostile garrisons sleep on until the difficulty is raised
  if (HOSTILE_RACES.has(info.race) && isPeaceful()) return false;
  // Vampires posted outdoors wait for nightfall rather than burning on arrival
  if (info.race === "vampire" && isDaylight() && exposedToSky(marker)) return false;
  if (info.kind === "boss") spawnBoss(marker, info.race);
  else spawnGarrison(marker, info.race, info.count);
  safeRemove(marker);
  return true;
}

function discoverSites(player) {
  const dk = dimKey(player.dimension);
  if (!dk) return;
  const loc = player.location;
  for (const s of sites) {
    if (s.d !== dk || Math.abs(s.x - loc.x) > DISCOVER_RANGE || Math.abs(s.z - loc.z) > DISCOVER_RANGE) continue;
    if (hdist(s, loc) > DISCOVER_RANGE) continue;
    if (!s.v) {
      s.v = 1;
      saveSites();
    }
    const key = siteKey(s);
    const visited = getVisited(player);
    if (visited.has(key)) continue;
    visited.add(key);
    saveVisited(player, visited);

    const info = RACE_INFO[s.r];
    try {
      player.onScreenDisplay.setTitle(`${info.color}${RACE_STRONGHOLDS[s.r]?.title ?? info.name}`, {
        subtitle: `§7${info.arrival}`,
        fadeInDuration: 10,
        stayDuration: 70,
        fadeOutDuration: 20,
      });
      if (info.attitude === "Boss") player.playSound("mob.enderdragon.growl", { volume: 0.5, pitch: 0.8 });
      else if (info.attitude === "Hostile") player.playSound("block.bell.hit", { volume: 0.8, pitch: 0.5 });
      else player.playSound("note.chime", { volume: 0.8, pitch: 0.8 });
    } catch {
      // Ignore
    }
  }
}

/** Records every loaded stronghold site marker, wherever the players are. */
function sweepSiteMarkers() {
  for (const dimId of ["minecraft:overworld", "minecraft:nether"]) {
    let markers;
    try {
      markers = world.getDimension(dimId).getEntities({ type: MARKER_ID });
    } catch {
      continue;
    }
    for (const m of markers) {
      const info = parseMarker(m.nameTag);
      if (info?.kind === "site") handleMarker(m);
    }
  }
}

/**
 * Peaceful difficulty: hostile races vanish like vanilla monsters do. Garrison members
 * and guardians leave a marker behind, so the stronghold wakes again on Easy or above.
 */
function peacefulTick() {
  if (!isPeaceful()) return;
  for (const dimId of ["minecraft:overworld", "minecraft:nether"]) {
    let mobs;
    try {
      mobs = world.getDimension(dimId).getEntities({ families: ["monster"] });
    } catch {
      continue;
    }
    for (const mob of mobs) {
      const race = mob.typeId.startsWith(`${NS}:`) ? mob.typeId.slice(NS.length + 1) : "";
      if (!HOSTILE_RACES.has(race)) continue;
      try {
        if (mob.hasTag(GARRISON_TAG)) {
          const marker = mob.dimension.spawnEntity(MARKER_ID, mob.location, { initialPersistence: true });
          marker.nameTag = mob.hasTag(BOSS_TAG) ? `lmboss:${race}` : `lmrace:${race}:1`;
        }
      } catch {
        continue; // unloaded: leave it for the next pass
      }
      safeRemove(mob);
    }
  }
}

function wakeTick() {
  let budget = 8;
  for (const player of world.getAllPlayers()) {
    if (!player.isValid) continue;
    let markers = [];
    try {
      markers = player.dimension.getEntities({ type: MARKER_ID, location: player.location, maxDistance: WAKE_RANGE });
    } catch {
      continue;
    }
    for (const m of markers) {
      if (budget <= 0) break;
      if (handleMarker(m)) budget--;
    }
    discoverSites(player);
  }
}

// ---------------------------------------------------------------------------
// Quarrels with the friendly peoples. Strike one and every one of them in sight turns on
// you, because their entity files hunt players who carry the people's WRONGED_TAG. Half a
// minute after the last blow, or when you die, the tag comes off and all is forgiven.
// ---------------------------------------------------------------------------
const quarrels = new Map(); // `${player.id}|${typeId}` -> tick at which it ends

const wrongedTag = (typeId) => WRONGED_TAG + typeId.slice(NS.length + 1);

function markAngry(mob, player, now) {
  player.addTag(wrongedTag(mob.typeId));
  quarrels.set(`${player.id}|${mob.typeId}`, now + ANGER_TICKS);
}

function angryAt(mob, player) {
  return player.hasTag(wrongedTag(mob.typeId));
}

function calmTick() {
  const now = system.currentTick;
  for (const [key, end] of quarrels) if (end <= now) quarrels.delete(key);
  for (const player of world.getAllPlayers()) {
    for (const typeId of FRIENDLY_TYPES) {
      if (!quarrels.has(`${player.id}|${typeId}`)) player.removeTag(wrongedTag(typeId));
    }
  }
}

function onPlayerDeath(ev) {
  for (const typeId of FRIENDLY_TYPES) quarrels.delete(`${ev.deadEntity.id}|${typeId}`);
}

// ---------------------------------------------------------------------------
// Race abilities (run every 10 ticks for race mobs within 24 blocks of a player)
// ---------------------------------------------------------------------------
const charges = new Map(); // minotaur id -> { mob, player, dir, step, last }
const trackedProjectiles = new Map(); // id -> { entity, born }
const seenBosses = new Set(); // `${player.id}|${boss.id}`

function shootAt(mob, projectileId, target, speed, spreadRad = 0, count = 1) {
  const dim = mob.dimension;
  let head;
  try {
    head = mob.getHeadLocation();
  } catch {
    return;
  }
  const tx = target.x - head.x;
  const ty = target.y - head.y;
  const tz = target.z - head.z;
  const l = Math.hypot(tx, ty, tz) || 1;
  for (let i = 0; i < count; i++) {
    const a = count > 1 ? (i - (count - 1) / 2) * spreadRad : 0;
    const dx = (tx / l) * Math.cos(a) - (tz / l) * Math.sin(a);
    const dz = (tx / l) * Math.sin(a) + (tz / l) * Math.cos(a);
    const dy = ty / l;
    try {
      const p = dim.spawnEntity(projectileId, { x: head.x + dx * 1.4, y: head.y + dy * 1.4, z: head.z + dz * 1.4 });
      trackedProjectiles.set(p.id, { entity: p, born: system.currentTick });
      const proj = p.getComponent("minecraft:projectile");
      if (proj) {
        proj.owner = mob;
        proj.shoot({ x: dx * speed, y: dy * speed, z: dz * speed });
      }
    } catch {
      // Ignore
    }
  }
}

/** Assassins step out of the shadows behind you; sorceresses step away to keep casting. */
function darkElf(mob, player, now) {
  const d = hdist(mob.location, player.location);
  let sorceress = false;
  try {
    sorceress = mob.getComponent("minecraft:mark_variant")?.value === 1;
  } catch {
    // Assassin by default
  }
  if (sorceress ? d > 4.5 : d < 4 || d > 14) return;
  if (Math.abs(mob.location.y - player.location.y) > 4 || !ready(mob, "step", now)) return;
  cool(mob, "step", now, sorceress ? 140 : 180);
  const dim = mob.dimension;
  const at = player.location;
  let spot;
  if (sorceress) {
    const away = towards(at, mob.location);
    for (let tries = 0; tries < 8 && !spot; tries++) {
      const a = Math.atan2(away.z, away.x) + (Math.random() - 0.5) * 2.2;
      const r = 8 + Math.random() * 3;
      spot = standSpot(dim, at.x + Math.cos(a) * r, at.y, at.z + Math.sin(a) * r);
    }
  } else {
    const view = player.getViewDirection();
    const vl = Math.hypot(view.x, view.z) || 1;
    spot = standSpot(dim, at.x - (view.x / vl) * 2, at.y, at.z - (view.z / vl) * 2);
  }
  if (!spot) return;
  fx(dim, "minecraft:mob_portal", mob.location);
  fx(dim, "minecraft:witchspell_emitter", mob.location);
  mob.teleport(spot, { facingLocation: player.getHeadLocation() });
  fx(dim, "minecraft:mob_portal", spot);
  sfx(dim, "mob.endermen.portal", spot, 0.8, 0.7);
  if (!sorceress) actionBar(player, "§5A dark elf steps out of the shadows behind you!");
}

function vampire(mob, player, now) {
  if (isDaylight() && mob.dimension.id === "minecraft:overworld") return;
  if (!ready(mob, "hunger", now)) return;
  cool(mob, "hunger", now, 200);
  effect(mob, "strength", 240, 0, false);
  effect(mob, "speed", 240, 0, false);
}

function druid(mob, player, now) {
  const dim = mob.dimension;
  if (ready(mob, "heal", now)) {
    cool(mob, "heal", now, 120);
    let healed = false;
    try {
      for (const ally of dim.getEntities({ location: mob.location, maxDistance: 10, families: ["realm_folk"] })) {
        const hp = healthOf(ally);
        if (!hp || hp.currentValue >= hp.effectiveMax * 0.75) continue;
        effect(ally, "regeneration", 80, 1);
        fx(dim, "minecraft:villager_happy", { x: ally.location.x, y: ally.location.y + 1.4, z: ally.location.z });
        healed = true;
      }
    } catch {
      // Ignore
    }
    if (healed) {
      fx(dim, "minecraft:crop_growth_emitter", mob.location);
      sfx(dim, "item.bone_meal.use", mob.location, 0.8, 0.9);
    }
  }
  if (angryAt(mob, player) && hdist(mob.location, player.location) < 14 && ready(mob, "roots", now)) {
    cool(mob, "roots", now, 160);
    if (!canSee(mob, player)) return;
    effect(player, "slowness", 50, 3);
    fx(dim, "minecraft:crop_growth_emitter", player.location);
    sfx(dim, "dig.grass", player.location, 1, 0.6);
    actionBar(player, "§2Roots burst from the ground and seize your legs!");
  }
}

function treant(mob, player, now) {
  if (!angryAt(mob, player)) return;
  const dim = mob.dimension;
  const d = hdist(mob.location, player.location);
  if (d < 4.5 && ready(mob, "slam", now)) {
    cool(mob, "slam", now, 120);
    const dir = towards(mob.location, player.location);
    try {
      player.applyDamage(5, { cause: EntityDamageCause.entityAttack, damagingEntity: mob });
      player.applyKnockback({ x: dir.x * 1.6, z: dir.z * 1.6 }, 0.6);
    } catch {
      // Ignore
    }
    effect(player, "slowness", 60, 2);
    fx(dim, "minecraft:knockback_roar_particle", mob.location);
    sfx(dim, "mob.zombie.woodbreak", mob.location, 1, 0.5);
  } else if (d >= 4.5 && d < 14 && ready(mob, "roots", now)) {
    cool(mob, "roots", now, 200);
    if (!canSee(mob, player)) return;
    effect(player, "slowness", 40, 3);
    fx(dim, "minecraft:crop_growth_emitter", player.location);
    sfx(dim, "dig.grass", player.location, 1, 0.5);
    actionBar(player, "§2The treant's roots grip your feet!");
  }
}

function minotaur(mob, player, now) {
  if (charges.has(mob.id)) return;
  const d = hdist(mob.location, player.location);
  if (d < 5 || d > 16 || Math.abs(mob.location.y - player.location.y) > 2.5) return;
  if (!ready(mob, "charge", now)) return;
  cool(mob, "charge", now, 160);
  if (!canSee(mob, player)) return;
  charges.set(mob.id, { mob, player, dir: towards(mob.location, player.location), step: 0 });
  sfx(mob.dimension, "mob.ravager.roar", mob.location, 1.2, 0.8);
  fx(mob.dimension, "minecraft:knockback_roar_particle", mob.location);
  effect(mob, "slowness", 10, 4, false); // paw the ground before the rush
}

function wallAhead(mob, dir) {
  const m = mob.location;
  for (const dy of [0.5, 1.5]) {
    try {
      const b = mob.dimension.getBlock({ x: m.x + dir.x * 1.2, y: m.y + dy, z: m.z + dir.z * 1.2 });
      if (b && !passable(b) && !b.isLiquid) return true;
    } catch {
      // Unloaded
    }
  }
  return false;
}

function chargeTick() {
  if (charges.size === 0) return;
  for (const [mid, c] of charges) {
    try {
      if (!c.mob.isValid || !c.player.isValid || c.mob.dimension.id !== c.player.dimension.id) {
        charges.delete(mid);
        continue;
      }
      c.step++;
      if (c.step <= 5) continue; // 10-tick wind-up
      const m = c.mob.location;
      const p = c.player.location;

      if (hdist(m, p) < 2.3 && Math.abs(p.y - m.y) < 2.5) {
        const dmg = c.mob.hasTag(BOSS_TAG) ? 13 : 9;
        c.player.applyDamage(dmg, { cause: EntityDamageCause.entityAttack, damagingEntity: c.mob });
        c.player.applyKnockback({ x: c.dir.x * 2.2, z: c.dir.z * 2.2 }, 0.55);
        sfx(c.mob.dimension, "mob.goat.ram_impact", p, 1.2, 0.7);
        fx(c.mob.dimension, "minecraft:critical_hit_emitter", { x: p.x, y: p.y + 1, z: p.z });
        charges.delete(mid);
        continue;
      }
      // After a few strides, a sudden stop against a wall leaves it dazed for a few seconds
      const stride = c.last ? hdist(m, c.last) : 1;
      c.last = { x: m.x, z: m.z };
      if (c.step > 9 && stride < 0.15 && wallAhead(c.mob, c.dir)) {
        effect(c.mob, "slowness", 60, 6);
        effect(c.mob, "weakness", 60, 1);
        sfx(c.mob.dimension, "mob.ravager.stun", m, 1, 1);
        fx(c.mob.dimension, "minecraft:critical_hit_emitter", { x: m.x, y: m.y + 3, z: m.z });
        actionBar(c.player, "§6The minotaur slams into the wall, dazed!");
        charges.delete(mid);
        continue;
      }
      if (c.step > 23) {
        charges.delete(mid);
        continue;
      }
      // Rush on, curving only slightly towards the target
      const t = towards(m, p);
      const nx = c.dir.x * 0.8 + t.x * 0.2;
      const nz = c.dir.z * 0.8 + t.z * 0.2;
      const nl = Math.hypot(nx, nz) || 1;
      c.dir = { x: nx / nl, z: nz / nl };
      c.mob.applyImpulse({ x: c.dir.x * 0.32, y: 0, z: c.dir.z * 0.32 });
    } catch {
      charges.delete(mid);
    }
  }
}

function harpy(mob, player, now) {
  const dim = mob.dimension;
  const d = dist3(mob.location, player.location);
  if (d < 12 && ready(mob, "screech", now)) {
    cool(mob, "screech", now, 240);
    if (canSee(mob, player)) {
      effect(player, "slowness", 80, 0);
      effect(player, "weakness", 80, 0);
      fx(dim, "minecraft:wind_explosion_emitter", mob.location);
      sfx(dim, "mob.goat.ambient.screamer", mob.location, 1.2, 1.5);
      actionBar(player, "§9The harpy's screech rattles your bones!");
    }
  }
  diveAt(mob, player, now, d, 0.9);
}

function diveAt(mob, player, now, d, power) {
  const above = mob.location.y - player.location.y;
  if (above < 3 || d > 16 || !ready(mob, "dive", now)) return;
  cool(mob, "dive", now, 120);
  const dx = player.location.x - mob.location.x;
  const dy = player.location.y + 1 - mob.location.y;
  const dz = player.location.z - mob.location.z;
  const l = Math.hypot(dx, dy, dz) || 1;
  try {
    mob.applyImpulse({ x: (dx / l) * power, y: (dy / l) * power * 0.7, z: (dz / l) * power });
  } catch {
    // Ignore
  }
  sfx(mob.dimension, "mob.phantom.swoop", mob.location, 1, 0.8);
}

function gargoyle(mob, player, now) {
  try {
    if (mob.getProperty(`${NS}:petrified`)) return;
  } catch {
    return;
  }
  diveAt(mob, player, now, dist3(mob.location, player.location), 1.0);
}

function dartatzal(mob, player, now) {
  const d = dist3(mob.location, player.location);
  if (d < 3 || d > 12 || !ready(mob, "breath", now)) return;
  cool(mob, "breath", now, 140);
  if (!canSee(mob, player)) return;
  const t = player.location;
  shootAt(mob, id("ember_breath"), { x: t.x, y: t.y + 1.1, z: t.z }, 1.0, 0.14, 3);
  sfx(mob.dimension, "mob.blaze.shoot", mob.location, 1, 0.7);
  fx(mob.dimension, "minecraft:basic_flame_particle", mob.getHeadLocation());
}

function neanae(mob, player, now) {
  if (angryAt(mob, player) || hdist(mob.location, player.location) > 8) return;
  if (!playerReady(player, "ward", now)) return;
  let burning = false;
  try {
    burning = Boolean(player.getComponent("minecraft:onfire"));
  } catch {
    // Ignore
  }
  if (!burning) return;
  cool(player, "ward", now, 1200);
  try {
    player.extinguishFire(true);
  } catch {
    // Ignore
  }
  effect(player, "fire_resistance", 300, 0);
  ring(mob.dimension, "minecraft:blue_flame_particle", player.location, 0.8, 10, 0.5);
  sfx(mob.dimension, "random.fizz", player.location, 0.8, 1.2);
  actionBar(player, "§dA Neanae warden smothers your flames and wards you against fire.");
}

function highElf(mob, player, now) {
  if (angryAt(mob, player) || hdist(mob.location, player.location) > 10) return;
  if (!playerReady(player, "bless", now)) return;
  const hp = healthOf(player);
  if (!hp || hp.currentValue > hp.effectiveMax * 0.5) return;
  cool(player, "bless", now, 1200);
  effect(player, "regeneration", 100, 1);
  fx(mob.dimension, "minecraft:totem_particle", { x: player.location.x, y: player.location.y + 1, z: player.location.z });
  sfx(mob.dimension, "note.chime", player.location, 1, 1.4);
  actionBar(player, "§eA High Elf warden lays a blessing upon you.");
}

function woodElf(mob, player, now) {
  if (angryAt(mob, player) || hdist(mob.location, player.location) > 8) return;
  if (!playerReady(player, "stride", now)) return;
  cool(player, "stride", now, 2400);
  effect(player, "speed", 600, 0);
  fx(mob.dimension, "minecraft:villager_happy", { x: player.location.x, y: player.location.y + 1, z: player.location.z });
  actionBar(player, "§aA Wood Elf ranger shows you the hidden paths. §7(Speed)");
}

function frostWyrm(mob, player, now) {
  if (dist3(mob.location, player.location) > 14 || !ready(mob, "nova", now)) return;
  cool(mob, "nova", now, 220);
  const dim = mob.dimension;
  sfx(dim, "mob.enderdragon.growl", mob.location, 1.5, 1.3);
  for (const r of [3, 6, 9]) ring(dim, "minecraft:snowflake_particle", mob.location, r, 12 + r * 2);
  fx(dim, "minecraft:ice_evaporation_emitter", mob.location);
  for (const p of dim.getPlayers({ location: mob.location, maxDistance: 10 })) {
    if (!inPlay(p)) continue;
    effect(p, "slowness", 100, 2);
    try {
      p.applyDamage(4, { cause: EntityDamageCause.freezing, damagingEntity: mob });
    } catch {
      // Ignore
    }
    actionBar(p, "§bThe Frost Wyrm's nova freezes you to the bone!");
  }
}

/** An open patch of air, big enough for a wyrm, on a ring around and above a point. */
function openAir(dim, around, rMin, rMax) {
  for (let tries = 0; tries < 12; tries++) {
    const a = Math.random() * Math.PI * 2;
    const r = rMin + Math.random() * (rMax - rMin);
    const spot = {
      x: Math.floor(around.x + Math.cos(a) * r) + 0.5,
      y: Math.floor(around.y + 3 + Math.random() * 4),
      z: Math.floor(around.z + Math.sin(a) * r) + 0.5,
    };
    let free = true;
    for (let dx = -2; free && dx <= 2; dx += 2)
      for (let dz = -2; free && dz <= 2; dz += 2)
        for (let dy = 0; free && dy <= 2; dy++) {
          try {
            free = Boolean(dim.getBlock({ x: spot.x + dx, y: spot.y + dy, z: spot.z + dz })?.isAir);
          } catch {
            free = false;
          }
        }
    if (free) return spot;
  }
  return undefined;
}

/** Blink: the drake folds through space to another side of its prey. (The vanilla
 *  teleport component would drop it off its floating island to the ground below.) */
function voidBlink(mob, player) {
  const dim = mob.dimension;
  const spot = openAir(dim, player.location, 7, 13);
  if (!spot) return;
  const from = mob.location;
  for (let i = 0; i < 4; i++) fx(dim, "minecraft:mob_portal", { x: from.x, y: from.y + 0.5 + i * 0.6, z: from.z });
  mob.teleport(spot, { facingLocation: player.getHeadLocation() });
  for (let i = 0; i < 4; i++) fx(dim, "minecraft:mob_portal", { x: spot.x, y: spot.y + 0.5 + i * 0.6, z: spot.z });
  sfx(dim, "mob.endermen.portal", spot, 1.5, 0.6);
}

function voidDrake(mob, player, now) {
  const d = dist3(mob.location, player.location);
  if (d < 20 && ready(mob, "blink", now)) {
    cool(mob, "blink", now, 130);
    voidBlink(mob, player);
    return;
  }
  if (d > 16 || !ready(mob, "pull", now)) return;
  cool(mob, "pull", now, 240);
  if (!canSee(mob, player)) return;
  effect(player, "levitation", 40, 3);
  fx(mob.dimension, "minecraft:mob_portal", player.location);
  fx(mob.dimension, "minecraft:dragon_breath_trail", player.location);
  sfx(mob.dimension, "mob.endermen.portal", player.location, 1, 0.5);
  actionBar(player, "§5The Void Drake tears you from the ground!");
}

function dropFireball(mob, dim, x, y, z) {
  try {
    let up = 2;
    while (up < 12 && dim.getBlock({ x, y: y + up + 1, z })?.isAir) up++;
    const ball = dim.spawnEntity(id("ember_breath"), { x, y: y + up, z });
    trackedProjectiles.set(ball.id, { entity: ball, born: system.currentTick });
    const proj = ball.getComponent("minecraft:projectile");
    if (proj) {
      if (mob.isValid) proj.owner = mob;
      proj.shoot({ x: 0, y: -1.1, z: 0 });
    }
  } catch {
    // Ignore
  }
}

function infernalWyrm(mob, player, now) {
  if (dist3(mob.location, player.location) > 18 || !ready(mob, "erupt", now)) return;
  cool(mob, "erupt", now, 240);
  const dim = mob.dimension;
  const p = player.location;
  // Embers mark where each fireball will land, a second before it does
  const spots = [{ x: p.x, z: p.z }];
  while (spots.length < 6) spots.push({ x: p.x + (Math.random() - 0.5) * 9, z: p.z + (Math.random() - 0.5) * 9 });
  for (const s of spots) fx(dim, "minecraft:lava_particle", { x: s.x, y: p.y + 0.3, z: s.z });
  system.runTimeout(() => {
    for (const s of spots) dropFireball(mob, dim, s.x, p.y, s.z);
  }, 20);
  fx(dim, "minecraft:lava_particle", mob.location);
  sfx(dim, "mob.ghast.fireball", mob.location, 1.5, 0.6);
  for (const near of dim.getPlayers({ location: mob.location, maxDistance: 6 })) {
    if (!inPlay(near)) continue;
    try {
      near.setOnFire(4, true);
    } catch {
      // Ignore
    }
  }
  actionBar(player, "§6Fire rains from the sky!");
}

const ABILITIES = {
  [id("dark_elf")]: darkElf,
  [id("vampire")]: vampire,
  [id("druid")]: druid,
  [id("treant")]: treant,
  [id("minotaur")]: minotaur,
  [id("harpy")]: harpy,
  [id("gargoyle")]: gargoyle,
  [id("dartatzal")]: dartatzal,
  [id("neanae")]: neanae,
  [id("high_elf")]: highElf,
  [id("wood_elf")]: woodElf,
  [id("frost_wyrm")]: frostWyrm,
  [id("void_drake")]: voidDrake,
  [id("infernal_wyrm")]: infernalWyrm,
};

function bossEncounter(mob, player) {
  const key = `${player.id}|${mob.id}`;
  if (seenBosses.has(key) || dist3(mob.location, player.location) > 22) return;
  seenBosses.add(key);
  let race;
  try {
    race = mob.getDynamicProperty(BOSS_PROP);
  } catch {
    return;
  }
  const b = BOSSES[race];
  if (!b) return;
  try {
    player.onScreenDisplay.setTitle(`${b.color}${b.name}`, {
      subtitle: b.subtitle,
      fadeInDuration: 10,
      stayDuration: 60,
      fadeOutDuration: 20,
    });
    player.playSound(b.sound, { volume: 1, pitch: 0.8 });
  } catch {
    // Ignore
  }
}

function abilityTick() {
  const now = system.currentTick;
  const done = new Set();
  for (const player of world.getAllPlayers()) {
    if (!player.isValid || !inPlay(player)) continue;
    let mobs;
    try {
      mobs = player.dimension.getEntities({ location: player.location, maxDistance: ABILITY_RANGE, families: ["mob"] });
    } catch {
      continue;
    }
    for (const mob of mobs) {
      const fn = ABILITIES[mob.typeId];
      if (!fn || done.has(mob.id)) continue;
      done.add(mob.id);
      try {
        if (mob.hasTag(BOSS_TAG)) bossEncounter(mob, player);
        fn(mob, player, now);
      } catch {
        // The mob unloaded or died mid-tick
      }
    }
  }
}

function cleanupTick() {
  const now = system.currentTick;
  for (const [k, t] of cooldowns) if (t < now - 1200) cooldowns.delete(k);
  if (seenBosses.size > 500) seenBosses.clear();
}

function projectileTick() {
  if (trackedProjectiles.size === 0) return;
  const now = system.currentTick;
  for (const [pid, rec] of trackedProjectiles) {
    if (!rec.entity.isValid) {
      trackedProjectiles.delete(pid);
    } else if (now - rec.born > 160) {
      safeRemove(rec.entity);
      trackedProjectiles.delete(pid);
    }
  }
}

// ---------------------------------------------------------------------------
// Event-driven abilities: life drain, mist form, constriction, war horns,
// anger of the friendly peoples, boss rage and boss rewards
// ---------------------------------------------------------------------------
function vampireDrain(vamp, damage) {
  const hp = healthOf(vamp);
  if (!hp || hp.currentValue <= 0) return;
  hp.setCurrentValue(Math.min(hp.effectiveMax, hp.currentValue + Math.min(6, damage * 0.6)));
  fx(vamp.dimension, "minecraft:heart_particle", { x: vamp.location.x, y: vamp.location.y + 2.1, z: vamp.location.z });
}

function vampireMist(vamp, attacker, now) {
  const hp = healthOf(vamp);
  if (!hp || hp.currentValue <= 0 || hp.currentValue > hp.effectiveMax * 0.35) return;
  if (!ready(vamp, "mist", now)) return;
  cool(vamp, "mist", now, 600);
  const dim = vamp.dimension;
  const from = attacker?.isValid ? attacker.location : vamp.location;
  const away = towards(from, vamp.location);
  ring(dim, "minecraft:white_smoke_particle", vamp.location, 0.6, 8, 1);
  for (let tries = 0; tries < 8; tries++) {
    const a = Math.atan2(away.z, away.x) + (Math.random() - 0.5) * 2.4;
    const r = 4 + Math.random() * 5;
    const spot = standSpot(dim, vamp.location.x + Math.cos(a) * r, vamp.location.y, vamp.location.z + Math.sin(a) * r);
    if (spot) {
      vamp.teleport(spot);
      break;
    }
  }
  // Mist form: unseen and swift for a few seconds, even when there is nowhere to flee
  effect(vamp, "invisibility", 70, 0, false);
  effect(vamp, "speed", 100, 1, false);
  sfx(dim, "mob.bat.takeoff", vamp.location, 1, 0.7);
  if (attacker?.typeId === "minecraft:player") actionBar(attacker, "§4The vampire dissolves into mist!");
}

function serpentCoil(snake, player, now) {
  if (Math.random() > 0.3 || !ready(snake, "coil", now)) return;
  cool(snake, "coil", now, 200);
  effect(player, "slowness", 30, 4);
  sfx(snake.dimension, "mob.cat.hiss", snake.location, 1, 0.5);
  actionBar(player, "§aThe serpent coils around you!");
}

function goblinHorn(goblin, player, now) {
  if (Math.random() > 0.4 || !ready(goblin, "horn", now)) return;
  cool(goblin, "horn", now, 600);
  const dim = goblin.dimension;
  sfx(dim, "horn.call.0", goblin.location, 0.6, 1.4);
  try {
    for (const g of dim.getEntities({ type: goblin.typeId, location: goblin.location, maxDistance: 20 })) {
      effect(g, "speed", 160, 0);
      effect(g, "strength", 160, 0);
      fx(dim, "minecraft:villager_angry", { x: g.location.x, y: g.location.y + 1.6, z: g.location.z });
    }
  } catch {
    // Ignore
  }
  actionBar(player, "§2A goblin blows its war horn and the warren rallies!");
}

function emberRage(mob) {
  const hp = healthOf(mob);
  if (!hp || hp.currentValue <= 0 || hp.currentValue > hp.effectiveMax * 0.4 || mob.hasTag("lm_ember_rage")) return;
  mob.addTag("lm_ember_rage");
  effect(mob, "strength", 400, 0);
  fx(mob.dimension, "minecraft:lava_particle", mob.location);
  sfx(mob.dimension, "mob.blaze.breathe", mob.location, 1, 0.6);
}

function bossRage(boss) {
  const hp = healthOf(boss);
  if (!hp || hp.currentValue <= 0 || hp.currentValue > hp.effectiveMax * 0.5 || boss.hasTag(ENRAGED_TAG)) return;
  boss.addTag(ENRAGED_TAG);
  const b = BOSSES[boss.getDynamicProperty(BOSS_PROP)];
  effect(boss, "strength", LONG_EFFECT, 1, false);
  effect(boss, "speed", LONG_EFFECT, 0, false);
  const dim = boss.dimension;
  fx(dim, "minecraft:huge_explosion_emitter", boss.location);
  sfx(dim, b?.sound ?? "mob.ravager.roar", boss.location, 2, 0.6);
  for (const p of dim.getPlayers({ location: boss.location, maxDistance: 48 })) {
    actionBar(p, `${b?.color ?? "§c"}${boss.nameTag || "The guardian"} §cis enraged!`);
  }
}

function onHurt(ev) {
  const victim = ev.hurtEntity;
  if (!victim || !victim.isValid) return;
  const src = ev.damageSource?.damagingEntity;
  const srcType = src?.isValid ? src.typeId : undefined;
  const vt = victim.typeId;
  const now = system.currentTick;
  try {
    if (srcType === id("vampire")) vampireDrain(src, ev.damage);
    if (srcType === id("giant_snake") && vt === "minecraft:player") serpentCoil(src, victim, now);
    if (!vt.startsWith(`${NS}:`)) return;

    if (srcType === "minecraft:player") {
      if (FRIENDLY_TYPES.has(vt)) markAngry(victim, src, now);
      if (vt === id("goblin")) goblinHorn(victim, src, now);
    }
    if (vt === id("vampire")) vampireMist(victim, src, now);
    else if (vt === id("dartatzal")) emberRage(victim);
    if (victim.hasTag(BOSS_TAG)) bossRage(victim);
  } catch {
    // Entity left mid-event
  }
}

function onBossDeath(ev) {
  const dead = ev.deadEntity;
  let race;
  let key;
  try {
    race = dead.getDynamicProperty(BOSS_PROP);
    key = dead.getDynamicProperty(SITE_KEY_PROP);
  } catch {
    return;
  }
  const b = BOSSES[race];
  if (!b) return;
  try {
    const dim = dead.dimension;
    const loc = dead.location;
    for (const [item, n] of b.bonus) dim.spawnItem(new ItemStack(item, n), { x: loc.x, y: loc.y + 0.5, z: loc.z });
    fx(dim, "minecraft:totem_particle", { x: loc.x, y: loc.y + 1.5, z: loc.z });
    sfx(dim, "random.totem", loc, 1.5, 0.8);
    const killer = ev.damageSource?.damagingEntity;
    const who = killer?.typeId === "minecraft:player" ? killer.name : "A brave adventurer";
    world.sendMessage(`§6${who} has slain ${b.color}${b.name}§6!`);
  } catch {
    // Ignore
  }
  if (typeof key === "string") markConquered(key);
}

// Felling trees near treants: one warning, then the grove's wrath
const treeStrikes = new Map(); // player.id -> tick of last felled log near a treant

function onBlockBreak(ev) {
  const blockId = ev.brokenBlockPermutation?.type?.id ?? "";
  if (!LOG_RE.test(blockId)) return;
  const player = ev.player;
  let treants;
  try {
    treants = ev.block.dimension.getEntities({ type: id("treant"), location: ev.block.location, maxDistance: 16 });
  } catch {
    return;
  }
  if (treants.length === 0 || !inPlay(player)) return;
  const now = system.currentTick;
  const last = treeStrikes.get(player.id);
  treeStrikes.set(player.id, now);
  if (last === undefined || now - last > 1200) {
    actionBar(player, "§2The treants groan... Fell no more trees in their grove!");
    sfx(ev.block.dimension, "mob.creaking.ambient", treants[0].location, 1, 0.6);
    return;
  }
  markAngry(treants[0], player, now);
  actionBar(player, "§cThe treants rise in wrath!");
}

// ---------------------------------------------------------------------------
// Codex chapter: Races of the Realm
// ---------------------------------------------------------------------------
const ROAD_TO_THE_DRAGON =
  `§6Everything you need to reach and slay the Ender Dragon now comes from the races:§r\n\n` +
  `§5• Ender Pearls:§r Dark Elves, Vampires and the Void Drake. 4 Shadow Essence craft 1 pearl.\n` +
  `§c• Blaze Rods:§r the Dartatzal of the Nether and the Infernal Wyrm. 3 Ember Scales craft 1 rod.\n` +
  `§b• Eyes of Ender:§r every Wyrm drops them, and a Wyrm Heart ringed by 4 pearls crafts 4 more.\n` +
  `§7• Obsidian and Flint and Steel:§r Gargoyles, the Gargoyle Cathedral, the Minotaur Labyrinth and the Void Drake.\n` +
  `§f• Diamonds and gear:§r Minotaurs, Wyrms, Gargoyles and every stronghold's vault.\n` +
  `§e• Golden apples, enchanted books and arcane staves:§r High Elf, Treant and Serpent Temple chests.\n\n` +
  `§7Strongholds hold far richer chests than the wilds, and their named guardians drop bonus treasure.`;

function raceDetail(race, player) {
  const info = RACE_INFO[race];
  const st = RACE_STRONGHOLDS[race];
  const near = getNearestRaceStrongholds(player.location, player.dimension.id).find((s) => s.race === race);
  const boss = Object.entries(BOSSES).find(([r]) => r === race)?.[1];
  const where = st?.dimension === "nether" ? "the Nether" : "the Overworld";
  let text =
    `${info.color}§l${info.name}§r §7(${info.attitude})§r\n\n` +
    `§7${info.lore}§r\n\n` +
    `§6Lands:§r ${info.lands}\n` +
    `§6Ability:§r ${info.ability}\n` +
    `§6Drops:§r ${info.drops}\n` +
    `§6Stronghold:§r ${st?.title ?? "?"} in ${where}\n`;
  if (boss) text += `§6Guardian:§r ${boss.color}${boss.name}§r\n`;
  text += near
    ? `\n§aNearest known stronghold:§r ~${near.dist}m ${bearing(player.location, near)} (X:${near.x}, Z:${near.z}) ${near.status}`
    : `\n§7No ${st?.title ?? "stronghold"} found nearby yet. Strongholds appear here once you travel near them.`;
  return text;
}

function knownStrongholds(player) {
  const lines = describeRaceStrongholds(player, 17);
  const where = player.dimension.id === "minecraft:nether" ? "the Nether" : "the Overworld";
  if (lines.length === 0) {
    return (
      `§7No race strongholds have been found in ${where} yet.\n\n` +
      `Strongholds reveal themselves to the Codex once you travel near them. Goblin Warrens, Elf Spires, ` +
      `Druid Groves and the rest hide in the wilds of the Overworld; the Dartatzal, Neanae and the Infernal Wyrm ` +
      `rule the Nether.`
    );
  }
  return `§6Race strongholds known in ${where}:§r\n\n` + lines.join("\n");
}

export async function openRacesChapter(player) {
  const form = new ActionFormData()
    .title("Races of the Realm")
    .body(
      `§6Seventeen peoples and beasts now rule the wilds in place of most vanilla mobs.§r\n` +
        `§7Friendly peoples trade and fight monsters, but anger one and its kin turn on you.\n` +
        `Every race has its own stronghold; ${sites.length} found in this world so far.`
    )
    .button("§lKnown Strongholds")
    .button("§lThe Road to the Ender Dragon");
  for (const race of RACE_ORDER) form.button(`${RACE_INFO[race].color}${RACE_INFO[race].name}`);

  let res;
  try {
    res = await form.show(player);
  } catch {
    return;
  }
  if (res.canceled || res.selection === undefined) return;

  let title;
  let body;
  if (res.selection === 0) {
    title = "Known Strongholds";
    body = knownStrongholds(player);
  } else if (res.selection === 1) {
    title = "The Road to the Ender Dragon";
    body = ROAD_TO_THE_DRAGON;
  } else {
    const race = RACE_ORDER[res.selection - 2];
    if (!race) return;
    title = RACE_INFO[race].name;
    body = raceDetail(race, player);
  }
  let back;
  try {
    back = await new ActionFormData().title(title).body(body).button("Back").button("Close").show(player);
  } catch {
    return;
  }
  if (!back.canceled && back.selection === 0) system.run(() => openRacesChapter(player));
}

// ---------------------------------------------------------------------------
export function initRaceSystems() {
  loadSites();

  world.afterEvents.entitySpawn.subscribe((ev) => {
    const e = ev.entity;
    if (e?.isValid && RACE_PROJECTILES.has(e.typeId)) {
      trackedProjectiles.set(e.id, { entity: e, born: system.currentTick });
    }
  });
  // Structure entities arrive through entityLoad (not entitySpawn) when a stronghold
  // generates: record the site at once; garrison markers wait for a player.
  world.afterEvents.entityLoad.subscribe((ev) => {
    const e = ev.entity;
    if (!e?.isValid || e.typeId !== MARKER_ID) return;
    if (parseMarker(e.nameTag)?.kind === "site") handleMarker(e);
  });

  world.afterEvents.entityHurt.subscribe(onHurt);
  world.afterEvents.entityDie.subscribe(onBossDeath, {
    entityTypes: Object.keys(BOSSES).map(id),
  });
  world.afterEvents.entityDie.subscribe(onPlayerDeath, { entityTypes: ["minecraft:player"] });
  world.afterEvents.playerBreakBlock.subscribe(onBlockBreak);
  world.afterEvents.playerLeave.subscribe((ev) => {
    visitedCache.delete(ev.playerId);
  });

  system.runInterval(wakeTick, 40);
  system.runInterval(sweepSiteMarkers, 200);
  system.runInterval(peacefulTick, 100);
  system.runInterval(abilityTick, 10);
  system.runInterval(chargeTick, 2);
  system.runInterval(projectileTick, 20);
  system.runInterval(calmTick, 20);
  system.runInterval(cleanupTick, 600);
}
