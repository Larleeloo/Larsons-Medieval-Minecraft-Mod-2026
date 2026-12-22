import { system, world } from "@minecraft/server";
import { registerSeasonComponents, initSeasonSystems } from "./seasons.js";
import { initSeasonWeather } from "./season_weather.js";
import { registerGeodeComponents } from "./geodes.js";
import { registerWeaponComponents, initWeaponSystems } from "./weapons.js";
import { initMobSystems } from "./mobs.js";
import { initRaceSystems } from "./races.js";
import { initStructureSystems } from "./structures.js";
import { registerUtilityComponents, initCodexStarterGift } from "./codex.js";

// Scripting V2 Early Execution: register all custom block & item components
system.beforeEvents.startup.subscribe((initEvent) => {
  registerSeasonComponents(initEvent);
  registerGeodeComponents(initEvent);
  registerWeaponComponents(initEvent);
  registerUtilityComponents(initEvent);
});

// Scripting V2 World Load: start all active gameplay loops & event listeners
world.afterEvents.worldLoad.subscribe(() => {
  initSeasonSystems();
  initSeasonWeather();
  initWeaponSystems();
  initStructureSystems();
  initMobSystems();
  initRaceSystems();
  initCodexStarterGift();
});
