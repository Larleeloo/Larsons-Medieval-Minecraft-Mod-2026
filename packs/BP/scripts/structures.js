import { world, system, StructureRotation, BlockPermutation } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";
import { equipCastleGarrisonMob } from "./mobs.js";
import { isNearRaceStronghold } from "./races.js";

const REGION_SIZE = 224; // 14x14 chunks per medieval landmark region
const STRUCTURES_PROP = `${NS}:placed_structures_v2`;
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

  // Guarantee all 6 grand landmark types appear in the inner ring around spawn!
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
  const mx = Math.floor((x1 + x2) / 2);
  const mz = Math.floor((z1 + z2) / 2);
  const points = [
    [x1, z1],
    [x2, z1],
    [x1, z2],
    [x2, z2],
    [mx, mz],
    [mx, z1],
    [mx, z2],
    [x1, mz],
    [x2, mz],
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
    // Walk down past tall custom trees (up to 36 blocks), leaves, logs, mushrooms & foliage
    let cur = top;
    for (let i = 0; i < 38; i++) {
      const id = cur.typeId;
      if (
        id.includes("leaves") ||
        id.includes("log") ||
        id.includes("wood") ||
        id.includes("mushroom") ||
        id.includes("shroomlight") ||
        id.includes("hanging_moss") ||
        (id.includes("grass") && id !== "minecraft:grass_block") ||
        id.includes("flower") ||
        id.includes("snow_layer") ||
        id.includes("fern") ||
        id.includes("vine") ||
        id.includes("bush") ||
        id.includes("lantern") ||
        id.includes("leaf_litter") ||
        id.includes("pink_petals")
      ) {
        const below = cur.offset({ x: 0, y: -1, z: 0 });
        if (!below) break;
        cur = below;
      } else {
        break;
      }
    }
    if (
      cur.isLiquid ||
      cur.typeId === "minecraft:water" ||
      cur.typeId === "minecraft:lava" ||
      cur.typeId === "minecraft:ice"
    ) {
      return null;
    }
    if (cur.y < 58 || cur.y > 160) return null;
    return cur.y;
  } catch {
    return null;
  }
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

function spawnSafe(dim, entityId, pos, onSpawn) {
  try {
    const e = dim.spawnEntity(entityId, pos);
    if (e && onSpawn) onSpawn(e);
    return e;
  } catch {
    return null;
  }
}

// ============================================================================
// 1. GRAND MEDIEVAL CASTLE (41 x 34 x 41)
// ============================================================================
function placeCastle(dim, x, y, z) {
  buildFoundationSkirt(dim, x, y, z, 41, 41, "minecraft:stone_bricks", 10);
  if (!safePlace(`${NS}:castle`, dim, { x, y, z })) return false;

  const guardSpots = [
    // 4 Corner Tower Watchmen
    { id: "minecraft:skeleton", pos: { x: x + 2.5, y: y + 23, z: z + 2.5 } },
    { id: "minecraft:skeleton", pos: { x: x + 38.5, y: y + 23, z: z + 2.5 } },
    { id: "minecraft:skeleton", pos: { x: x + 2.5, y: y + 23, z: z + 38.5 } },
    { id: "minecraft:skeleton", pos: { x: x + 38.5, y: y + 23, z: z + 38.5 } },
    // Curtain Wall Archers
    { id: "minecraft:skeleton", pos: { x: x + 12.5, y: y + 12, z: z + 36.5 } },
    { id: "minecraft:skeleton", pos: { x: x + 28.5, y: y + 12, z: z + 36.5 } },
    // Courtyard & Great Hall Garrison
    { id: "minecraft:zombie", pos: { x: x + 20.5, y: y + 1.5, z: z + 32.5 } },
    { id: "minecraft:zombie", pos: { x: x + 20.5, y: y + 1.5, z: z + 16.5 } },
    { id: "minecraft:zombie", pos: { x: x + 20.5, y: y + 10.5, z: z + 21.5 } },
    { id: `${NS}:orc`, pos: { x: x + 15.5, y: y + 1.5, z: z + 27.5 } },
    { id: `${NS}:orc`, pos: { x: x + 25.5, y: y + 1.5, z: z + 27.5 } },
    { id: `${NS}:orc`, pos: { x: x + 20.5, y: y + 10.5, z: z + 8.5 } },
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
          if (isWall) {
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
  spawnSafe(dim, "minecraft:skeleton", { x: x + 12.5, y: undergroundY + 1.5, z: z + 15.5 }, (e) =>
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

// ============================================================================
// 6. SPRAWLING CONNECTED MEDIEVAL VILLAGE (LEVEL TERRACE + COBBLESTONE ROADS!)
// ============================================================================
function paveVillageRoad(dim, x1, z1, x2, z2, y) {
  const air = BlockPermutation.resolve("minecraft:air");
  const cobble = BlockPermutation.resolve("minecraft:cobblestone");
  const brick = BlockPermutation.resolve("minecraft:stone_bricks");
  const gravel = BlockPermutation.resolve("minecraft:gravel");
  const xa = Math.min(x1, x2);
  const xb = Math.max(x1, x2);
  const za = Math.min(z1, z2);
  const zb = Math.max(z1, z2);

  for (let rx = xa; rx <= xb; rx++) {
    for (let rz = za; rz <= zb; rz++) {
      try {
        const isEdge = (xb - xa >= 2 && (rx === xa || rx === xb)) || (zb - za >= 2 && (rz === za || rz === zb));
        const surfacePerm = isEdge ? brick : (rx + rz) % 3 === 0 ? gravel : cobble;
        dim.getBlock({ x: rx, y, z: rz })?.setPermutation(surfacePerm);

        // Clear 4 blocks of air above every street so hills/trees never block walkways without clipping porch roofs
        for (let dy = 1; dy <= 4; dy++) {
          dim.getBlock({ x: rx, y: y + dy, z: rz })?.setPermutation(air);
        }
        // Solid cobblestone sub-road fill under dips (up to 8 blocks deep)
        for (let depth = 1; depth <= 8; depth++) {
          const below = dim.getBlock({ x: rx, y: y - depth, z: rz });
          if (!below || !isReplaceableTerrain(below)) break;
          below.setPermutation(cobble);
        }
      } catch {
        // Ignore
      }
    }
  }
}

function placeStreetLamp(dim, x, y, z) {
  try {
    dim.getBlock({ x, y, z })?.setPermutation(BlockPermutation.resolve("minecraft:stone_bricks"));
    dim.getBlock({ x, y: y + 1, z })?.setPermutation(BlockPermutation.resolve("minecraft:cobblestone_wall"));
    dim.getBlock({ x, y: y + 2, z })?.setPermutation(BlockPermutation.resolve("minecraft:spruce_fence"));
    dim.getBlock({ x, y: y + 3, z })?.setPermutation(BlockPermutation.resolve("minecraft:spruce_fence"));
    dim.getBlock({ x, y: y + 4, z })?.setPermutation(BlockPermutation.resolve("minecraft:lantern", { hanging: false }));
  } catch {
    // Ignore
  }
}

function placeMedievalVillage(dim, cx, baseY, cz) {
  // Sample median elevation across village terrace so all 7 buildings sit harmoniously level!
  const samples = [
    findGroundY(dim, cx, cz),
    findGroundY(dim, cx, cz - 16),
    findGroundY(dim, cx + 16, cz),
    findGroundY(dim, cx - 16, cz),
    findGroundY(dim, cx, cz + 16),
  ].filter((v) => typeof v === "number");
  samples.sort((a, b) => a - b);
  const terraceY = samples.length > 0 ? samples[Math.floor(samples.length / 2)] : baseY;

  // All 7 grand village landmarks positioned cleanly around the Town Square with ZERO overlap!
  const buildings = [
    { id: `${NS}:village_square`, dx: -8, dz: -8, sx: 17, sz: 17 },
    { id: `${NS}:village_tavern`, dx: -9, dz: -26, sx: 19, sz: 15 },
    { id: `${NS}:village_blacksmith`, dx: 12, dz: -6, sx: 17, sz: 13 },
    { id: `${NS}:village_windmill`, dx: -26, dz: -7, sx: 15, sz: 15 },
    { id: `${NS}:village_farm`, dx: 10, dz: 11, sx: 15, sz: 15 },
    { id: `${NS}:village_house`, dx: -24, dz: 11, sx: 13, sz: 13 },
    { id: `${NS}:village_house`, dx: -7, dz: 13, sx: 13, sz: 13 },
  ];

  // 1. Place every building flush at terraceY with deep cobblestone retaining foundations
  let placedAny = false;
  for (const b of buildings) {
    const bx = cx + b.dx;
    const bz = cz + b.dz;
    buildFoundationSkirt(dim, bx, terraceY, bz, b.sx, b.sz, "minecraft:cobblestone", 12);
    if (safePlace(b.id, dim, { x: bx, y: terraceY, z: bz })) {
      placedAny = true;
    }
  }
  if (!placedAny) return false;

  // 2. Pave seamless cobblestone medieval streets strictly in inter-building corridors!
  // North Avenue: Square (z=-8) <-> Tavern Front Porch (z=-12)
  paveVillageRoad(dim, cx - 1, cz - 11, cx + 1, cz - 9, terraceY);
  // East Street: Square (x=+8) <-> Blacksmith Forge Yard (x=+12)
  paveVillageRoad(dim, cx + 9, cz - 1, cx + 12, cz + 1, terraceY);
  // West Street: Square (x=-8) <-> Windmill Entrance (x=-13)
  paveVillageRoad(dim, cx - 12, cz - 1, cx - 9, cz + 1, terraceY);
  // South Avenue: Square (z=+8) <-> House #2 Front Door (z=+13)
  paveVillageRoad(dim, cx - 1, cz + 9, cx + 1, cz + 12, terraceY);
  // South Cross-Street: connects House #1 (cx-18) <-> South Avenue (cx) <-> Farm & Greenhouse Gate (cx+17)
  paveVillageRoad(dim, cx - 19, cz + 9, cx + 18, cz + 10, terraceY);

  // 3. Place warm medieval streetlamps along road junctions
  placeStreetLamp(dim, cx - 2, terraceY, cz - 10);
  placeStreetLamp(dim, cx + 2, terraceY, cz - 10);
  placeStreetLamp(dim, cx + 10, terraceY, cz - 2);
  placeStreetLamp(dim, cx + 10, terraceY, cz + 2);
  placeStreetLamp(dim, cx - 10, terraceY, cz - 2);
  placeStreetLamp(dim, cx - 10, terraceY, cz + 2);
  placeStreetLamp(dim, cx - 12, terraceY, cz + 8);
  placeStreetLamp(dim, cx + 12, terraceY, cz + 8);

  // 4. Populate the thriving medieval town with Villagers & Iron Golems!
  const villagerSpots = [
    { x: cx - 3, y: terraceY + 1.5, z: cz + 4 },
    { x: cx + 3, y: terraceY + 1.5, z: cz - 4 },
    { x: cx, y: terraceY + 1.5, z: cz - 10 },
    { x: cx + 10, y: terraceY + 1.5, z: cz },
    { x: cx - 10, y: terraceY + 1.5, z: cz },
    { x: cx + 16, y: terraceY + 1.5, z: cz + 9 },
  ];
  for (const vs of villagerSpots) {
    spawnSafe(dim, "minecraft:villager_v2", vs);
  }
  spawnSafe(dim, "minecraft:iron_golem", { x: cx, y: terraceY + 1.5, z: cz + 9 });
  spawnSafe(dim, "minecraft:iron_golem", { x: cx, y: terraceY + 1.5, z: cz - 9 });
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
  if (!isAreaLoaded(dim, hx, hz, hx + 29, hz + 29)) return;
  const hy = findGroundY(dim, hx + 14, hz + 14);
  if (hy === null) return;

  if (placeDragonHoard(dim, hx, hy, hz, dragon)) {
    const key = `wild_hoard_${hx}_${hz}`;
    placedMap.set(key, { key, type: "dragon_hoard", x: hx + 14, y: hy, z: hz + 14, skipped: false });
    savePersistedState();
  }
}

function tryGenerateRegion(dim, rx, rz) {
  const plan = getRegionPlan(rx, rz);
  if (!plan) return;
  if (placedMap.has(plan.key)) return;

  const halfPad =
    plan.type === "medieval_village" ? 28 : plan.type === "castle" ? 21 : 16;
  if (!isAreaLoaded(dim, plan.x - halfPad, plan.z - halfPad, plan.x + halfPad, plan.z + halfPad)) {
    return;
  }

  const groundY = findGroundY(dim, plan.x, plan.z);
  // Never stamp a landmark over a race stronghold (they generate natively from BP/worldgen)
  if (groundY === null || isNearRaceStronghold({ x: plan.x, z: plan.z }, halfPad + 48)) {
    placedMap.set(plan.key, { key: plan.key, type: plan.type, x: plan.x, y: 64, z: plan.z, skipped: true });
    savePersistedState();
    return;
  }

  let ok = false;
  if (plan.type === "castle") {
    ok = placeCastle(dim, plan.x - 20, groundY, plan.z - 20);
  } else if (plan.type === "keep") {
    ok = placeKeep(dim, plan.x - 12, groundY, plan.z - 12);
  } else if (plan.type === "wizard_tower") {
    ok = placeWizardTower(dim, plan.x - 9, groundY, plan.z - 9);
  } else if (plan.type === "dungeon") {
    ok = placeDungeon(dim, plan.x - 15, groundY, plan.z - 15);
  } else if (plan.type === "dragon_hoard") {
    ok = placeDragonHoard(dim, plan.x - 14, groundY, plan.z - 14);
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
