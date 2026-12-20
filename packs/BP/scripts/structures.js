import { world, system, StructureRotation, BlockPermutation } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";
import { equipCastleGarrisonMob } from "./mobs.js";

const REGION_SIZE = 224; // 14x14 chunks per medieval landmark region
const STRUCTURES_PROP = `${NS}:placed_structures_v1`;
const SEED_PROP = `${NS}:world_seed`;

// Balanced medieval structure types across Overworld regions
const STRUCTURE_TYPES = [
  "medieval_village",
  "castle",
  "keep",
  "wizard_tower",
  "dungeon",
  "dragon_hoard",
];

const FORTIFICATION_TYPES = new Set(["castle", "keep", "wizard_tower", "dungeon"]);

const LABELS = {
  medieval_village: "Medieval Village",
  castle: "Medieval Castle",
  keep: "Fortified Keep",
  wizard_tower: "Wizard Tower",
  dungeon: "Underground Dungeon",
  dragon_hoard: "Dragon Treasure Hoard",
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

  // Guarantee all 6 landmark types appear in the inner ring around spawn!
  const innerRing = {
    "1,0": "medieval_village",
    "-1,0": "castle",
    "0,1": "wizard_tower",
    "0,-1": "keep",
    "1,1": "dungeon",
    "-1,-1": "dragon_hoard",
    "1,-1": "medieval_village",
    "-1,1": "wizard_tower",
  };
  const key = `${rx},${rz}`;
  let type = innerRing[key];
  if (!type) {
    // 78% of outer regions spawn a medieval landmark
    if (hash2D(rx, rz, 1) % 100 >= 78) return null;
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
  // Keep latest 180 records within Bedrock's 32KB dynamic property string cap
  const list = Array.from(placedMap.values()).slice(-180);
  try {
    world.setDynamicProperty(STRUCTURES_PROP, JSON.stringify(list));
  } catch {
    // Fallback with smaller trim if needed
    world.setDynamicProperty(STRUCTURES_PROP, JSON.stringify(list.slice(-90)));
  }
}

export function isNearFortification(location, radius = 44) {
  const r2 = radius * radius;
  for (const rec of placedMap.values()) {
    if (!FORTIFICATION_TYPES.has(rec.type)) continue;
    const dx = location.x - rec.x;
    const dz = location.z - rec.z;
    if (dx * dx + dz * dz <= r2) return true;
  }
  return false;
}

export function getNearestStructures(location) {
  const rx0 = Math.floor(location.x / REGION_SIZE);
  const rz0 = Math.floor(location.z / REGION_SIZE);
  const bestByType = new Map();

  for (let drx = -3; drx <= 3; drx++) {
    for (let drz = -3; drz <= 3; drz++) {
      const plan = getRegionPlan(rx0 + drx, rz0 + drz);
      if (!plan) continue;
      const placed = placedMap.get(plan.key);
      if (placed?.skipped) continue;
      const tx = placed ? placed.x : plan.x;
      const tz = placed ? placed.z : plan.z;
      const dist = Math.round(Math.hypot(tx - location.x, tz - location.z));
      const existing = bestByType.get(plan.type);
      if (!existing || dist < existing.dist) {
        bestByType.set(plan.type, {
          type: plan.type,
          label: LABELS[plan.type] ?? plan.type,
          x: tx,
          z: tz,
          dist,
          generated: Boolean(placed && !placed.skipped),
        });
      }
    }
  }
  return Array.from(bestByType.values()).sort((a, b) => a.dist - b.dist);
}

function isAreaLoaded(dim, x1, z1, x2, z2) {
  const points = [
    [x1, z1],
    [x2, z1],
    [x1, z2],
    [x2, z2],
    [Math.floor((x1 + x2) / 2), Math.floor((z1 + z2) / 2)],
  ];
  for (const [px, pz] of points) {
    try {
      const b = dim.getBlock({ x: px, y: 64, z: pz });
      if (!b) return false;
    } catch {
      return false;
    }
  }
  return true;
}

function findGroundY(dim, x, z) {
  try {
    const top = dim.getTopmostBlock({ x, z });
    if (!top) return null;
    // Walk down past tree leaves/logs/plants to true solid terrain
    let cur = top;
    for (let i = 0; i < 24; i++) {
      const id = cur.typeId;
      if (
        id.includes("leaves") ||
        id.includes("log") ||
        id.includes("wood") ||
        id.includes("grass") && id !== "minecraft:grass_block" ||
        id.includes("flower") ||
        id.includes("snow_layer") ||
        id.includes("fern") ||
        id.includes("vine") ||
        id.includes("bush") ||
        id.includes("mushroom")
      ) {
        const below = cur.offset({ x: 0, y: -1, z: 0 });
        if (!below) break;
        cur = below;
      } else {
        break;
      }
    }
    if (cur.isLiquid || cur.typeId === "minecraft:water" || cur.typeId === "minecraft:lava" || cur.typeId === "minecraft:ice") {
      return null;
    }
    if (cur.y < 58 || cur.y > 160) return null;
    return cur.y;
  } catch {
    return null;
  }
}

/**
 * Builds a clean stone/cobblestone foundation skirt under a building footprint
 * so medieval structures sit naturally into slopes and hillsides without floating!
 */
function buildFoundationSkirt(dim, x, baseY, z, sx, sz, blockId = "minecraft:cobblestone") {
  const perm = BlockPermutation.resolve(blockId);
  for (let dx = 0; dx < sx; dx++) {
    for (let dz = 0; dz < sz; dz++) {
      // Fill perimeter + sparse interior pillars up to 7 blocks down
      const isEdge = dx === 0 || dz === 0 || dx === sx - 1 || dz === sz - 1;
      const isPillar = dx % 4 === 0 && dz % 4 === 0;
      if (!isEdge && !isPillar) continue;
      for (let depth = 1; depth <= 7; depth++) {
        try {
          const blk = dim.getBlock({ x: x + dx, y: baseY - depth, z: z + dz });
          if (!blk) break;
          const tid = blk.typeId;
          const replaceable =
            blk.isAir ||
            blk.isLiquid ||
            tid === "minecraft:short_grass" ||
            tid === "minecraft:tall_grass" ||
            tid === "minecraft:tallgrass" ||
            tid.includes("flower") ||
            tid.includes("fern") ||
            tid.includes("snow_layer");
          if (!replaceable) {
            break;
          }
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

function spawnSafe(dim, entityId, pos, onSpawn) {
  try {
    const e = dim.spawnEntity(entityId, pos);
    if (e && onSpawn) onSpawn(e);
    return e;
  } catch {
    return null;
  }
}

function placeCastle(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 27, 27, "minecraft:stone_bricks");
  if (!safePlace(`${NS}:castle`, dim, { x, y, z })) return false;

  // Armored Castle Garrison (Armored Zombies, Armored Skeletons & Orcs!)
  const guardSpots = [
    { id: "minecraft:skeleton", pos: { x: x + 3, y: y + 16, z: z + 3 } },
    { id: "minecraft:skeleton", pos: { x: x + 23, y: y + 16, z: z + 3 } },
    { id: "minecraft:skeleton", pos: { x: x + 3, y: y + 16, z: z + 23 } },
    { id: "minecraft:skeleton", pos: { x: x + 23, y: y + 16, z: z + 23 } },
    { id: "minecraft:zombie", pos: { x: x + 13, y: y + 2, z: z + 18 } },
    { id: "minecraft:zombie", pos: { x: x + 13, y: y + 2, z: z + 11 } },
    { id: "minecraft:zombie", pos: { x: x + 13, y: y + 9, z: z + 10 } },
    { id: `${NS}:orc`, pos: { x: x + 10, y: y + 2, z: z + 20 } },
    { id: `${NS}:orc`, pos: { x: x + 16, y: y + 2, z: z + 20 } },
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

function placeKeep(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 17, 17, "minecraft:cobblestone");
  if (!safePlace(`${NS}:keep`, dim, { x, y, z })) return false;

  const guardSpots = [
    { id: "minecraft:skeleton", pos: { x: x + 4, y: y + 17, z: z + 4 } },
    { id: "minecraft:skeleton", pos: { x: x + 12, y: y + 17, z: z + 12 } },
    { id: "minecraft:zombie", pos: { x: x + 8, y: y + 2, z: z + 11 } },
    { id: "minecraft:zombie", pos: { x: x + 8, y: y + 7, z: z + 8 } },
    { id: `${NS}:orc`, pos: { x: x + 8, y: y + 12, z: z + 8 } },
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

function placeWizardTower(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 13, 13, "minecraft:deepslate_bricks");
  if (!safePlace(`${NS}:wizard_tower`, dim, { x, y, z })) return false;

  spawnSafe(dim, `${NS}:wizard`, { x: x + 6.5, y: y + 17, z: z + 6.5 });
  spawnSafe(dim, `${NS}:wizard`, { x: x + 6.5, y: y + 6.5, z: z + 6.5 });
  spawnSafe(dim, "minecraft:skeleton", { x: x + 6.5, y: y + 1.5, z: z + 8.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  return true;
}

function placeDungeon(dim, x, y, z) {
  // Place ruined crypt entrance on surface & subterranean Dungeon chamber 13 blocks underneath
  const undergroundY = Math.max(-40, y - 13);
  buildFoundationSkirt(dim, x + 6, y, z + 6, 9, 9, "minecraft:mossy_cobblestone");
  if (!safePlace(`${NS}:dungeon_entrance`, dim, { x: x + 6, y, z: z + 6 })) return false;
  if (!safePlace(`${NS}:dungeon`, dim, { x, y: undergroundY, z })) return false;

  // Carve connecting staircase shaft between surface entrance and underground vault
  const air = BlockPermutation.resolve("minecraft:air");
  const brick = BlockPermutation.resolve("minecraft:stone_bricks");
  let ladder;
  try {
    ladder = BlockPermutation.resolve("minecraft:ladder", { facing_direction: 3 });
  } catch {
    ladder = BlockPermutation.resolve("minecraft:ladder");
  }
  for (let sy = undergroundY + 1; sy <= y; sy++) {
    for (let dx = 9; dx <= 11; dx++) {
      for (let dz = 9; dz <= 11; dz++) {
        try {
          const isInner = dx === 10 && dz === 10;
          const b = dim.getBlock({ x: x + dx, y: sy, z: z + dz });
          if (!b) continue;
          if (isInner) {
            b.setPermutation(air);
          } else if (dx === 10 && dz === 9) {
            b.setPermutation(ladder);
          } else if (dx === 9 || dx === 11 || dz === 9 || dz === 11) {
            b.setPermutation(brick);
          }
        } catch {
          // Ignore
        }
      }
    }
  }

  // Spawn armored dungeon defenders
  spawnSafe(dim, "minecraft:skeleton", { x: x + 8.5, y: undergroundY + 1.5, z: z + 8.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  spawnSafe(dim, "minecraft:zombie", { x: x + 12.5, y: undergroundY + 1.5, z: z + 12.5 }, (e) =>
    equipCastleGarrisonMob(e, true)
  );
  spawnSafe(dim, `${NS}:orc`, { x: x + 10.5, y: undergroundY + 1.5, z: z + 5.5 });
  return true;
}

function placeDragonHoard(dim, x, y, z, existingDragon = null) {
  buildFoundationSkirt(dim, x, y, z, 17, 17, "minecraft:cobbled_deepslate");
  if (!safePlace(`${NS}:dragon_hoard`, dim, { x, y, z })) return false;

  const hoardCenter = { x: x + 8.5, y: y + 2, z: z + 8.5 };
  const dragon =
    existingDragon ??
    spawnSafe(dim, `${NS}:overworld_dragon`, {
      x: hoardCenter.x,
      y: y + 10,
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

function placeMedievalVillage(dim, cx, baseY, cz) {
  // Multi-building medieval hamlet arranged cleanly around a central Town Square!
  const buildings = [
    { id: `${NS}:village_square`, dx: -6, dz: -6, sx: 13, sz: 13 },
    { id: `${NS}:village_tavern`, dx: -7, dz: -22, sx: 15, sz: 13 },
    { id: `${NS}:village_blacksmith`, dx: 10, dz: -5, sx: 13, sz: 11 },
    { id: `${NS}:village_house`, dx: -20, dz: -5, sx: 11, sz: 11 },
    { id: `${NS}:village_house`, dx: -16, dz: 10, sx: 11, sz: 11 },
    { id: `${NS}:village_farm`, dx: 6, dz: 10, sx: 11, sz: 11 },
  ];

  let placedAny = false;
  for (const b of buildings) {
    const bx = cx + b.dx;
    const bz = cz + b.dz;
    const gy = findGroundY(dim, bx + Math.floor(b.sx / 2), bz + Math.floor(b.sz / 2)) ?? baseY;
    buildFoundationSkirt(dim, bx, gy, bz, b.sx, b.sz, "minecraft:cobblestone");
    if (safePlace(b.id, dim, { x: bx, y: gy, z: bz })) {
      placedAny = true;
    }
  }

  if (!placedAny) return false;

  // Populate medieval hamlet with Villagers and a Village Iron Golem!
  for (let i = 0; i < 4; i++) {
    spawnSafe(dim, "minecraft:villager_v2", {
      x: cx + (i - 1.5) * 3,
      y: baseY + 2,
      z: cz + 1,
    });
  }
  spawnSafe(dim, "minecraft:iron_golem", { x: cx, y: baseY + 2, z: cz + 5 });
  return true;
}

/**
 * If an Overworld Dragon spawns naturally in the wild (outside a region Dragon Hoard),
 * construct a Treasure Hoard beneath its roost and bind it to guard the hoard!
 */
export function registerWildDragonHoardIfNeeded(dragon) {
  if (!dragon || !dragon.isValid) return;
  if (dragon.getDynamicProperty(`${NS}:hoard_pos`)) return;
  if (getPackSetting(`${NS}:enable_structure_gen`, true) === false) return;

  const loc = dragon.location;
  // Check if any dragon hoard is already within 96 blocks
  for (const rec of placedMap.values()) {
    if (rec.type === "dragon_hoard" && !rec.skipped) {
      if (Math.hypot(rec.x - loc.x, rec.z - loc.z) < 96) {
        dragon.setDynamicProperty(`${NS}:hoard_pos`, JSON.stringify({ x: rec.x, y: rec.y + 2, z: rec.z }));
        return;
      }
    }
  }

  const dim = dragon.dimension;
  const hx = Math.floor(loc.x) - 8;
  const hz = Math.floor(loc.z) - 8;
  if (!isAreaLoaded(dim, hx, hz, hx + 17, hz + 17)) return;
  const hy = findGroundY(dim, hx + 8, hz + 8);
  if (hy === null) return;

  if (placeDragonHoard(dim, hx, hy, hz, dragon)) {
    const key = `wild_hoard_${hx}_${hz}`;
    placedMap.set(key, { key, type: "dragon_hoard", x: hx + 8, y: hy, z: hz + 8, skipped: false });
    savePersistedState();
  }
}

function tryGenerateRegion(dim, rx, rz) {
  const plan = getRegionPlan(rx, rz);
  if (!plan) return;
  if (placedMap.has(plan.key)) return;

  const halfPad = plan.type === "medieval_village" ? 24 : 16;
  if (!isAreaLoaded(dim, plan.x - halfPad, plan.z - halfPad, plan.x + halfPad, plan.z + halfPad)) {
    return;
  }

  const groundY = findGroundY(dim, plan.x, plan.z);
  if (groundY === null) {
    // Ocean / invalid surface — skip cleanly so we don't retry every tick
    placedMap.set(plan.key, { key: plan.key, type: plan.type, x: plan.x, y: 64, z: plan.z, skipped: true });
    savePersistedState();
    return;
  }

  let ok = false;
  if (plan.type === "castle") {
    ok = placeCastle(dim, plan.x - 13, groundY, plan.z - 13);
  } else if (plan.type === "keep") {
    ok = placeKeep(dim, plan.x - 8, groundY, plan.z - 8);
  } else if (plan.type === "wizard_tower") {
    ok = placeWizardTower(dim, plan.x - 6, groundY, plan.z - 6);
  } else if (plan.type === "dungeon") {
    ok = placeDungeon(dim, plan.x - 10, groundY, plan.z - 10);
  } else if (plan.type === "dragon_hoard") {
    ok = placeDragonHoard(dim, plan.x - 8, groundY, plan.z - 8);
  } else if (plan.type === "medieval_village") {
    ok = placeMedievalVillage(dim, plan.x, groundY, plan.z);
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
          tryGenerateRegion(overworld, rx + dx, rz + dz);
        }
      }
    }
  }, 35);
}
