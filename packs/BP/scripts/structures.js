import { world, system, StructureRotation, BlockPermutation } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";
import { equipCastleGarrisonMob } from "./mobs.js";
import {
  initJigsawSites,
  getNearestJigsawLandmarks,
  isNearJigsawFortification,
  isNearJigsawLandmark,
} from "./jigsaw_sites.js";
import { CLEARING_REACH, clearBuildingSite, findGround } from "./forests.js";

const REGION_SIZE = 224; // 14x14 chunks per medieval landmark region
const STRUCTURES_PROP = `${NS}:placed_structures_v2`;
const SEED_PROP = `${NS}:world_seed`;

// Script-placed landmark types. Villages and castles now generate natively as jigsaw
// market towns and royal citadels (see jigsaw_sites.js); old worlds keep any already placed.
const STRUCTURE_TYPES = ["keep", "wizard_tower", "dungeon", "dragon_hoard"];

const FORTIFICATION_TYPES = new Set(["castle", "keep", "wizard_tower", "dungeon"]);

const LABELS = {
  medieval_village: "Medieval Village",
  castle: "Grand Medieval Castle",
  keep: "Fortified Citadel Keep",
  wizard_tower: "Grand Wizard Tower",
  dungeon: "Catacomb Dungeon",
  dragon_hoard: "Dragon Lair & Hoard",
};

// In-memory cache synced to world DynamicProperty
let placedMap = new Map();
let worldSeed = 1337;

function hash2D(rx, rz, salt = 0) {
  let h = (rx * 374761393 + rz * 668265263 + worldSeed * 1442695041 + salt * 2246822519) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h = h ^ (h >>> 16);
  return h >>> 0;
}

function getRegionPlan(rx, rz) {
  // Keep origin region (0,0) clear so player spawn is never buried
  if (rx === 0 && rz === 0) return null;

  // Guarantee every script landmark type appears in the inner ring around spawn
  const innerRing = {
    "0,1": "wizard_tower",
    "0,-1": "keep",
    "1,1": "dungeon",
    "-1,-1": "dragon_hoard",
    "-1,1": "wizard_tower",
  };
  const key = `${rx},${rz}`;
  let type = innerRing[key];
  if (!type) {
    // 55% of outer regions host a script landmark; jigsaw towns and forts fill the rest of the map
    if (hash2D(rx, rz, 1) % 100 >= 55) return null;
    type = STRUCTURE_TYPES[hash2D(rx, rz, 2) % STRUCTURE_TYPES.length];
  }

  // Pick a deterministic coordinate comfortably inside the region away from edges
  const ox = 48 + (hash2D(rx, rz, 3) % (REGION_SIZE - 96));
  const oz = 48 + (hash2D(rx, rz, 4) % (REGION_SIZE - 96));
  const wx = rx * REGION_SIZE + ox;
  const wz = rz * REGION_SIZE + oz;
  const rotIdx = hash2D(rx, rz, 5) % 4;

  return { key, rx, rz, type, x: wx, z: wz, rotIdx };
}

function loadPersistedState() {
  let seed = world.getDynamicProperty(SEED_PROP);
  if (typeof seed !== "number") {
    seed = Math.floor(Math.random() * 2000000000) + 1;
    world.setDynamicProperty(SEED_PROP, seed);
  }
  worldSeed = seed;

  placedMap = new Map();
  const raw = world.getDynamicProperty(STRUCTURES_PROP);
  if (typeof raw === "string" && raw.length > 0) {
    try {
      const list = JSON.parse(raw);
      if (Array.isArray(list)) {
        for (const rec of list) {
          if (rec && rec.key) placedMap.set(rec.key, rec);
        }
      }
    } catch {
      // Ignore corrupt data
    }
  }
}

function savePersistedState() {
  const list = Array.from(placedMap.values()).slice(-180);
  try {
    world.setDynamicProperty(STRUCTURES_PROP, JSON.stringify(list));
  } catch {
    world.setDynamicProperty(STRUCTURES_PROP, JSON.stringify(list.slice(-90)));
  }
}

export function isNearFortification(location, radius = 52) {
  const r2 = radius * radius;
  for (const rec of placedMap.values()) {
    if (!FORTIFICATION_TYPES.has(rec.type) || rec.skipped) continue;
    const dx = location.x - rec.x;
    const dz = location.z - rec.z;
    if (dx * dx + dz * dz <= r2) return true;
  }
  return isNearJigsawFortification(location, radius);
}

export function getNearestStructures(location) {
  const rx0 = Math.floor(location.x / REGION_SIZE);
  const rz0 = Math.floor(location.z / REGION_SIZE);
  const bestByType = new Map();

  for (let drx = -3; drx <= 3; drx++) {
    for (let drz = -3; drz <= 3; drz++) {
      const plan = getRegionPlan(rx0 + drx, rz0 + drz);
      const placed = placedMap.get(`${rx0 + drx},${rz0 + drz}`);
      if (!plan && !placed) continue;
      if (placed?.skipped) continue;
      const type = placed ? placed.type : plan.type;
      const tx = placed ? placed.x : plan.x;
      const tz = placed ? placed.z : plan.z;
      const dist = Math.round(Math.hypot(tx - location.x, tz - location.z));
      const existing = bestByType.get(type);
      if (!existing || dist < existing.dist) {
        bestByType.set(type, {
          type,
          label: LABELS[type] ?? type,
          x: tx,
          z: tz,
          dist,
          generated: Boolean(placed && !placed.skipped),
        });
      }
    }
  }
  const all = Array.from(bestByType.values()).concat(getNearestJigsawLandmarks(location));
  return all.sort((a, b) => a.dist - b.dist);
}

/** Does some work on a square of land while its chunks are held loaded, wherever the players are. */
async function whileLoaded(dim, name, x, z, radius, work) {
  const areas = world.tickingAreaManager;
  const id = `${NS}:${name}`;
  if (areas.hasTickingArea(id)) areas.removeTickingArea(id);
  await areas.createTickingArea(id, {
    dimension: dim,
    from: { x: x - radius, y: 64, z: z - radius },
    to: { x: x + radius, y: 64, z: z + radius },
  });
  try {
    await work();
  } finally {
    areas.removeTickingArea(id);
  }
}

/** Height of the ground at a column, below any tree standing there; null on water and in the peaks. */
function findGroundY(dim, x, z) {
  try {
    const ground = findGround(dim, x, z);
    if (!ground || ground.isLiquid || ground.typeId === "minecraft:ice") return null;
    return ground.y < 58 || ground.y > 160 ? null : ground.y;
  } catch {
    return null;
  }
}

// What each landmark covers around its centre. Trees that stand there or lean into it are felled.
const LANDMARK_SITES = {
  keep: { half: 12, height: 32 },
  wizard_tower: { half: 9, height: 40 },
  dungeon: { half: 6, height: 14 },
  dragon_hoard: { half: 14, height: 40 },
};
const SITE_MARGIN = 3;
const LANDMARK_REACH = 14 + SITE_MARGIN + CLEARING_REACH;

function clearLandmarkSite(dim, type, cx, y, cz) {
  const { half, height } = LANDMARK_SITES[type];
  const r = half + SITE_MARGIN;
  return clearBuildingSite(dim, { x1: cx - r, z1: cz - r, x2: cx + r, z2: cz + r, y, height });
}

// Surface blocks that only appear where something was built (jigsaw towns, forts, ruins)
const BUILT_RE = /planks|_stairs|_slab|bricks|cobblestone|_wool|glass|_fence|grass_path|dirt_path|farmland|hay_block|lantern|_door|bell|campfire/;

/** Samples a 5x5 grid of surface blocks; true if several look man-made. */
function looksBuiltUp(dim, cx, cz, half) {
  let built = 0;
  for (let i = -2; i <= 2; i++) {
    for (let j = -2; j <= 2; j++) {
      try {
        const top = findGround(dim, cx + Math.round((i * half) / 2), cz + Math.round((j * half) / 2));
        if (top && BUILT_RE.test(top.typeId)) built++;
      } catch {
        // Unloaded column: ignore
      }
    }
  }
  return built >= 3;
}

function isReplaceableTerrain(blk) {
  const tid = blk.typeId;
  return (
    blk.isAir ||
    blk.isLiquid ||
    tid === "minecraft:short_grass" ||
    tid === "minecraft:tall_grass" ||
    tid === "minecraft:short_dry_grass" ||
    tid === "minecraft:tall_dry_grass" ||
    tid.includes("flower") ||
    tid.includes("fern") ||
    tid.includes("snow_layer") ||
    tid.includes("leaves") ||
    tid.includes("leaf_litter") ||
    tid.includes("pink_petals")
  );
}

/**
 * Builds a solid stone/cobblestone foundation skirt under a building footprint
 * so grand medieval structures sit cleanly into slopes and hillsides without floating!
 */
function buildFoundationSkirt(dim, x, baseY, z, sx, sz, blockId = "minecraft:cobblestone", maxDepth = 10) {
  const perm = BlockPermutation.resolve(blockId);
  for (let dx = 0; dx < sx; dx++) {
    for (let dz = 0; dz < sz; dz++) {
      const isBorder = dx <= 1 || dz <= 1 || dx >= sx - 2 || dz >= sz - 2;
      const isPillar = dx % 3 === 0 && dz % 3 === 0;
      if (!isBorder && !isPillar) continue;
      for (let depth = 1; depth <= maxDepth; depth++) {
        try {
          const blk = dim.getBlock({ x: x + dx, y: baseY - depth, z: z + dz });
          if (!blk || !isReplaceableTerrain(blk)) break;
          blk.setPermutation(perm);
        } catch {
          break;
        }
      }
    }
  }
}

function safePlace(structId, dim, pos, rotation = StructureRotation.None) {
  try {
    world.structureManager.place(structId, dim, pos, {
      rotation,
      includeBlocks: true,
      includeEntities: false,
    });
    return true;
  } catch {
    return false;
  }
}

/** Garrisons are persistent: they hold their posts until a player comes, however far away that is. */
function spawnSafe(dim, entityId, pos, onSpawn) {
  try {
    const e = dim.spawnEntity(entityId, pos, { initialPersistence: true });
    if (e && onSpawn) onSpawn(e);
    return e;
  } catch {
    return null;
  }
}

// ============================================================================
// 2. FORTIFIED CITADEL KEEP (25 x 30 x 25)
// ============================================================================
function placeKeep(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 25, 25, "minecraft:cobblestone", 10);
  if (!safePlace(`${NS}:keep`, dim, { x, y, z })) return false;

  const guardSpots = [
    { id: "minecraft:skeleton", pos: { x: x + 6.5, y: y + 22.5, z: z + 6.5 } },
    { id: "minecraft:skeleton", pos: { x: x + 18.5, y: y + 22.5, z: z + 18.5 } },
    { id: "minecraft:zombie", pos: { x: x + 12.5, y: y + 1.5, z: z + 14.5 } },
    { id: "minecraft:zombie", pos: { x: x + 8.5, y: y + 8.5, z: z + 12.5 } },
    { id: `${NS}:orc`, pos: { x: x + 12.5, y: y + 15.5, z: z + 10.5 } },
    { id: `${NS}:orc`, pos: { x: x + 12.5, y: y + 1.5, z: z + 9.5 } },
  ];
  for (const g of guardSpots) {
    spawnSafe(dim, g.id, g.pos, (e) => {
      if (g.id === "minecraft:zombie" || g.id === "minecraft:skeleton") {
        equipCastleGarrisonMob(e, true);
      }
    });
  }
  return true;
}

// ============================================================================
// 3. GRAND ARCANE WIZARD TOWER (19 x 38 x 19)
// ============================================================================
function placeWizardTower(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 19, 19, "minecraft:deepslate_bricks", 10);
  if (!safePlace(`${NS}:wizard_tower`, dim, { x, y, z })) return false;

  spawnSafe(dim, `${NS}:wizard`, { x: x + 9.5, y: y + 22.5, z: z + 11.5 });
  spawnSafe(dim, `${NS}:wizard`, { x: x + 9.5, y: y + 15.5, z: z + 7.5 });
  spawnSafe(dim, "minecraft:skeleton", { x: x + 9.5, y: y + 8.5, z: z + 11.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  spawnSafe(dim, "minecraft:zombie", { x: x + 9.5, y: y + 1.5, z: z + 12.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  return true;
}

// ============================================================================
// 4. RUINED MAUSOLEUM + SPRAWLING CATACOMB DUNGEON (SOLID SPIRAL STAIRCASE!)
// ============================================================================
function placeDungeon(dim, x, y, z) {
  const undergroundY = Math.max(-44, y - 16);
  // Surface Mausoleum (13x12x13) sits at (x+9, y, z+9), centering its 5x5 well at (x+13..17, z+13..17)
  buildFoundationSkirt(dim, x + 9, y, z + 9, 13, 13, "minecraft:mossy_cobblestone", 8);
  if (!safePlace(`${NS}:dungeon_entrance`, dim, { x: x + 9, y, z: z + 9 })) return false;
  // Subterranean 4-Wing Catacomb (31x13x31) aligns its 5x5 rotunda ceiling well at (x+13..17, z+13..17)!
  if (!safePlace(`${NS}:dungeon`, dim, { x, y: undergroundY, z })) return false;

  // Construct a SOLID 7x7 stone-brick spiral staircase shaft (NO floating ladders!)
  const air = BlockPermutation.resolve("minecraft:air");
  const brick = BlockPermutation.resolve("minecraft:stone_bricks");
  const mossy = BlockPermutation.resolve("minecraft:mossy_stone_bricks");
  const pillar = BlockPermutation.resolve("minecraft:chiseled_stone_bricks");
  const stepBlock = BlockPermutation.resolve("minecraft:stone_brick_slab", {
    "minecraft:vertical_half": "bottom",
  });
  let glow;
  try {
    glow = BlockPermutation.resolve(`${NS}:citrine_lantern`);
  } catch {
    glow = BlockPermutation.resolve("minecraft:glowstone");
  }

  // 16-point clockwise outer-ring spiral around the 5x5 stairwell (dx/dz in 13..17, center newel at 15,15)
  const spiralRing = [
    [13, 13], [14, 13], [15, 13], [16, 13], [17, 13],
    [17, 14], [17, 15], [17, 16], [17, 17],
    [16, 17], [15, 17], [14, 17], [13, 17],
    [13, 16], [13, 15], [13, 14],
  ];

  // First enclose shaft walls & carve interior air + central newel column
  for (let sy = undergroundY + 1; sy <= y; sy++) {
    for (let dx = 12; dx <= 18; dx++) {
      for (let dz = 12; dz <= 18; dz++) {
        try {
          const b = dim.getBlock({ x: x + dx, y: sy, z: z + dz });
          if (!b) continue;
          const isWall = dx === 12 || dx === 18 || dz === 12 || dz === 18;
          // At the foot of the stairs archways lead out into the rotunda (the first steps climb the fourth side)
          const isArchway =
            isWall && sy <= undergroundY + 3 && dz !== 12 && (Math.abs(dx - 15) <= 1 || Math.abs(dz - 15) <= 1);
          if (isWall && !isArchway) {
            if (sy < y) {
              // Embed warm glowing lantern sconces safely into the stone shaft walls every 5 blocks
              const isSconce = (sy - undergroundY) % 5 === 2 && ((dx === 12 && dz === 15) || (dx === 18 && dz === 15));
              b.setPermutation(isSconce ? glow : (dx + sy + dz) % 3 === 0 ? mossy : brick);
            }
          } else if (dx === 15 && dz === 15) {
            b.setPermutation(pillar);
          } else {
            b.setPermutation(air);
          }
        } catch {
          // Ignore
        }
      }
    }
  }

  // Now lay solid walkable spiral stairs from dungeon rotunda floor (undergroundY+1) up to mausoleum entry (y)!
  for (let sy = undergroundY + 1; sy <= y; sy++) {
    const idx = (sy - (undergroundY + 1)) % spiralRing.length;
    const [sx, sz] = spiralRing[idx];
    // Add inner-ring companion step for a comfortable 2-block-wide grand spiral staircase!
    const ix = sx === 13 ? 14 : sx === 17 ? 16 : sx;
    const iz = sz === 13 ? 14 : sz === 17 ? 16 : sz;
    try {
      dim.getBlock({ x: x + sx, y: sy, z: z + sz })?.setPermutation(stepBlock);
      if (ix !== 15 || iz !== 15) {
        dim.getBlock({ x: x + ix, y: sy, z: z + iz })?.setPermutation(stepBlock);
      }
      // Solid stone tread support underneath each step so nothing feels flimsy
      if (sy > undergroundY + 1) {
        const below = dim.getBlock({ x: x + sx, y: sy - 1, z: z + sz });
        if (below?.isAir) below.setPermutation(brick);
      }
    } catch {
      // Ignore
    }
  }

  // Spawn armored catacomb defenders across the 4 wings!
  spawnSafe(dim, "minecraft:skeleton", { x: x + 10.5, y: undergroundY + 1.5, z: z + 15.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  spawnSafe(dim, "minecraft:zombie", { x: x + 15.5, y: undergroundY + 1.5, z: z + 7.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  spawnSafe(dim, `${NS}:orc`, { x: x + 24.5, y: undergroundY + 1.5, z: z + 15.5 });
  spawnSafe(dim, `${NS}:wizard`, { x: x + 5.5, y: undergroundY + 1.5, z: z + 15.5 });
  return true;
}

// ============================================================================
// 5. GRAND DRAGON LAIR & TREASURE HOARD (29 x 19 x 29)
// ============================================================================
function placeDragonHoard(dim, x, y, z, existingDragon = null) {
  buildFoundationSkirt(dim, x, y, z, 29, 29, "minecraft:cobbled_deepslate", 10);
  if (!safePlace(`${NS}:dragon_hoard`, dim, { x, y, z })) return false;

  const hoardCenter = { x: x + 14.5, y: y + 4, z: z + 14.5 };
  const dragon =
    existingDragon ??
    spawnSafe(dim, `${NS}:overworld_dragon`, {
      x: hoardCenter.x,
      y: y + 12,
      z: hoardCenter.z,
    });
  if (dragon && dragon.isValid) {
    try {
      dragon.setDynamicProperty(`${NS}:hoard_pos`, JSON.stringify(hoardCenter));
    } catch {
      // Ignore
    }
  }
  return true;
}

/**
 * If an Overworld Dragon spawns naturally in the wild (outside a region Dragon Hoard),
 * construct a Grand Treasure Hoard beneath its roost and bind it to guard the hoard!
 */
export function registerWildDragonHoardIfNeeded(dragon) {
  if (!dragon || !dragon.isValid) return;
  if (dragon.getDynamicProperty(`${NS}:hoard_pos`)) return;
  if (getPackSetting(`${NS}:enable_structure_gen`, true) === false) return;

  const loc = dragon.location;
  for (const rec of placedMap.values()) {
    if (rec.type === "dragon_hoard" && !rec.skipped) {
      if (Math.hypot(rec.x - loc.x, rec.z - loc.z) < 96) {
        dragon.setDynamicProperty(`${NS}:hoard_pos`, JSON.stringify({ x: rec.x, y: rec.y + 4, z: rec.z }));
        return;
      }
    }
  }

  const dim = dragon.dimension;
  const hx = Math.floor(loc.x) - 14;
  const hz = Math.floor(loc.z) - 14;
  const key = `wild_hoard_${hx}_${hz}`;
  whileLoaded(dim, key, hx + 14, hz + 14, LANDMARK_REACH, async () => {
    const hy = findGroundY(dim, hx + 14, hz + 14);
    if (hy === null) return;
    await clearLandmarkSite(dim, "dragon_hoard", hx + 14, hy, hz + 14);
    if (dragon.isValid && placeDragonHoard(dim, hx, hy, hz, dragon)) {
      placedMap.set(key, { key, type: "dragon_hoard", x: hx + 14, y: hy, z: hz + 14, skipped: false });
      savePersistedState();
    }
  }).catch(() => {
    // The land around its roost could not be loaded: this dragon goes without a hoard
  });
}

// Landmarks are built this far ahead of the players, before the site comes into view
const BUILD_DISTANCE = 176;
const underConstruction = new Set();

function tryGenerateRegion(dim, rx, rz, viewer) {
  const plan = getRegionPlan(rx, rz);
  if (!plan) return;
  if (placedMap.has(plan.key) || underConstruction.has(plan.key)) return;
  if (Math.hypot(plan.x - viewer.x, plan.z - viewer.z) > BUILD_DISTANCE) return;

  underConstruction.add(plan.key);
  whileLoaded(dim, `landmark_${plan.key}`, plan.x, plan.z, LANDMARK_REACH, () => raiseLandmark(dim, plan))
    .catch(() => {
      // The land around it could not be loaded: the next pass tries again
    })
    .finally(() => underConstruction.delete(plan.key));
}

async function raiseLandmark(dim, plan) {
  const halfPad = 16;

  // Never stamp a landmark over a jigsaw town, citadel or other generated structure
  const groundY = findGroundY(dim, plan.x, plan.z);
  if (
    groundY === null ||
    isNearJigsawLandmark({ x: plan.x, z: plan.z }, halfPad + 8) ||
    looksBuiltUp(dim, plan.x, plan.z, halfPad + 8)
  ) {
    placedMap.set(plan.key, { key: plan.key, type: plan.type, x: plan.x, y: 64, z: plan.z, skipped: true });
    savePersistedState();
    return;
  }

  await clearLandmarkSite(dim, plan.type, plan.x, groundY, plan.z);

  let ok = false;
  if (plan.type === "keep") {
    ok = placeKeep(dim, plan.x - 12, groundY, plan.z - 12);
  } else if (plan.type === "wizard_tower") {
    ok = placeWizardTower(dim, plan.x - 9, groundY, plan.z - 9);
  } else if (plan.type === "dungeon") {
    ok = placeDungeon(dim, plan.x - 15, groundY, plan.z - 15);
  } else if (plan.type === "dragon_hoard") {
    ok = placeDragonHoard(dim, plan.x - 14, groundY, plan.z - 14);
  }

  if (ok) {
    placedMap.set(plan.key, {
      key: plan.key,
      type: plan.type,
      x: plan.x,
      y: groundY,
      z: plan.z,
      skipped: false,
    });
    savePersistedState();
  }
}

export function initStructureSystems() {
  loadPersistedState();
  initJigsawSites();

  // Check nearby regions smoothly every 35 ticks (~1.75s)
  system.runInterval(() => {
    if (getPackSetting(`${NS}:enable_structure_gen`, true) === false) return;
    const overworld = world.getDimension("overworld");
    for (const player of world.getAllPlayers()) {
      if (player.dimension.id !== "minecraft:overworld") continue;
      const rx = Math.floor(player.location.x / REGION_SIZE);
      const rz = Math.floor(player.location.z / REGION_SIZE);
      for (let dx = -1; dx <= 1; dx++) {
        for (let dz = -1; dz <= 1; dz++) {
          tryGenerateRegion(overworld, rx + dx, rz + dz, player.location);
        }
      }
    }
  }, 35);
}
