import { world, system, BlockVolume, LiquidType, ListBlockVolume } from "@minecraft/server";
import { NS } from "./seasons.js";

/**
 * Living among the grand forests (tools/gen_trees.py)
 *
 * The custom trees stand up to 58 blocks tall with crowns up to 31 blocks wide. Scripts that look for
 * the ground, decide what is overhead or stamp a building into the world have to see through them:
 *  - Dimension.getTopmostBlock is no help. It skips vanilla leaves, snow layers and water but stops
 *    at boughs and custom leaves, so it returns neither the ground nor the top of the canopy.
 *  - A building placed over a trunk would leave the rest of the tree hanging in the air.
 */

const WOODS = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak", "poplar"];

/** Trunks, boughs and prop roots: what holds a tree up. */
const LOG_TYPES = [
  ...WOODS.flatMap((w) => [
    `minecraft:${w}_log`,
    `minecraft:${w}_wood`,
    `minecraft:stripped_${w}_log`,
    `minecraft:stripped_${w}_wood`,
  ]),
  "minecraft:mangrove_roots",
  "minecraft:creaking_heart",
];

const LEAF_TYPES = [
  ...WOODS.filter((w) => w !== "poplar").map((w) => `minecraft:${w}_leaves`),
  "minecraft:orange_poplar_leaves",
  "minecraft:red_poplar_leaves",
  "minecraft:yellow_poplar_leaves",
  "minecraft:azalea_leaves",
  "minecraft:azalea_leaves_flowered",
  `${NS}:golden_autumn_leaves`,
  `${NS}:frost_pine_leaves`,
  `${NS}:shadowwood_leaves`,
  `${NS}:elder_willow_leaves`,
  `${NS}:palm_frond_leaves`,
  `${NS}:wisteria_blossom_leaves`,
  `${NS}:moonpetal_blossom_leaves`,
];

/** Giant mushrooms are trees too: a stem for a trunk and a cap for a crown. */
const STEM_TYPES = ["minecraft:mushroom_stem"];
const CAP_TYPES = ["minecraft:red_mushroom_block", "minecraft:brown_mushroom_block", "minecraft:shroomlight"];

/** Whatever hangs from, climbs on or lies upon a tree. */
const TRIMMING_TYPES = [
  "minecraft:vine",
  "minecraft:cocoa",
  "minecraft:bee_nest",
  "minecraft:glow_lichen",
  "minecraft:shelf_mushroom",
  "minecraft:hanging_roots",
  "minecraft:spore_blossom",
  "minecraft:cave_vines",
  "minecraft:cave_vines_body_with_berries",
  "minecraft:cave_vines_head_with_berries",
  "minecraft:pale_hanging_moss",
  "minecraft:mangrove_propagule",
  "minecraft:iron_chain",
  "minecraft:lantern",
  "minecraft:moss_carpet",
  "minecraft:snow_layer",
  "minecraft:brown_mushroom",
  "minecraft:red_mushroom",
];

const TRUNK_TYPES = [...LOG_TYPES, ...STEM_TYPES];
const TREE_TYPES = [...TRUNK_TYPES, ...LEAF_TYPES, ...CAP_TYPES];
const TRUNKS = new Set(TRUNK_TYPES);
const LEAVES = new Set(LEAF_TYPES);
const TREES = new Set(TREE_TYPES);
const SNOW = "minecraft:snow_layer";

const EVERYTHING = { includePassableBlocks: true, includeLiquidBlocks: true };
const ALL_BUT_TREES = { ...EVERYTHING, excludeTypes: [...TREE_TYPES, ...TRIMMING_TYPES.filter((id) => id !== SNOW)] };
const ALL_BUT_TRIMMINGS = { ...EVERYTHING, excludeTypes: TRIMMING_TYPES };

function fromTheSky(dim, x, z, options) {
  return dim.getBlockBelow({ x: Math.floor(x), y: dim.heightRange.max - 1, z: Math.floor(z) }, options);
}

/** The first thing the open sky touches in a column: treetop, snow, water, grass or bare ground. */
export function skyTop(dim, x, z) {
  return fromTheSky(dim, x, z, EVERYTHING);
}

/** The first thing in a column that is no part of a tree: a roof, or the grass, snow or water below. */
export function belowTrees(dim, x, z) {
  let block = fromTheSky(dim, x, z, ALL_BUT_TREES);
  while (block?.typeId === SNOW && TREES.has(block.below()?.typeId)) {
    block = dim.getBlockBelow(block.below().location, ALL_BUT_TREES);
  }
  return block;
}

/** The lowest leaves over a point; undefined in the open, below a bare bough and under a roof. */
export function canopyAbove(dim, { x, y, z }) {
  const block = dim.getBlockAbove(
    { x: Math.floor(x), y: Math.floor(y), z: Math.floor(z) },
    { ...ALL_BUT_TRIMMINGS, maxDistance: 64 }
  );
  return block && LEAVES.has(block.typeId) ? block : undefined;
}

/**
 * The ground of a column, below any tree, plant or snow on it; or the water that covers it.
 * A column that runs down a trunk ends at its sunken roots, so it steps sideways out of the trunk.
 */
export function findGround(dim, x, z) {
  for (let r = 0; r <= 8; r += 2) {
    for (const [dx, dz] of r === 0 ? [[0, 0]] : [[r, 0], [-r, 0], [0, r], [0, -r]]) {
      let block = belowTrees(dim, x + dx, z + dz);
      // Water stops at the ground but not at flowers, carpets, snow and the like
      while (block && !block.isLiquid && (GROWS_TALL.has(block.typeId) || !block.isLiquidBlocking(LiquidType.Water))) {
        block = block.below();
      }
      if (block && !TRUNKS.has(block.typeId) && !TRUNKS.has(block.above()?.typeId)) return block;
    }
  }
  return undefined;
}

const GROWS_TALL = new Set(["minecraft:bamboo", "minecraft:cactus"]);

// ============================================================================
// Clearing a building site
// ============================================================================
// What a block is to its tree; FUNGUS is added for the parts of a giant mushroom
const WOOD = 1;
const CROWN = 2;
const TRIMMING = 4;
const FUNGUS = 8;
const PARTS = [
  [TRIMMING, TRIMMING_TYPES],
  [CROWN, LEAF_TYPES],
  [WOOD, LOG_TYPES],
  [CROWN | FUNGUS, CAP_TYPES],
  [WOOD | FUNGUS, STEM_TYPES],
];

/** Roots are sunk at most this deep. */
const ROOT_DEPTH = 6;
/** How far trees that lean over a site can reach: a crown to the trunk and a crown beyond it. */
export const CLEARING_REACH = 32;
/** Heights above and below the site searched for the trees that lean over it. */
const SEARCH_UP = 90;
const SEARCH_DOWN = 30;

/**
 * Does some work on a square of land while its chunks are held loaded, wherever the players are.
 * The work begins a second later, since entities such as site markers arrive after their chunk.
 */
export async function whileLoaded(dim, name, x, z, radius, work) {
  const areas = world.tickingAreaManager;
  const id = `${NS}:${name}`;
  if (areas.hasTickingArea(id)) areas.removeTickingArea(id);
  await areas.createTickingArea(id, {
    dimension: dim,
    from: { x: x - radius, y: 64, z: z - radius },
    to: { x: x + radius, y: 64, z: z + radius },
  });
  try {
    await system.waitTicks(20);
    return await work();
  } finally {
    areas.removeTickingArea(id);
  }
}

/**
 * Fells every tree that stands on a building site or stretches a bough into it, crown and all, and
 * leaves its neighbours whole even where their crowns are interlaced. The site is the box x1..x2,
 * z1..z2, from its floor at y up to y + height. The chunks around it must be loaded for as far as
 * CLEARING_REACH. The work is spread over several ticks.
 */
export async function clearBuildingSite(dim, site) {
  const { x1, z1, x2, z2, y, height } = site;
  const box = new BlockVolume({ x: x1, y: y - ROOT_DEPTH, z: z1 }, { x: x2, y: y + height, z: z2 });
  if (dim.getBlocks(box, { includeTypes: TRUNK_TYPES }).getCapacity() === 0) return;
  await new Promise((resolve, reject) => {
    system.runJob(
      (function* () {
        try {
          yield* fellTrees(dim, site);
          resolve();
        } catch (error) {
          reject(error);
        }
      })()
    );
  });
}

function* fellTrees(dim, site) {
  // Every tree block around the site, in one flat grid
  const x0 = site.x1 - CLEARING_REACH;
  const z0 = site.z1 - CLEARING_REACH;
  const y0 = Math.max(dim.heightRange.min, site.y - SEARCH_DOWN);
  const w = site.x2 - site.x1 + 1 + CLEARING_REACH * 2;
  const d = site.z2 - site.z1 + 1 + CLEARING_REACH * 2;
  const h = Math.min(dim.heightRange.max, site.y + SEARCH_UP) - y0;
  const layer = w * d;
  const kind = new Uint8Array(layer * h);
  const trimmings = [];
  for (let bx = 0; bx < w; bx += 16) {
    for (let bz = 0; bz < d; bz += 16) {
      const slice = new BlockVolume(
        { x: x0 + bx, y: y0, z: z0 + bz },
        { x: x0 + Math.min(bx + 16, w) - 1, y: y0 + h - 1, z: z0 + Math.min(bz + 16, d) - 1 }
      );
      for (const [part, types] of PARTS) {
        for (const p of dim.getBlocks(slice, { includeTypes: types }).getBlockLocationIterator()) {
          const i = (p.y - y0) * layer + (p.z - z0) * w + (p.x - x0);
          kind[i] = part;
          if (part === TRIMMING) trimmings.push(i);
        }
      }
      yield;
    }
  }

  const at = (i) => ({ x: x0 + (i % w), y: y0 + Math.floor(i / layer), z: z0 + (Math.floor(i / w) % d) });
  const beside = (i) => [i - 1, i + 1, i - w, i + w];
  const isGround = (i) => {
    if (kind[i] !== 0) return false;
    const block = dim.getBlock(at(i));
    return block !== undefined && !block.isAir && block.isLiquidBlocking(LiquidType.Water);
  };
  const eachNeighbour = (i, visit) => {
    const px = i % w;
    const pz = Math.floor(i / w) % d;
    const py = Math.floor(i / layer);
    for (let dy = py > 0 ? -1 : 0; dy <= (py < h - 1 ? 1 : 0); dy++) {
      for (let dz = pz > 0 ? -1 : 0; dz <= (pz < d - 1 ? 1 : 0); dz++) {
        for (let dx = px > 0 ? -1 : 0; dx <= (px < w - 1 ? 1 : 0); dx++) {
          visit(i + dy * layer + dz * w + dx);
        }
      }
    }
  };

  // Stumps: the lowest wood of each column that rests on something, and the wood just above it
  const stump = new Uint8Array(layer * h);
  const bottoms = new Set();
  for (let c = 0; c < layer; c++) {
    if (c % w === 0) yield;
    let i = c;
    while (i < kind.length && !(kind[i] & WOOD)) i += layer;
    if (i >= kind.length || i < layer || !isGround(i - layer)) continue;
    bottoms.add(i);
    for (let k = 0; k <= ROOT_DEPTH && kind[i + k * layer] & WOOD; k++) stump[i + k * layer] = 1;
  }

  // Stumps that touch belong to one tree. Those sunk into the soil are trunks for certain, others
  // may be boughs that lean on a hillside.
  const trees = [];
  for (const bottom of bottoms) {
    if (stump[bottom] !== 1) continue;
    const cells = [bottom];
    stump[bottom] = 2;
    for (let n = 0; n < cells.length; n++) {
      eachNeighbour(cells[n], (j) => {
        if (stump[j] === 1) {
          stump[j] = 2;
          cells.push(j);
        }
      });
    }
    trees.push({ cells, sunk: cells.some((i) => bottoms.has(i) && beside(i).some(isGround)), felled: false });
  }
  yield;

  // Each tree claims its trunk and boughs, then its foliage, then whatever is left within reach.
  // Every block goes to the nearest tree, and neither leaves nor mushroom caps grow into the other.
  const owner = new Uint16Array(layer * h);
  const claimed = [];
  function* grow(parts, anyKind = false) {
    for (let n = 0; n < claimed.length; n++) {
      const i = claimed[n];
      eachNeighbour(i, (j) => {
        if (kind[j] & parts && owner[j] === 0 && (anyKind || !((kind[i] ^ kind[j]) & FUNGUS))) {
          owner[j] = owner[i];
          claimed.push(j);
        }
      });
      if (n % 512 === 0) yield;
    }
  }
  for (const sunk of [true, false]) {
    trees.forEach((tree, id) => {
      if (tree.sunk !== sunk || tree.cells.some((i) => owner[i] !== 0)) return;
      for (const i of tree.cells) {
        owner[i] = id + 1;
        claimed.push(i);
      }
    });
    yield* grow(WOOD);
  }
  for (const i of claimed) {
    const p = at(i);
    if (
      p.x >= site.x1 && p.x <= site.x2 && p.z >= site.z1 && p.z <= site.z2 &&
      p.y >= site.y - ROOT_DEPTH && p.y <= site.y + site.height
    ) {
      trees[owner[i] - 1].felled = true;
    }
  }
  yield* grow(WOOD | CROWN);
  yield* grow(WOOD | CROWN, true);

  // Vines, snow, lanterns and the like go with whatever carried them, from top to bottom
  const isFelled = (i) => owner[i] > 0 && trees[owner[i] - 1].felled;
  trimmings.sort((a, b) => b - a);
  for (const i of trimmings) {
    const carriers = [i + layer, ...beside(i), i - layer].filter((j) => owner[j] > 0);
    const carrier = owner[i + layer] > 0 ? i + layer : carriers.find((j) => !isFelled(j)) ?? carriers[0];
    if (carrier !== undefined) owner[i] = owner[carrier];
  }
  yield;

  // Root holes are closed, layer by layer, up to the ground around them
  const soil = [];
  const air = [];
  const filled = new Set();
  const isHole = (i) => kind[i] & WOOD && !filled.has(i) && isFelled(i) && (bottoms.has(i) || filled.has(i - layer));
  const felled = claimed.concat(trimmings).filter(isFelled).sort((a, b) => a - b);
  for (const [n, start] of felled.entries()) {
    if (n % 1024 === 0) yield;
    if (filled.has(start)) continue;
    if (!isHole(start)) {
      air.push(at(start));
      continue;
    }
    const hole = [start];
    const seen = new Set(hole);
    let rim = 0;
    let ground = 0;
    for (let k = 0; k < hole.length; k++) {
      for (const j of beside(hole[k])) {
        if (seen.has(j)) continue;
        seen.add(j);
        if (isHole(j)) hole.push(j);
        else if (!isFelled(j)) {
          rim++;
          if (isGround(j)) ground++;
        }
      }
    }
    if (ground * 2 < rim) {
      air.push(at(start));
      continue;
    }
    for (const i of hole) {
      filled.add(i);
      soil.push(at(i));
    }
  }
  for (const [cells, block] of [[air, "minecraft:air"], [soil, "minecraft:dirt"]]) {
    for (let n = 0; n < cells.length; n += 4096) {
      dim.fillBlocks(new ListBlockVolume(cells.slice(n, n + 4096)), block);
      yield;
    }
  }
}
