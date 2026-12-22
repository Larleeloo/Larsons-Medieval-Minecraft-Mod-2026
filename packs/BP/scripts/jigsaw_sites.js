import { world, system, BlockPermutation } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";
import { CLEARING_REACH, clearBuildingSite, whileLoaded } from "./forests.js";

// ============================================================================
// Jigsaw landmarks: market towns, royal citadels, brigand watchforts, mountain
// monasteries, stilt hamlets and mining holds generate natively from
// BP/worldgen (tools/gen_jigsaw_structures.py). Each start piece carries an
// invisible landmark_marker entity named "lm_landmark:<kind>"; this module
// records where it appeared (for the Wayfinder and garrison logic) and removes
// it. It also swaps the tower of every freshly generated vanilla pillager
// outpost for a brigand watchfort keep, so outposts join the medieval world.
// ============================================================================

const MARKER_ID = `${NS}:landmark_marker`;
const MARKER_PREFIX = "lm_landmark:";
const LANDMARKS_PROP = `${NS}:jigsaw_landmarks_v1`;
const OUTPOSTS_PROP = `${NS}:converted_outposts_v1`;
const CONVERTED_KEEP = `${NS}:jigsaw/fort/keep_converted`;
const KEEP_SIZE = 19;
const KEEP_HALF = 9;
const KEEP_HEIGHT = 36;
// The centre of the tower is known to within a few blocks before it is surveyed
const OUTPOST_REACH = 6 + KEEP_HALF + 1 + CLEARING_REACH;

export const JIGSAW_LANDMARK_LABELS = {
  market_town_heartland: "Heartland Market Town",
  market_town_timber: "Northern Timber Market Town",
  market_town_sandstone: "Sandstone Market Town",
  market_town_savanna: "Savanna Market Town",
  royal_citadel: "Royal Citadel & Castle Town",
  brigand_watchfort: "Brigand Watchfort",
  monastery: "Mountain Monastery",
  stilt_hamlet: "Swamp Stilt Hamlet",
  mining_hold: "Badlands Mining Hold",
};

// How far (blocks) each landmark sprawls from its marker; script landmarks keep clear of it.
const FOOTPRINT = {
  royal_citadel: 96,
  brigand_watchfort: 40,
  monastery: 64,
  stilt_hamlet: 64,
  mining_hold: 48,
};
const TOWN_FOOTPRINT = 96;
const FORTIFIED_KINDS = new Set(["royal_citadel", "brigand_watchfort"]);

let landmarks = []; // { kind, x, y, z }
let outposts = []; // { x, z, y, state: "pending" | "done" | "rejected", tries }
const pillagerClusters = []; // { pts: [{x,y,z}], last }

function footprintOf(kind) {
  return kind.startsWith("market_town_") ? TOWN_FOOTPRINT : FOOTPRINT[kind] ?? 48;
}

function readList(prop) {
  const raw = world.getDynamicProperty(prop);
  if (typeof raw !== "string" || raw.length === 0) return [];
  try {
    const list = JSON.parse(raw);
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function writeList(prop, list, cap) {
  let out = list.slice(-cap);
  try {
    world.setDynamicProperty(prop, JSON.stringify(out));
  } catch {
    out = out.slice(-Math.floor(cap / 2));
    world.setDynamicProperty(prop, JSON.stringify(out));
  }
}

// ---------------------------------------------------------------------------
// Landmark registry
// ---------------------------------------------------------------------------
function registerLandmark(kind, x, y, z) {
  if (!JIGSAW_LANDMARK_LABELS[kind]) return;
  for (const l of landmarks) {
    if (l.kind === kind && Math.abs(l.x - x) < 48 && Math.abs(l.z - z) < 48) return;
  }
  landmarks.push({ kind, x: Math.round(x), y: Math.round(y), z: Math.round(z) });
  writeList(LANDMARKS_PROP, landmarks, 400);
}

function consumeMarker(entity) {
  try {
    if (!entity || !entity.isValid || entity.typeId !== MARKER_ID) return;
    if (entity.dimension.id === "minecraft:overworld") {
      const tag = entity.nameTag ?? "";
      if (tag.startsWith(MARKER_PREFIX)) {
        const loc = entity.location;
        registerLandmark(tag.slice(MARKER_PREFIX.length), loc.x, loc.y, loc.z);
      }
    }
    entity.remove();
  } catch {
    // Entity unloaded mid-tick: the next sweep catches it
  }
}

function sweepMarkers() {
  for (const id of ["minecraft:overworld", "minecraft:nether"]) {
    try {
      for (const e of world.getDimension(id).getEntities({ type: MARKER_ID })) consumeMarker(e);
    } catch {
      // Ignore
    }
  }
}

/** Nearest discovered jigsaw landmark of each kind, in the Wayfinder's format. */
export function getNearestJigsawLandmarks(location, maxDist = 4000) {
  const best = new Map();
  for (const l of landmarks) {
    const dist = Math.round(Math.hypot(l.x - location.x, l.z - location.z));
    if (dist > maxDist) continue;
    const cur = best.get(l.kind);
    if (!cur || dist < cur.dist) {
      best.set(l.kind, {
        type: l.kind,
        label: JIGSAW_LANDMARK_LABELS[l.kind] ?? l.kind,
        x: l.x,
        z: l.z,
        dist,
        generated: true,
      });
    }
  }
  return Array.from(best.values());
}

/** True near a royal citadel or brigand watchfort (castle garrisons, armored undead). */
export function isNearJigsawFortification(location, radius = 52) {
  for (const l of landmarks) {
    if (!FORTIFIED_KINDS.has(l.kind)) continue;
    const r = radius + (l.kind === "royal_citadel" ? 24 : 0);
    const dx = location.x - l.x;
    const dz = location.z - l.z;
    if (dx * dx + dz * dz <= r * r) return true;
  }
  return false;
}

/** True when a known jigsaw landmark's footprint comes within `radius` of (x, z). */
export function isNearJigsawLandmark(location, radius = 0) {
  for (const l of landmarks) {
    const r = radius + footprintOf(l.kind);
    const dx = location.x - l.x;
    const dz = location.z - l.z;
    if (dx * dx + dz * dz <= r * r) return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// Pillager outpost -> brigand watchfort
// ---------------------------------------------------------------------------
// Vanilla outposts are hard-coded and cannot be switched off by data, but their
// garrison of pillagers spawns with cause "Event" the moment the tower generates.
// Cluster those spawns, check the tower (birch plank floors, cobblestone walls),
// then overwrite it with the brigand keep template and move the pillagers in.

function notePillager(loc) {
  for (const c of pillagerClusters) {
    const p = c.pts[0];
    if (Math.abs(p.x - loc.x) < 20 && Math.abs(p.z - loc.z) < 20) {
      c.pts.push({ x: loc.x, y: loc.y, z: loc.z });
      c.last = system.currentTick;
      return;
    }
  }
  pillagerClusters.push({ pts: [{ x: loc.x, y: loc.y, z: loc.z }], last: system.currentTick });
}

function flushClusters() {
  for (let i = pillagerClusters.length - 1; i >= 0; i--) {
    const c = pillagerClusters[i];
    if (system.currentTick - c.last < 60) continue;
    pillagerClusters.splice(i, 1);
    if (c.pts.length < 4) continue;
    const x = Math.round(c.pts.reduce((s, p) => s + p.x, 0) / c.pts.length);
    const z = Math.round(c.pts.reduce((s, p) => s + p.z, 0) / c.pts.length);
    const y = Math.floor(Math.min(...c.pts.map((p) => p.y))) - 1;
    if (outposts.some((o) => Math.abs(o.x - x) < 48 && Math.abs(o.z - z) < 48)) continue;
    outposts.push({ x, y, z, state: "pending", tries: 0 });
    writeList(OUTPOSTS_PROP, outposts, 200);
  }
}

function blockId(dim, x, y, z) {
  try {
    return dim.getBlock({ x, y, z })?.typeId;
  } catch {
    return undefined;
  }
}

function areaLoaded(dim, x1, z1, x2, z2, y) {
  for (const [x, z] of [
    [x1, z1],
    [x2, z1],
    [x1, z2],
    [x2, z2],
  ]) {
    try {
      if (!dim.getBlock({ x, y, z })) return false;
    } catch {
      return false;
    }
  }
  return true;
}

const TOWER_FLOOR = "minecraft:birch_planks";
const TOWER_POST = "minecraft:dark_oak_log";
const TOWER_WALLS = new Set([TOWER_FLOOR, "minecraft:cobblestone", "minecraft:dark_oak_planks"]);

function hasFloorNear(dim, x, y, z) {
  for (let dx = -1; dx <= 1; dx++) {
    for (let dz = -1; dz <= 1; dz++) {
      if (blockId(dim, x + dx, y, z + dz) === TOWER_FLOOR) return true;
    }
  }
  return false;
}

/** Find the outpost tower around a pillager cluster: { cx, cz, floorY } or null. */
function surveyTower(dim, o) {
  // Find a birch plank floor near the lowest pillager, then step down floor by floor.
  let floorY = null;
  for (let y = o.y + 1; y >= o.y - 3; y--) {
    if (hasFloorNear(dim, o.x, y, o.z)) {
      floorY = y;
      break;
    }
  }
  if (floorY === null) return null;
  for (let guard = 0; guard < 8; guard++) {
    let below = null;
    for (let y = floorY - 2; y >= floorY - 7; y--) {
      if (hasFloorNear(dim, o.x, y, o.z)) {
        below = y;
        break;
      }
    }
    if (below === null) break;
    floorY = below;
  }
  // Footprint of the tower at its ground floor and the course of wall above it. Posts count only
  // beside a wall or floor, since trees around the tower may have dark oak trunks as well.
  const isWall = (x, z) => [floorY, floorY + 1].some((y) => TOWER_WALLS.has(blockId(dim, x, y, z)));
  const isPost = (x, z) =>
    [floorY, floorY + 1].some((y) => blockId(dim, x, y, z) === TOWER_POST) &&
    [-1, 0, 1].some((dx) => [-1, 0, 1].some((dz) => isWall(x + dx, z + dz)));
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let planks = 0;
  for (let x = o.x - 10; x <= o.x + 10; x++) {
    for (let z = o.z - 10; z <= o.z + 10; z++) {
      if (!isWall(x, z) && !isPost(x, z)) continue;
      if (blockId(dim, x, floorY, z) === TOWER_FLOOR) planks++;
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minZ = Math.min(minZ, z);
      maxZ = Math.max(maxZ, z);
    }
  }
  const w = maxX - minX + 1;
  const d = maxZ - minZ + 1;
  if (planks < 25 || w < 7 || d < 7 || w > 17 || d > 17) return null;
  return { cx: Math.round((minX + maxX) / 2), cz: Math.round((minZ + maxZ) / 2), floorY };
}

const SOFT_GROUND = [
  "air",
  "water",
  "flowing_water",
  "short_grass",
  "tall_grass",
  "fern",
  "large_fern",
  "snow_layer",
  "leaves",
  "flower",
  "bush",
  "vine",
  "sapling",
];

function isSoft(id) {
  if (!id) return false;
  const short = id.replace("minecraft:", "");
  return SOFT_GROUND.some((s) => short === s || short.includes(s));
}

/** Stone underpinning for the keep's 13x13 plinth so it never floats on a slope. */
function underpin(dim, x0, floorY, z0) {
  const cobble = BlockPermutation.resolve("minecraft:cobblestone");
  const mossy = BlockPermutation.resolve("minecraft:mossy_cobblestone");
  for (let x = x0 + 3; x <= x0 + 15; x++) {
    for (let z = z0 + 3; z <= z0 + 15; z++) {
      for (let y = floorY - 1; y >= floorY - 14; y--) {
        let blk;
        try {
          blk = dim.getBlock({ x, y, z });
        } catch {
          break;
        }
        if (!blk || !isSoft(blk.typeId)) break;
        blk.setPermutation((x * 7 + y * 3 + z * 5) % 4 === 0 ? mossy : cobble);
      }
    }
  }
}

// Safe standing spots inside the keep template (relative to its centre and floor).
const GARRISON_SPOTS = [
  [0, 1, 0],
  [2, 1, -1],
  [0, 11, 0],
  [-2, 11, 1],
  [0, 17, 0],
  [1, 17, 2],
  [0, 25, -6],
  [6, 25, 0],
  [-6, 25, 0],
  [0, 25, 6],
];

async function convertOutpost(dim, o) {
  const t = surveyTower(dim, o);
  if (!t) return "rejected";
  const x0 = t.cx - KEEP_HALF;
  const z0 = t.cz - KEEP_HALF;
  // The keep is wider than the tower was: fell the trees that it would slice
  await clearBuildingSite(dim, {
    x1: x0 - 1,
    z1: z0 - 1,
    x2: x0 + KEEP_SIZE,
    z2: z0 + KEEP_SIZE,
    y: t.floorY,
    height: KEEP_HEIGHT,
  });
  try {
    world.structureManager.place(CONVERTED_KEEP, dim, { x: x0, y: t.floorY, z: z0 }, {
      includeBlocks: true,
      includeEntities: true,
    });
  } catch {
    return "rejected";
  }
  underpin(dim, x0, t.floorY, z0);
  // Move the outpost's pillagers out of the old walls and onto the keep's floors.
  let i = 0;
  try {
    const crew = dim.getEntities({
      type: "minecraft:pillager",
      location: { x: t.cx, y: t.floorY + 12, z: t.cz },
      maxDistance: 26,
    });
    for (const p of crew) {
      const [dx, dy, dz] = GARRISON_SPOTS[i % GARRISON_SPOTS.length];
      i++;
      p.teleport({ x: t.cx + dx + 0.5, y: t.floorY + dy, z: t.cz + dz + 0.5 });
    }
  } catch {
    // Ignore
  }
  registerLandmark("brigand_watchfort", t.cx, t.floorY + 1, t.cz);
  o.x = t.cx;
  o.z = t.cz;
  o.y = t.floorY;
  return "done";
}

const converting = new Set();

function processOutposts() {
  flushClusters();
  if (getPackSetting(`${NS}:enable_structure_gen`, true) === false) return;
  const dim = world.getDimension("overworld");
  for (const o of outposts) {
    if (o.state !== "pending" || converting.has(o)) continue;
    if (!areaLoaded(dim, o.x - 12, o.z - 12, o.x + 12, o.z + 12, o.y)) continue;
    converting.add(o);
    whileLoaded(dim, `outpost_${o.x}_${o.z}`, o.x, o.z, OUTPOST_REACH, () => convertOutpost(dim, o))
      .then(
        (state) => {
          o.state = state;
        },
        () => {
          // The land around it could not be loaded: try again, but not for ever
          o.tries = (o.tries ?? 0) + 1;
          if (o.tries > 30) o.state = "rejected";
        }
      )
      .finally(() => {
        converting.delete(o);
        writeList(OUTPOSTS_PROP, outposts, 200);
      });
  }
}

// ---------------------------------------------------------------------------
export function initJigsawSites() {
  landmarks = readList(LANDMARKS_PROP).filter((l) => l && typeof l.kind === "string");
  outposts = readList(OUTPOSTS_PROP).filter((o) => o && typeof o.x === "number");

  world.afterEvents.entitySpawn.subscribe((ev) => {
    const e = ev.entity;
    if (!e || !e.isValid) return;
    if (e.typeId === MARKER_ID) {
      consumeMarker(e);
    } else if (e.typeId === "minecraft:pillager" && ev.cause === "Event") {
      if (e.dimension.id === "minecraft:overworld") notePillager(e.location);
    }
  });
  world.afterEvents.entityLoad.subscribe((ev) => {
    if (ev.entity?.typeId === MARKER_ID) consumeMarker(ev.entity);
  });

  system.runInterval(processOutposts, 40);
  system.runInterval(sweepMarkers, 200);
}
