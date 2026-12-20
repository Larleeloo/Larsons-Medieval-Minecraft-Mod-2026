import { world, system, EquipmentSlot, EntityDamageCause, GameMode } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";

// Guard against recursive damage triggers from applyDamage
const activeBonusHits = new Set();

function classifyWeapon(itemStack) {
  if (!itemStack) return null;
  const id = itemStack.typeId;

  if (id === `${NS}:dragonbane_greatsword`) {
    return { archetype: "dragonbane", material: "dragon", label: "Dragonbane Greatsword", base: 13 };
  }
  if (id.startsWith(`${NS}:`)) {
    const short = id.slice(NS.length + 1);
    const parts = short.split("_");
    const mat = parts[0];
    const kind = parts.slice(1).join("_");
    const validKinds = ["battleaxe", "warhammer", "halberd", "dagger", "greatsword", "sword", "staff"];
    if (validKinds.includes(kind)) {
      const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
      return {
        archetype: kind,
        material: mat,
        label: `${cap(mat)} ${cap(kind)}`,
        base: estimateBaseDamage(mat, kind),
      };
    }
  }

  // Also include vanilla melee weapons in the dynamic scaling system!
  if (id.endsWith("_sword")) return { archetype: "sword", material: "vanilla", label: "Sword", base: 6 };
  if (id.endsWith("_axe")) return { archetype: "battleaxe", material: "vanilla", label: "Axe", base: 7 };
  if (id === "minecraft:trident") return { archetype: "halberd", material: "vanilla", label: "Trident", base: 8 };
  if (id === "minecraft:mace") return { archetype: "warhammer", material: "vanilla", label: "Mace", base: 7 };
  return null;
}

function estimateBaseDamage(mat, kind) {
  const matBonus = { iron: 0, bronze: 0, emerald: 1, diamond: 2, ruby: 3, sapphire: 3, citrine: 1 }[mat] ?? 0;
  const kindBase = {
    sword: 6,
    battleaxe: 8,
    warhammer: 7,
    halberd: 6,
    dagger: 4,
    greatsword: 8,
    staff: 7,
  }[kind] ?? 6;
  return kindBase + matBonus;
}

function countArmorPieces(entity) {
  try {
    const eq = entity.getComponent("minecraft:equippable");
    if (!eq) return 0;
    let count = 0;
    for (const slot of [EquipmentSlot.Head, EquipmentSlot.Chest, EquipmentSlot.Legs, EquipmentSlot.Feet]) {
      if (eq.getEquipment(slot)) count++;
    }
    return count;
  } catch {
    return 0;
  }
}

function inspectTarget(target) {
  const id = target.typeId;
  const fam = target.getComponent("minecraft:type_family");
  const hasFam = (f) => {
    try {
      return fam ? fam.hasTypeFamily(f) : false;
    } catch {
      return false;
    }
  };
  const healthComp = target.getComponent("minecraft:health");
  const maxHp = healthComp?.effectiveMax ?? 20;
  const armorCount = countArmorPieces(target);

  const isDragon = id === `${NS}:overworld_dragon` || id === "minecraft:ender_dragon" || hasFam("dragon");
  const isBoss = isDragon || maxHp >= 100 || hasFam("boss") || id === "minecraft:wither" || id === "minecraft:warden";
  const isSkeleton = hasFam("skeleton") || id.includes("skeleton") || id === "minecraft:stray" || id === "minecraft:bogged";
  const isUndead = hasFam("undead") || isSkeleton || id.includes("zombie") || id === "minecraft:husk" || id === "minecraft:drowned";
  const isOrc = id === `${NS}:orc` || hasFam("orc");
  const isWizard = id === `${NS}:wizard` || hasFam("wizard") || hasFam("spellcaster") || id === "minecraft:witch" || id === "minecraft:evocation_illager";
  const isIllager = hasFam("illager") || id.includes("pillager") || id.includes("vindicator") || id.includes("ravager");
  const isBeast = id === `${NS}:boar` || hasFam("boar") || hasFam("beast") || id === "minecraft:hoglin" || id === "minecraft:ravager" || id === "minecraft:spider" || id === "minecraft:cave_spider";
  const isGolem = hasFam("irongolem") || id.includes("golem");
  const isHeavy = maxHp >= 40 || isBoss || id === "minecraft:ravager" || id === "minecraft:iron_golem";

  return {
    id,
    maxHp,
    armorCount,
    isDragon,
    isBoss,
    isSkeleton,
    isUndead,
    isOrc,
    isWizard,
    isIllager,
    isBeast,
    isGolem,
    isHeavy,
    isUnarmored: armorCount === 0 && !isGolem,
  };
}

function isBackstab(attacker, victim) {
  try {
    const aDir = attacker.getViewDirection();
    const vDir = victim.getViewDirection();
    const dot = aDir.x * vDir.x + aDir.z * vDir.z;
    return dot > 0.55;
  } catch {
    return false;
  }
}

function prettyTargetName(id) {
  const short = id.includes(":") ? id.split(":")[1] : id;
  return short
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export function registerWeaponComponents(initEvent) {
  // Custom Item Component: Craftable Arcane Staves (Citrine, Sapphire, Ruby)
  initEvent.itemComponentRegistry.registerCustomComponent(`${NS}:arcane_staff`, {
    onUse({ source, itemStack }, { params }) {
      if (!source || source.typeId !== "minecraft:player") return;
      const element = params?.element ?? "radiant";
      const dim = source.dimension;
      const view = source.getViewDirection();
      const head = source.getHeadLocation();

      const spawnPos = {
        x: head.x + view.x * 1.4,
        y: head.y + view.y * 1.4 - 0.1,
        z: head.z + view.z * 1.4,
      };

      const projId = element === "fire" ? `${NS}:dragon_fireball` : `${NS}:arcane_bolt`;
      try {
        const bolt = dim.spawnEntity(projId, spawnPos);
        const projComp = bolt.getComponent("minecraft:projectile");
        if (projComp) {
          projComp.owner = source;
          projComp.shoot({ x: view.x * 1.9, y: view.y * 1.9, z: view.z * 1.9 });
        } else {
          bolt.applyImpulse({ x: view.x * 1.8, y: view.y * 1.8, z: view.z * 1.8 });
        }
        bolt.setDynamicProperty(`${NS}:staff_element`, element);

        const particle =
          element === "fire"
            ? "minecraft:basic_flame_particle"
            : element === "frost"
            ? "minecraft:snowflake_particle"
            : "minecraft:villager_happy";
        for (let step = 1; step <= 4; step++) {
          try {
            dim.spawnParticle(particle, {
              x: head.x + view.x * (0.8 + step * 0.7),
              y: head.y + view.y * (0.8 + step * 0.7),
              z: head.z + view.z * (0.8 + step * 0.7),
            });
          } catch {
            // Safe fallback
          }
        }
        dim.playSound(element === "fire" ? "mob.blaze.shoot" : "mob.evocation_illager.cast_spell", head);
      } catch {
        // Ignore if projectile blocked at world edge
      }

      // Apply 1 durability damage in Survival
      if (source.getGameMode() !== GameMode.Creative && itemStack) {
        try {
          const dur = itemStack.getComponent("minecraft:durability");
          const eq = source.getComponent("minecraft:equippable");
          if (dur && eq) {
            if (dur.damage + 1 >= dur.maxDurability) {
              eq.setEquipment(EquipmentSlot.Mainhand, undefined);
              dim.playSound("random.break", head);
            } else {
              dur.damage += 1;
              eq.setEquipment(EquipmentSlot.Mainhand, itemStack);
            }
          }
        } catch {
          // Safe fallback
        }
      }
    },
  });
}

export function initWeaponSystems() {
  // 1. Dynamic Damage Scaling on EVERY melee strike!
  world.afterEvents.entityHitEntity.subscribe((ev) => {
    const attacker = ev.damagingEntity;
    const victim = ev.hitEntity;
    if (!attacker || !victim || !victim.isValid) return;

    const hitKey = `${attacker.id}->${victim.id}`;
    if (activeBonusHits.has(hitKey)) return;

    const eq = attacker.getComponent("minecraft:equippable");
    const held = eq?.getEquipment(EquipmentSlot.Mainhand);
    const weapon = classifyWeapon(held);
    if (!weapon) return;

    const profile = inspectTarget(victim);
    let pctBonus = 0;
    let flatBonus = 0;
    const reasons = [];

    // Archetype-specific Dynamic Target Scaling
    if (weapon.archetype === "warhammer") {
      if (profile.armorCount > 0) {
        const armorPct = profile.armorCount * 18;
        pctBonus += armorPct;
        reasons.push(`Armor Crush +${armorPct}%`);
      }
      if (profile.isSkeleton || profile.isGolem) {
        pctBonus += 35;
        reasons.push("Bone/Plate Shatter +35%");
      }
      if (pctBonus > 0) {
        try {
          victim.addEffect("slowness", 45, { amplifier: 0, showParticles: false });
        } catch {
          // Ignore
        }
      }
    } else if (weapon.archetype === "battleaxe") {
      if (profile.isOrc || profile.isBeast || profile.isIllager) {
        pctBonus += 40;
        reasons.push("Brutal Cleave +40%");
      }
      if (profile.armorCount >= 1 && profile.armorCount <= 2) {
        pctBonus += 15;
        reasons.push("Shield Split +15%");
      }
    } else if (weapon.archetype === "halberd") {
      if (profile.isDragon) {
        pctBonus += 50;
        reasons.push("Dragon Piercer +50%");
      } else if (profile.isHeavy || profile.isBeast) {
        pctBonus += 35;
        reasons.push("Giant Impale +35%");
      }
    } else if (weapon.archetype === "dagger") {
      if (isBackstab(attacker, victim)) {
        pctBonus += 60;
        reasons.push("Backstab +60%");
      }
      if (profile.isWizard) {
        pctBonus += 40;
        reasons.push("Mage Slayer +40%");
      } else if (profile.isUnarmored && profile.maxHp <= 30) {
        pctBonus += 25;
        reasons.push("Quick Strike +25%");
      }
    } else if (weapon.archetype === "greatsword" || weapon.archetype === "dragonbane") {
      if (weapon.archetype === "dragonbane" && (profile.isDragon || profile.isBoss)) {
        pctBonus += 75;
        reasons.push("Dragonbane +75%");
      } else if (profile.isBoss || profile.isDragon || profile.isHeavy) {
        pctBonus += 35;
        reasons.push("Colossus Bane +35%");
      }
      // Sweeping AoE cleave against nearby monsters
      if (attacker.typeId === "minecraft:player") {
        try {
          const nearby = victim.dimension.getEntities({
            location: victim.location,
            maxDistance: 2.8,
            excludeFamilies: ["player", "villager", "inanimate"],
          });
          let cleaved = 0;
          for (const other of nearby) {
            if (other.id === victim.id || other.id === attacker.id || cleaved >= 3) continue;
            const cKey = `${attacker.id}->${other.id}`;
            activeBonusHits.add(cKey);
            try {
              other.applyDamage(Math.max(2, Math.round(weapon.base * 0.45)), {
                cause: EntityDamageCause.entityAttack,
                damagingEntity: attacker,
              });
              cleaved++;
            } finally {
              activeBonusHits.delete(cKey);
            }
          }
          if (cleaved > 0) reasons.push(`Sweep x${cleaved}`);
        } catch {
          // Ignore
        }
      }
    } else if (weapon.archetype === "sword") {
      if (profile.isUnarmored && profile.maxHp <= 26) {
        pctBonus += 25;
        reasons.push("Keen Edge +25%");
      }
    } else if (weapon.archetype === "staff") {
      if (profile.isUndead || profile.isWizard) {
        pctBonus += 45;
        reasons.push("Arcane Smite +45%");
      }
    }

    // Material Elemental Affinities
    if (weapon.material === "ruby" && (profile.isUndead || profile.id.includes("stray"))) {
      flatBonus += 2.0;
      reasons.push("Ruby Scorch");
      try {
        victim.setOnFire(3, true);
      } catch {
        // Ignore
      }
    } else if (weapon.material === "sapphire" && (profile.isDragon || profile.isWizard)) {
      flatBonus += 2.5;
      reasons.push("Sapphire Wardbreak");
    } else if (weapon.material === "emerald" && (profile.isOrc || profile.isIllager)) {
      flatBonus += 2.0;
      reasons.push("Emerald Bane");
    } else if (weapon.material === "bronze" && (profile.isBeast || profile.armorCount > 0)) {
      flatBonus += 1.5;
      reasons.push("Bronze Temper");
    }

    const bonusDamage = Math.round(((weapon.base * pctBonus) / 100 + flatBonus) * 10) / 10;
    if (bonusDamage >= 1.0) {
      activeBonusHits.add(hitKey);
      try {
        victim.applyDamage(bonusDamage, {
          cause: weapon.archetype === "staff" ? EntityDamageCause.magic : EntityDamageCause.entityAttack,
          damagingEntity: attacker,
        });
        victim.dimension.spawnParticle("minecraft:critical_hit_emitter", {
          x: victim.location.x,
          y: victim.location.y + 1.1,
          z: victim.location.z,
        });
      } catch {
        // Entity may already have died from base hit
      } finally {
        activeBonusHits.delete(hitKey);
      }

      if (attacker.typeId === "minecraft:player" && getPackSetting(`${NS}:show_combat_feedback`, true) !== false) {
        const targetLabel = prettyTargetName(victim.typeId);
        const armorTag = profile.armorCount > 0 ? ` §8[${profile.armorCount} Armor]` : "";
        try {
          attacker.onScreenDisplay.setActionBar(
            `§6${weapon.label} §7vs §f${targetLabel}${armorTag} §a(${reasons.join(", ")} +${bonusDamage.toFixed(1)} dmg)`
          );
        } catch {
          // Ignore
        }
      }
    }
  });

  // 2. Full Custom Armor Set Passive Bonuses (every 40 ticks = 2s)
  system.runInterval(() => {
    for (const player of world.getAllPlayers()) {
      try {
        const eq = player.getComponent("minecraft:equippable");
        if (!eq) continue;
        const head = eq.getEquipment(EquipmentSlot.Head)?.typeId ?? "";
        const chest = eq.getEquipment(EquipmentSlot.Chest)?.typeId ?? "";
        const legs = eq.getEquipment(EquipmentSlot.Legs)?.typeId ?? "";
        const feet = eq.getEquipment(EquipmentSlot.Feet)?.typeId ?? "";

        const isSet = (tier) =>
          head === `${NS}:${tier}_helmet` &&
          chest === `${NS}:${tier}_chestplate` &&
          legs === `${NS}:${tier}_leggings` &&
          feet === `${NS}:${tier}_boots`;

        if (isSet("ruby")) {
          player.addEffect("fire_resistance", 80, { amplifier: 0, showParticles: false });
        } else if (isSet("sapphire")) {
          player.addEffect("water_breathing", 80, { amplifier: 0, showParticles: false });
        } else if (isSet("bronze")) {
          const hp = player.getComponent("minecraft:health");
          if (hp && hp.currentValue <= hp.effectiveMax * 0.5) {
            player.addEffect("resistance", 80, { amplifier: 0, showParticles: false });
          }
        } else if (isSet("emerald")) {
          player.addEffect("speed", 80, { amplifier: 0, showParticles: false });
        }
      } catch {
        // Ignore
      }
    }
  }, 40);
}
