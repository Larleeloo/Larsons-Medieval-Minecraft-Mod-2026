import { world, system, EquipmentSlot, EntityDamageCause, GameMode } from "@minecraft/server";
import { NS, getPackSetting } from "./seasons.js";

// Guard against recursive damage triggers from applyDamage
const activeBonusHits = new Set();

// Track active staff-cast projectiles for trails, elemental impacts, and lifetime cleanup
const activeStaffProjectiles = new Map();
// Track mob-cast custom projectiles (Overworld Dragon & Wizard) for clean auto-despawn
const trackedMobProjectiles = new Map();

const STAFF_FX = {
  fire: {
    label: "§cRuby Flame Orb",
    trailParticle: "minecraft:basic_flame_particle",
    burstParticle: "minecraft:lava_particle",
    castSound: "mob.blaze.shoot",
    hitSound: "mob.ghast.fireball",
  },
  frost: {
    label: "§bSapphire Frost Bolt",
    trailParticle: "minecraft:blue_flame_particle",
    burstParticle: "minecraft:endrod",
    castSound: "mob.evocation_illager.cast_spell",
    hitSound: "random.glass",
  },
  radiant: {
    label: "§eCitrine Radiant Bolt",
    trailParticle: "minecraft:endrod",
    burstParticle: "minecraft:totem_particle",
    castSound: "mob.evocation_illager.cast_spell",
    hitSound: "note.chime",
  },
};

function spawnParticleRing(dim, particleId, center, count = 8, radius = 1.2, yOffset = 0.6) {
  for (let i = 0; i < count; i++) {
    const angle = (Math.PI * 2 * i) / count;
    try {
      dim.spawnParticle(particleId, {
        x: center.x + Math.cos(angle) * radius,
        y: center.y + yOffset + (i % 2) * 0.35,
        z: center.z + Math.sin(angle) * radius,
      });
    } catch {
      // Safe fallback if particle is out of loaded bounds
    }
  }
}

function applyStaffElementalImpact(element, directTarget, impactLoc, caster, dim, baseDamage = 9, includeBaseDamage = false) {
  const fx = STAFF_FX[element] ?? STAFF_FX.radiant;
  spawnParticleRing(dim, fx.trailParticle, impactLoc, 10, 1.35, 0.5);
  spawnParticleRing(dim, fx.burstParticle, impactLoc, 8, 0.7, 0.9);
  try {
    dim.playSound(fx.hitSound, impactLoc, { volume: 0.85, pitch: element === "frost" ? 1.35 : 1.15 });
  } catch {
    // Ignore sound fallback
  }

  const casterId = caster?.isValid ? caster.id : null;
  let hitCount = 0;

  const damageEntitySafe = (target, amount, cause) => {
    if (!target || !target.isValid) return;
    if (casterId && target.id === casterId) return;
    const key = `${casterId ?? "spell"}->${target.id}`;
    if (activeBonusHits.has(key)) return;
    activeBonusHits.add(key);
    try {
      const opts = caster && caster.isValid ? { cause, damagingEntity: caster } : { cause };
      target.applyDamage(amount, opts);
      hitCount++;
    } catch {
      // Entity may already be dead
    } finally {
      activeBonusHits.delete(key);
    }
  };

  // Direct hit bonus & status effects
  if (directTarget && directTarget.isValid && directTarget.id !== casterId) {
    const profile = inspectTarget(directTarget);
    if (element === "fire") {
      try {
        directTarget.setOnFire(5, true);
      } catch {
        // Ignore
      }
      if (includeBaseDamage) {
        damageEntitySafe(directTarget, baseDamage + 4, EntityDamageCause.fire);
      } else {
        system.runTimeout(() => {
          if (directTarget.isValid) damageEntitySafe(directTarget, 4, EntityDamageCause.fire);
        }, 11);
      }
    } else if (element === "frost") {
      try {
        directTarget.addEffect("slowness", 100, { amplifier: 2, showParticles: true });
        directTarget.addEffect("weakness", 80, { amplifier: 0, showParticles: false });
      } catch {
        // Ignore
      }
      if (includeBaseDamage) {
        damageEntitySafe(directTarget, baseDamage + 5, EntityDamageCause.magic);
      } else {
        system.runTimeout(() => {
          if (directTarget.isValid) damageEntitySafe(directTarget, 5, EntityDamageCause.magic);
        }, 11);
      }
    } else {
      const smite = profile.isUndead || profile.isWizard ? 8 : 0;
      if (includeBaseDamage) {
        damageEntitySafe(directTarget, baseDamage + 5 + smite, EntityDamageCause.magic);
      } else {
        system.runTimeout(() => {
          if (directTarget.isValid) damageEntitySafe(directTarget, 5 + smite, EntityDamageCause.magic);
        }, 11);
      }
    }
  }

  // Elemental AoE pulse around impact point
  const aoeRadius = element === "fire" ? 3.6 : 3.4;
  try {
    const nearby = dim.getEntities({
      location: impactLoc,
      maxDistance: aoeRadius,
      excludeFamilies: ["player", "villager", "inanimate", "projectile"],
    });
    for (const mob of nearby) {
      if (!mob.isValid || mob.id === casterId) continue;
      if (directTarget && mob.id === directTarget.id) continue;
      if (element === "fire") {
        damageEntitySafe(mob, 6, EntityDamageCause.fire);
        try {
          mob.setOnFire(4, true);
        } catch {
          // Ignore
        }
      } else if (element === "frost") {
        damageEntitySafe(mob, 4, EntityDamageCause.magic);
        try {
          mob.addEffect("slowness", 80, { amplifier: 1, showParticles: true });
        } catch {
          // Ignore
        }
      } else {
        const prof = inspectTarget(mob);
        const dmg = prof.isUndead || prof.isWizard ? 9 : 4;
        damageEntitySafe(mob, dmg, EntityDamageCause.magic);
      }
    }
  } catch {
    // Ignore unloaded entities
  }

  // Radiant Citrine Staff restores 1 heart to the caster when striking foes
  if (element === "radiant" && hitCount > 0 && caster && caster.isValid) {
    try {
      const hp = caster.getComponent("minecraft:health");
      if (hp && hp.currentValue > 0 && hp.currentValue < hp.effectiveMax) {
        hp.setCurrentValue(Math.min(hp.effectiveMax, hp.currentValue + 2));
      }
    } catch {
      // Ignore
    }
  }
}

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
      const baseDamage = params?.base_damage ?? 9;
      const fx = STAFF_FX[element] ?? STAFF_FX.radiant;
      const dim = source.dimension;
      const view = source.getViewDirection();
      const head = source.getHeadLocation();

      // Immediate spell cast sound & forward beam particles
      try {
        dim.playSound(fx.castSound, head, { volume: 0.9, pitch: element === "fire" ? 1.0 : 1.25 });
      } catch {
        // Ignore
      }
      for (let step = 1; step <= 4; step++) {
        try {
          dim.spawnParticle(fx.trailParticle, {
            x: head.x + view.x * (0.75 + step * 0.55),
            y: head.y + view.y * (0.75 + step * 0.55) - 0.08,
            z: head.z + view.z * (0.75 + step * 0.55),
          });
        } catch {
          // Safe fallback
        }
      }

      // Close-range point-blank hit check so casting right in a mob's face always lands cleanly!
      let handledPointBlank = false;
      try {
        const closeHits = source.getEntitiesFromViewDirection({ maxDistance: 3.2 });
        for (const hit of closeHits) {
          const target = hit.entity;
          if (!target || !target.isValid || target.id === source.id) continue;
          applyStaffElementalImpact(element, target, target.location, source, dim, baseDamage, true);
          handledPointBlank = true;
          break;
        }
      } catch {
        // Ignore viewcast errors
      }

      if (!handledPointBlank) {
        const spawnPos = {
          x: head.x + view.x * 1.45,
          y: head.y + view.y * 1.45 - 0.1,
          z: head.z + view.z * 1.45,
        };
        const projId = element === "fire" ? `${NS}:dragon_fireball` : `${NS}:arcane_bolt`;
        let launched = false;
        try {
          const bolt = dim.spawnEntity(projId, spawnPos);
          const projComp = bolt.getComponent("minecraft:projectile");
          if (projComp) {
            projComp.owner = source;
            projComp.shoot({ x: view.x * 2.05, y: view.y * 2.05, z: view.z * 2.05 });
          } else {
            bolt.applyImpulse({ x: view.x * 1.9, y: view.y * 1.9, z: view.z * 1.9 });
          }
          activeStaffProjectiles.set(bolt.id, {
            entity: bolt,
            element,
            owner: source,
            dim,
            baseDamage,
            spawnedTick: system.currentTick,
          });
          launched = true;
        } catch {
          // Fallback if player is pressed flush against a solid wall
        }

        if (!launched) {
          try {
            const blockHit = source.getBlockFromViewDirection({ maxDistance: 2.5 });
            if (blockHit?.block) {
              applyStaffElementalImpact(element, null, blockHit.block.location, source, dim, baseDamage, true);
            }
          } catch {
            // Ignore
          }
        }
      }

      if (getPackSetting(`${NS}:show_combat_feedback`, true) !== false) {
        try {
          source.onScreenDisplay.setActionBar(`${fx.label} §7cast!`);
        } catch {
          // Ignore
        }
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
  // 0. Arcane Staff Projectile Impacts, Trails & Clean Auto-Despawn
  world.afterEvents.projectileHitEntity.subscribe((ev) => {
    const proj = ev.projectile;
    if (!proj) return;
    const rec = activeStaffProjectiles.get(proj.id);
    if (!rec) return;
    activeStaffProjectiles.delete(proj.id);
    const hitEnt = ev.getEntityHit()?.entity ?? null;
    const loc = ev.location ?? hitEnt?.location;
    if (loc) {
      applyStaffElementalImpact(rec.element, hitEnt, loc, rec.owner, rec.dim, rec.baseDamage, false);
    }
  });

  world.afterEvents.projectileHitBlock.subscribe((ev) => {
    const proj = ev.projectile;
    if (!proj) return;
    const rec = activeStaffProjectiles.get(proj.id);
    if (!rec) return;
    activeStaffProjectiles.delete(proj.id);
    const loc = ev.location ?? ev.getBlockHit()?.block?.location;
    if (loc) {
      applyStaffElementalImpact(rec.element, null, loc, rec.owner, rec.dim, rec.baseDamage, false);
    }
  });

  // Track wild Dragon/Wizard custom projectiles so missed shots despawn cleanly after 8s
  world.afterEvents.entitySpawn.subscribe((ev) => {
    const e = ev.entity;
    if (!e || !e.isValid) return;
    if (e.typeId === `${NS}:dragon_fireball` || e.typeId === `${NS}:arcane_bolt`) {
      if (!activeStaffProjectiles.has(e.id)) {
        trackedMobProjectiles.set(e.id, { entity: e, spawnedTick: system.currentTick });
      }
    }
  });

  // Particle trails & projectile lifetime cleanup (every 2 ticks)
  system.runInterval(() => {
    const now = system.currentTick;
    for (const [id, rec] of activeStaffProjectiles.entries()) {
      if (!rec.entity || !rec.entity.isValid) {
        activeStaffProjectiles.delete(id);
        continue;
      }
      if (now - rec.spawnedTick > 140) {
        try {
          rec.entity.remove();
        } catch {
          // Ignore
        }
        activeStaffProjectiles.delete(id);
        continue;
      }
      const fx = STAFF_FX[rec.element] ?? STAFF_FX.radiant;
      try {
        rec.dim.spawnParticle(fx.trailParticle, rec.entity.location);
      } catch {
        // Ignore out-of-bounds
      }
    }

    for (const [id, rec] of trackedMobProjectiles.entries()) {
      if (!rec.entity || !rec.entity.isValid) {
        trackedMobProjectiles.delete(id);
        continue;
      }
      if (now - rec.spawnedTick > 160) {
        try {
          rec.entity.remove();
        } catch {
          // Ignore
        }
        trackedMobProjectiles.delete(id);
      }
    }
  }, 2);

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
