import { BlockVolume, ListBlockVolume } from "@minecraft/server";
import { NS } from "./seasons.js";

/**
 * Living among the grand forests (tools/gen_trees.py)
 *
 * The custom trees stand up to 61 blocks tall with crowns up to 31 blocks wide. Scripts that look for
 * "the ground", decide what is overhead or stamp a building into the world have to see through them:
 *  - Dimension.getTopmostBlock skips vanilla leaves, snow layers and water but stops at boughs, so it
 *    is neither the ground nor the top of the canopy.
 *  - A building placed over a trunk would leave the rest of the tree hanging in the air.
 */

const WOODS = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak", "poplar"];

/** Trunks, boughs, prop roots and mushroom stems: what holds a tree up. */
const WOOD_TYPES = [
  ...WOODS.flatMap((w) => [
    `minecraft:${w}_log`,
    `minecraft:${w}_wood`,
    `minecraft:stripped_${w}_log`,
    `minecraft:stripped_${w}_wood`,
  ]),
  "minecraft:mangrove_roots",
  "minecraft:mushroom_stem",
  "minecraft:creaking_heart",
];

/** Foliage and mushroom caps. */
const CROWN_TYPES = [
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
  "minecraft:red_mushroom_block",
  "minecraft:brown_mushroom_block",
  "minecraft:shroomlight",
];

/** Whatever hangs from, climbs on or rests upon a tree. */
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

const WOOD_SET = new Set(WOOD_TYPES);
const TREE_SET = new Set([...WOOD_TYPES, ...CROWN_TYPES]);
const EVERY_TREE_BLOCK = [...WOOD_TYPES, ...CROWN_TYPES, ...TRIMMING_TYPES];

/** Crowns reach at most this far from the trunk, and trees stand at most this tall. */
const CROWN_REACH = 16;
const TREE_HEIGHT = 66;
/** Roots are sunk up to this deep into the soil. */
const ROOT_DEPTH = 6;

/** The first thing the open sky touches in a column: canopy, snow, water, grass or bare ground. */
export function skyTop(dim, x, z) {
  return dim.getBlockBelow(
    { x: Math.floor(x), y: dim.heightRange.max - 1, z: Math.floor(z) },
    { includePassableBlocks: true, includeLiquidBlocks: true }
  );
}

/** Is this column topped by a tree? Rain, snow and wind still reach you under one. */
export function isCanopy(top) {
  if (!top) return false;
  const block = top.typeId === "minecraft:snow_layer" ? top.below() : top;
  return block !== undefined && TREE_SET.has(block.typeId);
}

function groundUnder(dim, x, z) {
  return dim.getBlockBelow(
    { x, y: dim.heightRange.max - 1, z },
    { excludeTypes: EVERY_TREE_BLOCK, includeLiquidBlocks: true }
  );
}

/**
 * The ground of a column, seen through any tree standing there (or the water above it).
 * A column that runs down a trunk ends at its sunken roots, so it steps sideways out of the trunk.
 */
export function findGround(dim, x, z) {
  for (let r = 0; r <= 8; r += 2) {
    const around = r === 0 ? [[0, 0]] : [[r, 0], [-r, 0], [0, r], [0, -r]];
    for (const [dx, dz] of around) {
      const ground = groundUnder(dim, Math.floor(x) + dx, Math.floor(z) + dz);
      if (ground && !WOOD_SET.has(ground.above()?.typeId)) return ground;
    }
  }
  return undefined;
}

const EMPTY = 0;
const WOOD = 1;
const CROWN = 2;
const TRIMMING = 3;

const STANDING = 1;
const FELLED = 2;

/**
 * Fells every tree that stands on a building site (x1..x2, z1..z2 with its floor at height y): trunk,
 * boughs, crown and all. Neighbours keep their crowns even where the two are interlaced.
 *
 * Returns false when a tree has to go but its crown reaches into chunks that are not loaded yet;
 * nothing is touched then, so the caller can try again later.
 */
export function fellTreesOnSite(dim, x1, z1, x2, z2, y) {
  const onSite = dim.getBlocks(
    new BlockVolume({ x: x1, y: y - ROOT_DEPTH, z: z1 }, { x: x2, y: y + ROOT_DEPTH, z: z2 }),
    { includeTypes: WOOD_TYPES },
    true
  );
  if (onSite.getCapacity() === 0) return true;

  const x0 = x1 - CROWN_REACH;
  const z0 = z1 - CROWN_REACH;
  const y0 = Math.max(dim.heightRange.min, y - ROOT_DEPTH * 2);
  const w = x2 - x1 + 1 + CROWN_REACH * 2;
  const d = z2 - z1 + 1 + CROWN_REACH * 2;
  const h = Math.min(dim.heightRange.max, y + TREE_HEIGHT + ROOT_DEPTH) - y0;
  for (let cx = x0; cx < x0 + w + 15; cx += 16) {
    for (let cz = z0; cz < z0 + d + 15; cz += 16) {
      const corner = { x: Math.min(cx, x0 + w - 1), y, z: Math.min(cz, z0 + d - 1) };
      if (!dim.isChunkLoaded(corner)) return false;
    }
  }

  // Every tree block around the site, in one flat grid
  const layer = w * d;
  const kind = new Uint8Array(layer * h);
  const box = new BlockVolume({ x: x0, y: y0, z: z0 }, { x: x0 + w - 1, y: y0 + h - 1, z: z0 + d - 1 });
  const trimmings = [];
  for (const [types, value] of [[TRIMMING_TYPES, TRIMMING], [CROWN_TYPES, CROWN], [WOOD_TYPES, WOOD]]) {
    for (const loc of dim.getBlocks(box, { includeTypes: types }, true).getBlockLocationIterator()) {
      const i = (loc.y - y0) * layer + (loc.z - z0) * w + (loc.x - x0);
      kind[i] = value;
      if (value === TRIMMING) trimmings.push(i);
    }
  }
  const at = (i) => ({ x: x0 + (i % w), y: y0 + Math.floor(i / layer), z: z0 + (Math.floor(i / w) % d) });
  const inside = (i) => {
    const p = at(i);
    return p.x >= x1 && p.x <= x2 && p.z >= z1 && p.z <= z2;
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

  // Stumps: the lowest wood of each column that rests on something, plus the wood just above it
  const stump = new Uint8Array(layer * h);
  const rooted = [];
  for (let c = 0; c < layer; c++) {
    let i = c;
    while (i < kind.length && kind[i] !== WOOD) i += layer;
    if (i >= kind.length || i < layer) continue;
    const below = dim.getBlock(at(i - layer));
    if (!below || below.isAir || below.isLiquid || TREE_SET.has(below.typeId)) continue;
    rooted.push(i);
    for (let k = 0; k <= ROOT_DEPTH && i + k * layer < kind.length && kind[i + k * layer] === WOOD; k++) {
      stump[i + k * layer] = 1;
    }
  }

  // One stump belongs to one tree: it is felled as soon as any part of it is on the site
  const fate = new Uint8Array(layer * h);
  let front = [];
  for (const start of rooted) {
    if (fate[start]) continue;
    const members = [start];
    let doomed = false;
    fate[start] = STANDING;
    for (let n = 0; n < members.length; n++) {
      doomed = doomed || inside(members[n]);
      eachNeighbour(members[n], (j) => {
        if (stump[j] && !fate[j]) {
          fate[j] = STANDING;
          members.push(j);
        }
      });
    }
    if (doomed) for (const i of members) fate[i] = FELLED;
    for (const i of members) front.push(i);
  }

  // Trees claim their wood first, then their foliage, each block going to the nearest stump
  for (const claims of [WOOD, CROWN]) {
    let next = [];
    let wave = claims === WOOD ? front : front.filter((i) => kind[i] === WOOD);
    while (wave.length) {
      next = [];
      for (const i of wave) {
        eachNeighbour(i, (j) => {
          if (kind[j] === claims && !fate[j]) {
            fate[j] = fate[i];
            next.push(j);
            front.push(j);
          }
        });
      }
      wave = next;
    }
  }

  // Vines, snow, lanterns and the like go with whatever carried them, top to bottom
  trimmings.sort((a, b) => b - a);
  for (const i of trimmings) {
    const above = i + layer < fate.length ? fate[i + layer] : 0;
    const carriers = [above, i >= layer ? fate[i - layer] : 0, fate[i - 1], fate[i + 1], fate[i - w], fate[i + w]];
    if (above === FELLED || (carriers.includes(FELLED) && !carriers.includes(STANDING))) fate[i] = FELLED;
  }

  const air = [];
  const soil = [];
  const bottoms = new Set(rooted);
  for (let i = 0; i < fate.length; i++) {
    if (fate[i] !== FELLED) continue;
    // Close the root holes of trunks at the edge of the site
    const sunken = bottoms.has(i) || (i >= layer && bottoms.has(i - layer));
    (sunken && !inside(i) ? soil : air).push(at(i));
  }
  for (const [cells, block] of [[air, "minecraft:air"], [soil, "minecraft:dirt"]]) {
    for (let n = 0; n < cells.length; n += 16384) {
      dim.fillBlocks(new ListBlockVolume(cells.slice(n, n + 16384)), block, { ignoreChunkBoundErrors: true });
    }
  }
  return true;
}
