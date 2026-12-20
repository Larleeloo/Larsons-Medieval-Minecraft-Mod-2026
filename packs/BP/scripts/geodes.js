import { BlockPermutation } from "@minecraft/server";
import { NS } from "./seasons.js";

const DIRECTIONS = [
  { dx: 0, dy: 1, dz: 0, face: "up" },
  { dx: 0, dy: -1, dz: 0, face: "down" },
  { dx: 0, dy: 0, dz: -1, face: "north" },
  { dx: 0, dy: 0, dz: 1, face: "south" },
  { dx: -1, dy: 0, dz: 0, face: "west" },
  { dx: 1, dy: 0, dz: 0, face: "east" },
];

export function registerGeodeComponents(initEvent) {
  // Custom Block Component: Budding Quartz & Budding Citrine crystal growth
  initEvent.blockComponentRegistry.registerCustomComponent(`${NS}:crystal_budding`, {
    onRandomTick({ block }, { params }) {
      const stages = params?.stages;
      if (!Array.isArray(stages) || stages.length === 0) return;

      // ~25% chance on each random tick (mirrors vanilla Budding Amethyst cadence)
      if (Math.random() > 0.25) return;

      const dir = DIRECTIONS[Math.floor(Math.random() * DIRECTIONS.length)];
      let target;
      try {
        target = block.offset({ x: dir.dx, y: dir.dy, z: dir.dz });
      } catch {
        return;
      }
      if (!target) return;

      try {
        if (target.isAir || target.typeId === "minecraft:water") {
          const perm = BlockPermutation.resolve(stages[0], {
            "minecraft:block_face": dir.face,
          });
          target.setPermutation(perm);
          return;
        }

        const idx = stages.indexOf(target.typeId);
        if (idx >= 0 && idx < stages.length - 1) {
          const face = target.permutation.getState("minecraft:block_face");
          if (face === dir.face) {
            const nextPerm = BlockPermutation.resolve(stages[idx + 1], {
              "minecraft:block_face": dir.face,
            });
            target.setPermutation(nextPerm);
          }
        }
      } catch {
        // Ignore chunk boundary or state errors
      }
    },
  });
}
