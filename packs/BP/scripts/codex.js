import { world, system, ItemStack } from "@minecraft/server";
import { ActionFormData } from "@minecraft/server-ui";
import { NS, getSeasonInfo } from "./seasons.js";
import { getWeatherLabel } from "./season_weather.js";
import { getNearestStructures } from "./structures.js";
import { openRacesChapter, describeRaceStrongholds } from "./races.js";

function compassBearing(from, to) {
  const dx = to.x - from.x;
  const dz = to.z - from.z;
  const angle = (Math.atan2(dz, dx) * 180) / Math.PI;
  // East = 0, South = 90, West = ±180, North = -90
  const dirs = ["E", "SE", "S", "SW", "W", "NW", "N", "NE"];
  const idx = Math.round(((angle + 360) % 360) / 45) % 8;
  return dirs[idx];
}

function showSundialInfo(player) {
  const { season, dayInSeason, daysPerSeason, year } = getSeasonInfo();
  player.sendMessage(
    `§8[§6Season Sundial§8] ${season.color}${season.icon} ${season.name} §7(Day ${dayInSeason}/${daysPerSeason}, Year ${year})\n` +
      `§7Weather: ${getWeatherLabel()}\n` +
      `§7Thriving Crops: §f${season.crops}\n` +
      `§7Tip: §oPlace Glass above farmland to build a Medieval Greenhouse for off-season crops!`
  );
  try {
    player.playSound("note.chime", { volume: 0.6, pitch: 1.2 });
  } catch {
    // Ignore
  }
}

function showWayfinderInfo(player) {
  const raceLines = describeRaceStrongholds(player);
  if (player.dimension.id !== "minecraft:overworld") {
    if (raceLines.length === 0) {
      player.sendMessage("§cThe Medieval Wayfinder only resonates in the Overworld.");
      return;
    }
    player.sendMessage(["§8=== §6Medieval Wayfinder — Nether Strongholds §8===", ...raceLines].join("\n"));
    return;
  }
  const nearby = getNearestStructures(player.location);
  const lines = ["§8=== §6Medieval Wayfinder — Nearest Landmarks §8==="];
  for (const s of nearby) {
    const dir = compassBearing(player.location, s);
    const status = s.generated ? "§a[Discovered]" : "§7[Unexplored]";
    lines.push(`§e${s.label}§7: §f~${s.dist}m ${dir} §8(X:${s.x}, Z:${s.z}) ${status}`);
  }
  if (raceLines.length > 0) lines.push("§8--- §5Race Strongholds §8---", ...raceLines);
  player.sendMessage(lines.join("\n"));
  try {
    player.playSound("block.bell.hit", { volume: 0.5, pitch: 1.4 });
  } catch {
    // Ignore
  }
}

async function openCodexMenu(player) {
  const { season, dayInSeason, daysPerSeason, year } = getSeasonInfo();
  const form = new ActionFormData()
    .title("Larson's Medieval Codex")
    .body(
      `§6Welcome to Larson's Medieval Mod!§r\n` +
        `Current Season: ${season.color}${season.icon} ${season.name} §7(Day ${dayInSeason}/${daysPerSeason}, Year ${year})§r\n` +
        `Choose a chapter below:`
    )
    .button("Seasons & Crops")
    .button("Dynamic Weapons & Staves")
    .button("Ores, Geodes & Tall Trees")
    .button("Medieval Mobs & Structures")
    .button("Races of the Realm")
    .button("Locate Nearest Structures");

  let res;
  try {
    res = await form.show(player);
  } catch {
    return;
  }
  if (res.canceled) return;

  const infoForm = new ActionFormData();
  if (res.selection === 0) {
    infoForm
      .title("Dynamic Seasons & Crops")
      .body(
        `§6Current Season: ${season.color}${season.name} §7(Day ${dayInSeason}/${daysPerSeason})§r\n` +
          `§6Current Weather: ${getWeatherLabel()}§r\n\n` +
          `§aSpring:§r Strawberries (1.85x), Wheat, Carrots, Potatoes\n` +
          `§eSummer:§r Golden Corn (1.85x), Melons, Sugar Cane\n` +
          `§6Autumn:§r Turnips (1.85x), Pumpkins, Beetroots\n` +
          `§bWinter:§r Frostberries (1.85x) & hardy Turnips\n\n` +
          `§6Seasonal Weather:§r\n` +
          `§a• Spring:§r Frequent rain showers & thunderstorms, petals on the breeze, and winter snow thaws away.\n` +
          `§e• Summer:§r Long golden days (the sun crawls slower), rare storms, fireflies on warm nights.\n` +
          `§6• Autumn:§r Gusting winds carry tumbling leaves; leaves drift down from the trees.\n` +
          `§b• Winter:§r Rain turns to snow in EVERY land and storms become blizzards. Snow piles up and ponds freeze.\n\n` +
          `§7• Break Tall Grass/Ferns or visit Market Towns (complete with Glass Greenhouses!) to gather seasonal seeds.\n` +
          `• Right-click mature crops to harvest & replant.\n` +
          `• Place Glass overhead to create a Greenhouse for off-season crops!`
      )
      .button("Close");
    await infoForm.show(player);
  } else if (res.selection === 1) {
    infoForm
      .title("Dynamic Weapons & Arcane Staves")
      .body(
        `§6Every weapon scales dynamically against what you fight:§r\n\n` +
          `§e• Warhammers:§r +18% per armor piece worn (up to +72%) & +35% vs Skeletons/Golems!\n` +
          `§e• Battleaxes:§r +40% vs Orcs, Wild Boars/Beasts & Illagers.\n` +
          `§e• Halberds:§r Extended 4.5-block piercing reach + +50% vs Dragons & +35% vs Large foes.\n` +
          `§e• Daggers:§r Ultra-fast +60% Backstab & +40% vs Wizards/Casters.\n` +
          `§e• Greatswords:§r +35% vs Bosses & Heavy foes + Sweeping AoE cleave!\n` +
          `§e• Arcane Staves (Right-Click to Cast!):§r\n` +
          `  §cRuby Ember Staff:§r Blazing fireball + AoE fire scorch.\n` +
          `  §bSapphire Frost Staff:§r Frost bolt + Slowness III & frost nova.\n` +
          `  §eCitrine Sun Staff:§r Radiant bolt + bonus Smite vs Undead/Wizards + heals caster 1 heart!`
      )
      .button("Close");
    await infoForm.show(player);
  } else if (res.selection === 2) {
    infoForm
      .title("Ores, Geodes & Tall Biome Trees")
      .body(
        `§c• Ruby Ore:§r Y -56 to 28. High-tier crimson tools, weapons & Fire-Resistant armor.\n` +
          `§9• Sapphire Ore:§r Y -48 to 40. Azure tools, weapons & Water-Breathing armor.\n` +
          `§a• Common Emeralds:§r Generates across ALL Overworld biomes (Y -48 to 96) for Emerald gear!\n` +
          `§6• Bronze Alloy:§r Craft 2 Copper + 1 Iron -> Raw Bronze Blend -> smelt into Bronze Ingots (Diamond-grade armor!).\n` +
          `§f• Quartz & §eCitrine Geodes:§r Underground crystal chambers with regenerating Budding blocks.\n` +
          `§2• Grand Open Forests:§r Every vanilla tree is gone. 114 custom tree species, up to 58 blocks tall, grow in open forests across all 66 Overworld surface biomes, with at least 6 kinds in each: Giant Sequoias & Coast Redwoods, Kapok Emergents & Banyan Halls, Wisteria Arbors, Moonlit Sakuras, Ghostwillows, Crimson Cap Titans & more!\n` +
          `§a• Azalea Giants:§r A flowering azalea hung with glow berries marks a Lush Cave. Dig beneath it!\n` +
          `§d• Blossom Leaves:§r Gather Wisteria Blossom & Moonpetal Blossom leaves with shears.`
      )
      .button("Close");
    await infoForm.show(player);
  } else if (res.selection === 3) {
    infoForm
      .title("Medieval Mobs & Grand Structures")
      .body(
        `§4• Overworld Dragon:§r 120 HP, NO regen towers! Guards grand scorched obsidian Treasure Hoards. Drops Dragon Scales for the Dragonbane Greatsword.\n` +
          `§6• Wild Boars:§r Hostile tusked pigs roaming forests, plains & taigas.\n` +
          `§2• Orcs:§r Brutal green warriors garrisoning Keeps & Catacombs.\n` +
          `§5• Wizards:§r Arcane spellcasters inhabiting Grand Wizard Towers & dark forests.\n` +
          `§e• Market Towns:§r Sprawling towns that replace vanilla villages, built from connected pieces in four regional styles (Heartland, Northern Timber, Sandstone, Savanna): a fountain market plaza, church, town hall, tavern, workshops, windmills, glass greenhouses, farms & winding lamplit streets.\n` +
          `§e• Royal Citadels:§r A 41x41 castle ringed by walled baileys, a moated twin-tower barbican and its own castle town.\n` +
          `§c• Brigand Watchforts:§r Timber keeps and raider camps in the hills. Every pillager outpost is seized by brigands and rebuilt as one!\n` +
          `§b• Wild Lands:§r Mountain Monasteries with cloisters & bell towers, Swamp Stilt Hamlets on boardwalks, and Badlands Mining Holds whose shafts drop into ore-rich galleries.\n` +
          `§e• Grand Landmarks:§r Citadel Keeps, 38-tall Wizard Towers, 4-wing Spiral-Stair Catacombs & Dragon Amphitheaters!`
      )
      .button("Close");
    await infoForm.show(player);
  } else if (res.selection === 4) {
    await openRacesChapter(player);
  } else if (res.selection === 5) {
    showWayfinderInfo(player);
  }
}

export function registerUtilityComponents(initEvent) {
  initEvent.itemComponentRegistry.registerCustomComponent(`${NS}:utility_item`, {
    onUse({ source }, { params }) {
      if (!source || source.typeId !== "minecraft:player") return;
      const action = params?.action;
      if (action === "codex") {
        system.run(() => openCodexMenu(source));
      } else if (action === "sundial") {
        showSundialInfo(source);
      } else if (action === "wayfinder") {
        showWayfinderInfo(source);
      }
    },
  });
}

export function initCodexStarterGift() {
  world.afterEvents.playerSpawn.subscribe((ev) => {
    const player = ev.player;
    if (!ev.initialSpawn || !player || !player.isValid) return;
    if (player.getDynamicProperty(`${NS}:got_codex`)) return;

    system.runTimeout(() => {
      if (!player.isValid) return;
      try {
        const inv = player.getComponent("minecraft:inventory")?.container;
        if (inv) {
          inv.addItem(new ItemStack(`${NS}:medieval_codex`, 1));
        }
        player.setDynamicProperty(`${NS}:got_codex`, true);
        player.sendMessage(
          "§6Welcome to Larson's Medieval Mod! §7Use your §eMedieval Codex §7to view Seasons, Weapon Scaling, Ores/Geodes, and locate Market Towns, Citadels, Keeps, Wizard Towers, Dungeons & Dragon Hoards!"
        );
      } catch {
        // Ignore
      }
    }, 20);
  });
}
