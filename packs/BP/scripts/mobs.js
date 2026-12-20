import { world, system, EquipmentSlot, ItemStack } from "@minecraft/server";
import { NS } from "./seasons.js";
import { isNearFortification, registerWildDragonHoardIfNeeded } from "./structures.js";

const UNDEAD_SOLDIERS = new Set([
  "minecraft:zombie",
  "minecraft:skeleton",
  "minecraft:husk",
  "minecraft:stray",
]);

const ARMOR_POOLS = {
  helmet: [
    "minecraft:chainmail_helmet",
    "minecraft:iron_helmet",
    `${NS}:bronze_helmet`,
    `${NS}:emerald_helmet`,
    `${NS}:ruby_helmet`,
  ],
  chestplate: [
    "minecraft:chainmail_chestplate",
    "minecraft:iron_chestplate",
    `${NS}:bronze_chestplate`,
    `${NS}:emerald_chestplate`,
  ],
  leggings: [
    "minecraft:chainmail_leggings",
    "minecraft:iron_leggings",
    `${NS}:bronze_leggings`,
  ],
  boots: [
    "minecraft:chainmail_boots",
    "minecraft:iron_boots",
    `${NS}:bronze_boots`,
  ],
};

const ZOMBIE_WEAPONS = [
  "minecraft:iron_sword",
  `${NS}:bronze_sword`,
  `${NS}:iron_battleaxe`,
  `${NS}:bronze_warhammer`,
  `${NS}:iron_halberd`,
];

function pickWeighted(arr, eliteChance = 0.25) {
  if (arr.length <= 2) return arr[Math.floor(Math.random() * arr.length)];
  if (Math.random() < eliteChance) {
    return arr[Math.min(arr.length - 1, 2 + Math.floor(Math.random() * (arr.length - 2)))];
  }
  return arr[Math.floor(Math.random() * 2)];
}

/**
 * Equips a zombie/skeleton with medieval castle/tower armor and weapons.
 */
export function equipCastleGarrisonMob(entity, guaranteed = false) {
  if (!entity || !entity.isValid) return;
  if (!UNDEAD_SOLDIERS.has(entity.typeId)) return;
  if (entity.getDynamicProperty(`${NS}:armored_guard`)) return;

  // In castles, keeps, towers, and dungeons: 82% chance to spawn armored!
  if (!guaranteed && Math.random() > 0.82) return;

  try {
    const eq = entity.getComponent("minecraft:equippable");
    if (!eq) return;

    // Equip 2 to 4 armor pieces (guaranteed helmet + chestplate in fortresses!)
    eq.setEquipment(EquipmentSlot.Head, new ItemStack(pickWeighted(ARMOR_POOLS.helmet, 0.35), 1));
    eq.setEquipment(EquipmentSlot.Chest, new ItemStack(pickWeighted(ARMOR_POOLS.chestplate, 0.35), 1));
    if (guaranteed || Math.random() < 0.7) {
      eq.setEquipment(EquipmentSlot.Legs, new ItemStack(pickWeighted(ARMOR_POOLS.leggings, 0.3), 1));
    }
    if (guaranteed || Math.random() < 0.65) {
      eq.setEquipment(EquipmentSlot.Feet, new ItemStack(pickWeighted(ARMOR_POOLS.boots, 0.3), 1));
    }

    // Give melee zombies medieval weapons (leave skeletons with bows)
    if (entity.typeId === "minecraft:zombie" || entity.typeId === "minecraft:husk") {
      if (Math.random() < 0.75) {
        const w = ZOMBIE_WEAPONS[Math.floor(Math.random() * ZOMBIE_WEAPONS.length)];
        eq.setEquipment(EquipmentSlot.Mainhand, new ItemStack(w, 1));
      }
    }

    entity.setDynamicProperty(`${NS}:armored_guard`, true);
  } catch {
    // Ignore if entity despawned mid-tick
  }
}

export function initMobSystems() {
  // 1. Armored Zombies & Skeletons near Castles, Keeps, Wizard Towers, and Dungeons!
  world.afterEvents.entitySpawn.subscribe((ev) => {
    const entity = ev.entity;
    if (!entity || !entity.isValid) return;
    if (entity.dimension.id !== "minecraft:overworld") return;

    if (UNDEAD_SOLDIERS.has(entity.typeId)) {
      if (isNearFortification(entity.location, 52)) {
        system.runTimeout(() => equipCastleGarrisonMob(entity, false), 2);
      }
      return;
    }

    // Wild naturally-spawned Overworld Dragons build/claim a treasure hoard nearby!
    if (entity.typeId === `${NS}:overworld_dragon`) {
      system.runTimeout(() => {
        if (entity.isValid) {
          registerWildDragonHoardIfNeeded(entity);
        }
      }, 20);
    }
  });

  // 2. Wizard Arcane Blink Escape when hurt (<55% HP, 8s cooldown)
  const wizardBlinkCooldown = new Map();
  world.afterEvents.entityHurt.subscribe((ev) => {
    const entity = ev.hurtEntity;
    if (!entity || !entity.isValid || entity.typeId !== `${NS}:wizard`) return;
    const hp = entity.getComponent("minecraft:health");
    if (!hp || hp.currentValue <= 0 || hp.currentValue > hp.effectiveMax * 0.55) return;

    const now = system.currentTick;
    const last = wizardBlinkCooldown.get(entity.id) ?? 0;
    if (now - last < 160) return;
    wizardBlinkCooldown.set(entity.id, now);

    const dim = entity.dimension;
    const loc = entity.location;
    for (let tries = 0; tries < 6; tries++) {
      const ang = Math.random() * Math.PI * 2;
      const dist = 4 + Math.random() * 3;
      const tx = Math.floor(loc.x + Math.cos(ang) * dist);
      const tz = Math.floor(loc.z + Math.sin(ang) * dist);
      const ty = Math.floor(loc.y);
      try {
        const feet = dim.getBlock({ x: tx, y: ty, z: tz });
        const head = dim.getBlock({ x: tx, y: ty + 1, z: tz });
        const floor = dim.getBlock({ x: tx, y: ty - 1, z: tz });
        if (feet?.isAir && head?.isAir && floor && !floor.isAir && !floor.isLiquid) {
          dim.spawnParticle("minecraft:endrod", { x: loc.x, y: loc.y + 1, z: loc.z });
          entity.teleport({ x: tx + 0.5, y: ty, z: tz + 0.5 });
          dim.spawnParticle("minecraft:endrod", { x: tx + 0.5, y: ty + 1, z: tz + 0.5 });
          dim.playSound("mob.endermen.portal", { x: tx + 0.5, y: ty, z: tz + 0.5 });
          break;
        }
      } catch {
        // Ignore unloaded blocks
      }
    }
  });

  // 3. Overworld Dragon Hoard-Guarding Tether (every 60 ticks = 3s)
  system.runInterval(() => {
    const overworld = world.getDimension("overworld");
    let dragons;
    try {
      dragons = overworld.getEntities({ type: `${NS}:overworld_dragon` });
    } catch {
      return;
    }
    for (const dragon of dragons) {
      if (!dragon.isValid) continue;
      const rawHome = dragon.getDynamicProperty(`${NS}:hoard_pos`);
      if (typeof rawHome !== "string") continue;
      let home;
      try {
        home = JSON.parse(rawHome);
      } catch {
        continue;
      }
      const loc = dragon.location;
      const dx = home.x - loc.x;
      const dy = (home.y + 8) - loc.y;
      const dz = home.z - loc.z;
      const dist = Math.sqrt(dx * dx + dz * dz);

      // If the dragon strayed far from its treasure hoard, nudge it back to patrol its hoard
      if (dist > 44) {
        const nx = dx / dist;
        const nz = dz / dist;
        try {
          dragon.applyImpulse({
            x: nx * 0.65,
            y: Math.max(-0.2, Math.min(0.35, dy * 0.05)),
            z: nz * 0.65,
          });
        } catch {
          // Ignore
        }
      }
    }
  }, 60);
}
