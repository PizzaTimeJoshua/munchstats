// MunchStats Damage Calculator
var t = window.msT || function (s) { return s; };
// Attacker = your Pokemon (fully editable stats/move/item/ability).
// Defender = average opponent based on usage-weighted stat distributions.

// ─── NATURES ─────────────────────────────────────────────────────────────────
// Each entry maps stat keys to their multiplier (1.1 boost, 0.9 nerf; omitted = 1.0).
const NATURES = {
  Hardy:{}, Docile:{}, Serious:{}, Bashful:{}, Quirky:{},
  Lonely:{atk:1.1,def:0.9}, Brave:{atk:1.1,spe:0.9}, Adamant:{atk:1.1,spa:0.9}, Naughty:{atk:1.1,spd:0.9},
  Bold:{def:1.1,atk:0.9},   Relaxed:{def:1.1,spe:0.9}, Impish:{def:1.1,spa:0.9}, Lax:{def:1.1,spd:0.9},
  Timid:{spe:1.1,atk:0.9},  Hasty:{spe:1.1,def:0.9},  Jolly:{spe:1.1,spa:0.9},  Naive:{spe:1.1,spd:0.9},
  Modest:{spa:1.1,atk:0.9}, Mild:{spa:1.1,def:0.9},   Quiet:{spa:1.1,spe:0.9},  Rash:{spa:1.1,spd:0.9},
  Calm:{spd:1.1,atk:0.9},   Gentle:{spd:1.1,def:0.9}, Sassy:{spd:1.1,spe:0.9},  Careful:{spd:1.1,spa:0.9},
};

// ─── TYPE CHART (Gen 9 / SV) ─────────────────────────────────────────────────
const TYPE_CHART = {
  Normal:   { Normal:1, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:1, Rock:0.5, Ghost:0, Dragon:1, Dark:1, Steel:0.5, Fairy:1, Stellar:1 },
  Fire:     { Normal:1, Fire:0.5, Water:0.5, Electric:1, Grass:2, Ice:2, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:2, Rock:0.5, Ghost:1, Dragon:0.5, Dark:1, Steel:2, Fairy:1, Stellar:1 },
  Water:    { Normal:1, Fire:2, Water:0.5, Electric:1, Grass:0.5, Ice:1, Fighting:1, Poison:1, Ground:2, Flying:1, Psychic:1, Bug:1, Rock:2, Ghost:1, Dragon:0.5, Dark:1, Steel:1, Fairy:1, Stellar:1 },
  Electric: { Normal:1, Fire:1, Water:2, Electric:0.5, Grass:0.5, Ice:1, Fighting:1, Poison:1, Ground:0, Flying:2, Psychic:1, Bug:1, Rock:1, Ghost:1, Dragon:0.5, Dark:1, Steel:1, Fairy:1, Stellar:1 },
  Grass:    { Normal:1, Fire:0.5, Water:2, Electric:1, Grass:0.5, Ice:1, Fighting:1, Poison:0.5, Ground:2, Flying:0.5, Psychic:1, Bug:0.5, Rock:2, Ghost:1, Dragon:0.5, Dark:1, Steel:0.5, Fairy:1, Stellar:1 },
  Ice:      { Normal:1, Fire:0.5, Water:0.5, Electric:1, Grass:2, Ice:0.5, Fighting:1, Poison:1, Ground:2, Flying:2, Psychic:1, Bug:1, Rock:1, Ghost:1, Dragon:2, Dark:1, Steel:0.5, Fairy:1, Stellar:1 },
  Fighting: { Normal:2, Fire:1, Water:1, Electric:1, Grass:1, Ice:2, Fighting:1, Poison:0.5, Ground:1, Flying:0.5, Psychic:0.5, Bug:0.5, Rock:2, Ghost:0, Dragon:1, Dark:2, Steel:2, Fairy:0.5, Stellar:1 },
  Poison:   { Normal:1, Fire:1, Water:1, Electric:1, Grass:2, Ice:1, Fighting:1, Poison:0.5, Ground:0.5, Flying:1, Psychic:1, Bug:1, Rock:0.5, Ghost:0.5, Dragon:1, Dark:1, Steel:0, Fairy:2, Stellar:1 },
  Ground:   { Normal:1, Fire:2, Water:1, Electric:2, Grass:0.5, Ice:1, Fighting:1, Poison:2, Ground:1, Flying:0, Psychic:1, Bug:0.5, Rock:2, Ghost:1, Dragon:1, Dark:1, Steel:2, Fairy:1, Stellar:1 },
  Flying:   { Normal:1, Fire:1, Water:1, Electric:0.5, Grass:2, Ice:1, Fighting:2, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:2, Rock:0.5, Ghost:1, Dragon:1, Dark:1, Steel:0.5, Fairy:1, Stellar:1 },
  Psychic:  { Normal:1, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:2, Poison:2, Ground:1, Flying:1, Psychic:0.5, Bug:1, Rock:1, Ghost:1, Dragon:1, Dark:0, Steel:0.5, Fairy:1, Stellar:1 },
  Bug:      { Normal:1, Fire:0.5, Water:1, Electric:1, Grass:2, Ice:1, Fighting:0.5, Poison:0.5, Ground:1, Flying:0.5, Psychic:2, Bug:1, Rock:1, Ghost:0.5, Dragon:1, Dark:2, Steel:0.5, Fairy:0.5, Stellar:1 },
  Rock:     { Normal:1, Fire:2, Water:1, Electric:1, Grass:1, Ice:2, Fighting:0.5, Poison:1, Ground:0.5, Flying:2, Psychic:1, Bug:2, Rock:1, Ghost:1, Dragon:1, Dark:1, Steel:0.5, Fairy:1, Stellar:1 },
  Ghost:    { Normal:0, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:2, Bug:1, Rock:1, Ghost:2, Dragon:1, Dark:0.5, Steel:1, Fairy:1, Stellar:1 },
  Dragon:   { Normal:1, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:1, Rock:1, Ghost:1, Dragon:2, Dark:1, Steel:0.5, Fairy:0, Stellar:1 },
  Dark:     { Normal:1, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:0.5, Poison:1, Ground:1, Flying:1, Psychic:2, Bug:1, Rock:1, Ghost:2, Dragon:1, Dark:0.5, Steel:1, Fairy:0.5, Stellar:1 },
  Steel:    { Normal:1, Fire:0.5, Water:0.5, Electric:0.5, Grass:1, Ice:2, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:1, Rock:2, Ghost:1, Dragon:1, Dark:1, Steel:0.5, Fairy:2, Stellar:1 },
  Fairy:    { Normal:1, Fire:0.5, Water:1, Electric:1, Grass:1, Ice:1, Fighting:2, Poison:0.5, Ground:1, Flying:1, Psychic:1, Bug:1, Rock:1, Ghost:1, Dragon:2, Dark:2, Steel:0.5, Fairy:1, Stellar:1 },
  Stellar:  { Normal:1, Fire:1, Water:1, Electric:1, Grass:1, Ice:1, Fighting:1, Poison:1, Ground:1, Flying:1, Psychic:1, Bug:1, Rock:1, Ghost:1, Dragon:1, Dark:1, Steel:1, Fairy:1, Stellar:1 },
};

const TYPE_COLORS = {
  Normal:"#a8a878", Fire:"#f08030", Water:"#6890f0", Electric:"#f8d030",
  Grass:"#78c850", Ice:"#98d8d8", Fighting:"#c03028", Poison:"#a040a0",
  Ground:"#e0c068", Flying:"#a890f0", Psychic:"#f85888", Bug:"#a8b820",
  Rock:"#b8a038", Ghost:"#705898", Dragon:"#7038f8", Dark:"#705848",
  Steel:"#b8b8d0", Fairy:"#f0b6bc", Stellar:"#40a0ff",
};

const TYPE_BOOST_ITEMS = {
  "Silk Scarf":"Normal","Charcoal":"Fire","Mystic Water":"Water","Magnet":"Electric",
  "Miracle Seed":"Grass","Never-Melt Ice":"Ice","Black Belt":"Fighting","Poison Barb":"Poison",
  "Soft Sand":"Ground","Sharp Beak":"Flying","Twisted Spoon":"Psychic","Odd Incense":"Psychic",
  "Silver Powder":"Bug","Hard Stone":"Rock","Rock Incense":"Rock","Spell Tag":"Ghost",
  "Dragon Fang":"Dragon","Black Glasses":"Dark","Metal Coat":"Steel","Fairy Feather":"Fairy",
  "Sea Incense":"Water","Wave Incense":"Water","Rose Incense":"Grass","Pure Incense":"Normal",
};

const RESIST_BERRIES = {
  "Occa Berry":"Fire","Passho Berry":"Water","Wacan Berry":"Electric","Rindo Berry":"Grass",
  "Yache Berry":"Ice","Chople Berry":"Fighting","Kebia Berry":"Poison","Shuca Berry":"Ground",
  "Coba Berry":"Flying","Payapa Berry":"Psychic","Tanga Berry":"Bug","Charti Berry":"Rock",
  "Kasib Berry":"Ghost","Haban Berry":"Dragon","Colbur Berry":"Dark","Babiri Berry":"Steel",
  "Roseli Berry":"Fairy","Chilan Berry":"Normal",
};

const TYPE_IMMUNITY_ABILITIES = {
  "Flash Fire":"Fire","Levitate":"Ground","Storm Drain":"Water",
  "Lightning Rod":"Electric","Volt Absorb":"Electric","Water Absorb":"Water",
  "Sap Sipper":"Grass","Motor Drive":"Electric","Earth Eater":"Ground",
  "Soundproof":"_sound","Bulletproof":"_ball",
};

// ─── ABILITY ACTIVATIONS ─────────────────────────────────────────────────────
// Abilities with a toggle checkbox: "activated" means their switch-in or
// trigger effect has occurred.  Abilities NOT listed here are passive
// (always-on) and have no checkbox (e.g. Technician, Levitate, Adaptability).
const ABILITY_ACTIVATIONS = {
  // ── Default ON (switch-in) ──
  "Intimidate": {
    defaultOn: true, target: "opponent", desc: "\u22121 Atk to opponent",
    boosts: { atk: -1 },
    immuneAbilities: [
      "Inner Focus","Scrappy","Oblivious","Own Tempo",
      "Clear Body","White Smoke","Full Metal Body","Hyper Cutter",
    ],
    reactions: {
      "Contrary":     { replace: { atk: 1 } },
      "Defiant":      { extra: { atk: 2 } },
      "Competitive":  { extra: { spa: 2 } },
      "Mirror Armor": { reflect: true },
    },
  },
  "Intrepid Sword":  { defaultOn: true, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Dauntless Shield": { defaultOn: true, target: "self", desc: "+1 Def",  boosts: { def: 1 } },
  "Embody Aspect (Teal Mask)":        { defaultOn: true, target: "self", desc: "+1 Spe", boosts: { spe: 1 } },
  "Embody Aspect (Wellspring Mask)":  { defaultOn: true, target: "self", desc: "+1 SpD", boosts: { spd: 1 } },
  "Embody Aspect (Hearthflame Mask)": { defaultOn: true, target: "self", desc: "+1 Atk", boosts: { atk: 1 } },
  "Embody Aspect (Cornerstone Mask)": { defaultOn: true, target: "self", desc: "+1 Def", boosts: { def: 1 } },

  // ── Default OFF (conditional triggers) ──
  "Electromorphosis": { defaultOn: false, target: "self", desc: "Charge (2\u00d7 Elec)", effect: "charge" },
  "Wind Power":       { defaultOn: false, target: "self", desc: "Charge (2\u00d7 Elec)", effect: "charge" },
  "Unburden":         { defaultOn: false, target: "self", desc: "2\u00d7 Speed", effect: "unburden" },
  "Flash Fire":       { defaultOn: false, target: "self", desc: "+50% Fire",  effect: "flashfire" },
  "Justified":        { defaultOn: false, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Moxie":            { defaultOn: false, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Chilling Neigh":   { defaultOn: false, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Grim Neigh":       { defaultOn: false, target: "self", desc: "+1 SpA",  boosts: { spa: 1 } },
  "Beast Boost":      { defaultOn: false, target: "self", desc: "+1 highest stat", boosts: { atk: 1 } },
  "Weak Armor":       { defaultOn: false, target: "self", desc: "\u22121 Def +2 Spe", boosts: { def: -1, spe: 2 } },
  "Steam Engine":     { defaultOn: false, target: "self", desc: "+6 Spe",  boosts: { spe: 6 } },
  "Wind Rider":       { defaultOn: false, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Thermal Exchange": { defaultOn: false, target: "self", desc: "+1 Atk",  boosts: { atk: 1 } },
  "Stamina":          { defaultOn: false, target: "self", desc: "+1 Def",  boosts: { def: 1 } },
  "Seed Sower":       { defaultOn: false, target: "self", desc: "Grassy Terrain", effect: "grassyterrain" },
  "Berserk":          { defaultOn: false, target: "self", desc: "+1 SpA",  boosts: { spa: 1 } },
  "Soul-Heart":       { defaultOn: false, target: "self", desc: "+1 SpA",  boosts: { spa: 1 } },
  "Anger Point":      { defaultOn: false, target: "self", desc: "+6 Atk",  boosts: { atk: 6 } },
  "Water Compaction":  { defaultOn: false, target: "self", desc: "+2 Def",  boosts: { def: 2 } },
  "Anger Shell":      { defaultOn: false, target: "self", desc: "\u22121 Def/SpD +1 Atk/SpA/Spe", boosts: { def:-1, spd:-1, atk:1, spa:1, spe:1 } },
  "Rattled":          { defaultOn: false, target: "self", desc: "+1 Spe",  boosts: { spe: 1 } },
  "Cotton Down":      { defaultOn: false, target: "opponent", desc: "\u22121 Spe to opponent", boosts: { spe: -1 } },
};

// ─── GENERATIONS ─────────────────────────────────────────────────────────────
// window.calcRules holds what the chosen format is played with: its generation,
// level and game type (munchstats/battle_rules.py). Gens 1 to 8 always run on
// @smogon/calc, with that generation's rules and data. The local engine below
// only knows Gen 9 and only stands in there.
const CURRENT_GENERATION = 9;

function calcGeneration() {
  return Number(window.calcRules?.generation) || CURRENT_GENERATION;
}

function isOldGeneration() {
  return calcGeneration() < CURRENT_GENERATION;
}

// Gens 1 and 2 have DVs from 0 to 15 where later ones have IVs, no natures and
// no limit on EVs. Their damage has 39 possible rolls instead of 16.
function usesDVs() {
  return calcGeneration() <= 2;
}

function maxIVInput() { return usesDVs() ? 15 : 31; }

function neutralEVs() { return Array(6).fill(usesDVs() ? 252 : 0); }

// @smogon/calc's types, moves, items and abilities for the format's generation.
function generationData() {
  return getOfficialCalc()?.Generations?.get(calcGeneration()) || null;
}

function toCalcId(name) {
  return String(name || "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

// A pasted set can carry an ability or item from a later generation than the
// format's. It does nothing there.
function onlyGenerationGear(pokemon) {
  const gen = isOldGeneration() ? generationData() : null;
  if (!gen || !pokemon) return pokemon;
  const { ability, item } = pokemon;
  return {
    ...pokemon,
    ability: ability && gen.abilities.get(toCalcId(ability)) ? ability : "",
    item: item && gen.items.get(toCalcId(item)) ? item : "",
  };
}

// Attacks without a power of their own whose damage can still be worked out, by
// @smogon/calc or by ownRolls(), and what the move list shows in its place.
const COMPUTED_MOVES = {
  return: 102, frustration: 102, pikapapow: 102, veeveevolley: 102,
  trumpcard: 40,  // until its last few PP
  seismictoss: "fixed", nightshade: "fixed", dragonrage: "fixed", sonicboom: "fixed",
  finalgambit: "fixed", naturesmadness: "fixed", guardianofalola: "fixed",
  superfang: "fixed", ruination: "fixed",
  fissure: "ohko", guillotine: "ohko", horndrill: "ohko", sheercold: "ohko",
  psywave: "random",
  flail: "varies", reversal: "varies", crushgrip: "varies", wringout: "varies", hardpress: "varies",
  gyroball: "varies", electroball: "varies", heatcrash: "varies", heavyslam: "varies",
  fling: "varies", naturalgift: "varies", punishment: "varies",
  present: "varies", magnitude: "varies",
};

// [power, chances]. Present can also heal its target, which is the 0.
const RANDOM_POWERS = {
  present: [[0, 2], [40, 4], [80, 3], [120, 1]],
  magnitude: [[10, 1], [30, 2], [50, 4], [70, 6], [90, 4], [110, 2], [150, 1]],
};

function computedMovePower(move) {
  return move?.category !== "Status" ? COMPUTED_MOVES[move?.id] || null : null;
}

// Nothing on the field or on either Pokémon changes the damage.
function isFixedDamageMove(move) {
  return ["fixed", "ohko", "random"].includes(computedMovePower(move));
}

// Why there is no damage to show for a move, or "" if there is. What the move
// does can hang on things this page is never told.
function noDamageReason(move, user) {
  const item = onlyGenerationGear(user)?.item || "";
  let reason = "";
  if (move.category === "Status") {
    reason = t("{move} is a status move, so there is no damage to calculate.");
  } else if (["counter", "mirrorcoat", "metalburst", "comeuppance", "bide"].includes(move.id)) {
    reason = t("{move} returns the damage its user has just taken, so it depends on the attack it answers.");
  } else if (move.id === "endeavor") {
    reason = t("{move} brings the target down to its user's HP, so it depends on how much HP both have left.");
  } else if (move.id === "beatup") {
    reason = t("{move} hits once for each healthy team member, so it depends on the whole team.");
  } else if (move.id === "spitup") {
    reason = t("{move} depends on how many times its user has used Stockpile.");
  } else if ((move.id === "fling" && (!item || item === "None"))
      || (move.id === "naturalgift" && !item.endsWith("Berry"))) {
    reason = t("{move} fails without an item it can use.");
  } else if (!isDamagingMove(move)) {
    reason = t("{move} does not have supported damage data, so there is no damage to calculate.");
  }
  return reason.replace("{move}", move.name);
}

// ABILITY_ACTIVATIONS describes abilities as they are now. Two used to differ.
function abilityActivation(ability) {
  const act = ABILITY_ACTIVATIONS[ability];
  const generation = calcGeneration();
  if (ability === "Intimidate" && generation < 8) {
    const later = ["Inner Focus", "Scrappy", "Oblivious", "Own Tempo"];
    return { ...act, immuneAbilities: act.immuneAbilities.filter(name => !later.includes(name)) };
  }
  if (ability === "Weak Armor" && generation < 7) {
    return { ...act, desc: "\u22121 Def +1 Spe", boosts: { def: -1, spe: 1 } };
  }
  return act;
}

// ─── UTILITY ─────────────────────────────────────────────────────────────────
function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "\"": "&quot;",
    "'": "&#39;"
  }[ch]));
}

// Modifier results round half DOWN in Pokémon (x.5 truncates) — same as
// @smogon/calc's pokeRound. Rounding half up overstates a roll by 1 whenever a
// modifier lands exactly on .5, and type effectiveness then doubles the error.
function pokeRound(n) { return n % 1 > 0.5 ? Math.ceil(n) : Math.floor(n); }

// Damage percentages truncate rather than round, the way Smogon's calc prints
// them — a rounded "104.0%" next to another calc's "103.9%" reads as a mismatch.
function damagePct(value) { return (Math.floor(Number(value) * 10) / 10).toFixed(1); }

function chainMods(mods) {
  let M = 0x1000;
  for (const m of mods) M = (M * m + 0x800) >> 12;
  return M;
}

function getTypeEffectiveness(moveType, defTypes, defTera, field) {
  const effectiveTypes = defTera && !["None", "Stellar"].includes(defTera) ? [defTera] : defTypes;
  const chart = isOldGeneration()
    ? generationData()?.types.get(toCalcId(moveType))?.effectiveness
    : TYPE_CHART[moveType];
  if (!chart) return 1;
  let eff = 1;
  for (const dt of effectiveTypes) {
    let mult = chart[dt] !== undefined ? chart[dt] : 1;
    // Gravity: Ground moves hit Flying types (override immunity)
    if (field?.isGravity && moveType === "Ground" && dt === "Flying" && mult === 0) mult = 1;
    eff *= mult;
  }
  return eff;
}

const ABILITY_IGNORING_MOVES = [
  "moongeistbeam", "sunsteelstrike", "photongeyser",
  "menacingmoonrazemaelstrom", "searingsunrazesmash", "lightthatburnsthesky",
];

// The same for one attack between two Pokémon: a few moves and abilities bend
// the type chart.
function getMoveEffectiveness(move, moveType, attacker, defender, field) {
  const tera = defender.tera && defender.tera !== "None" ? defender.tera : "";
  const shell = abilityProtects("Tera Shell", defender, attacker) && !ABILITY_IGNORING_MOVES.includes(move.id);
  if (move.id === "struggle" && calcGeneration() > 1) return shell ? 0.5 : 1;
  if (moveType === "Stellar") return shell ? 0.5 : tera ? 2 : 1;
  const seesGhosts = ["Scrappy", "Mind's Eye"].includes(attacker.ability) && ["Normal", "Fighting"].includes(moveType);
  let eff = 1;
  for (const type of tera && tera !== "Stellar" ? [tera] : defender.types || []) {
    if (move.id === "freezedry" && type === "Water") eff *= 2;
    else if ((seesGhosts && type === "Ghost") || (move.id === "nihillight" && type === "Fairy")) continue;
    else eff *= getTypeEffectiveness(moveType, [type], "", field);
    if (move.id === "flyingpress") eff *= getTypeEffectiveness("Flying", [type], "", field);
  }
  if (!eff && move.id === "thousandarrows") eff = 1;
  return eff && shell ? 0.5 : eff;
}

function checkAbilityImmunity(moveType, defAbility, moveFlags, field) {
  const abilImm = TYPE_IMMUNITY_ABILITIES[defAbility];
  if (!abilImm) return false;
  if (abilImm === "_sound") return !!(moveFlags && moveFlags.sound);
  if (abilImm === "_ball") return !!(moveFlags && (moveFlags.bullet || moveFlags.bomb));
  // Gravity: Ground-immunity abilities (Levitate, Earth Eater) are bypassed
  if (field?.isGravity && abilImm === "Ground") return false;
  return abilImm === moveType;
}

function attackerIsBurned(attacker, field) {
  return attacker?.status === "Burned";
}

function attackerHasMajorStatus(attacker, field) {
  return !!(attacker?.status && attacker.status !== "Healthy");
}

function variableBasePowerType(move) {
  if (!move || move.category === "Status") return "";
  const moveId = (move.id || "").toLowerCase();
  if (move.variableBpType) return move.variableBpType;
  if (moveId === "lowkick" || moveId === "grassknot") return "targetWeight";
  return "";
}

function targetWeightBasePower(weightkg) {
  const weight = Number(weightkg) || 0;
  if (weight >= 200) return 120;
  if (weight >= 100) return 100;
  if (weight >= 50) return 80;
  if (weight >= 25) return 60;
  if (weight >= 10) return 40;
  return 20;
}

function isWeatherBall(move) {
  const id = (move?.id || move?.name || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  return id === "weatherball";
}

function weatherBallWeather(field = {}, attacker = null) {
  if (attacker?.ability === "Mega Sol" || field.attackerAbility === "Mega Sol") return "Sun";
  const weather = field.weather;
  return weather && weather !== "None" ? weather : "";
}

function getEffectiveMoveType(move, attacker = null, field = {}) {
  if (!move) return "Normal";
  if (isWeatherBall(move)) {
    const weather = weatherBallWeather(field, attacker);
    if (weather === "Sun" || weather === "Harsh Sunshine") return "Fire";
    if (weather === "Rain" || weather === "Heavy Rain") return "Water";
    if (weather === "Sand" || weather === "Sandstorm") return "Rock";
    if (weather === "Snow" || weather === "Hail") return "Ice";
    return "Normal";
  }
  const noTypeChange = ["terrainpulse", "struggle", "judgment", "naturalgift", "technoblast", "multiattack", "revelationdance", "terablast"];
  const moveId = (move.id || move.name || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  const generation = calcGeneration();
  if (isOldGeneration() && ((moveId === "struggle" && generation >= 2)
      || (["futuresight", "doomdesire"].includes(moveId) && generation <= 4))) return "???";
  if (move.type === "Normal" && !noTypeChange.includes(moveId)) {
    if (attacker?.ability === "Pixilate") return "Fairy";
    if (attacker?.ability === "Aerilate") return "Flying";
    if (attacker?.ability === "Galvanize") return "Electric";
    if (attacker?.ability === "Refrigerate") return "Ice";
  }
  return move.type || "Normal";
}

function getMoveBasePower(move, field = {}) {
  if (!move || move.category === "Status") return 0;
  const bp = Number(move.bp) || 0;
  if (bp > 0) {
    if (isWeatherBall(move) && weatherBallWeather(field)) return bp * 2;
    return bp;
  }
  if (variableBasePowerType(move) === "targetWeight") {
    return targetWeightBasePower(field.targetWeightkg);
  }
  return 0;
}

function isDamagingMove(move) {
  if (!move || move.category === "Status") return false;
  // A power of 1 is a placeholder (Counter in Gen 1, Z-Moves), and so is Beat
  // Up's 10: each party member hits with its own Attack.
  return !!computedMovePower(move) || !!variableBasePowerType(move)
    || (Number(move.bp) > 1 && move.id !== "beatup");
}

function moveBasePowerLabel(move, field = null) {
  if (move.category === "Status") return "-";
  const computed = computedMovePower(move);
  if (computed === "fixed") return t("Fixed damage");
  if (computed === "ohko") return "OHKO";
  if (["varies", "random"].includes(computed) || !isDamagingMove(move)) return t("Power varies");
  if (computed) return `${computed} BP`;
  if (variableBasePowerType(move) === "targetWeight" && field?.targetWeightkg == null) return "20-120 BP";
  return `${getMoveBasePower(move, field || {})} BP`;
}

function getSTABMod(attTypes, ability, moveType, atkTera) {
  const teraActive = atkTera && atkTera !== "None" && atkTera !== "";
  const hasOrigSTAB = attTypes.includes(moveType);
  if (teraActive && atkTera !== "Stellar") {
    if (moveType === atkTera && hasOrigSTAB) return ability === "Adaptability" ? 0x2400 : 0x2000;
    if (moveType === atkTera || hasOrigSTAB) return ability === "Adaptability" && moveType === atkTera ? 0x2000 : 0x1800;
    return 0x1000;
  }
  if (!teraActive) {
    if (hasOrigSTAB) return ability === "Adaptability" ? 0x2000 : 0x1800;
    if (ability === "Protean" || ability === "Libero") return 0x1800;
    return 0x1000;
  }
  return hasOrigSTAB ? 0x2000 : 0x1555; // Stellar
}

// ─── EFFECTIVE BASE POWER ─────────────────────────────────────────────────────
function getEffectiveBasePower(move, attacker, field) {
  let bp = getMoveBasePower(move, { ...field, attackerAbility: attacker.ability });
  if (!bp) return 0;
  const ability = attacker.ability;
  const flags = move.flags || {};
  const moveType = getEffectiveMoveType(move, attacker, field);
  if (ability === "Technician" && bp <= 60) bp = Math.floor(bp * 1.5);
  if (["Pixilate", "Aerilate", "Galvanize", "Refrigerate"].includes(ability) && move.type === "Normal" && moveType !== "Normal") bp = Math.floor(bp * 1.2);
  if (ability === "Strong Jaw" && flags.bite) bp = Math.floor(bp * 1.5);
  if (ability === "Iron Fist" && flags.punch) bp = Math.floor(bp * 1.2);
  if (ability === "Tough Claws" && flags.contact) bp = Math.floor(bp * 1.3);
  if (ability === "Reckless" && move.hasRecoil) bp = Math.floor(bp * 1.2);
  if (ability === "Punk Rock" && flags.sound) bp = Math.floor(bp * 1.3);
  if (ability === "Steelworker" && moveType === "Steel") bp = Math.floor(bp * 1.5);
  if (ability === "Transistor" && moveType === "Electric") bp = Math.floor(bp * 1.5);
  if (ability === "Dragon's Maw" && moveType === "Dragon") bp = Math.floor(bp * 1.5);
  if (ability === "Rocky Payload" && moveType === "Rock") bp = Math.floor(bp * 1.5);
  if (ability === "Sheer Force" && move.hasSecondary) bp = Math.floor(bp * 1.3);
  if (ability === "Sand Force" && field.weather === "Sand" && ["Ground","Rock","Steel"].includes(moveType)) bp = Math.floor(bp * 1.3);
  // Ability activation effects (legacy path)
  if (attacker._abilityFlags?.charge && moveType === "Electric") bp = Math.floor(bp * 2);
  if (attacker._abilityFlags?.flashfire && moveType === "Fire") bp = Math.floor(bp * 1.5);
  if (field.terrain === "Electric" && moveType === "Electric") bp = Math.floor(bp * 1.3);
  if (field.terrain === "Grassy" && moveType === "Grass") bp = Math.floor(bp * 1.3);
  if (field.terrain === "Psychic" && moveType === "Psychic") bp = Math.floor(bp * 1.3);
  if (field.terrain === "Misty" && moveType === "Dragon") bp = Math.floor(bp * 0.5);
  return bp;
}

// ─── EFFECTIVE ATTACK / DEFENSE STATS ────────────────────────────────────────
function getEffectiveAtkStat(attacker, move, defAbility = "", defStats = null, defBoosts = null) {
  const isPhys = move.category === "Physical";
  const stats = attacker.customStats;
  let stat;
  // Foul Play: uses target's Atk stat and boosts
  if (move.overrideOffensivePokemon === "target" && defStats) {
    stat = isPhys ? (defStats.atk || 1) : (defStats.spa || 1);
    const boost = (defBoosts || {})[isPhys ? "atk" : "spa"] || 0;
    if (boost !== 0) stat = Math.floor(stat * (boost >= 0 ? (2 + boost) / 2 : 2 / (2 + Math.abs(boost))));
    if (defAbility === "Tablets of Ruin" && isPhys) stat = Math.floor(stat * 0.75);
    if (defAbility === "Vessel of Ruin" && !isPhys) stat = Math.floor(stat * 0.75);
    return stat;
  }
  // Body Press: uses attacker's Def stat
  if (move.overrideOffensiveStat) {
    stat = stats[move.overrideOffensiveStat] || (isPhys ? stats.atk : stats.spa);
  } else {
    stat = isPhys ? stats.atk : stats.spa;
  }
  const ability = attacker.ability;
  const item = attacker.item;
  if (item === "Choice Band" && isPhys) stat = Math.floor(stat * 1.5);
  if (item === "Choice Specs" && !isPhys) stat = Math.floor(stat * 1.5);
  if ((ability === "Huge Power" || ability === "Pure Power") && isPhys) stat *= 2;
  if (ability === "Guts" && isPhys && attackerHasMajorStatus(attacker, {})) stat = Math.floor(stat * 1.5);
  if (ability === "Hustle" && isPhys) stat = Math.floor(stat * 1.5);
  if (ability === "Gorilla Tactics" && isPhys) stat = Math.floor(stat * 1.5);
  if (item === "Thick Club" && isPhys) stat *= 2;
  if (item === "Light Ball") stat *= 2;
  if (defAbility === "Tablets of Ruin" && isPhys) stat = Math.floor(stat * 0.75);
  if (defAbility === "Vessel of Ruin" && !isPhys) stat = Math.floor(stat * 0.75);
  const boostKey = move.overrideOffensiveStat || (isPhys ? "atk" : "spa");
  const boost = Math.max(-6, Math.min(6, ((attacker.boosts || {})[boostKey] || 0) + ((attacker._abilityBoosts || {})[boostKey] || 0)));
  if (boost !== 0) stat = Math.floor(stat * (boost >= 0 ? (2 + boost) / 2 : 2 / (2 + Math.abs(boost))));
  return stat;
}

function getEffectiveDefStat(defStats, defItem, atkAbility, move, defBoosts, field = {}, defTypes = [], defTera = "") {
  // Psyshock/Psystrike/Secret Sword: Special moves that target Def
  const hitsPhysical = move.overrideDefensiveStat === "def"
    || (move.category === "Physical" && !move.overrideDefensiveStat);
  let stat = hitsPhysical ? defStats.def : defStats.spd;
  if (defItem === "Assault Vest" && !hitsPhysical) stat = Math.floor(stat * 1.5);
  if (defItem === "Eviolite") stat = Math.floor(stat * 1.5);
  const activeDefTypes = defTera && defTera !== "None" ? [defTera] : defTypes;
  if (field.weather === "Snow" && hitsPhysical && activeDefTypes.includes("Ice")) stat = Math.floor(stat * 1.5);
  if (atkAbility === "Sword of Ruin" && hitsPhysical) stat = Math.floor(stat * 0.75);
  if (atkAbility === "Beads of Ruin" && !hitsPhysical) stat = Math.floor(stat * 0.75);
  const boostKey = move.overrideDefensiveStat || (move.category === "Physical" ? "def" : "spd");
  const boost = (defBoosts || {})[boostKey] || 0;
  if (boost !== 0) stat = Math.floor(stat * (boost >= 0 ? (2 + boost) / 2 : 2 / (2 + Math.abs(boost))));
  return stat;
}

// ─── CORE DAMAGE ROLLS ───────────────────────────────────────────────────────
// Returns { rolls: number[], typeEff: number, immune: boolean } or null
function calcDamageRolls(attacker, move, defStats, defTypes, defTera, defAbility, defItem, field, defBoosts) {
  // These are Gen 9's rules. No number is better than a wrong one.
  if (isOldGeneration()) return null;
  // Protect: blocks all damage in Gen 9 VGC (no Max/Z-moves)
  if (field.isProtected) {
    const moveType = getEffectiveMoveType(move, attacker, field);
    const typeEff = getTypeEffectiveness(moveType, defTypes, defTera, field);
    return { rolls: [0], typeEff, immune: false, isProtected: true };
  }
  let bp = getEffectiveBasePower(move, attacker, field);
  if (bp === 0) return null;
  const moveType = getEffectiveMoveType(move, attacker, field);
  if (moveType === "Fairy" && (attacker.ability === "Fairy Aura" || defAbility === "Fairy Aura")) {
    bp = (attacker.ability === "Aura Break" || defAbility === "Aura Break")
      ? Math.floor(bp * 0.75)
      : Math.floor(bp * 5448 / 4096);
  }
  if (moveType === "Dark" && (attacker.ability === "Dark Aura" || defAbility === "Dark Aura")) {
    bp = (attacker.ability === "Aura Break" || defAbility === "Aura Break")
      ? Math.floor(bp * 0.75)
      : Math.floor(bp * 5448 / 4096);
  }

  const atkStat = getEffectiveAtkStat(attacker, move, defAbility, defStats, defBoosts);
  const defStat = getEffectiveDefStat(defStats, defItem, attacker.ability, move, defBoosts, field, defTypes, defTera);
  const level = attacker.level || 50;
  const isPhys = move.category === "Physical";

  if (!atkStat || !defStat) return null;

  const typeEff = getTypeEffectiveness(moveType, defTypes, defTera, field);
  if (typeEff === 0) return { rolls: [0], typeEff: 0, immune: true };
  if (checkAbilityImmunity(moveType, defAbility, move.flags, field)) return { rolls: [0], typeEff: 0, immune: true };
  if (defAbility === "Wonder Guard" && typeEff <= 1) return { rolls: [0], typeEff: 0, immune: true };

  const stabMod = getSTABMod(attacker.types, attacker.ability, moveType, attacker.tera);
  let base = Math.floor(Math.floor((Math.floor(2 * level / 5 + 2) * bp * atkStat) / defStat) / 50 + 2);

  if (move.isSpread && field.format !== "Singles") base = pokeRound(base * 0xC00 / 0x1000);
  const sunActive = field.weather === "Sun" || field.weather === "Harsh Sunshine";
  const rainActive = field.weather === "Rain" || field.weather === "Heavy Rain";
  if ((sunActive && moveType === "Fire") || (rainActive && moveType === "Water")) base = pokeRound(base * 0x1800 / 0x1000);
  else if ((sunActive && moveType === "Water") || (rainActive && moveType === "Fire")) base = pokeRound(base * 0x800 / 0x1000);
  if (field.isCritical) base = Math.floor(base * 1.5);

  const finalMods = [];
  if (field.isHelpingHand) finalMods.push(0x1800);
  if (field.isBattery && !isPhys) finalMods.push(0x14CD);
  if (field.isPowerSpot) finalMods.push(0x14CD);
  if (field.isSteelySpirit && moveType === "Steel") finalMods.push(0x1800);
  if (!field.isCritical) {
    const screenMod = field.format !== "Singles" ? 0xAAC : 0x800;
    if (field.isAuroraVeil) finalMods.push(screenMod);
    else if (field.isReflect && isPhys) finalMods.push(screenMod);
    else if (field.isLightScreen && !isPhys) finalMods.push(screenMod);
  }
  if (field.isFriendGuard) finalMods.push(0xC00);
  if ((defAbility === "Filter" || defAbility === "Solid Rock" || defAbility === "Prism Armor") && typeEff > 1) finalMods.push(0xC00);
  if (defAbility === "Multiscale" || defAbility === "Shadow Shield") finalMods.push(0x800);
  if (defAbility === "Thick Fat" && (moveType === "Fire" || moveType === "Ice")) finalMods.push(0x800);
  if (defAbility === "Ice Scales" && !isPhys) finalMods.push(0x800);
  if (defAbility === "Heatproof" && moveType === "Fire") finalMods.push(0x800);
  if (defAbility === "Punk Rock" && (move.flags || {}).sound) finalMods.push(0x800);
  if (attacker.item === "Life Orb") finalMods.push(0x14CC);
  if (attacker.item === "Expert Belt" && typeEff > 1) finalMods.push(0x1333);
  if (attacker.item === "Muscle Band" && isPhys) finalMods.push(0x1199);
  if (attacker.item === "Wise Glasses" && !isPhys) finalMods.push(0x1199);
  const typeBoostType = TYPE_BOOST_ITEMS[attacker.item];
  if (typeBoostType && typeBoostType === moveType) finalMods.push(0x1333);
  const berryType = RESIST_BERRIES[defItem];
  if (berryType && berryType === moveType && typeEff > 1) finalMods.push(0x800);

  const finalChain = chainMods(finalMods);
  const isBurned = attackerIsBurned(attacker, field) && isPhys && attacker.ability !== "Guts";

  const rolls = [];
  for (let i = 0; i <= 15; i++) {
    let d = Math.floor(base * (85 + i) / 100);
    d = pokeRound(d * stabMod / 0x1000);
    d = Math.floor(d * typeEff);
    if (isBurned) d = Math.floor(d / 2);
    d = pokeRound(d * finalChain / 0x1000);
    rolls.push(Math.max(1, d));
  }
  return { rolls, typeEff, immune: false };
}

// Wrapper that handles multi-hit: regular (multiply) and escalating BP (Triple Axel/Kick)
function calcMultihitRolls(attacker, move, defStats, defTypes, defTera, defAbility, defItem, field, defBoosts, hits) {
  if (!move.escalatingBp || hits <= 1) {
    const result = calcDamageRolls(attacker, move, defStats, defTypes, defTera, defAbility, defItem, field, defBoosts);
    if (!result || result.immune || hits <= 1) return result;
    return { ...result, rolls: result.rolls.map(r => r * hits) };
  }
  // Escalating BP: each hit has BP = baseBP × hitNumber
  let totalRolls = new Array(16).fill(0);
  let lastResult = null;
  for (let h = 1; h <= hits; h++) {
    const hitMove = { ...move, bp: move.bp * h };
    const result = calcDamageRolls(attacker, hitMove, defStats, defTypes, defTera, defAbility, defItem, field, defBoosts);
    if (!result) return null;
    if (result.immune) return result;
    lastResult = result;
    for (let i = 0; i < 16; i++) totalRolls[i] += result.rolls[i];
  }
  return lastResult ? { ...lastResult, rolls: totalRolls } : null;
}

// Official engine adapter. A Pokémon's calcGeneration picks the rules: 1 to 9, or
// 0 for Champions, which keeps its local stat formula/data and then runs through
// Gen 9 damage mechanics with mod overrides.
function getOfficialCalc() {
  return window.MunchSmogonCalc || window.calc || null;
}

function officialCalcGeneration(pokemon) {
  const gen = Number(pokemon?.calcGeneration);
  if (gen >= 0 && gen <= CURRENT_GENERATION) return gen;
  if (pokemon?.isChampions) return 0;
  return null;
}

function officialRuntimeGeneration(pokemon) {
  const gen = officialCalcGeneration(pokemon);
  return gen === 0 ? CURRENT_GENERATION : gen;
}

function supportsOfficialCalc(attacker, defender) {
  if (!getOfficialCalc()) return false;
  const generation = officialRuntimeGeneration(attacker);
  return !!generation && generation === officialRuntimeGeneration(defender);
}

function normalizeCalcStatus(status) {
  switch (status) {
    case "Burned": return "brn";
    case "Poisoned": return "psn";
    case "Badly Poisoned": return "tox";
    case "Paralyzed": return "par";
    case "Asleep": return "slp";
    case "Frozen": return "frz";
    default: return "";
  }
}

function normalizeCalcWeather(weather) {
  if (!weather || weather === "None") return undefined;
  if (weather === "Sandstorm") return "Sand";
  return weather;
}

function normalizeCalcTerrain(terrain) {
  if (!terrain || terrain === "None") return undefined;
  return terrain;
}

function effectiveWeatherForAttacker(attacker, field) {
  const weather = normalizeCalcWeather(field?.weather);
  if (attacker?.ability === "Mega Sol") return "Sun";
  return weather;
}

function buildOfficialField(attacker, defender, field) {
  const calc = getOfficialCalc();
  return new calc.Field({
    gameType: field?.format === "Singles" ? "Singles" : "Doubles",
    weather: effectiveWeatherForAttacker(attacker, field),
    terrain: normalizeCalcTerrain(field?.terrain),
    isGravity: !!field?.isGravity,
    isFairyAura: attacker?.ability === "Fairy Aura" || defender?.ability === "Fairy Aura",
    isDarkAura: attacker?.ability === "Dark Aura" || defender?.ability === "Dark Aura",
    isAuraBreak: attacker?.ability === "Aura Break" || defender?.ability === "Aura Break",
    isBeadsOfRuin: attacker?.ability === "Beads of Ruin" || defender?.ability === "Beads of Ruin",
    isSwordOfRuin: attacker?.ability === "Sword of Ruin" || defender?.ability === "Sword of Ruin",
    isTabletsOfRuin: attacker?.ability === "Tablets of Ruin" || defender?.ability === "Tablets of Ruin",
    isVesselOfRuin: attacker?.ability === "Vessel of Ruin" || defender?.ability === "Vessel of Ruin",
    attackerSide: {
      isHelpingHand: !!field?.isHelpingHand,
      isTailwind: !!field?.isAtkTailwind,
      isBattery: !!field?.isBattery,
      isPowerSpot: !!field?.isPowerSpot,
      isSteelySpirit: !!field?.isSteelySpirit,
    },
    defenderSide: {
      isReflect: !!field?.isReflect,
      isLightScreen: !!field?.isLightScreen,
      isAuroraVeil: !!field?.isAuroraVeil,
      isFriendGuard: !!field?.isFriendGuard,
      isProtected: !!field?.isProtected,
      isTailwind: !!field?.isDefTailwind,
    },
  });
}

function calcSpeciesOverrides(pokemon) {
  const baseStats = pokemon?.baseStats || {};
  const [type1 = "Normal", type2 = ""] = pokemon?.types || [];
  return {
    ...(pokemon?.speciesOverrides || {}),
    name: pokemon?.calcSpecies || pokemon?.name,
    // Always two: the library writes this list over the species' own, which
    // would keep its second type if there were none here.
    types: [type1, type2],
    weightkg: Number(pokemon?.weightkg) || 0,
    baseStats: {
      hp: Number(baseStats.hp) || 1,
      atk: Number(baseStats.atk) || 1,
      def: Number(baseStats.def) || 1,
      spa: Number(baseStats.spa) || 1,
      spd: Number(baseStats.spd) || 1,
      spe: Number(baseStats.spe) || 1,
    },
    abilities: {
      "0": pokemon?.ability || pokemon?.speciesOverrides?.abilities?.["0"] || "",
    },
  };
}

function exactStatsFromPokemon(pokemon, spreadOrStats) {
  const source = spreadOrStats?.stats || spreadOrStats || pokemon?.customStats || pokemon?.averageStats || {};
  const stats = {};
  for (const k of ["hp", "atk", "def", "spa", "spd", "spe"]) stats[k] = Number(source[k]) || 1;
  return stats;
}

// calculate() clones both Pokémon internally, and Pokemon.clone() rebuilds its
// stats from EVs/IVs/nature — so stats assigned after construction have to be
// re-applied to every copy or they're dropped before any damage math runs. That
// silently reverted Champions stats (base+SP+20 × alignment) to the Gen 9 EV
// formula, and dropped Unburden's doubled Speed.
// The current HP goes the same way: a clone that thought its maximum was lower
// was no longer at full HP, so Multiscale did nothing and Eruption was weaker.
function applyExactStats(mon, stats, curHP = stats.hp) {
  for (const k of ["hp", "atk", "def", "spa", "spd", "spe"]) {
    mon.rawStats[k] = stats[k];
    mon.stats[k] = stats[k];
  }
  mon.originalCurHP = curHP;
  const inner = mon.clone.bind(mon);
  mon.clone = () => applyExactStats(inner(), stats, curHP);
  return mon;
}

function buildOfficialPokemon(pokemon, spreadOrStats, curHP) {
  const calc = getOfficialCalc();
  const genNum = officialRuntimeGeneration(pokemon);
  if (!calc || !genNum) return null;
  const stats = exactStatsFromPokemon(pokemon, spreadOrStats);
  const spread = spreadOrStats?.stats ? spreadOrStats : null;
  // Gens 1 and 2 have one Special for both sides, and the engine refuses a
  // spread where the two differ. It needs none: the exact stats are set below.
  const keepSpread = genNum >= 3;
  const speciesName = pokemon?.calcSpecies || pokemon?.name || "Mew";
  const mon = new calc.Pokemon(genNum, speciesName, {
    name: pokemon?.name || speciesName,
    level: Number(pokemon?.level) || 50,
    ability: pokemon?.ability || undefined,
    item: pokemon?.item || undefined,
    status: normalizeCalcStatus(pokemon?.status),
    teraType: genNum === CURRENT_GENERATION && pokemon?.tera && pokemon.tera !== "None" ? pokemon.tera : undefined,
    nature: (keepSpread && (spread?.nature || pokemon?.nature)) || "Serious",
    evs: (keepSpread && (spread?.evs || pokemon?.evs)) || undefined,
    ivs: (keepSpread && (spread?.ivs || pokemon?.ivs)) || undefined,
    boosts: getMergedBoosts(pokemon),
    overrides: calcSpeciesOverrides(pokemon),
    abilityOn: (pokemon?.ability === "Flash Fire" && pokemon?._abilityFlags?.flashfire) || undefined,
  });
  const exact = { ...stats };
  // Unburden: double speed stat
  if (pokemon?._abilityFlags?.unburden) exact.spe = exact.spe * 2;
  applyExactStats(mon, exact, curHP);
  mon.types = pokemon?.types?.length ? pokemon.types : mon.types;
  mon.weightkg = Number(pokemon?.weightkg) || mon.weightkg || 0;
  return mon;
}

// `power` stands in for a move whose own is random or unknown to the library.
function buildOfficialMove(attacker, move, field, hits, power) {
  const calc = getOfficialCalc();
  const genNum = officialRuntimeGeneration(attacker);
  if (!calc || !genNum) return null;
  const moveName = move?.calcName || move?.name || move?.id || "Tackle";
  const options = {
    ability: attacker?.ability || undefined,
    item: attacker?.item || undefined,
    species: attacker?.name || undefined,
    isCrit: !!field?.isCritical,
    hits,
  };
  // An earlier generation's own data describes its moves best. Only the number
  // of hits is ours, so that it can be chosen.
  if (genNum < CURRENT_GENERATION && calc.Generations.get(genNum).moves.get(toCalcId(moveName))) {
    return new calc.Move(genNum, moveName, {
      ...options,
      overrides: {
        ...(move?.multihit ? { multihit: move.multihit } : {}),
        ...(power ? { basePower: power } : {}),
      },
    });
  }
  const overrides = { ...(move?.calcOverrides || {}) };
  if (!overrides.name) overrides.name = move?.calcName || move?.name;
  // A power of 0 is no power: the library has its own rule for such a move.
  if (move?.variableBp || !(Number(move?.bp) > 0)) delete overrides.basePower;
  else overrides.basePower = Number(move.bp);
  if (power) overrides.basePower = power;
  if (move?.type) overrides.type = move.type;
  if (move?.category) overrides.category = move.category;
  if (move?.flags) overrides.flags = move.flags;
  if (move?.isSpread) overrides.target = field?.format === "Singles" ? "normal" : "allAdjacentFoes";
  if (move?.multihit) overrides.multihit = move.multihit;
  // Charge: double Electric move base power (Electromorphosis / Wind Power)
  if (attacker?._abilityFlags?.charge && (overrides.type || move?.type) === "Electric" && overrides.basePower) {
    overrides.basePower = overrides.basePower * 2;
  }
  return new calc.Move(genNum, moveName, { ...options, overrides });
}

function rollsFromOfficialDamage(damage) {
  if (typeof damage === "number") return [damage];
  if (!Array.isArray(damage)) return [];
  if (damage.length && Array.isArray(damage[0])) {
    const rollCount = Math.max(...damage.map(hit => hit.length || 1), 1);
    const rolls = [];
    for (let i = 0; i < rollCount; i++) {
      let total = 0;
      for (const hit of damage) total += Number(hit[Math.min(i, hit.length - 1)]) || 0;
      rolls.push(total);
    }
    return rolls;
  }
  return damage.map(d => Number(d) || 0);
}

// Whether the target's ability is this one and the attacker does not get past it.
function abilityProtects(ability, defender, attacker) {
  return defender.ability === ability && (defender.item === "Ability Shield"
    || !["Mold Breaker", "Teravolt", "Turboblaze", "Neutralizing Gas"].includes(attacker.ability));
}

// The rolls of an attack @smogon/calc has no damage for, each as likely as the
// next, or null if the library knows it. libraryRolls(power) asks the library
// for the same attack with a power, which settles immunities too.
function ownRolls(move, attacker, defender, atkStats, defStats, libraryRolls) {
  const generation = calcGeneration();
  const kind = computedMovePower(move);
  const immune = () => libraryRolls(50).every(roll => !roll);

  if (kind === "ohko") {
    const defTypes = defender.tera && !["None", "Stellar"].includes(defender.tera) ? [defender.tera] : defender.types || [];
    const sturdy = abilityProtects("Sturdy", defender, attacker);
    const tooSlow = generation === 1
      && boostedStat(atkStats.spe, attacker.boosts?.spe || 0) < boostedStat(defStats.spe, defender.boosts?.spe || 0);
    const fails = sturdy || tooSlow || (move.id === "sheercold" && generation >= 7 && defTypes.includes("Ice"));
    return [fails || immune() ? 0 : defStats.hp];
  }
  if (move.id === "superfang" || move.id === "ruination") {
    // Gen 1's Super Fang hits Ghosts.
    return [generation > 1 && immune() ? 0 : Math.max(1, Math.floor(defStats.hp / 2))];
  }
  if (kind === "random") {
    if (immune()) return [0];
    const level = attacker.level || 50;
    if (usesDVs()) return Array.from({ length: Math.floor(level * 1.5) - 1 }, (_, i) => i + 1);
    return Array.from({ length: 101 }, (_, i) => Math.max(1, Math.floor((50 + i) * level / 100)));
  }
  if (RANDOM_POWERS[move.id]) {
    const rollCount = usesDVs() ? 39 : 16;
    return RANDOM_POWERS[move.id].flatMap(([power, chances]) => {
      let rolls = power ? libraryRolls(power) : [0];
      if (rolls.length < rollCount) rolls = Array(rollCount).fill(rolls[0]);
      return Array(chances).fill(rolls).flat();
    }).sort((a, b) => a - b);
  }
  return null;
}

// What every use after the first does, where that is not the same again:
// Multiscale only guards a target at full HP, the first hit can cost the target
// its item, and some attacks take a share of the HP that is left or lose power
// with it. `again(hp)` gives the rolls against a target with that much HP and
// without the item it lost.
function laterRolls(move, defender, hp, rolls, lostItem, again) {
  if (["superfang", "ruination", "naturesmadness", "guardianofalola"].includes(move.id)) return [0];
  const needsHP = ["Multiscale", "Shadow Shield", "Tera Shell"].includes(defender.ability)
    || ["crushgrip", "wringout", "hardpress"].includes(move.id);
  const left = Math.max(1, hp - rolls[Math.floor(rolls.length / 2)]);
  return lostItem || (needsHP && left < hp) ? again(left) : rolls;
}

// { rolls, later, immune }: the damage of one use, and of any use after it.
function calcOfficialResult(attacker, move, defender, field, hits = 1, attackerStats = null, defenderStats = null) {
  try {
    if (!supportsOfficialCalc(attacker, defender)) return null;
    attacker = onlyGenerationGear(attacker);
    defender = onlyGenerationGear(defender);
    const knockOff = move.id === "knockoff";
    // A Paradox Pokémon cannot lose its Booster Energy, so there is no bonus for it.
    if (knockOff && defender.item === "Booster Energy" && ["Protosynthesis", "Quark Drive"].includes(defender.ability)) {
      defender = { ...defender, item: "" };
    }
    const calc = getOfficialCalc();
    const genNum = officialRuntimeGeneration(attacker);
    const defSpread = defenderStats || defender.customStats || defender.averageStats;
    const atkMon = buildOfficialPokemon(attacker, attackerStats || attacker.customStats || attacker.averageStats);
    const defMon = buildOfficialPokemon(defender, defSpread);
    const calcField = buildOfficialField(attacker, defender, field);
    if (!atkMon || !defMon || !calcField) return null;
    // Knock Off's bonus, and whatever the item did, end with the first hit. An
    // item that cannot be knocked off gives no bonus and does nothing for bulk,
    // so leaving it out changes nothing.
    let lostItem = knockOff && !!defender.item && !abilityProtects("Sticky Hold", defender, attacker);
    const libraryRolls = (target, power) => {
      const calcMove = buildOfficialMove(attacker, move, field, hits, power);
      const { damage, rawDesc } = calc.calculate(genNum, atkMon, target, calcMove, calcField);
      // The library names the target's item when it weakened the hit.
      if (RESIST_BERRIES[rawDesc.defenderItem]) lostItem = true;
      // Two numbers are Parental Bond's two hits, where 16 would be 16 rolls.
      if (isFixedDamageMove(move) && damage.length === 2) return [damage[0] + damage[1]];
      return rollsFromOfficialDamage(damage);
    };
    const fixedPower = COMPUTED_MOVES[move.id] > 0 ? COMPUTED_MOVES[move.id] : undefined;
    const rollsAgainst = target =>
      ownRolls(move, attacker, defender, atkMon.rawStats, defMon.rawStats, power => libraryRolls(target, power))
      || libraryRolls(target, fixedPower);
    const rolls = rollsAgainst(defMon);
    const immune = !rolls.length || rolls.every(r => r === 0);
    const later = immune ? rolls : laterRolls(move, defender, defMon.rawStats.hp, rolls, lostItem, hpLeft =>
      rollsAgainst(buildOfficialPokemon(lostItem ? { ...defender, item: "" } : defender, defSpread, hpLeft)));
    return { rolls, later, immune, typeEff: immune ? 0 : 1 };
  } catch (err) {
    console.warn("Official calc failed; falling back to legacy damage path.", err);
    return null;
  }
}

function calcWeightedNHKOChance(entries, n) {
  if (!entries?.length) return 0;
  let total = 0, weighted = 0;
  for (const entry of entries) {
    const w = Number(entry.weight) || 0;
    if (!w) continue;
    total += w;
    weighted += w * calcNHKOChance(entry.rolls, entry.hp, n, entry.later);
  }
  return total ? weighted / total : 0;
}

function renderWeightedNHKORow(entries) {
  const o = calcWeightedNHKOChance(entries, 1);
  const two = o > 0 ? 0 : calcWeightedNHKOChance(entries, 2);
  const h = o > 0 || two > 0 ? 0 : calcWeightedNHKOChance(entries, 3);
  let label, pct;
  if (o > 0)      { label = "OHKO"; pct = o; }
  else if (two > 0) { label = "2HKO"; pct = two; }
  else if (h > 0) { label = "3HKO"; pct = h; }
  else return `<span style="color:var(--text-ghost-2);font-size:11px">${t("Cannot 3HKO")}</span>`;
  const col = pct >= 100 ? "var(--pos-2)" : pct >= 93.75 ? ink("#66bb6a") : pct >= 50 ? "var(--accent)" : ink("#ff9800");
  const txt = pct >= 100 ? `${label}: ${t("Guaranteed")}` : `${label}: ${pct.toFixed(1)}%`;
  return `<span class="calc-nhko-badge" style="color:${col}">${txt}</span>`;
}

function summarizeOfficialTier(entries, isPhys) {
  if (!entries?.length) return null;
  const weight = entries.reduce((sum, e) => sum + (Number(e.weight) || 0), 0) || 1;
  // A popular opponent runs thousands of spreads of 16 rolls each: more numbers
  // than Math.min(...) can take as arguments.
  let minDamage = Infinity, maxDamage = -Infinity, minPct = Infinity, maxPct = -Infinity;
  for (const { rolls, hp } of entries) {
    const low = Math.min(...rolls), high = Math.max(...rolls);
    minDamage = Math.min(minDamage, low);
    maxDamage = Math.max(maxDamage, high);
    minPct = Math.min(minPct, low / hp * 100);
    maxPct = Math.max(maxPct, high / hp * 100);
  }
  const avgHP = Math.round(entries.reduce((sum, e) => sum + e.hp * e.weight, 0) / weight);
  const avgDef = Math.round(entries.reduce((sum, e) => sum + e.defStat * e.weight, 0) / weight);
  const repr = entries[Math.floor(entries.length / 2)] || entries[0];
  return {
    koPct: calcWeightedNHKOChance(entries, 1),
    weight,
    hp: avgHP,
    defStat: avgDef,
    reprRolls: repr.rolls,
    reprHP: repr.hp,
    rollResults: entries,
    minDamage,
    maxDamage,
    minPct,
    maxPct,
    isPhys,
  };
}

function buildOfficialTierResults(entries, isPhys) {
  const buckets = { ohko: [], "2hko": [], "3hko": [], survives: [] };
  for (const entry of entries) {
    const { o1, o2, o3 } = koChances(entry.rolls, entry.hp, entry.later);
    buckets[o1 > 0 ? "ohko" : o2 > 0 ? "2hko" : o3 > 0 ? "3hko" : "survives"].push(entry);
  }
  return {
    ohko: summarizeOfficialTier(buckets.ohko, isPhys),
    "2hko": summarizeOfficialTier(buckets["2hko"], isPhys),
    "3hko": summarizeOfficialTier(buckets["3hko"], isPhys),
    survives: summarizeOfficialTier(buckets.survives, isPhys),
  };
}

function collapseEquivalentSpreads(spreads) {
  const byStats = new Map();
  for (const spread of spreads || []) {
    const key = JSON.stringify(spread.stats || {});
    const existing = byStats.get(key);
    if (existing) {
      existing.weight += Number(spread.weight) || 0;
    } else {
      byStats.set(key, { ...spread, weight: Number(spread.weight) || 0 });
    }
  }
  return [...byStats.values()];
}

function calcKODistributionOfficial(attacker, move, defenderData, field, hits = 1) {
  const rawSpreads = defenderData?.allSpreads?.length ? defenderData.allSpreads : defenderData?.spreads;
  const spreads = collapseEquivalentSpreads(rawSpreads);
  if (!spreads?.length || !supportsOfficialCalc(attacker, defenderData)) return null;
  const isPhys = move.category === "Physical";
  const entries = [];
  let anyImmune = false;
  for (const spread of spreads) {
    const result = calcOfficialResult(attacker, move, defenderData, field, hits, attacker.customStats, spread);
    const stats = spread.stats || {};
    const hp = Number(stats.hp) || 1;
    const defStat = Number(isPhys ? stats.def : stats.spd) || 1;
    const weight = Number(spread.weight) || 0;
    if (!result) return null;
    if (result.immune) {
      anyImmune = true;
      if (weight) entries.push({ weight, hp, defStat, rolls: [0], spread, immune: true });
      continue;
    }
    entries.push({ weight, hp, defStat, rolls: result.rolls, later: result.later, spread });
  }
  if (!entries.length) return null;
  const nonImmune = entries.filter(e => !e.immune);
  const tiers = buildOfficialTierResults(entries, isPhys);
  return {
    koPct: calcWeightedNHKOChance(entries, 1),
    tiers,
    isPhys,
    immune: anyImmune && !nonImmune.length,
    usedOfficial: true,
  };
}

// ─── TIERED KO DISTRIBUTION ──────────────────────────────────────────────────
// Returns { koPct, tiers: { ohko?, 2hko?, 3hko?, survives? }, immune }
function calcKODistribution(attacker, move, defenderData, field, hits = 1) {
  const official = calcKODistributionOfficial(attacker, move, defenderData, field, hits);
  if (official) return official;
  if (!attacker || !move || !defenderData || isOldGeneration()) return null;
  const isPhys = move.category === "Physical";
  const allGroups = isPhys ? defenderData.defGroups : defenderData.spdGroups;
  if (!allGroups?.length) return null;

  const entries = [];
  let anyImmune = false;

  for (const grp of allGroups) {
    const defStats = { hp: grp.hp, def: isPhys ? grp.def : 999, spd: isPhys ? 999 : grp.spd };
    const result = calcMultihitRolls(attacker, move, defStats,
      defenderData.types, defenderData.tera, defenderData.ability, defenderData.item, field, getMergedBoosts(defenderData), hits);
    const weight = Number(grp.weight) || 0;
    if (!result) { entries.push({ weight, hp: grp.hp, defStat: isPhys ? grp.def : grp.spd, rolls: [0] }); continue; }
    if (result.immune) { anyImmune = true; entries.push({ weight, hp: grp.hp, defStat: isPhys ? grp.def : grp.spd, rolls: [0], immune: true }); continue; }
    entries.push({ weight, hp: grp.hp, defStat: isPhys ? grp.def : grp.spd, rolls: result.rolls });
  }

  if (!entries.length) return null;
  const nonImmune = entries.filter(e => !e.immune);
  const tiers = buildOfficialTierResults(entries, isPhys);

  return {
    koPct: calcWeightedNHKOChance(entries, 1),
    tiers,
    isPhys,
    immune: anyImmune && !nonImmune.length,
  };
}

// Reverse: single set check (attacker's one specific stats vs rolling damage)
function calcSingleKOChance(rolls, atkHP) {
  return (rolls.filter(r => r >= atkHP).length / 16) * 100;
}

// nHKO: probability sum of n independent random rolls >= hp
// (rolls sorted, lowest first). `later` holds the rolls of every use after the first.
function calcNHKOChance(rolls, hp, n, later = rolls) {
  if (!rolls || !rolls.length || !hp) return 0;
  // How many of the ways the remaining uses can go reach `hp`.
  function ways(left, sum) {
    const after = left - 1;
    const pool = left === n ? rolls : later;
    if (sum + pool[pool.length - 1] + later[later.length - 1] * after < hp) return 0;
    if (sum + pool[0] + later[0] * after >= hp) return pool.length * Math.pow(later.length, after);
    if (!after) {  // the rolls from the first one that is enough
      let low = 0, high = pool.length;
      while (low < high) {
        const middle = (low + high) >> 1;
        if (sum + pool[middle] >= hp) high = middle;
        else low = middle + 1;
      }
      return pool.length - low;
    }
    let count = 0;
    for (let i = 0, next; i < pool.length; i = next) {
      for (next = i + 1; pool[next] === pool[i]; next++);  // equal rolls count once
      count += (next - i) * ways(after, sum + pool[i]);
    }
    return count;
  }
  return ways(n, 0) / (rolls.length * Math.pow(later.length, n - 1)) * 100;
}

// Chances to KO in one, two and three uses. Only the quickest that can happen counts.
function koChances(rolls, hp, later) {
  const o1 = calcNHKOChance(rolls, hp, 1, later);
  const o2 = o1 > 0 ? 0 : calcNHKOChance(rolls, hp, 2, later);
  const o3 = o1 > 0 || o2 > 0 ? 0 : calcNHKOChance(rolls, hp, 3, later);
  return { o1, o2, o3 };
}

// Render the single best applicable nHKO label (cascade: OHKO → 2HKO → 3HKO)
function renderNHKORow(rolls, hp, later) {
  if (!rolls || !hp) return "";
  const { o1: o, o2: two, o3: h } = koChances(rolls, hp, later);
  let label, pct;
  if (o > 0)      { label = "OHKO"; pct = o; }
  else if (two > 0) { label = "2HKO"; pct = two; }
  else if (h > 0) { label = "3HKO"; pct = h; }
  else return `<span style="color:var(--text-ghost-2);font-size:11px">${t("Cannot 3HKO")}</span>`;
  const col = pct >= 100 ? "var(--pos-2)" : pct >= 93.75 ? ink("#66bb6a") : pct >= 50 ? "var(--accent)" : ink("#ff9800");
  const txt = pct >= 100 ? `${label}: ${t("Guaranteed")}` : `${label}: ${pct.toFixed(1)}%`;
  return `<span class="calc-nhko-badge" style="color:${col}">${txt}</span>`;
}

// ─── QUICK DAMAGE SUMMARY (for move list badges) ──────────────────────────────
// Returns a short string like "54–64%" or "immune" using defender average stats.
function quickDamageSummary(attacker, move, defenderData, field, hits = 1) {
  if (!isDamagingMove(move)) return "-";
  const useManual = defenderData.defenderMode === "manual" && defenderData.customStats;
  const defStats = useManual ? defenderData.customStats : defenderData.averageStats;
  if (!defStats) return "-";
  const official = calcOfficialResult(attacker, move, defenderData, field, hits, attacker.customStats, defStats);
  const result = official || calcMultihitRolls(attacker, move, defStats,
    defenderData.types, defenderData.tera, defenderData.ability, defenderData.item, field, undefined, hits);
  if (!result) return "-";
  if (result.immune) return "immune";
  const hp = defStats.hp || 1;
  const minP = (result.rolls[0] / hp * 100).toFixed(0);
  const maxP = (result.rolls[result.rolls.length - 1] / hp * 100).toFixed(0);
  return `${minP}–${maxP}%`;
}

// Quick damage for reverse (defender attacks user Pokemon using average stats)
function quickReverseSummary(defenderData, move, attacker, field, hits = 1) {
  if (!isDamagingMove(move)) return "-";
  const defStats = (defenderData.defenderMode === "manual" && defenderData.customStats)
    ? defenderData.customStats : defenderData.averageStats;
  const defAsAttacker = {
    types: defenderData.types, ability: defenderData.ability, item: defenderData.item,
    tera: defenderData.tera, level: defenderData.level,
    customStats: defStats,
    boosts: defenderData.boosts || {},
    status: defenderData.status || "Healthy",
    name: defenderData.name,
    weightkg: defenderData.weightkg,
    baseStats: defenderData.baseStats || {},
    calcSpecies: defenderData.calcSpecies,
    calcGeneration: defenderData.calcGeneration,
    speciesOverrides: defenderData.speciesOverrides,
    _abilityBoosts: defenderData._abilityBoosts,
    _abilityFlags: defenderData._abilityFlags,
    abilityActivated: defenderData.abilityActivated,
  };
  const atkHP = attacker.customStats.hp || 1;
  const official = calcOfficialResult(defAsAttacker, move, attacker, field, hits, defStats, attacker.customStats);
  const result = official || calcMultihitRolls(defAsAttacker, move, attacker.customStats,
    attacker.types, attacker.tera, attacker.ability, attacker.item, field, undefined, hits);
  if (!result) return "-";
  if (result.immune) return "immune";
  const minP = (result.rolls[0] / atkHP * 100).toFixed(0);
  const maxP = (result.rolls[result.rolls.length - 1] / atkHP * 100).toFixed(0);
  return `${minP}–${maxP}%`;
}

// ─── STATE ────────────────────────────────────────────────────────────────────
let calcCache = {};
let calcState = {
  attacker: null,
  defender: null,
  selectedMove: null,  // { source: "attacker"|"defender", move: {...}, isCrit: false }
  critByMove: {},
  hitsByMove: {},
  field: {
    format: "Doubles",
    weather: "None",
    terrain: "None",
    yourReflect: false, yourLightScreen: false, yourAuroraVeil: false,
    yourHelpingHand: false, yourTailwind: false, yourFriendGuard: false, yourProtect: false,
    yourBattery: false, yourPowerSpot: false, yourSteelySpirit: false,
    oppReflect: false, oppLightScreen: false, oppAuroraVeil: false,
    oppHelpingHand: false, oppTailwind: false, oppFriendGuard: false, oppProtect: false,
    oppBattery: false, oppPowerSpot: false, oppSteelySpirit: false,
    isReflect: false, isLightScreen: false, isAuroraVeil: false,
    isHelpingHand: false, isAtkTailwind: false,
    isDefTailwind: false, isFriendGuard: false,
    isGravity: false,
    isTrickRoom: false,
    isCritical: false,
  },
};

function moveCritKey(source, moveId) {
  return `${source}:${moveId}`;
}

function isMoveCrit(source, moveId) {
  return !!calcState.critByMove?.[moveCritKey(source, moveId)];
}

function setMoveCrit(source, moveId, checked) {
  const key = moveCritKey(source, moveId);
  if (checked) calcState.critByMove[key] = true;
  else delete calcState.critByMove[key];
}

function clearCritStateForSource(source) {
  Object.keys(calcState.critByMove || {}).forEach(key => {
    if (key.startsWith(`${source}:`)) delete calcState.critByMove[key];
  });
}

function moveHitsKey(source, moveId) {
  return `${source}:${moveId}`;
}

function getMoveHits(source, moveId, move) {
  const stored = calcState.hitsByMove?.[moveHitsKey(source, moveId)];
  if (stored != null) return stored;
  if (move?.multihit) return move.multihit[1]; // default to max hits
  return 1;
}

function setMoveHits(source, moveId, hits) {
  calcState.hitsByMove[moveHitsKey(source, moveId)] = hits;
}

function clearHitsStateForSource(source) {
  Object.keys(calcState.hitsByMove || {}).forEach(key => {
    if (key.startsWith(`${source}:`)) delete calcState.hitsByMove[key];
  });
}

function getEffectiveFieldForSource(source, isCritical = false) {
  const field = calcState.field;
  const userAttacking = source === "attacker";
  const target = userAttacking ? calcState.defender : calcState.attacker;
  const sourcePokemon = userAttacking ? calcState.attacker : calcState.defender;
  // Seed Sower: override terrain to Grassy when activated on either side
  const seedSowerTerrain = (sourcePokemon?._abilityFlags?.grassyterrain || target?._abilityFlags?.grassyterrain);
  return {
    ...field,
    terrain: seedSowerTerrain ? "Grassy" : field.terrain,
    isCritical,
    attackerWeightkg: sourcePokemon?.weightkg ?? null,
    targetWeightkg: target?.weightkg ?? null,
    attackerAbility: sourcePokemon?.ability || "",
    isHelpingHand: userAttacking ? field.yourHelpingHand : field.oppHelpingHand,
    isReflect: userAttacking ? field.oppReflect : field.yourReflect,
    isLightScreen: userAttacking ? field.oppLightScreen : field.yourLightScreen,
    isAuroraVeil: userAttacking ? field.oppAuroraVeil : field.yourAuroraVeil,
    isFriendGuard: userAttacking ? field.oppFriendGuard : field.yourFriendGuard,
    isProtected: userAttacking ? field.oppProtect : field.yourProtect,
    isBattery: userAttacking ? field.yourBattery : field.oppBattery,
    isPowerSpot: userAttacking ? field.yourPowerSpot : field.oppPowerSpot,
    isSteelySpirit: userAttacking ? field.yourSteelySpirit : field.oppSteelySpirit,
  };
}

// ─── ABILITY ACTIVATION ──────────────────────────────────────────────────────
function _mergeBoosts(target, source) {
  for (const [k, v] of Object.entries(source || {})) {
    target[k] = Math.max(-6, Math.min(6, (target[k] || 0) + v));
  }
}

function _applyTargetedAbility(activation, source, target, sourceBoosts, targetBoosts) {
  const targetAbility = target?.ability || "";
  if (activation.immuneAbilities?.includes(targetAbility)) return;
  const reaction = activation.reactions?.[targetAbility];
  if (reaction) {
    if (reaction.reflect) { _mergeBoosts(sourceBoosts, activation.boosts); return; }
    if (reaction.replace) { _mergeBoosts(targetBoosts, reaction.replace); return; }
    if (reaction.extra)   { _mergeBoosts(targetBoosts, activation.boosts); _mergeBoosts(targetBoosts, reaction.extra); return; }
  }
  _mergeBoosts(targetBoosts, activation.boosts);
}

// Recompute _abilityBoosts / _abilityFlags on both sides before every calc.
function recomputeAbilityEffects() {
  const atk = calcState.attacker;
  const def = calcState.defender;
  if (atk) { atk._abilityBoosts = {}; atk._abilityFlags = {}; }
  if (def) { def._abilityBoosts = {}; def._abilityFlags = {}; }
  if (!atk || !def) return;

  if (atk.abilityActivated) {
    const act = abilityActivation(atk.ability);
    if (act) {
      if (act.target === "self") {
        if (act.boosts) _mergeBoosts(atk._abilityBoosts, act.boosts);
        if (act.effect) atk._abilityFlags[act.effect] = true;
      } else if (act.target === "opponent") {
        _applyTargetedAbility(act, atk, def, atk._abilityBoosts, def._abilityBoosts);
      }
    }
  }

  if (def.abilityActivated) {
    const act = abilityActivation(def.ability);
    if (act) {
      if (act.target === "self") {
        if (act.boosts) _mergeBoosts(def._abilityBoosts, act.boosts);
        if (act.effect) def._abilityFlags[act.effect] = true;
      } else if (act.target === "opponent") {
        _applyTargetedAbility(act, def, atk, def._abilityBoosts, atk._abilityBoosts);
      }
    }
  }
}

function getMergedBoosts(pokemon) {
  const base = { ...(pokemon?.boosts || {}) };
  for (const [k, v] of Object.entries(pokemon?._abilityBoosts || {})) {
    base[k] = Math.max(-6, Math.min(6, (base[k] || 0) + v));
  }
  return base;
}

function updateAbilityCheckbox(isAttacker) {
  const prefix = isAttacker ? "calc-attacker" : "calc-defender";
  const stateKey = isAttacker ? "attacker" : "defender";
  const wrapEl = document.getElementById(`${prefix}-ability-activate`);
  const cbEl   = document.getElementById(`${prefix}-ability-activate-cb`);
  if (!wrapEl || !cbEl) return;

  const pokemon = calcState[stateKey];
  const ability = pokemon?.ability || "";
  const activation = abilityActivation(ability);

  if (!activation) {
    wrapEl.style.display = "none";
    if (pokemon) pokemon.abilityActivated = false;
    return;
  }

  wrapEl.style.display = "";
  wrapEl.title = `${ability}: ${activation.desc}`;
  cbEl.checked = activation.defaultOn;
  if (pokemon) pokemon.abilityActivated = activation.defaultOn;
}

function onAbilityActivationToggle(isAttacker) {
  const prefix = isAttacker ? "calc-attacker" : "calc-defender";
  const stateKey = isAttacker ? "attacker" : "defender";
  const cbEl = document.getElementById(`${prefix}-ability-activate-cb`);
  const pokemon = calcState[stateKey];
  if (pokemon) pokemon.abilityActivated = cbEl?.checked || false;
  runCalc();
}

// ─── API FETCH ────────────────────────────────────────────────────────────────
// Answers arrive in any order, so each load takes a number: one that a later
// choice has overtaken changes nothing on the page. "source" is the format and
// rating, the others are the Pokémon of a side.
const _calcLoads = { source: 0, attacker: 0, defender: 0 };

function startCalcLoad(kind) {
  _calcLoads[kind]++;
  return overtakenCheck(kind);
}

function overtakenCheck(kind) {
  const number = _calcLoads[kind];
  return () => number !== _calcLoads[kind];
}

// For the format and rating chosen when the answer arrives. null when this
// format has no such Pokémon; throws (see load_error.js) when the data could
// not be loaded.
async function fetchCalcData(pokemonName) {
  const sourceChanged = overtakenCheck("source");
  const key = `${window.selectedFormat}/${window.selectedRating}/${pokemonName}`;
  if (calcCache[key]) return calcCache[key];
  const monthParam = window.selectedMonth ? `?month=${window.selectedMonth}` : "";
  const url = `/api/${window.selectedFormat}/${window.selectedRating}/calc/${encodeURIComponent(pokemonName)}${monthParam}`;
  let data = null, error = null;
  try {
    data = await msFetchJson(url);
  } catch (e) {
    if (e.reason !== "missing") error = e;
  }
  if (sourceChanged()) return fetchCalcData(pokemonName);
  if (error) throw error;
  if (data) calcCache[key] = data;
  return data;
}

// The Pokémon just picked for a side did not load. That side stays as it was,
// so the box goes back to the name it is showing; the notice can try again.
function calcPickFailed(side, wanted, error, retry) {
  const input = document.getElementById(`calc-${side}-input`);
  const shown = calcState[side]?.name;
  if (shown) {
    input.value = shown;
    const formSel = document.getElementById(`calc-${side}-form`);
    if (formSel) formSel.value = shown;
  }
  msLoadError(error, () => {
    input.value = wanted;
    return retry();
  });
}

// ─── STAT CALCULATION FROM EVs / SPs ─────────────────────────────────────────
const STAT_KEYS = ["hp", "atk", "def", "spa", "spd", "spe"];

function boostedStat(stat, stage) {
  if (usesDVs()) {
    const percent = stage >= 0 ? 100 + 50 * stage : [100, 66, 50, 40, 33, 28, 25][-stage];
    return Math.min(999, Math.max(1, Math.floor(stat * percent / 100)));
  }
  return Math.floor(stat * (stage >= 0 ? (2 + stage) / 2 : 2 / (2 + Math.abs(stage))));
}

function applyEffectiveStat(el, base, boost) {
  if (boost !== 0) {
    el.textContent = boostedStat(base, boost);
    el.style.color = boost > 0 ? "var(--pos-soft)" : "var(--neg-soft)";
  } else {
    el.textContent = base;
    el.style.color = el.dataset.natColor || "";
  }
}

function calcFinalStat(base, ev, natureMult, isHP, level, iv) {
  if (iv === undefined) iv = 31;
  if (isHP && base === 1) return 1;  // Shedinja, whatever its level and EVs
  if (isHP) return Math.floor((2 * base + iv + Math.floor(ev / 4)) * level / 100) + level + 10;
  return Math.floor((Math.floor((2 * base + iv + Math.floor(ev / 4)) * level / 100) + 5) * natureMult);
}
// The games' formula with perfect IVs, where the first stat point counts as 4 EVs
// and each one after it as 8. At level 50, where nearly every Champions format is
// played, that comes to base + points + 20, and base + points + 75 for HP.
function calcChampionsStat(base, sp, alignment, isHP, level = 50) {
  if (isHP && base === 1) return 1;
  const inner = Math.floor((2 * base + 31 + Math.max(2 * sp - 1, 0)) * level / 100);
  return isHP ? inner + level + 10 : Math.floor((inner + 5) * alignment);
}

// The IV typed in a stat row ("atk" = your side, "def" = the opponent's). Gens 1
// and 2 take a DV, which is worth two IVs.
function readIV(prefix, stat) {
  const typed = parseInt(document.getElementById(`calc-${prefix}-iv-${stat}`)?.value);
  const value = isNaN(typed) ? maxIVInput() : typed;
  return usesDVs() ? value * 2 : value;
}

// In Gens 1 and 2 SpA and SpD share one DV and one EV, and HP's DV is made of the
// last bit of the other four. The page fills those in by itself.
function syncSharedStats(prefix) {
  if (!usesDVs()) return;
  const field = (kind, stat) => document.getElementById(`calc-${prefix}-${kind}-${stat}`);
  for (const kind of ["iv", "ev"]) {
    const spa = field(kind, "spa"), spd = field(kind, "spd");
    if (spa && spd) spd.value = spa.value;
  }
  const bit = stat => (readIV(prefix, stat) / 2) % 2;
  const hp = field("iv", "hp");
  if (hp) hp.value = 8 * bit("atk") + 4 * bit("def") + 2 * bit("spe") + bit("spa");
}

// Reads nature + EV/SP inputs, calculates final stats, updates display spans, returns stats object.
function computeStatsFromInputs() {
  const atk = calcState.attacker;
  if (!atk || !atk.baseStats) return null;
  const nature = document.getElementById("calc-atk-nature")?.value || "Hardy";
  const mods = NATURES[nature] || {};
  const level = atk.level || 50;
  const isChamp = atk.isChampions;
  syncSharedStats("atk");
  const stats = {};
  const evTable = {};
  const ivTable = {};
  for (const k of STAT_KEYS) {
    const ev = parseInt(document.getElementById(`calc-atk-ev-${k}`)?.value) || 0;
    evTable[k] = ev;
    const iv = isChamp ? 31 : readIV("atk", k);
    ivTable[k] = iv;
    const base = atk.baseStats[k] || 0;
    const isHP = k === "hp";
    const mult = isHP ? 1 : (mods[k] || 1);
    stats[k] = isChamp ? calcChampionsStat(base, ev, mult, isHP, level)
                       : calcFinalStat(base, ev, mult, isHP, level, iv);
    const finalEl = document.getElementById(`calc-atk-final-${k}`);
    if (finalEl) {
      let natColor = "";
      if (!isHP) {
        if (mods[k] === 1.1) natColor = "var(--neg-soft)";
        else if (mods[k] === 0.9) natColor = "var(--info-soft)";
      }
      if (isHP) {
        finalEl.textContent = stats[k];
        finalEl.style.color = natColor;
      } else {
        finalEl.dataset.base = stats[k];
        finalEl.dataset.natColor = natColor;
        applyEffectiveStat(finalEl, stats[k], (atk.boosts || {})[k] || 0);
      }
    }
  }
  atk.nature = nature;
  atk.evs = evTable;
  atk.ivs = ivTable;
  updateEVTotal();
  return stats;
}

function populateNatureSelect(selectId, selected) {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  const groups = [
    ["Neutral", ["Hardy","Docile","Serious","Bashful","Quirky"]],
    ["+Atk",    ["Lonely","Brave","Adamant","Naughty"]],
    ["+Def",    ["Bold","Relaxed","Impish","Lax"]],
    ["+SpA",    ["Modest","Mild","Quiet","Rash"]],
    ["+SpD",    ["Calm","Gentle","Sassy","Careful"]],
    ["+Spe",    ["Timid","Hasty","Jolly","Naive"]],
  ];
  sel.innerHTML = groups.map(([lbl, nats]) =>
    `<optgroup label="${lbl}">${nats.map(n => `<option value="${n}"${n === selected ? " selected" : ""}>${n}</option>`).join("")}</optgroup>`
  ).join("");
}

function fillEVTable(nature, evs) {
  populateNatureSelect("calc-atk-nature", nature);
  STAT_KEYS.forEach((k, i) => {
    const el = document.getElementById(`calc-atk-ev-${k}`);
    if (el) el.value = evs[i] ?? 0;
  });
  computeStatsFromInputs();
}

function setBaseStatDisplay(baseStats) {
  STAT_KEYS.forEach(k => {
    const el = document.getElementById(`calc-atk-base-${k}`);
    if (el) el.textContent = baseStats[k] ?? "-";
  });
}

function toggleIVColumns(isChampions) {
  const display = isChampions ? "none" : "";
  document.querySelectorAll(".calc-atk-iv-col, .calc-def-iv-col").forEach(el => {
    el.style.display = display;
  });
}

// ─── DEFENDER STAT HELPERS ───────────────────────────────────────────────────
function computeDefenderStatsFromInputs() {
  const def = calcState.defender;
  if (!def || !def.baseStats) return null;
  const nature = document.getElementById("calc-defender-nature")?.value || "Hardy";
  const mods = NATURES[nature] || {};
  const level = def.level || 50;
  const isChamp = def.isChampions;
  syncSharedStats("def");
  const stats = {};
  const evTable = {};
  const ivTable = {};
  for (const k of STAT_KEYS) {
    const ev = parseInt(document.getElementById(`calc-def-ev-${k}`)?.value) || 0;
    evTable[k] = ev;
    const iv = isChamp ? 31 : readIV("def", k);
    ivTable[k] = iv;
    const base = def.baseStats[k] || 0;
    const isHP = k === "hp";
    const mult = isHP ? 1 : (mods[k] || 1);
    stats[k] = isChamp ? calcChampionsStat(base, ev, mult, isHP, level)
                       : calcFinalStat(base, ev, mult, isHP, level, iv);
    const finalEl = document.getElementById(`calc-def-final-${k}`);
    if (finalEl) {
      let natColor = "";
      if (!isHP) {
        if (mods[k] === 1.1) natColor = "var(--neg-soft)";
        else if (mods[k] === 0.9) natColor = "var(--info-soft)";
      }
      if (isHP) {
        finalEl.textContent = stats[k];
        finalEl.style.color = natColor;
      } else {
        finalEl.dataset.base = stats[k];
        finalEl.dataset.natColor = natColor;
        applyEffectiveStat(finalEl, stats[k], (def.boosts || {})[k] || 0);
      }
    }
  }
  def.nature = nature;
  def.evs = evTable;
  def.ivs = ivTable;
  updateDefenderEVTotal();
  return stats;
}

function fillDefenderEVTable(nature, evs) {
  populateNatureSelect("calc-defender-nature", nature);
  STAT_KEYS.forEach((k, i) => {
    const el = document.getElementById(`calc-def-ev-${k}`);
    if (el) el.value = evs[i] ?? 0;
  });
  if (calcState.defender?.defenderMode === "manual") {
    computeDefenderStatsFromInputs();
  }
}

function updateDefenderEVTotal() {
  let total = 0;
  STAT_KEYS.forEach(k => {
    total += parseInt(document.getElementById(`calc-def-ev-${k}`)?.value) || 0;
  });
  const el = document.getElementById("calc-def-ev-total");
  if (el) el.textContent = total;
}

function updateDefenderEVInputLimits(isChampions) {
  const max = isChampions ? 32 : 252;
  STAT_KEYS.forEach(k => {
    const el = document.getElementById(`calc-def-ev-${k}`);
    if (el) {
      el.max = max;
      if (parseInt(el.value) > max) el.value = max;
    }
  });
  const maxLabel = document.getElementById("calc-def-ev-max");
  if (maxLabel) maxLabel.textContent = isChampions || usesDVs() ? "" : " / 510";
  updateDefenderEVTotal();
}

function onDefenderStatChange() {
  if (!calcState.defender || calcState.defender.defenderMode !== "manual") return;
  const max = calcState.defender.isChampions ? 32 : 252;
  STAT_KEYS.forEach(k => {
    const el = document.getElementById(`calc-def-ev-${k}`);
    if (el) {
      let v = parseInt(el.value) || 0;
      if (v > max) { el.value = max; }
      if (v < 0) { el.value = 0; }
    }
    // Clamp IV values (0-31, DVs 0-15)
    const ivEl = document.getElementById(`calc-def-iv-${k}`);
    if (ivEl) {
      let iv = parseInt(ivEl.value) || 0;
      if (iv > maxIVInput()) { ivEl.value = maxIVInput(); }
      if (iv < 0) { ivEl.value = 0; }
    }
  });
  calcState.defender.customStats = computeDefenderStatsFromInputs();

  // Sync preset display to current nature+EVs
  const nature = document.getElementById("calc-defender-nature")?.value || "Hardy";
  const evTable = {};
  STAT_KEYS.forEach(k => { evTable[k] = parseInt(document.getElementById(`calc-def-ev-${k}`)?.value) || 0; });
  const currentStr = buildSpreadStr(nature, evTable);
  const match = findMatchingSpread(calcState.defender.spreads, currentStr);
  const display = document.getElementById("calc-defender-preset-display");
  if (match) {
    const readable = formatSpreadReadable(match.spread.spread);
    if (display) { display.textContent = spreadDisplayText(readable, match.spread.weight); display.dataset.value = String(match.idx); }
  } else {
    if (display) { display.textContent = t("Custom Spread"); display.dataset.value = ""; }
  }

  runCalc();
}

// ─── POPULATE HELPERS ─────────────────────────────────────────────────────────
function populateTeraSelect(selectId, currentTera) {
  const types = ["None","Normal","Fire","Water","Electric","Grass","Ice","Fighting","Poison","Ground","Flying","Psychic","Bug","Rock","Ghost","Dragon","Dark","Steel","Fairy","Stellar"];
  const sel = document.getElementById(selectId);
  if (!sel) return;
  sel.innerHTML = types.map(type => `<option value="${type}"${type === currentTera ? " selected" : ""}>${type === "None" ? t("None") : type}</option>`).join("");
}

// Registry for option autocompletes (ability/item fields)
const _optionACs = {};

// What exists in the format's generation, from smogon-calc (loadSmogonCalcLists)
let _allAbilityNames = [];
let _allItemNames = [];

function loadSmogonCalcLists() {
  try {
    const gen = generationData();
    if (!gen) return;
    if (gen.abilities) _allAbilityNames = [...gen.abilities].map(a => a.name).sort();
    if (gen.items) _allItemNames = [...gen.items].map(i => i.name).sort();
  } catch (e) { /* ignore */ }
}

function initOptionAutocomplete(inputId, dropdownId, onChange) {
  const input = document.getElementById(inputId);
  const dropdown = document.getElementById(dropdownId);
  if (!input || !dropdown) return;
  let activeIdx = -1;
  // options: array of { name, usage } — usage may be null for non-usage entries
  let options = [];

  function setOptions(opts, selected) {
    options = opts;
    input.value = selected || "";
  }

  function filterItems(query) {
    const val = query.trim().toLowerCase();
    if (!val) return options;
    const starts = options.filter(o => o.name.toLowerCase().startsWith(val));
    const contains = options.filter(o => !o.name.toLowerCase().startsWith(val) && o.name.toLowerCase().includes(val));
    return [...starts, ...contains];
  }

  function renderItem(o, i) {
    const usageHtml = o.usage != null
      ? `<span class="calc-ac-usage">${escapeHTML(o.usage.toFixed(1) + "%")}</span>`
      : "";
    return `<div class="calc-ac-item calc-option-ac-item" data-idx="${i}" data-name="${escapeHTML(o.name)}">
      <span class="calc-ac-name">${escapeHTML(o.name)}</span>${usageHtml}</div>`;
  }

  function showItems(items) {
    activeIdx = -1;
    if (!items.length) { dropdown.style.display = "none"; return; }
    dropdown.innerHTML = items.map(renderItem).join("");
    dropdown.style.display = "block";
    dropdown.querySelectorAll(".calc-ac-item").forEach(el => {
      el.addEventListener("mousedown", e => { e.preventDefault(); choose(el.dataset.name); });
    });
  }

  function choose(name) {
    input.value = name;
    dropdown.style.display = "none";
    activeIdx = -1;
    onChange(name);
  }

  function commit() {
    const val = input.value.trim();
    onChange(val);
  }

  function setActive(idx) {
    const items = dropdown.querySelectorAll(".calc-ac-item");
    items.forEach(el => el.classList.remove("active"));
    activeIdx = Math.max(-1, Math.min(idx, items.length - 1));
    if (activeIdx >= 0) items[activeIdx]?.classList.add("active");
  }

  input.addEventListener("input", () => showItems(filterItems(input.value)));
  input.addEventListener("keydown", e => {
    const items = dropdown.querySelectorAll(".calc-ac-item");
    if (e.key === "ArrowDown") { e.preventDefault(); setActive(activeIdx + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive(activeIdx - 1); }
    else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIdx >= 0) choose(items[activeIdx].dataset.name);
      else commit();
    }
    else if (e.key === "Escape") { dropdown.style.display = "none"; }
  });
  input.addEventListener("blur", () => setTimeout(() => { dropdown.style.display = "none"; commit(); }, 150));
  input.addEventListener("focus", () => { setTimeout(() => input.select(), 0); showItems(options); });
  input.addEventListener("click", () => showItems(options));

  _optionACs[inputId] = { setOptions };
}

function populateAbilitySelect(inputId, allAbilities, top) {
  const ac = _optionACs[inputId];
  if (!ac) return;
  // allAbilities: [{name, usage}] from API
  const usageNames = new Set(allAbilities.map(a => a.name));
  const rest = _allAbilityNames.filter(n => !usageNames.has(n)).map(n => ({ name: n, usage: null }));
  ac.setOptions([...allAbilities, ...rest], top || (allAbilities[0]?.name) || "");
}

// Ability/item fields are free-text autocompletes — a value outside the option
// list (an imported set's item, say) is still valid.
function setOptionInputValue(inputId, value) {
  const el = document.getElementById(inputId);
  if (el) el.value = value;
}

function populateItemSelect(inputId, allItems, top) {
  const ac = _optionACs[inputId];
  if (!ac) return;
  // allItems: [{name, usage}] from API
  const usageNames = new Set(allItems.map(a => a.name));
  const rest = _allItemNames.filter(n => !usageNames.has(n) && n.toLowerCase() !== "none").map(n => ({ name: n, usage: null }));
  ac.setOptions([{ name: "None", usage: null }, ...allItems, ...rest], top || "None");
}

function formatSpreadReadable(spreadStr) {
  const [nature, evStr] = (spreadStr || "").split(":");
  if (!nature || !evStr) return spreadStr || "";
  const labels = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];
  const evs = evStr.split("/").map(Number);
  if (usesDVs()) {
    // No natures, every stat is normally full, and SpA and SpD share their EVs:
    // name only what is not full.
    const notFull = evs.map((v, i) => v !== 252 && i !== 4 ? `${v} ${labels[i]}` : "").filter(Boolean);
    const rest = notFull.join(" / ");
    return notFull.length === 5 ? rest : [t("Full EVs"), rest].filter(Boolean).join(", ");
  }
  const parts = evs.map((v, i) => v ? `${v} ${labels[i]}` : "").filter(Boolean);
  return parts.length ? `${nature} ${parts.join(" / ")}` : nature;
}

function buildSpreadStr(nature, evs) {
  return nature + ":" + STAT_KEYS.map(k => evs[k] || 0).join("/");
}

function findMatchingSpread(spreads, spreadStr) {
  if (!spreads) return null;
  for (let i = 0; i < spreads.length; i++) {
    if (spreads[i].spread === spreadStr) return { idx: i, spread: spreads[i] };
  }
  return null;
}

function spreadDisplayText(readableStr, weight) {
  const pct = (weight * 100).toFixed(1) + "%";
  return readableStr + "  (" + pct + ")";
}

function spreadItemHTML(spread, idx, dataAttr = "data-idx") {
  const pct = (spread.weight * 100).toFixed(1) + "%";
  return `<div class="calc-ac-item calc-preset-item" ${dataAttr}="${idx}">
    <span class="calc-preset-name">${escapeHTML(formatSpreadReadable(spread.spread))}</span>
    <span class="calc-preset-usage">${escapeHTML(pct)}</span>
  </div>`;
}

function initPresetDropdown(displayId, dropdownId, onSelect) {
  const display = document.getElementById(displayId);
  const dropdown = document.getElementById(dropdownId);
  if (!display || !dropdown) return;
  display.addEventListener("click", () => {
    if (dropdown.children.length === 0) return;
    dropdown.style.display = dropdown.style.display === "block" ? "none" : "block";
  });
  display.addEventListener("keydown", e => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); display.click(); }
    if (e.key === "Escape") dropdown.style.display = "none";
  });
  display.addEventListener("blur", () => setTimeout(() => { dropdown.style.display = "none"; }, 150));
  // Delegate click on items
  dropdown.addEventListener("mousedown", e => {
    e.preventDefault();
    const item = e.target.closest(".calc-ac-item");
    if (!item) return;
    const val = item.dataset.idx ?? item.dataset.value;
    if (val != null) { dropdown.style.display = "none"; onSelect(val); }
  });
}

function populatePresetSelect(data) {
  const display = document.getElementById("calc-attacker-preset-display");
  const dropdown = document.getElementById("calc-attacker-preset-dropdown");
  if (!display || !dropdown) return;
  if (!data.spreads?.length) {
    display.textContent = t("No spread data");
    dropdown.innerHTML = "";
    return;
  }
  dropdown.innerHTML = data.spreads.map((s, i) => spreadItemHTML(s, i)).join("");
  const first = data.spreads[0];
  display.textContent = spreadDisplayText(formatSpreadReadable(first.spread), first.weight);
  display.dataset.value = "0";
}

// With no usage data behind it the opponent falls back to a neutral spread, so
// the default entry has to say that rather than claim a usage-weighted average.
function defenderAverageLabel(data) {
  if (data?.averageNature) return `${t("Usage-weighted average")} (${data.averageNature})`;
  return data?.hasUsageData === false ? t("Neutral spread (no usage data)") : t("Usage-weighted average");
}

function defenderAverageTip(data) {
  if (data?.averageNature) {
    return t("Stats are averaged across the {nature} spreads this Pokémon runs on ladder, weighted by usage, because the team sheet has no EVs. Damage is calculated against every one of those spreads.").replace("{nature}", data.averageNature);
  }
  if (data?.hasUsageData === false && usesDVs()) {
    return t("This Pokémon has no spreads on ladder at this rating, so it defaults to full EVs and DVs. Pick Custom to set its spread yourself.");
  }
  return data?.hasUsageData === false
    ? t("This Pokémon has no spreads on ladder at this rating, so it defaults to 0 EVs and a neutral nature. Pick Custom to set its spread yourself.")
    : t("Stats are averaged across all spreads this Pokémon runs on ladder, weighted by usage. Damage is calculated against every individual spread.");
}

function setDefenderPresetDisplayCustom() {
  const display = document.getElementById("calc-defender-preset-display");
  if (!display) return;
  display.innerHTML = `${t("Custom")}${tipHTML(usesDVs() ? t("Set the opponent's EVs and DVs by hand.") : t("Set the opponent's nature, EVs and IVs by hand."))}`;
  display.dataset.value = "custom";
}

function populateDefenderPresetDisplay(data) {
  const display = document.getElementById("calc-defender-preset-display");
  const dropdown = document.getElementById("calc-defender-preset-dropdown");
  if (display && dropdown) {
    let html = `<div class="calc-ac-item calc-preset-item" data-value="average">
      <span class="calc-preset-name">${escapeHTML(defenderAverageLabel(data))}</span>
    </div>
    <div class="calc-ac-item calc-preset-item" data-value="custom">
      <span class="calc-preset-name">${t("Custom")}</span>
    </div>`;
    html += (data.spreads || []).map((s, i) => spreadItemHTML(s, i, "data-value")).join("");
    dropdown.innerHTML = html;
    display.innerHTML = `${escapeHTML(defenderAverageLabel(data))}${tipHTML(defenderAverageTip(data))}`;
    display.dataset.value = "average";
  }
}

function setDefenderStatDisplay(baseStats, avgStats) {
  STAT_KEYS.forEach(k => {
    const baseEl = document.getElementById(`calc-def-base-${k}`);
    const avgEl = document.getElementById(`calc-def-avg-${k}`);
    const finalEl = document.getElementById(`calc-def-final-${k}`);
    const baseVal = baseStats?.[k];
    const avgVal = avgStats?.[k];
    if (baseEl) baseEl.textContent = baseVal ?? "-";
    if (avgEl) avgEl.textContent = avgVal ?? "-";
    if (!finalEl) return;
    if (avgVal == null) {
      finalEl.textContent = "-";
      finalEl.dataset.base = "";
      finalEl.style.color = "";
      return;
    }
    if (k === "hp") {
      finalEl.textContent = avgVal;
      finalEl.dataset.base = avgVal;
      finalEl.style.color = "";
    } else {
      finalEl.dataset.base = avgVal;
      finalEl.dataset.natColor = "";
      applyEffectiveStat(finalEl, avgVal, (calcState.defender?.boosts || {})[k] || 0);
    }
  });
}

// ─── CUSTOM AUTOCOMPLETE ──────────────────────────────────────────────────────
function initCalcAutocomplete(inputId, dropdownId, onSelect) {
  const input = document.getElementById(inputId);
  const dropdown = document.getElementById(dropdownId);
  if (!input || !dropdown) return;
  let activeIdx = -1;

  function getPokemonOptions() {
    const source = (Array.isArray(window.calcPokemonOptions) && window.calcPokemonOptions.length)
      ? window.calcPokemonOptions
      : (window.calcPokemonNames || []).map(name => ({ name, usage: "" }));
    return source
      .map(p => (typeof p === "string" ? { name: p, usage: "" } : p))
      .filter(p => p?.name);
  }

  function formatUsage(usage) {
    const text = String(usage ?? "").trim();
    if (!text) return "";
    // "-" marks a Pokémon with no usage at this rating; it isn't a percentage.
    if (!/[0-9]/.test(text)) return text;
    return text.endsWith("%") ? text : `${text}%`;
  }

  function filterItems(query) {
    const val = query.trim().toLowerCase();
    const options = getPokemonOptions();
    if (!val) return options;
    const starts = options.filter(p => p.name.toLowerCase().startsWith(val));
    const contains = options.filter(p => !p.name.toLowerCase().startsWith(val) && p.name.toLowerCase().includes(val));
    return [...starts, ...contains];
  }

  function showItems(items) {
    activeIdx = -1;
    if (!items.length) { dropdown.style.display = "none"; return; }
    dropdown.innerHTML = items.map((p, i) => {
      const name = escapeHTML(p.name);
      const usage = formatUsage(p.usage);
      return `<div class="calc-ac-item calc-pokemon-ac-item" data-idx="${i}" data-name="${name}">
        <span class="calc-ac-name">${name}</span>
        <span class="calc-ac-usage">${escapeHTML(usage)}</span>
      </div>`;
    }).join("");
    dropdown.style.display = "block";
    dropdown.querySelectorAll(".calc-ac-item").forEach(el => {
      el.addEventListener("mousedown", e => { e.preventDefault(); choose(el.dataset.name); });
    });
  }

  function choose(name) {
    input.value = name;
    dropdown.style.display = "none";
    activeIdx = -1;
    onSelect(name);
  }

  function setActive(idx) {
    const items = dropdown.querySelectorAll(".calc-ac-item");
    items.forEach(el => el.classList.remove("active"));
    activeIdx = Math.max(-1, Math.min(idx, items.length - 1));
    if (activeIdx >= 0) items[activeIdx]?.classList.add("active");
  }

  input.addEventListener("input", () => {
    showItems(filterItems(input.value));
  });

  input.addEventListener("keydown", e => {
    const items = dropdown.querySelectorAll(".calc-ac-item");
    if (e.key === "ArrowDown") { e.preventDefault(); setActive(activeIdx + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive(activeIdx - 1); }
    else if (e.key === "Enter" && activeIdx >= 0) { e.preventDefault(); choose(items[activeIdx].dataset.name); }
    else if (e.key === "Escape") { dropdown.style.display = "none"; }
  });

  input.addEventListener("blur", () => setTimeout(() => { dropdown.style.display = "none"; }, 150));
  input.addEventListener("focus", () => {
    setTimeout(() => input.select(), 0);
    showItems(getPokemonOptions());
  });
  input.addEventListener("click", () => showItems(getPokemonOptions()));
}

function typeBadgeHTML(type) {
  const color = TYPE_COLORS[type] || "#888";
  const white = ["Fighting","Poison","Ghost","Dragon","Dark"].includes(type);
  return `<span class="calc-type-badge" style="background:${color};color:${white?"#fff":"#222"}">${type}</span>`;
}

// A fixed pastel as a text color: as it is on dark themes, darkened on light
// ones (--ink-keep in style.css).
function ink(color) {
  return color.startsWith("#") ? `color-mix(in srgb, ${color} var(--ink-keep), #000)` : color;
}

// ─── MOVE LIST RENDERING ──────────────────────────────────────────────────────
function renderHitsDropdown(move, source, isAttacker) {
  if (!move.multihit) return "";
  const [min, max] = move.multihit;
  const current = getMoveHits(source, move.id, move);
  let opts = "";
  for (let i = min; i <= max; i++) {
    opts += `<option value="${i}"${i === current ? " selected" : ""}>${i}×</option>`;
  }
  return `<select class="move-hits-select" data-moveid="${escapeHTML(move.id)}" onchange="onMoveHitsChange(this.dataset.moveid, ${isAttacker}, this.value)">${opts}</select>`;
}

// An imported set's moves lead the list; the format's top moves fill the rest.
function orderedMoveList(pokemon) {
  const setMoves = pokemon.setMoves || [];
  const setIds = new Set(setMoves.map(m => m.id));
  const top = (pokemon.topMoves || [])
    .filter(m => !setIds.has(m.id))
    .slice(0, Math.max(0, 6 - setMoves.length));
  return { moves: [...setMoves, ...top, ...(pokemon.customMoves || [])], setIds };
}

function moveSourceTag(m, setIds) {
  if (setIds.has(m.id)) return ` <span class="move-set-tag">${t("team")}</span>`;
  if (m.id.startsWith("custom")) return ` <span style='color:var(--text-ghost);font-size:10px'>(${t("custom")})</span>`;
  return "";
}

function renderAttackerMoveList() {
  const { attacker, defender, selectedMove } = calcState;
  const container = document.getElementById("calc-atk-movelist");
  if (!container || !attacker) return;
  const { moves: allMoves, setIds } = orderedMoveList(attacker);

  container.innerHTML = allMoves.map(m => {
    const isSel = selectedMove?.source === "attacker" && selectedMove?.move?.id === m.id;
    const isCrit = isMoveCrit("attacker", m.id);
    const moveField = getEffectiveFieldForSource("attacker", isCrit);
    const hits = getMoveHits("attacker", m.id, m);
    let dmgLabel = "";
    if (defender && !noDamageReason(m, attacker)) {
      dmgLabel = `<span class="move-dmg-badge">${quickDamageSummary(attacker, m, defender, moveField, hits)}</span>`;
    }
    const isStatus = m.category === "Status";
    const catLabel = m.category === "Physical" ? t("Phy") : m.category === "Special" ? t("Spc") : t("Status");
    const critBtn = isStatus ? "" : `<button type="button" class="move-crit-btn${isCrit ? " crit-on" : ""}" data-moveid="${escapeHTML(m.id)}" aria-pressed="${isCrit}" onclick="onMoveCritToggle(this.dataset.moveid, true)">${t("Crit")}</button>`;
    return `<div class="calc-move-row">
      <div class="calc-move-btn${isSel ? " selected" : ""}" data-moveid="${escapeHTML(m.id)}" onclick="onMoveClick(this.dataset.moveid, true)">
        <span class="move-name">${m.name}</span>${moveSourceTag(m, setIds)}
        ${typeBadgeHTML(m.type)}
        <span class="move-meta">${moveBasePowerLabel(m, moveField)} ${catLabel}</span>
        ${dmgLabel}
      </div>
      ${renderHitsDropdown(m, "attacker", true)}
      ${critBtn}
    </div>`;
  }).join("") || `<div style="color:var(--text-ghost);font-size:12px">${t("No moves")}</div>`;
}

function renderDefenderMoveList() {
  const { attacker, defender, selectedMove } = calcState;
  const container = document.getElementById("calc-def-movelist");
  if (!container || !defender) return;
  const { moves: allMoves, setIds } = orderedMoveList(defender);

  container.innerHTML = allMoves.map(m => {
    const isSel = selectedMove?.source === "defender" && selectedMove?.move?.id === m.id;
    const isCrit = isMoveCrit("defender", m.id);
    const moveField = getEffectiveFieldForSource("defender", isCrit);
    const hits = getMoveHits("defender", m.id, m);
    let dmgLabel = "";
    if (attacker && !noDamageReason(m, defender)) {
      dmgLabel = `<span class="move-dmg-badge">${quickReverseSummary(defender, m, attacker, moveField, hits)}</span>`;
    }
    const isStatus = m.category === "Status";
    const catLabel = m.category === "Physical" ? t("Phy") : m.category === "Special" ? t("Spc") : t("Status");
    const critBtn = isStatus ? "" : `<button type="button" class="move-crit-btn${isCrit ? " crit-on" : ""}" data-moveid="${escapeHTML(m.id)}" aria-pressed="${isCrit}" onclick="onMoveCritToggle(this.dataset.moveid, false)">${t("Crit")}</button>`;
    return `<div class="calc-move-row">
      <div class="calc-move-btn${isSel ? " selected" : ""}" data-moveid="${escapeHTML(m.id)}" onclick="onMoveClick(this.dataset.moveid, false)">
        <span class="move-name">${m.name}</span>${moveSourceTag(m, setIds)}
        ${typeBadgeHTML(m.type)}
        <span class="move-meta">${moveBasePowerLabel(m, moveField)} ${catLabel}</span>
        ${dmgLabel}
      </div>
      ${renderHitsDropdown(m, "defender", false)}
      ${critBtn}
    </div>`;
  }).join("") || `<div style="color:var(--text-ghost);font-size:12px">${t("No moves")}</div>`;
}

// ─── RESULTS RENDERING ────────────────────────────────────────────────────────
const TIER_CONFIG = {
  ohko:     { label: t("OHKO range"),  color: "#f16c69", bg: "#ef535020", tip: t("Sets where at least one damage roll can knock out in a single hit.") },
  "2hko":   { label: t("2HKO range"),  color: "#ffa726", bg: "#ffa72620", tip: t("Sets that require two hits to knock out.") },
  "3hko":   { label: t("3HKO range"),  color: "#ffd54f", bg: "#ffd54f20", tip: t("Sets that require three hits to knock out.") },
  survives: { label: t("Survives"),    color: "#a5d6a7", bg: "#a5d6a720", tip: t("Sets that survive three or more hits.") },
};

// Returns HTML of factor chips affecting the damage calculation
function renderFactorChips(atkObj, move, defObj, field) {
  atkObj = onlyGenerationGear(atkObj);
  defObj = onlyGenerationGear(defObj);
  const generation = calcGeneration();
  const chips = [];
  if (computedMovePower(move) === "ohko") {
    const atkTypes = atkObj.tera && !["None", "Stellar"].includes(atkObj.tera) ? [atkObj.tera] : atkObj.types || [];
    const accuracy = move.id === "sheercold" && generation >= 7 && !atkTypes.includes("Ice") ? 20 : 30;
    return `<div class="calc-factors"><span class="calc-factor-chip" style="color:var(--neg-soft)">${t("{n}% accuracy").replace("{n}", accuracy)}</span></div>`;
  }
  if (isFixedDamageMove(move)) return "";
  const isPhys = move.category === "Physical";
  const moveType = getEffectiveMoveType(move, atkObj, field);
  const basePower = getMoveBasePower(move, { ...field, attackerAbility: atkObj.ability });
  const typeEff = getMoveEffectiveness(move, moveType, atkObj, defObj, field);

  if (typeEff === 4) chips.push(["4× " + t("effective"), "var(--pos-2)"]);
  else if (typeEff === 2) chips.push(["2× " + t("effective"), "#66bb6a"]);
  else if (typeEff === 0.5) chips.push(["½× " + t("effective"), "var(--neg-soft)"]);
  else if (typeEff === 0.25) chips.push(["¼× " + t("effective"), "#ef5350"]);

  const stabMod = getSTABMod(atkObj.types || [], atkObj.ability, moveType, atkObj.tera);
  if (stabMod === 0x2400) chips.push(["Adaptability STAB ×2.25", "#ffd54f"]);
  else if (stabMod === 0x2000) chips.push(["STAB ×2", "#ffd54f"]);
  else if (stabMod === 0x1800) chips.push(["STAB ×1.5", "#ffd54f"]);
  else if (stabMod > 0x1000) chips.push(["STAB", "#ffd54f"]);

  if (basePower > 0 && basePower <= 60 && atkObj.ability === "Technician") chips.push(["Technician ×1.5 BP", "#b0bec5"]);
  if (["Pixilate", "Aerilate", "Galvanize", "Refrigerate"].includes(atkObj.ability) && move.type === "Normal" && moveType !== "Normal") chips.push([`${atkObj.ability} ${moveType}`, "#b0bec5"]);
  if (atkObj.ability === "Fairy Aura" && moveType === "Fairy") chips.push(["Fairy Aura ×1.33", "#b0bec5"]);
  if (defObj.ability === "Fairy Aura" && moveType === "Fairy") chips.push([t("Opp") + " Fairy Aura ×1.33", "#b0bec5"]);
  if (atkObj.ability === "Dark Aura" && moveType === "Dark") chips.push(["Dark Aura ×1.33", "#b0bec5"]);
  if (defObj.ability === "Dark Aura" && moveType === "Dark") chips.push([t("Opp") + " Dark Aura ×1.33", "#b0bec5"]);
  if (atkObj.ability === "Guts" && isPhys && attackerHasMajorStatus(atkObj, field)) chips.push(["Guts x1.5 Atk", "#b0bec5"]);
  if ((move.flags||{}).bite && atkObj.ability === "Strong Jaw") chips.push(["Strong Jaw ×1.5 BP", "#b0bec5"]);
  if ((move.flags||{}).punch && atkObj.ability === "Iron Fist") chips.push(["Iron Fist ×1.2 BP", "#b0bec5"]);
  if (atkObj.ability === "Huge Power" || atkObj.ability === "Pure Power") chips.push([`${atkObj.ability} ×2 Atk`, "#b0bec5"]);
  if (atkObj.ability === "Gorilla Tactics" && isPhys) chips.push(["Gorilla Tactics ×1.5", "#b0bec5"]);
  if (atkObj.ability === "Hustle" && isPhys) chips.push(["Hustle ×1.5", "#b0bec5"]);

  if (atkObj.item === "Life Orb") chips.push(["Life Orb ×1.3", "var(--text-soft)"]);
  if (atkObj.item === "Choice Band" && isPhys) chips.push(["Choice Band ×1.5", "var(--text-soft)"]);
  if (atkObj.item === "Choice Specs" && !isPhys) chips.push(["Choice Specs ×1.5", "var(--text-soft)"]);
  if (atkObj.item === "Expert Belt" && typeEff > 1) chips.push(["Expert Belt ×1.2", "var(--text-soft)"]);
  if (atkObj.item === "Muscle Band" && isPhys) chips.push(["Muscle Band ×1.1", "var(--text-soft)"]);
  if (atkObj.item === "Wise Glasses" && !isPhys) chips.push(["Wise Glasses ×1.1", "var(--text-soft)"]);
  if (itemBoostedType(atkObj.item) === moveType) chips.push([`${atkObj.item} ${itemTypeBoostText(atkObj.item)}`, "var(--text-soft)"]);

  const da = defObj.ability || "";
  if ((da === "Filter" || da === "Solid Rock" || da === "Prism Armor") && typeEff > 1) chips.push([`${da} ×0.75`, "var(--neg-soft)"]);
  if (da === "Multiscale" || da === "Shadow Shield") chips.push([`${da} ×0.5`, "var(--neg-soft)"]);
  if (da === "Thick Fat" && (moveType === "Fire" || moveType === "Ice")) chips.push(["Thick Fat ×0.5", "var(--neg-soft)"]);
  if (da === "Ice Scales" && !isPhys) chips.push(["Ice Scales ×0.5", "var(--neg-soft)"]);
  if (da === "Heatproof" && moveType === "Fire") chips.push(["Heatproof ×0.5", "var(--neg-soft)"]);
  if (da === "Tablets of Ruin" && isPhys) chips.push(["Tablets of Ruin ×0.75 Atk", "var(--neg-soft)"]);
  if (da === "Vessel of Ruin" && !isPhys) chips.push(["Vessel of Ruin ×0.75 SpA", "var(--neg-soft)"]);
  if (atkObj.ability === "Sword of Ruin" && isPhys) chips.push(["Sword of Ruin ×0.75 Def", "var(--pos-soft)"]);
  if (atkObj.ability === "Beads of Ruin" && !isPhys) chips.push(["Beads of Ruin ×0.75 SpD", "var(--pos-soft)"]);
  const berryMod = resistBerryMod(defObj, moveType, typeEff, atkObj);
  if (berryMod < 1) chips.push([`${defObj.item} ×${berryMod}`, "var(--neg-soft)"]);
  if ((defObj.item || "") === "Assault Vest" && !isPhys) chips.push(["Assault Vest ×1.5 SpD", "var(--neg-soft)"]);

  const activeWeather = weatherBallWeather(field, atkObj) || field.weather;
  const sun = activeWeather === "Sun" || activeWeather === "Harsh Sunshine";
  const rain = activeWeather === "Rain" || activeWeather === "Heavy Rain";
  if (sun && moveType === "Fire") chips.push([t("Sun") + " ×1.5", "#f08030"]);
  if (sun && moveType === "Water") chips.push([t("Sun") + " ×0.5", "#f08030"]);
  if (rain && moveType === "Water") chips.push([t("Rain") + " ×1.5", "#6890f0"]);
  if (rain && moveType === "Fire") chips.push([t("Rain") + " ×0.5", "#6890f0"]);
  if (field.weather === "Sand" && atkObj.ability === "Sand Force" && ["Ground","Rock","Steel"].includes(moveType)) chips.push(["Sand Force ×1.3 BP", "#b0a070"]);
  const terrainBoost = generation >= 8 ? "×1.3" : "×1.5";
  if (field.terrain === "Electric" && moveType === "Electric") chips.push([`Elec Terrain ${terrainBoost} BP`, "#f8d030"]);
  if (field.terrain === "Grassy" && moveType === "Grass") chips.push([`Grassy Terrain ${terrainBoost} BP`, "#78c850"]);
  if (field.terrain === "Psychic" && moveType === "Psychic") chips.push([`Psychic Terrain ${terrainBoost} BP`, "#f85888"]);
  if (field.terrain === "Misty" && moveType === "Dragon") chips.push(["Misty Terrain ×0.5 BP", "#98d8d8"]);

  if (!field.isCritical) {
    if (field.isAuroraVeil) chips.push(["Aurora Veil ÷2", "var(--info-soft)"]);
    else if (field.isReflect && isPhys) chips.push(["Reflect ÷2", "var(--info-soft)"]);
    else if (field.isLightScreen && !isPhys) chips.push(["Light Screen ÷2", "#f8d030"]);
  }
  if (move.isSpread && field.format !== "Singles") {
    if (generation >= 4) chips.push([t("Spread ×0.75"), "var(--text-muted)"]);
    // Gen 3 halves moves that hit both foes, and leaves Earthquake and the like alone.
    else if (generation === 3 && move.calcOverrides?.target === "allAdjacentFoes") chips.push([t("Spread ×0.5"), "var(--text-muted)"]);
  }
  if (field.isHelpingHand) chips.push(["Helping Hand ×1.5", "var(--pos-soft)"]);
  if (field.isBattery && !isPhys) chips.push(["Battery ×1.3", "var(--pos-soft)"]);
  if (field.isPowerSpot) chips.push(["Power Spot ×1.3", "var(--pos-soft)"]);
  if (field.isSteelySpirit && moveType === "Steel") chips.push(["Steely Spirit ×1.5", "var(--pos-soft)"]);
  if (field.isCritical) chips.push([t("Crit") + (generation >= 6 ? " ×1.5" : " ×2"), "var(--neg-soft)"]);
  if (attackerIsBurned(atkObj, field) && isPhys && atkObj.ability !== "Guts") chips.push([t("Burned") + " ÷2", "#f08030"]);
  if (field.isGravity) chips.push(["Gravity", "#b0bec5"]);
  if (field.isProtected) chips.push([t("Protected"), "var(--neg-soft)"]);
  if (move.overrideOffensiveStat === "def") chips.push([t("Uses Def as Atk"), "var(--info-soft)"]);
  if (move.overrideOffensivePokemon === "target") chips.push([t("Uses target's Atk"), "var(--info-soft)"]);
  if (move.overrideDefensiveStat === "def" && move.category === "Special") chips.push([t("Targets Def"), "var(--info-soft)"]);

  const atkBoostKey = move.overrideOffensiveStat || (isPhys ? "atk" : "spa");
  const atkBoostLabel = { atk: "Atk", spa: "SpA", def: "Def", spd: "SpD", spe: "Spe" }[atkBoostKey] || atkBoostKey;
  const atkBoost = move.overrideOffensivePokemon === "target"
    ? ((defObj.boosts || {})[isPhys ? "atk" : "spa"] || 0)
    : ((atkObj.boosts || {})[atkBoostKey] || 0);
  if (atkBoost) {
    const m = atkBoost >= 0 ? `×${(2+atkBoost)/2}` : `÷${(2+Math.abs(atkBoost))/2}`;
    chips.push([`${atkBoost>0?"+":""}${atkBoost} ${atkBoostLabel} ${m}`, atkBoost > 0 ? "var(--pos-soft)" : "var(--neg-soft)"]);
  }
  const defBoostKey = move.overrideDefensiveStat || (isPhys ? "def" : "spd");
  const defBoostLabel = { def: "Def", spd: "SpD", atk: "Atk", spa: "SpA" }[defBoostKey] || defBoostKey;
  const defBoost = (defObj.boosts || {})[defBoostKey] || 0;
  if (defBoost) {
    const m = defBoost >= 0 ? `×${(2+defBoost)/2}` : `÷${(2+Math.abs(defBoost))/2}`;
    chips.push([`${t("Opp")} ${defBoost>0?"+":""}${defBoost} ${defBoostLabel} ${m}`, defBoost > 0 ? "var(--neg-soft)" : "var(--pos-soft)"]);
  }

  // ── Ability activation chips ──
  const _statLabel = { atk:"Atk", def:"Def", spa:"SpA", spd:"SpD", spe:"Spe" };
  function _abilityChips(pokemon, opponent, isOpp) {
    const pfx = isOpp ? t("Opp") + " " : "";
    const act = abilityActivation(pokemon?.ability);
    if (!act || !pokemon?.abilityActivated) return;
    // Effect-based
    if (act.effect === "charge") chips.push([`${pfx}Charge 2\u00d7 Elec BP`, "#f8d030"]);
    if (act.effect === "flashfire") chips.push([`${pfx}Flash Fire +50% Fire`, "#f08030"]);
    if (act.effect === "unburden") chips.push([`${pfx}Unburden 2\u00d7 Spe`, "#b0bec5"]);
    if (act.effect === "grassyterrain") chips.push([`${pfx}Seed Sower \u2192 Grassy`, "#78c850"]);
    // Self-targeting boosts
    if (act.target === "self" && act.boosts) {
      const desc = Object.entries(act.boosts).map(([k,v]) => `${v>0?"+":""}${v} ${_statLabel[k]||k}`).join(", ");
      chips.push([`${pfx}${pokemon.ability}: ${desc}`, isOpp ? "var(--neg-soft)" : "#b0bec5"]);
    }
    // Opponent-targeting (Intimidate, Cotton Down)
    if (act.target === "opponent") {
      const ta = opponent?.ability || "";
      if (act.immuneAbilities?.includes(ta)) {
        chips.push([`${pfx}${pokemon.ability} ${t("blocked")} (${ta})`, "var(--text-disabled)"]);
      } else {
        const rx = act.reactions?.[ta];
        if (rx?.reflect)  { chips.push([`${pfx}${pokemon.ability} \u2192 Mirror Armor`, isOpp ? "var(--pos-soft)" : "var(--neg-soft)"]); }
        else if (rx?.replace || rx?.extra) { chips.push([`${pfx}${pokemon.ability} \u2192 ${ta}`, "#ffd54f"]); }
        else {
          const desc = Object.entries(act.boosts).map(([k,v]) => `${v>0?"+":""}${v} ${_statLabel[k]||k}`).join(", ");
          chips.push([`${pfx}${pokemon.ability}: ${desc} ${t("opp")}`, isOpp ? "var(--pos-soft)" : "var(--neg-soft)"]);
        }
      }
    }
  }
  _abilityChips(atkObj, defObj, false);
  _abilityChips(defObj, atkObj, true);

  if (!chips.length) return "";
  return `<div class="calc-factors">${chips.map(([t,c]) => `<span class="calc-factor-chip" style="color:${ink(c)}">${t}</span>`).join("")}</div>`;
}

function renderKOLabel(koPct, label = "OHKO") {
  if (koPct >= 100) return `<span style="color:var(--pos-2);font-weight:bold">${t("Guaranteed {ko}").replace("{ko}", label)}</span>`;
  if (koPct >= 93.75) return `<span style="color:${ink("#66bb6a")};font-weight:bold">${koPct.toFixed(1)}% ${label}${rollFraction(koPct)}</span>`;
  if (koPct >= 6.25) return `<span style="color:var(--accent);font-weight:bold">${koPct.toFixed(1)}% ${label}${rollFraction(koPct)}</span>`;
  if (koPct > 0) return `<span style="color:${ink("#ff9800")};font-weight:bold">&lt;6.25% ${label}</span>`;
  return `<span style="color:var(--text-ghost)">0% ${label}</span>`;
}

function renderPrimaryResult(title, damageText, koHTML, note = "") {
  return `<div class="calc-primary-result">
    <div class="calc-primary-title">${title}</div>
    <div class="calc-primary-main">${damageText}</div>
    <div class="calc-primary-ko">${koHTML}${note ? ` <span>${note}</span>` : ""}</div>
  </div>`;
}

function renderBestKOLabelForRolls(rolls, hp, later) {
  const { o1, o2, o3 } = koChances(rolls, hp, later);
  if (o1 > 0) return renderKOLabel(o1, "OHKO");
  if (o2 > 0) return renderKOLabel(o2, "2HKO");
  if (o3 > 0) return renderKOLabel(o3, "3HKO");
  return `<span style="color:var(--text-ghost)">${t("Cannot 3HKO")}</span>`;
}

// The type an item strengthens ("" for none), and by how much.
function itemBoostedType(item) {
  if (calcGeneration() === 2) {
    // The games have these two the wrong way round.
    if (item === "Dragon Fang") return "";
    if (item === "Dragon Scale") return "Dragon";
    if (item === "Pink Bow" || item === "Polkadot Bow") return "Normal";
  }
  return TYPE_BOOST_ITEMS[item] || "";
}

function itemTypeBoostText(item) {
  const generation = calcGeneration();
  if (generation === 3 && item === "Sea Incense") return "×1.05";
  return generation <= 3 ? "×1.1" : "×1.2";
}

// " (15/16)" after a KO chance. Gens 1 and 2 have 39 rolls, so no sixteenths.
function rollFraction(koPct) {
  return usesDVs() ? "" : ` (${Math.round(koPct / 6.25)}/16)`;
}

function doesAtkItemBoostDamage(item, move, isPhys, typeEff) {
  if (!item || item === "None" || isFixedDamageMove(move)) return false;
  if (item === "Life Orb") return true;
  if (item === "Choice Band" && isPhys) return true;
  if (item === "Choice Specs" && !isPhys) return true;
  if (item === "Expert Belt" && typeEff > 1) return true;
  if (item === "Muscle Band" && isPhys) return true;
  if (item === "Wise Glasses" && !isPhys) return true;
  return itemBoostedType(item) === move.type;
}

// What the target's berry leaves of a hit: 1 if it has none that helps. Chilan
// Berry is the one that needs no weakness.
function resistBerryMod(defender, moveType, typeEff, attacker) {
  const type = RESIST_BERRIES[defender.item];
  const helps = type && type === moveType && (typeEff > 1 || (type === "Normal" && typeEff > 0));
  const ability = attacker.ability || "";
  if (!helps || ability === "Unnerve" || ability.startsWith("As One") || defender.ability === "Klutz") return 1;
  return defender.ability === "Ripen" ? 0.25 : 0.5;
}

function doesDefItemReduceDamage(defender, move, isPhys, typeEff, attacker) {
  if (!defender.item || isFixedDamageMove(move)) return false;
  return (defender.item === "Assault Vest" && !isPhys) || resistBerryMod(defender, move.type, typeEff, attacker) < 1;
}

// Builds a Smogon-style calc string.
// useEVNotation = true           → reads attacker EVs/nature from DOM
// defEvStr      = "252 HP / 4 SpD" → prepended before defender name (reverse calc)
// overridePcts  = { o1, o2, o3 } → precomputed weighted KO probabilities (forward calc)
function buildCalcString(atkObj, move, rolls, hp, defObj, field, useEVNotation, defEvStr, overridePcts, extraClass = "", hits = 1) {
  if (!rolls || !rolls.length || !hp) return "";
  const isPhys = move.category === "Physical";
  const statKey = isPhys ? "atk" : "spa";
  const statLabel = isPhys ? "Atk" : "SpA";
  const moveType = getEffectiveMoveType(move, atkObj, field);
  const displayMove = { ...move, type: moveType };
  const typeEff = getMoveEffectiveness(move, moveType, atkObj, defObj, field);

  // Boost stage prefix (includes ability activation boosts)
  const isFixed = isFixedDamageMove(move);
  const atkBoost = Math.max(-6, Math.min(6, ((atkObj.boosts || {})[statKey] || 0) + ((atkObj._abilityBoosts || {})[statKey] || 0)));
  const boostPart = atkBoost !== 0 && !isFixed ? `${atkBoost > 0 ? "+" : ""}${atkBoost} ` : "";

  // EV / nature notation (attacker side, reads from DOM)
  // Gens 1 and 2 have no natures, and every stat is normally full.
  let evPart = "";
  if (useEVNotation && !usesDVs() && !isFixed) {
    const evVal = parseInt(document.getElementById(`calc-atk-ev-${statKey}`)?.value) || 0;
    const nature = document.getElementById("calc-atk-nature")?.value || "Hardy";
    const natMult = (NATURES[nature] || {})[statKey];
    const natSign = natMult === 1.1 ? "+" : natMult === 0.9 ? "-" : "";
    evPart = `${evVal}${natSign} ${statLabel} `;
  }

  const hhPart = field.isHelpingHand && !isFixed ? "Helping Hand " : "";

  // Attacker item: only show if it boosts damage
  const itemPart = doesAtkItemBoostDamage(atkObj.item, displayMove, isPhys, typeEff) ? `${atkObj.item} ` : "";
  const statusPart = attackerIsBurned(atkObj, field) && isPhys && atkObj.ability !== "Guts" && !isFixed ? "burned " : "";

  // Defender boost on defense stat (includes ability activation boosts)
  const defBoostKey = isPhys ? "def" : "spd";
  const defBoostLabel = isPhys ? "Def" : "SpD";
  const defBoost = Math.max(-6, Math.min(6, ((defObj.boosts || {})[defBoostKey] || 0) + ((defObj._abilityBoosts || {})[defBoostKey] || 0)));
  const defBoostPart = defBoost !== 0 && !isFixed ? ` (${defBoost > 0 ? "+" : ""}${defBoost} ${defBoostLabel})` : "";

  // Defender EVs (only in reverse calc where user's Pokemon is the defender)
  const defEvPart = defEvStr && !usesDVs() ? `${defEvStr} ` : "";

  // Defender item: only show if it reduces incoming damage
  const defItemPart = doesDefItemReduceDamage(defObj, displayMove, isPhys, typeEff, atkObj) ? `${defObj.item} ` : "";

  // Screen
  let screenPart = "";
  if (!field.isCritical && !isFixed) {
    if (field.isAuroraVeil) screenPart = " through Aurora Veil";
    else if (field.isReflect && isPhys) screenPart = " through Reflect";
    else if (field.isLightScreen && !isPhys) screenPart = " through Light Screen";
  }
  if (field.isFriendGuard && !isFixed) screenPart += " (Friend Guard)";

  // Damage range as % — use override range if provided (overall across all tiers)
  const minPct = overridePcts?.minPct != null ? overridePcts.minPct : damagePct(rolls[0] / hp * 100);
  const maxPct = overridePcts?.maxPct != null ? overridePcts.maxPct : damagePct(rolls[rolls.length - 1] / hp * 100);

  // KO label — use weighted override when provided, else compute from rolls
  const { o1, o2, o3 } = overridePcts || koChances(rolls, hp);
  let koText = "";
  if      (o1 >= 100)    koText = "guaranteed OHKO";
  else if (o1 >= 93.75)  koText = `${o1.toFixed(1)}% chance to OHKO${rollFraction(o1)}`;
  else if (o1 > 0)       koText = `${o1.toFixed(1)}% chance to OHKO`;
  else if (o2 >= 100)    koText = "guaranteed 2HKO";
  else if (o2 >= 93.75)  koText = `${o2.toFixed(1)}% chance to 2HKO${rollFraction(o2)}`;
  else if (o2 > 0)       koText = `${o2.toFixed(1)}% chance to 2HKO`;
  else if (o3 >= 100)    koText = "guaranteed 3HKO";
  else if (o3 >= 93.75)  koText = `${o3.toFixed(1)}% chance to 3HKO${rollFraction(o3)}`;
  else if (o3 > 0)       koText = `${o3.toFixed(1)}% chance to 3HKO`;
  else                   koText = "cannot 3HKO";

  // Weather residual note
  let residual = "";
  if (field.weather === "Sand" || field.weather === "Sandstorm") residual = " after sandstorm damage";
  else if (field.weather === "Hail") residual = " after hail damage";

  const hitsPart = move.multihit ? ` (${hits} ${hits === 1 ? "hit" : "hits"})` : "";
  const str = `${boostPart}${evPart}${itemPart}${statusPart}${atkObj.name} ${hhPart}${move.name}${hitsPart} vs. ${defEvPart}${defItemPart}${defObj.name}${defBoostPart}${screenPart}: (${minPct} - ${maxPct}%) -- ${koText}${residual}`;
  // The string carries quotes and & — hand it over in a data attribute rather
  // than inlining it into onclick, where its first quote ended the attribute.
  return `<div class="calc-string${extraClass ? ` ${extraClass}` : ""}"><code>${escapeHTML(str)}</code><button class="calc-copy-btn" data-calc="${escapeHTML(str)}" onclick="copyCalcString(this)">${t("Copy")}</button></div>`;
}

function copyCalcString(btn) {
  const text = btn?.dataset?.calc;
  if (!text || !navigator.clipboard) return;
  navigator.clipboard.writeText(text).then(() => {
    btn.textContent = t("Copied");
    setTimeout(() => { btn.textContent = t("Copy"); }, 1200);
  }).catch(() => {});
}

function renderNoResult() {
  return `<div style="color:var(--text-disabled);padding:6px 0">${t("No data.")}</div>`;
}

function renderForwardResults(koDist, move, attacker, defenderData, field, hits = 1) {
  if (!koDist) return renderNoResult();
  const moveName = move.name, defenderName = defenderData.name;
  if (koDist.immune) return renderPrimaryResult(`${moveName} -> ${defenderName}`, t("No effect"), `<span style="color:var(--text-disabled)">${t("{name} is immune").replace("{name}", defenderName)}</span>`);

  const defLabel = koDist.isPhys ? "Def" : "SpD";
  let html = renderFactorChips(attacker, move, defenderData, field);

  const tierNames = ["ohko", "2hko", "3hko", "survives"];
  const activeTierCount = tierNames.filter(n => koDist.tiers[n]?.reprRolls).length;
  let hasTiers = false;
  let w2 = 0, w3 = 0, wTotal = 0;
  let allMinPct = Infinity, allMaxPct = -Infinity;

  for (const name of tierNames) {
    const tier = koDist.tiers[name];
    if (!tier || !tier.reprRolls) continue;
    hasTiers = true;
    const cfg = TIER_CONFIG[name];
    const rolls = tier.reprRolls, hp = tier.reprHP;
    const minD = tier.minDamage ?? rolls[0];
    const maxD = tier.maxDamage ?? rolls[rolls.length - 1];
    const minPctVal = tier.minPct ?? (minD / hp * 100);
    const maxPctVal = tier.maxPct ?? (maxD / hp * 100);
    const minP = damagePct(minPctVal);
    const maxP = damagePct(maxPctVal);
    allMinPct = Math.min(allMinPct, minPctVal);
    allMaxPct = Math.max(allMaxPct, maxPctVal);
    const pct = (tier.weight * 100).toFixed(0);
    const p2 = tier.rollResults ? calcWeightedNHKOChance(tier.rollResults, 2) : calcNHKOChance(rolls, hp, 2);
    const p3 = tier.rollResults ? calcWeightedNHKOChance(tier.rollResults, 3) : calcNHKOChance(rolls, hp, 3);
    w2 += tier.weight * p2; w3 += tier.weight * p3; wTotal += tier.weight;
    // Skip rendering tier rows when there's only 1 tier — the primary result already covers it
    if (activeTierCount > 1) {
      // Show KO chance within bucket for context
      const bucketKO = tier.rollResults ? calcWeightedNHKOChance(tier.rollResults, name === "ohko" ? 1 : name === "2hko" ? 2 : 3) : 0;
      const koDetail = name !== "survives" && bucketKO > 0
        ? `<span style="color:var(--text-dim);font-size:11px">${bucketKO >= 100 ? t("guaranteed") : t("avg {n} chance").replace("{n}", `${bucketKO.toFixed(1)}%`)}</span>`
        : "";
      html += `<div class="calc-tier-row" style="border-left:3px solid ${cfg.color}">
        <div class="calc-tier-left">
          <span class="calc-tier-badge" style="background:${cfg.bg};color:${ink(cfg.color)}">${cfg.label}${tipHTML(cfg.tip)}</span>
          <span class="calc-tier-freq">${pct}% ${t("of sets")}</span>
          ${koDetail}
        </div>
        <div class="calc-tier-right">
          <span class="calc-tier-dmg">${minD}–${maxD} <strong>(${minP}–${maxP}%)</strong></span>
          ${tier.rollResults ? renderWeightedNHKORow(tier.rollResults) : renderNHKORow(rolls, hp)}
        </div>
      </div>`;
    }
  }

  if (!hasTiers) {
    html += `<div style="color:var(--text-disabled);font-size:12px;padding:6px 0">${t("No spread distribution available.")}</div>`;
  }

  const overall2 = wTotal > 0 ? w2 / wTotal : 0;
  const overall3 = wTotal > 0 ? w3 / wTotal : 0;
  let ovLabel, ovPct;
  if (koDist.koPct > 0)   { ovLabel = "OHKO"; ovPct = koDist.koPct; }
  else if (overall2 > 0)  { ovLabel = "2HKO"; ovPct = overall2; }
  else if (overall3 > 0)  { ovLabel = "3HKO"; ovPct = overall3; }
  const ovHTML = ovLabel ? renderKOLabel(ovPct, ovLabel) : `<span style="color:var(--text-ghost-2)">${t("Cannot 3HKO")}</span>`;
  // Show the weighted overall line only when there are multiple tiers to aggregate
  if (activeTierCount > 1) {
    html += `<div class="calc-overall-ko"><strong>${t("Weighted overall:")}</strong>${tipHTML(t("KO chance averaged across all opponent spreads, weighted by how often each spread is used on ladder."))} ${ovHTML} <span style="color:var(--text-ghost);font-size:11px">${t("across all usage sets")}</span></div>`;
  }

  const damageSummary = isFinite(allMinPct) && isFinite(allMaxPct)
    ? `${damagePct(allMinPct)}-${damagePct(allMaxPct)}%`
    : t("No damage range");
  const primaryHTML = renderPrimaryResult(`${moveName} -> ${defenderName}`, damageSummary, ovHTML, `${t("weighted across usage sets")}${tipHTML(t("Damage range and KO chance calculated against every spread your opponent runs, weighted by popularity."))}`);

  // Calc string: overall damage range (min of all tier mins → max of all tier maxes)
  const reprTier = koDist.tiers.ohko || koDist.tiers["2hko"] || koDist.tiers["3hko"] || koDist.tiers.survives;
  let calcStringHTML = "";
  if (reprTier?.reprRolls) {
    const overridePcts = {
      o1: koDist.koPct || 0,
      o2: (koDist.koPct > 0) ? 0 : (overall2 || 0),
      o3: (koDist.koPct > 0 || overall2 > 0) ? 0 : (overall3 || 0),
      minPct: isFinite(allMinPct) ? damagePct(allMinPct) : null,
      maxPct: isFinite(allMaxPct) ? damagePct(allMaxPct) : null,
    };
    calcStringHTML = buildCalcString(attacker, move, reprTier.reprRolls, reprTier.reprHP, defenderData, field, true, null, overridePcts, "calc-string-primary", hits);
  }
  return primaryHTML + calcStringHTML + html;
}

// Renders a single-result block (reverse: defender's move vs attacker's single HP pool)
function renderSingleResult(result, move, atkObj, defObj, field, hits = 1) {
  if (!result) return renderNoResult();
  const moveOwner = t("{name}'s {move}").replace("{name}", atkObj.name).replace("{move}", move.name);
  const hp = defObj.customStats?.hp || 1;
  let detailHTML = renderFactorChips(atkObj, move, defObj, field);
  if (result.immune) {
    return renderPrimaryResult(`${moveOwner} -> ${defObj.name}`, t("No effect"), `<span style="color:var(--text-disabled)">${t("Immune")}</span>`);
  }
  const rolls = result.rolls;
  const minD = rolls[0], maxD = rolls[rolls.length - 1];
  const damageText = `${minD}-${maxD} (${damagePct(minD/hp*100)}-${damagePct(maxD/hp*100)}%)`;
  const primaryHTML = renderPrimaryResult(`${moveOwner} -> ${defObj.name}`, damageText, renderBestKOLabelForRolls(rolls, hp, result.later));
  detailHTML += `<div class="calc-tier-row" style="border-left:3px solid var(--pos-soft)">
    <div class="calc-tier-left">
      <span class="calc-tier-stats">HP ${hp}</span>
    </div>
    <div class="calc-tier-right">
      <span class="calc-tier-dmg">${minD}–${maxD} <strong>(${damagePct(minD/hp*100)}–${damagePct(maxD/hp*100)}%)</strong></span>
      ${renderNHKORow(rolls, hp, result.later)}
    </div>
  </div>`;
  // Defender (user's Pokemon) EVs from DOM for the calc string
  const _isPhys = move.category === "Physical";
  const _hpEV = parseInt(document.getElementById("calc-atk-ev-hp")?.value) || 0;
  const _defEV = parseInt(document.getElementById(`calc-atk-ev-${_isPhys ? "def" : "spd"}`)?.value) || 0;
  const defEvStr = `${_hpEV} HP / ${_defEV} ${_isPhys ? "Def" : "SpD"}`;
  const calcStringHTML = buildCalcString(atkObj, move, rolls, hp, defObj, field, false, defEvStr, koChances(rolls, hp, result.later), "calc-string-primary", hits);
  return primaryHTML + calcStringHTML + detailHTML;
}

// Renders a single-result block (forward: attacker's move vs defender's specific stats in manual mode)
function renderSingleForwardResult(result, move, attacker, defender, field, hits = 1) {
  if (!result) return renderNoResult();
  const hp = defender.customStats?.hp || 1;
  let detailHTML = renderFactorChips(attacker, move, defender, field);
  if (result.immune) {
    return renderPrimaryResult(`${move.name} -> ${defender.name}`, t("No effect"), `<span style="color:var(--text-disabled)">${t("Immune")}</span>`);
  }
  const rolls = result.rolls;
  const minD = rolls[0], maxD = rolls[rolls.length - 1];
  const damageText = `${minD}-${maxD} (${damagePct(minD/hp*100)}-${damagePct(maxD/hp*100)}%)`;
  const primaryHTML = renderPrimaryResult(`${move.name} -> ${defender.name}`, damageText, renderBestKOLabelForRolls(rolls, hp, result.later));
  detailHTML += `<div class="calc-tier-row" style="border-left:3px solid var(--pos-soft)">
    <div class="calc-tier-left">
      <span class="calc-tier-stats">HP ${hp}</span>
    </div>
    <div class="calc-tier-right">
      <span class="calc-tier-dmg">${minD}–${maxD} <strong>(${damagePct(minD/hp*100)}–${damagePct(maxD/hp*100)}%)</strong></span>
      ${renderNHKORow(rolls, hp, result.later)}
    </div>
  </div>`;
  // Defender EVs from DOM for the calc string
  const _isPhys = move.category === "Physical";
  const _hpEV = parseInt(document.getElementById("calc-def-ev-hp")?.value) || 0;
  const _defEV = parseInt(document.getElementById(`calc-def-ev-${_isPhys ? "def" : "spd"}`)?.value) || 0;
  const defEvStr = `${_hpEV} HP / ${_defEV} ${_isPhys ? "Def" : "SpD"}`;
  const calcStringHTML = buildCalcString(attacker, move, rolls, hp, defender, field, true, defEvStr, koChances(rolls, hp, result.later), "calc-string-primary", hits);
  return primaryHTML + calcStringHTML + detailHTML;
}

// ─── SPEED COMPARISON ────────────────────────────────────────────────────────
function defSpeedFromSpread(spreadStr, baseSpe, level, isChampions, iv) {
  if (iv === undefined) iv = usesDVs() ? 30 : 31;
  const [nature, evStr] = spreadStr.split(":");
  const speEV = evStr ? (parseInt(evStr.split("/")[5]) || 0) : 0;
  const natMult = (NATURES[nature] || {}).spe || 1;
  if (isChampions) return calcChampionsStat(baseSpe, speEV, natMult, false, level);
  return calcFinalStat(baseSpe, speEV, natMult, false, level, iv);
}

function _weatherSpeedMultiplier(ability, weather) {
  if (!ability || !weather || weather === "None") return 1;
  const sun = weather === "Sun" || weather === "Harsh Sunshine";
  const rain = weather === "Rain" || weather === "Heavy Rain";
  const sand = weather === "Sand" || weather === "Sandstorm";
  const snow = weather === "Snow" || weather === "Hail";
  if (ability === "Swift Swim" && rain) return 2;
  if (ability === "Chlorophyll" && sun) return 2;
  if (ability === "Sand Rush" && sand) return 2;
  if (ability === "Slush Rush" && snow) return 2;
  return 1;
}

function computeSpeedComparison() {
  const field = calcState.field;
  const baseSpe = parseInt(document.getElementById("calc-atk-final-spe")?.textContent) || 0;
  const atkUnburden = calcState.attacker?._abilityFlags?.unburden ? 2 : 1;
  const atkWeatherSpe = _weatherSpeedMultiplier(calcState.attacker?.ability, field.weather);
  const userSpe = baseSpe * atkUnburden * atkWeatherSpe * (field.isAtkTailwind ? 2 : 1);
  const def = calcState.defender;
  if (!baseSpe || !def) return null;
  const isTR = field.isTrickRoom;

  const defSpeBoost = Math.max(-6, Math.min(6, ((def.boosts || {}).spe || 0) + ((def._abilityBoosts || {}).spe || 0)));
  const defMultiplier = (def._abilityFlags?.unburden ? 2 : 1)
    * _weatherSpeedMultiplier(def.ability, field.weather) * (field.isDefTailwind ? 2 : 1);
  const defSpeed = spe => boostedStat(spe, defSpeBoost) * defMultiplier;

  // Manual mode: single speed value comparison
  if (def.defenderMode === "manual" && def.customStats?.spe) {
    const defSpe = defSpeed(def.customStats.spe);
    const faster = isTR ? (userSpe < defSpe) : (userSpe > defSpe);
    const slower = isTR ? (userSpe > defSpe) : (userSpe < defSpe);
    return {
      outPct: faster ? 100 : 0,
      tiePct: userSpe === defSpe ? 100 : 0,
      sloPct: slower ? 100 : 0,
      userSpe, baseSpe, defSpe,
      atkTailwind: field.isAtkTailwind, defTailwind: field.isDefTailwind,
      isTrickRoom: isTR,
      defName: def.name,
      isManual: true,
    };
  }

  // Average mode: every spread the opponent runs, weighted by how often it does.
  // `spreads` is only the few offered in the dropdown, and empty without usage data.
  if (!def.spreads?.length || !def.baseStats?.spe) return null;
  let totalW = 0, outW = 0, tieW = 0;
  for (const s of def.allSpreads?.length ? def.allSpreads : def.spreads) {
    const defSpe = defSpeed(defSpeedFromSpread(s.spread, def.baseStats.spe, def.level, def.isChampions, s.ivs?.spe));
    const w = Number(s.weight) || 0;
    totalW += w;
    if (isTR ? (userSpe < defSpe) : (userSpe > defSpe)) outW += w;
    else if (userSpe === defSpe) tieW += w;
  }
  if (!totalW) return null;
  return {
    outPct: (outW / totalW) * 100,
    tiePct: (tieW / totalW) * 100,
    sloPct: ((totalW - outW - tieW) / totalW) * 100,
    userSpe, baseSpe,
    atkTailwind: field.isAtkTailwind, defTailwind: field.isDefTailwind,
    isTrickRoom: isTR,
    defName: def.name,
  };
}

// ─── RUN CALC ────────────────────────────────────────────────────────────────
function runCalc() {
  const resultsEl = document.getElementById("calc-results");
  if (!resultsEl) return;

  recomputeAbilityEffects();

  renderAttackerMoveList();
  renderDefenderMoveList();

  const { attacker, defender, selectedMove, field } = calcState;

  // Speed comparison display (attacker panel + opponent panel)
  const sc = (attacker && defender) ? computeSpeedComparison() : null;
  const scEl = document.getElementById("calc-speed-comp");
  const scOppEl = document.getElementById("calc-speed-comp-opp");
  if (scEl) scEl.innerHTML = "";
  if (scOppEl) scOppEl.innerHTML = "";
  if (sc) {
    const atkTwHtml = sc.atkTailwind ? ` <span style="color:var(--info-soft)">TW</span>` : "";
    const defTwHtml = sc.defTailwind ? ` <span style="color:var(--info-soft)">TW</span>` : "";
    const trHtml = sc.isTrickRoom ? ` <span style="color:${ink("#ce93d8")}">TR</span>` : "";
    const atkName = attacker.name || "You";
    if (sc.isManual) {
      const defSpeLabel = sc.defSpe || "?";
      let atkResult, oppResult;
      if (sc.outPct === 100) { atkResult = `<span style="color:var(--pos-soft)">${t("Outspeeds")}</span>`; oppResult = `<span style="color:var(--neg-soft)">${t("Slower")}</span>`; }
      else if (sc.tiePct === 100) { atkResult = `<span style="color:var(--accent)">${t("Speed tie")}</span>`; oppResult = `<span style="color:var(--accent)">${t("Speed tie")}</span>`; }
      else { atkResult = `<span style="color:var(--neg-soft)">${t("Slower")}</span>`; oppResult = `<span style="color:var(--pos-soft)">${t("Outspeeds")}</span>`; }
      if (scEl) scEl.innerHTML = `<span style="color:var(--text-disabled)">Spe ${sc.userSpe}${atkTwHtml} vs ${sc.defName} ${defSpeLabel}${defTwHtml}${trHtml}: </span>${atkResult}`;
      if (scOppEl) scOppEl.innerHTML = `<span style="color:var(--text-disabled)">Spe ${defSpeLabel}${defTwHtml} vs ${atkName} ${sc.userSpe}${atkTwHtml}${trHtml}: </span>${oppResult}`;
    } else {
      // Attacker panel: your speed vs opponent spreads
      const outColor = sc.outPct >= 75 ? "var(--pos-soft)" : sc.outPct >= 40 ? "var(--accent)" : "var(--neg-soft)";
      const tieHtml = sc.tiePct >= 1 ? ` | <span style="color:var(--accent)">${t("Ties")} ${sc.tiePct.toFixed(0)}%</span>` : "";
      const sloHtml = ` | <span style="color:var(--neg-soft)">${t("Slower")} ${sc.sloPct.toFixed(0)}%</span>`;
      if (scEl) scEl.innerHTML = `<span style="color:var(--text-disabled)">Spe ${sc.userSpe}${atkTwHtml} vs ${sc.defName}${defTwHtml}${trHtml}: </span><span style="color:${outColor}">${t("Outspeeds")} ${sc.outPct.toFixed(0)}%</span>${tieHtml}${sloHtml} <span style="color:var(--text-ghost-2)">${t("of sets")}</span>`;
      // Opponent panel: opponent's perspective (inverted percentages)
      const oppOutColor = sc.sloPct >= 75 ? "var(--pos-soft)" : sc.sloPct >= 40 ? "var(--accent)" : "var(--neg-soft)";
      const oppTieHtml = sc.tiePct >= 1 ? ` | <span style="color:var(--accent)">${t("Ties")} ${sc.tiePct.toFixed(0)}%</span>` : "";
      const oppSloHtml = ` | <span style="color:var(--neg-soft)">${t("Slower")} ${sc.outPct.toFixed(0)}%</span>`;
      if (scOppEl) scOppEl.innerHTML = `<span style="color:var(--text-disabled)">${sc.defName}${defTwHtml} vs ${atkName} ${sc.userSpe}${atkTwHtml}${trHtml}: </span><span style="color:${oppOutColor}">${t("Outspeeds")} ${sc.sloPct.toFixed(0)}%</span>${oppTieHtml}${oppSloHtml} <span style="color:var(--text-ghost-2)">${t("of sets")}</span>`;
    }
  }

  if (!attacker || !defender) {
    resultsEl.innerHTML = `<div style="color:var(--text-dim);padding:10px 0;">${t("Select both a Pokémon and an opponent to see results.")}</div>`;
    return;
  }
  if (isOldGeneration() && !getOfficialCalc()) {
    resultsEl.innerHTML = `<div style="color:var(--text-dim);padding:10px 0;">${t("The damage engine did not load. Reload the page to try again.")}</div>`;
    return;
  }
  if (!selectedMove) {
    resultsEl.innerHTML = `<div style="color:var(--text-dim);padding:10px 0;">${t("Click a move from either side to see the damage breakdown.")}</div>`;
    return;
  }

  const { source, move, isCrit } = selectedMove;
  const effectiveField = getEffectiveFieldForSource(source, isCrit);
  const hits = getMoveHits(source, move.id, move);

  let html = "";
  const reason = noDamageReason(move, source === "attacker" ? attacker : defender);
  if (reason) {
    html = `<div class="calc-result-section"><div style="color:var(--text-dim)">${reason}</div></div>`;
  } else if (source === "attacker") {
    if (defender.defenderMode === "manual" && defender.customStats) {
      // Manual mode: single-result calc against specific stats
      const official = calcOfficialResult(attacker, move, defender, effectiveField, hits, attacker.customStats, defender.customStats);
      const result = official || calcMultihitRolls(attacker, move, defender.customStats,
        defender.types, defender.tera, defender.ability, defender.item, effectiveField, getMergedBoosts(defender), hits);
      html = `<div class="calc-result-section">${renderSingleForwardResult(result, move, attacker, defender, effectiveField, hits)}</div>`;
    } else {
      // Average mode: tier-based distribution
      const koDist = calcKODistribution(attacker, move, defender, effectiveField, hits);
      html = `<div class="calc-result-section">${renderForwardResults(koDist, move, attacker, defender, effectiveField, hits)}</div>`;
    }
  } else {
    const defStats = (defender.defenderMode === "manual" && defender.customStats)
      ? defender.customStats : defender.averageStats;
    const defAsAttacker = {
      name: defender.name, types: defender.types, ability: defender.ability,
      item: defender.item, tera: defender.tera, level: defender.level,
      customStats: defStats, boosts: defender.boosts || {},
      status: defender.status || "Healthy",
      weightkg: defender.weightkg,
      baseStats: defender.baseStats || {},
      calcSpecies: defender.calcSpecies,
      calcGeneration: defender.calcGeneration,
      speciesOverrides: defender.speciesOverrides,
      _abilityBoosts: defender._abilityBoosts,
      _abilityFlags: defender._abilityFlags,
      abilityActivated: defender.abilityActivated,
    };
    const official = calcOfficialResult(defAsAttacker, move, attacker, effectiveField, hits, defStats, attacker.customStats);
    const result = official || calcMultihitRolls(defAsAttacker, move, attacker.customStats,
      attacker.types, attacker.tera, attacker.ability, attacker.item, effectiveField, getMergedBoosts(attacker), hits);
    html = `<div class="calc-result-section">${renderSingleResult(result, move, defAsAttacker, attacker, effectiveField, hits)}</div>`;
  }
  resultsEl.innerHTML = html;
}

// ─── EVENT HANDLERS ───────────────────────────────────────────────────────────
function onMoveClick(moveId, isAttacker) {
  const source = isAttacker ? "attacker" : "defender";
  const poke = isAttacker ? calcState.attacker : calcState.defender;
  const pool = [...(poke?.setMoves || []), ...(poke?.topMoves || []), ...(poke?.customMoves || [])];
  const move = pool.find(m => m.id === moveId);
  calcState.selectedMove = move ? { source, move, isCrit: isMoveCrit(source, move.id) } : null;
  runCalc();
}

function onMoveCritToggle(moveId, isAttacker, checked = null) {
  const source = isAttacker ? "attacker" : "defender";
  if (checked === null) checked = !isMoveCrit(source, moveId);
  setMoveCrit(source, moveId, checked);
  onMoveClick(moveId, isAttacker);
}

function onMoveHitsChange(moveId, isAttacker, value) {
  const source = isAttacker ? "attacker" : "defender";
  setMoveHits(source, moveId, parseInt(value));
  runCalc();
}

function applyBoostColor(el) {
  if (!el) return;
  const v = parseInt(el.value) || 0;
  el.style.color = v > 0 ? "var(--pos-soft)" : v < 0 ? "var(--neg-soft)" : "";
  el.style.borderColor = v > 0 ? "#4caf50" : v < 0 ? "#ef5350" : "";
}

function onBoostChange(statKey, isAttacker) {
  const prefix = isAttacker ? "calc-boost-" : "calc-boost-opp-";
  const el = document.getElementById(`${prefix}${statKey}`);
  const val = parseInt(el?.value) || 0;
  applyBoostColor(el);
  if (isAttacker) {
    if (calcState.attacker) {
      calcState.attacker.boosts = calcState.attacker.boosts || {};
      calcState.attacker.boosts[statKey] = val;
      const finalEl = document.getElementById(`calc-atk-final-${statKey}`);
      const baseStat = parseInt(finalEl?.dataset?.base) || 0;
      if (finalEl) applyEffectiveStat(finalEl, baseStat, val);
    }
  } else {
    if (calcState.defender) {
      calcState.defender.boosts = calcState.defender.boosts || {};
      calcState.defender.boosts[statKey] = val;
      const finalEl = document.getElementById(`calc-def-final-${statKey}`);
      const baseStat = parseInt(finalEl?.dataset?.base) || 0;
      if (finalEl) applyEffectiveStat(finalEl, baseStat, val);
    }
  }
  runCalc();
}

// ─── MOVE SEARCH ─────────────────────────────────────────────────────────────
const _movePool = {};  // moveId → move object (populated from search results)

async function searchMoves(query, isAttacker) {
  const prefix = isAttacker ? "calc-atk-move" : "calc-def-move";
  const dropdown = document.getElementById(`${prefix}-dropdown`);
  if (!dropdown) return;
  const q = query.trim();
  if (!q || q.length < 2) { dropdown.style.display = "none"; return; }
  try {
    const fmt = encodeURIComponent(window.selectedFormat || "");
    const resp = await fetch(`/api/moves/search?q=${encodeURIComponent(q)}&format=${fmt}`);
    const moves = await resp.json();
    if (!moves.length) { dropdown.style.display = "none"; return; }
    moves.forEach(m => { _movePool[m.id] = m; });
    dropdown.innerHTML = moves.map(m =>
      `<div class="calc-ac-item" data-moveid="${m.id}" onmousedown="selectSearchedMove('${m.id}',${isAttacker})">
        ${typeBadgeHTML(m.type)}
        <span>${m.name}</span>
        <span style="color:var(--text-ghost);font-size:10px;margin-left:4px">${moveBasePowerLabel(m)} ${m.category}</span>
       </div>`
    ).join("");
    dropdown.style.display = "block";
  } catch { dropdown.style.display = "none"; }
}

function selectSearchedMove(moveId, isAttacker) {
  const move = _movePool[moveId];
  if (!move) return;
  const prefix = isAttacker ? "calc-atk-move" : "calc-def-move";
  const input = document.getElementById(`${prefix}-search`);
  const dropdown = document.getElementById(`${prefix}-dropdown`);
  if (input) input.value = move.name;
  if (dropdown) dropdown.style.display = "none";
  if (isAttacker && calcState.attacker) {
    calcState.attacker.customMoves = [{ ...move }];
  } else if (!isAttacker && calcState.defender) {
    calcState.defender.customMoves = [{ ...move }];
  }
  onMoveClick(move.id, isAttacker);
}

function onAttackerPresetChange(val) {
  if (!calcState.attacker) return;
  const idx = parseInt(val);
  if (isNaN(idx)) return;
  const spread = calcState.attacker.spreads?.[idx];
  if (!spread) return;
  const [nature, evStr] = spread.spread.split(":");
  const evs = evStr ? evStr.split("/").map(Number) : Array(6).fill(0);
  fillEVTable(nature, evs);
  const display = document.getElementById("calc-attacker-preset-display");
  if (display) { display.textContent = spreadDisplayText(formatSpreadReadable(spread.spread), spread.weight); display.dataset.value = val; }
  calcState.attacker.customStats = computeStatsFromInputs();
  runCalc();
}

function setDefenderMode(mode) {
  const isAverage = mode === "average";
  if (calcState.defender) calcState.defender.defenderMode = mode;

  // Toggle column header
  const colLabel = document.getElementById("calc-def-ev-col-label");
  if (colLabel) colLabel.textContent = isAverage ? t("Avg") : (calcState.defender?.isChampions ? "SP" : "EV");

  // Toggle avg spans vs EV inputs
  STAT_KEYS.forEach(k => {
    const avgSpan = document.getElementById(`calc-def-avg-${k}`);
    const evInput = document.getElementById(`calc-def-ev-${k}`);
    if (avgSpan) avgSpan.style.display = isAverage ? "" : "none";
    if (evInput) evInput.style.display = isAverage ? "none" : "";
  });

  // Toggle EV total row
  const totalRow = document.getElementById("calc-def-ev-total-row");
  if (totalRow) totalRow.style.display = isAverage ? "none" : "";

  // Toggle nature dropdown
  const natureEl = document.getElementById("calc-defender-nature");
  if (natureEl) {
    if (isAverage) {
      natureEl.disabled = true;
      natureEl.innerHTML = `<option value="Average">${t("Average")}</option>`;
    } else {
      natureEl.disabled = false;
      populateNatureSelect("calc-defender-nature", calcState.defender?.nature || "Hardy");
    }
  }

  // Update header text
  const headerEl = document.getElementById("calc-defender-header");
  if (headerEl) headerEl.textContent = isAverage ? t("Average Opponent") : t("Opponent");

  // In manual mode, update EV input limits and compute stats
  if (!isAverage && calcState.defender) {
    updateDefenderEVInputLimits(calcState.defender.isChampions);
    calcState.defender.customStats = computeDefenderStatsFromInputs();
  }
}

function onDefenderPresetChange(val) {
  if (!calcState.defender) return;
  const display = document.getElementById("calc-defender-preset-display");

  if (val === "average") {
    const label = defenderAverageLabel(calcState.defender);
    if (display) { display.innerHTML = `${escapeHTML(label)}${tipHTML(defenderAverageTip(calcState.defender))}`; display.dataset.value = "average"; }
    setDefenderMode("average");
    setDefenderStatDisplay(calcState.defender.baseStats, calcState.defender.averageStats);
    runCalc();
    return;
  }

  if (val === "custom") {
    // Coming from the averaged view there are no meaningful EVs in the inputs
    // yet; coming from a usage spread, keep it as the starting point to edit.
    if (calcState.defender.defenderMode !== "manual") fillDefenderEVTable("Hardy", neutralEVs());
    setDefenderPresetDisplayCustom();
    setDefenderMode("manual");
    calcState.defender.customStats = computeDefenderStatsFromInputs();
    runCalc();
    return;
  }

  const idx = parseInt(val);
  if (isNaN(idx)) return;
  const spread = calcState.defender.spreads?.[idx];
  if (!spread) return;

  if (display) { display.textContent = spreadDisplayText(formatSpreadReadable(spread.spread), spread.weight); display.dataset.value = val; }

  const [nature, evStr] = spread.spread.split(":");
  const evs = evStr ? evStr.split("/").map(Number) : Array(6).fill(0);

  setDefenderMode("manual");
  fillDefenderEVTable(nature, evs);

  calcState.defender.customStats = computeDefenderStatsFromInputs();
  runCalc();
}

function updateEVTotal() {
  let total = 0;
  STAT_KEYS.forEach(k => {
    total += parseInt(document.getElementById(`calc-atk-ev-${k}`)?.value) || 0;
  });
  const el = document.getElementById("calc-atk-ev-total");
  if (el) el.textContent = total;
}

function updateEVInputLimits(isChampions) {
  const max = isChampions ? 32 : 252;
  STAT_KEYS.forEach(k => {
    const el = document.getElementById(`calc-atk-ev-${k}`);
    if (el) {
      el.max = max;
      if (parseInt(el.value) > max) el.value = max;
    }
  });
  const maxLabel = document.getElementById("calc-atk-ev-max");
  if (maxLabel) maxLabel.textContent = isChampions || usesDVs() ? "" : " / 510";
  updateEVTotal();
}

const ALL_POKEMON_TYPES = ["Normal","Fire","Water","Electric","Grass","Ice","Fighting","Poison","Ground","Flying","Psychic","Bug","Rock","Ghost","Dragon","Dark","Steel","Fairy"];

function populateTypeSelects(side, types) {
  const sel1 = document.getElementById(`calc-${side}-type1`);
  const sel2 = document.getElementById(`calc-${side}-type2`);
  if (!sel1 || !sel2) return;
  // No Dark or Steel in Gen 1, no Fairy before Gen 6.
  const gen = isOldGeneration() ? generationData() : null;
  const available = ALL_POKEMON_TYPES.filter(type => !gen || gen.types.get(toCalcId(type)));
  sel1.innerHTML = available.map(t => `<option value="${t}"${t === types[0] ? " selected" : ""}>${t}</option>`).join("");
  sel2.innerHTML = `<option value="None"${types.length < 2 ? " selected" : ""}>${t("None")}</option>` +
    available.map(t => `<option value="${t}"${types.length >= 2 && t === types[1] ? " selected" : ""}>${t}</option>`).join("");
}

function _onTypeChange(side, stateKey) {
  if (!calcState[stateKey]) return;
  const t1 = document.getElementById(`calc-${side}-type1`)?.value;
  const t2 = document.getElementById(`calc-${side}-type2`)?.value;
  if (t1) {
    calcState[stateKey].types = t2 && t2 !== "None" && t2 !== t1 ? [t1, t2] : [t1];
  }
  runCalc();
}
function onAttackerTypeChange() { _onTypeChange("attacker", "attacker"); }
function onDefenderTypeChange() { _onTypeChange("defender", "defender"); }

// A Pokémon with no usage at the chosen rating still calcs — off pokedex base
// stats, with empty moves/spreads. Say so, and point at a rating that has data.
function renderCalcDataNote(side, data) {
  const el = document.getElementById(`calc-${side}-note`);
  if (!el) return;
  if (!data || data.hasUsageData !== false) {
    el.style.display = "none";
    el.textContent = "";
    return;
  }
  const rating = String(window.selectedRating ?? "0");
  const tiers = (data.dataRatings || []).map(String).filter(r => r !== rating);
  const fallback = tiers.length ? " " + t("Try the {rating}+ rating.").replace("{rating}", tiers[tiers.length - 1]) : "";
  el.textContent = t("No usage data for {name} at {rating}+. Showing base stats only.")
    .replace("{name}", data.name).replace("{rating}", rating) + fallback;
  el.style.display = "";
}

function populateFormSelect(side, formeOrder, currentName) {
  const wrap = document.getElementById(`calc-${side}-form-wrap`);
  const sel = document.getElementById(`calc-${side}-form`);
  if (!wrap || !sel) return;
  if (!formeOrder || formeOrder.length <= 1) {
    wrap.style.display = "none";
    return;
  }
  wrap.style.display = "";
  sel.innerHTML = formeOrder.map(f =>
    `<option value="${f}"${f === currentName ? " selected" : ""}>${f}</option>`
  ).join("");
}

function onAttackerFormChange() {
  const sel = document.getElementById("calc-attacker-form");
  if (!sel) return;
  const input = document.getElementById("calc-attacker-input");
  if (input) input.value = sel.value;
  onAttackerChange({ formSwap: true });
}

function onDefenderFormChange() {
  const sel = document.getElementById("calc-defender-form");
  if (!sel) return;
  const input = document.getElementById("calc-defender-input");
  if (input) input.value = sel.value;
  const team = calcTeams.defender;
  onDefenderChange({ formSwap: true, nature: sheetNature(team?.sets?.[team.active]) });
}

function onAttackerStatChange() {
  if (!calcState.attacker) return;
  // Clamp EV/SP values
  const max = calcState.attacker.isChampions ? 32 : 252;
  STAT_KEYS.forEach(k => {
    const el = document.getElementById(`calc-atk-ev-${k}`);
    if (el) {
      let v = parseInt(el.value) || 0;
      if (v > max) { el.value = max; }
      if (v < 0) { el.value = 0; }
    }
    // Clamp IV values (0-31, DVs 0-15)
    const ivEl = document.getElementById(`calc-atk-iv-${k}`);
    if (ivEl) {
      let iv = parseInt(ivEl.value) || 0;
      if (iv > maxIVInput()) { ivEl.value = maxIVInput(); }
      if (iv < 0) { ivEl.value = 0; }
    }
  });
  calcState.attacker.customStats = computeStatsFromInputs();

  // Sync preset display to current nature+EVs
  const nature = document.getElementById("calc-atk-nature")?.value || "Hardy";
  const evTable = {};
  STAT_KEYS.forEach(k => { evTable[k] = parseInt(document.getElementById(`calc-atk-ev-${k}`)?.value) || 0; });
  const currentStr = buildSpreadStr(nature, evTable);
  const match = findMatchingSpread(calcState.attacker.spreads, currentStr);
  const display = document.getElementById("calc-attacker-preset-display");
  if (match) {
    const readable = formatSpreadReadable(match.spread.spread);
    if (display) { display.textContent = spreadDisplayText(readable, match.spread.weight); display.dataset.value = String(match.idx); }
  } else {
    if (display) { display.textContent = t("Custom Spread"); display.dataset.value = ""; }
  }

  runCalc();
}

// false when a later choice for this side has overtaken it.
async function onAttackerChange(opts = {}) {
  const input = document.getElementById("calc-attacker-input")?.value.trim();
  if (!input) return;

  // An imported set reports its own failures (applyCalcSet).
  const overtaken = startCalcLoad("attacker");
  let data;
  try {
    if (!opts.fromImport) msClearLoadError();
    data = await fetchCalcData(input);
    if (overtaken()) return false;
    if (!data && !opts.fromImport) throw Object.assign(new Error(`No data for ${input}`), { reason: "missing" });
  } catch (e) {
    if (overtaken()) return false;
    if (opts.fromImport) throw e;
    calcPickFailed("attacker", input, e, () => onAttackerChange(opts));
    return;
  }
  if (!data) {
    calcState.attacker = null;
    return;
  }
  const isFormSwap = opts.formSwap && calcState.attacker;
  if (!isFormSwap && !opts.fromImport) clearActiveCalcSet("attacker");
  clearCritStateForSource("attacker");
  clearHitsStateForSource("attacker");

  populateTeraSelect("calc-attacker-tera", isFormSwap ? (calcState.attacker._selectedTera || "None") : "None");
  populateAbilitySelect("calc-attacker-ability", data.allAbilities, data.topAbility);
  populateItemSelect("calc-attacker-item", data.allItems, isFormSwap ? calcState.attacker.item : data.topItem);
  populateTypeSelects("attacker", data.types || ["Normal"]);
  populateFormSelect("attacker", data.formeOrder || [], data.name);
  renderCalcDataNote("attacker", data);
  const attackerStatusSel = document.getElementById("calc-attacker-status");
  if (attackerStatusSel && !isFormSwap) attackerStatusSel.value = "Healthy";
  populatePresetSelect(data);

  // Update EV/SP column label and input limits
  const evLabel = document.getElementById("calc-ev-col-label");
  if (evLabel) evLabel.textContent = data.isChampions ? "SP" : "EV";
  updateEVInputLimits(data.isChampions);
  toggleIVColumns(data.isChampions);
  if (!isFormSwap) {
    // Reset IV inputs to the best value for new Pokemon
    STAT_KEYS.forEach(k => {
      const el = document.getElementById(`calc-atk-iv-${k}`);
      if (el) el.value = maxIVInput();
    });
  }

  // Preserve prior state on form swap
  const prevAbility = isFormSwap ? calcState.attacker.ability : null;
  const prevItem = isFormSwap ? calcState.attacker.item : null;
  const prevStatus = isFormSwap ? calcState.attacker.status : "Healthy";
  const prevBoosts = isFormSwap ? { ...calcState.attacker.boosts } : { atk: 0, def: 0, spa: 0, spd: 0, spe: 0 };
  const prevTera = isFormSwap ? calcState.attacker._selectedTera : "None";
  const prevTeraActive = isFormSwap ? calcState.attacker.teraActive : false;
  const prevSetMoves = isFormSwap ? (calcState.attacker.setMoves || []) : [];

  // Store attacker state (needed by computeStatsFromInputs)
  const firstDamaging = data.topMoves.find(isDamagingMove);
  calcState.attacker = {
    name: data.name, types: data.types, level: data.level, weightkg: data.weightkg || 0,
    isChampions: data.isChampions, calcGeneration: data.calcGeneration, calcSpecies: data.calcSpecies,
    speciesOverrides: data.speciesOverrides || {}, baseStats: data.baseStats || {},
    ability: prevAbility || data.topAbility || "", item: prevItem || data.topItem || "",
    status: prevStatus,
    tera: prevTeraActive ? prevTera : "None", _selectedTera: prevTera, teraActive: prevTeraActive,
    customStats: {}, spreads: data.spreads, allSpreads: data.allSpreads || data.spreads || [], topMoves: data.topMoves,
    boosts: prevBoosts, customMoves: [], setMoves: prevSetMoves,
  };
  updateAbilityCheckbox(true);
  if (!isFormSwap) {
    // Reset boost selects
    ["atk","def","spa","spd","spe"].forEach(k => {
      const el = document.getElementById(`calc-boost-${k}`);
      if (el) { el.value = "0"; applyBoostColor(el); }
    });
  }

  // Populate base stat column
  setBaseStatDisplay(data.baseStats || {});

  // Load top spread into EV table — on form swap, keep current EVs/nature
  if (!isFormSwap) {
    const firstSpread = data.spreads[0];
    if (firstSpread) {
      const [nature, evStr] = firstSpread.spread.split(":");
      const evs = evStr ? evStr.split("/").map(Number) : Array(6).fill(0);
      fillEVTable(nature, evs);
    } else {
      fillEVTable("Hardy", neutralEVs());
    }
  }

  calcState.attacker.customStats = computeStatsFromInputs() || data.averageStats;
  syncTeraToggle(true);
  if (!isFormSwap && firstDamaging) calcState.selectedMove = { source: "attacker", move: firstDamaging, isCrit: false };
  runCalc();
}

// false when a later choice for this side has overtaken it.
async function onDefenderChange(opts = {}) {
  const input = document.getElementById("calc-defender-input")?.value.trim();
  if (!input) return;

  const overtaken = startCalcLoad("defender");
  let data;
  try {
    if (!opts.fromImport) msClearLoadError();
    data = await fetchCalcData(input);
    if (overtaken()) return false;
    if (!data && !opts.fromImport) throw Object.assign(new Error(`No data for ${input}`), { reason: "missing" });
    if (data && opts.nature) data = withSpreadsOfNature(data, opts.nature);
  } catch (e) {
    if (overtaken()) return false;
    if (opts.fromImport) throw e;
    calcPickFailed("defender", input, e, () => onDefenderChange(opts));
    return;
  }
  if (!data) {
    setDefenderStatDisplay({}, {});
    const presetDisplay = document.getElementById("calc-defender-preset-display");
    const presetDrop = document.getElementById("calc-defender-preset-dropdown");
    if (presetDisplay) { presetDisplay.textContent = t("Load a Pokémon first"); presetDisplay.dataset.value = ""; }
    if (presetDrop) presetDrop.innerHTML = "";
    const natureEl = document.getElementById("calc-defender-nature");
    if (natureEl) {
      natureEl.disabled = true;
      natureEl.innerHTML = `<option value="Average">${t("Average")}</option>`;
    }
    calcState.defender = null;
    return;
  }
  const isFormSwap = opts.formSwap && calcState.defender;
  if (!isFormSwap && !opts.fromImport) clearActiveCalcSet("defender");
  clearCritStateForSource("defender");
  clearHitsStateForSource("defender");

  populateTeraSelect("calc-defender-tera", isFormSwap ? (calcState.defender._selectedTera || "None") : "None");
  populateAbilitySelect("calc-defender-ability", data.allAbilities, data.topAbility);
  populateItemSelect("calc-defender-item", data.allItems, isFormSwap ? calcState.defender.item : data.topItem);
  populateTypeSelects("defender", data.types || ["Normal"]);
  populateFormSelect("defender", data.formeOrder || [], data.name);
  renderCalcDataNote("defender", data);
  const defenderStatusSel = document.getElementById("calc-defender-status");
  if (defenderStatusSel && !isFormSwap) defenderStatusSel.value = "Healthy";
  populateDefenderPresetDisplay(data);

  // Preserve prior state on form swap
  const prevAbility = isFormSwap ? calcState.defender.ability : null;
  const prevItem = isFormSwap ? calcState.defender.item : null;
  const prevStatus = isFormSwap ? calcState.defender.status : "Healthy";
  const prevBoosts = isFormSwap ? { ...calcState.defender.boosts } : { atk: 0, def: 0, spa: 0, spd: 0, spe: 0 };
  const prevTera = isFormSwap ? calcState.defender._selectedTera : "None";
  const prevTeraActive = isFormSwap ? calcState.defender.teraActive : false;
  const prevMode = isFormSwap ? calcState.defender.defenderMode : "average";
  const prevCustomStats = isFormSwap ? calcState.defender.customStats : null;
  const prevSetMoves = isFormSwap ? (calcState.defender.setMoves || []) : [];
  // On form swap with no new spread data, inherit spreads from previous form.
  // The neutral fallback spread counts: inheriting the old form's *computed*
  // stats across a base-stat change (Lucario-Mega -> Lucario) is worse than a
  // 0 EV spread built from the form you actually switched to.
  const hasSpreads = (data.allSpreads?.length || data.spreads?.length || 0) > 0;
  const prevSpreads = isFormSwap && !hasSpreads ? calcState.defender.spreads : (data.spreads || []);
  const prevAllSpreads = isFormSwap && !hasSpreads ? calcState.defender.allSpreads : (data.allSpreads || data.spreads || []);
  const prevAvgStats = isFormSwap && !hasSpreads ? calcState.defender.averageStats : data.averageStats;

  calcState.defender = {
    name: data.name, types: data.types, level: data.level, weightkg: data.weightkg || 0,
    isChampions: data.isChampions || false, calcGeneration: data.calcGeneration, calcSpecies: data.calcSpecies,
    speciesOverrides: data.speciesOverrides || {}, baseStats: data.baseStats || {},
    spreads: prevSpreads, allSpreads: prevAllSpreads,
    ability: prevAbility || data.topAbility || "", item: prevItem || data.topItem || "",
    status: prevStatus,
    tera: prevTeraActive ? prevTera : "None", _selectedTera: prevTera, teraActive: prevTeraActive,
    averageStats: prevAvgStats, averageNature: data.averageNature || "",
    defGroups: data.defGroups || [], spdGroups: data.spdGroups || [],
    atkGroups: data.atkGroups || [], spaGroups: data.spaGroups || [],
    defTiers: data.defTiers || {}, spdTiers: data.spdTiers || {},
    topMoves: data.topMoves,
    boosts: prevBoosts, customMoves: [], setMoves: prevSetMoves,
    defenderMode: prevMode,
    hasUsageData: data.hasUsageData !== false,
  };
  updateAbilityCheckbox(false);
  if (!isFormSwap) {
    // Reset opponent boost selects
    ["atk","spa","def","spd","spe"].forEach(k => {
      const el = document.getElementById(`calc-boost-opp-${k}`);
      if (el) { el.value = "0"; applyBoostColor(el); }
    });
    // Reset IV inputs to the best value for new Pokemon
    STAT_KEYS.forEach(k => {
      const el = document.getElementById(`calc-def-iv-${k}`);
      if (el) el.value = maxIVInput();
    });
  }
  setDefenderMode(prevMode);
  // populateDefenderPresetDisplay reset the label above; a swap that stayed in
  // manual mode is editing raw inputs now, not tracking the old usage spread.
  if (prevMode === "manual") setDefenderPresetDisplayCustom();
  if (isFormSwap && prevMode === "manual" && prevCustomStats) {
    calcState.defender.customStats = computeDefenderStatsFromInputs() || prevCustomStats;
  }
  syncTeraToggle(false);
  setDefenderStatDisplay(data.baseStats || {}, prevAvgStats || {});
  runCalc();
}


function onAttackerAbilityChange(val) { if (calcState.attacker) { calcState.attacker.ability = val || ""; updateAbilityCheckbox(true); runCalc(); } }
function onAttackerItemChange(val)    { if (calcState.attacker) { calcState.attacker.item = (!val || val === "None") ? "" : val; runCalc(); } }
function onAttackerStatusChange()  { if (calcState.attacker) { calcState.attacker.status = document.getElementById("calc-attacker-status")?.value || "Healthy"; runCalc(); } }
function onAttackerTeraChange() {
  if (!calcState.attacker) return;
  const val = document.getElementById("calc-attacker-tera")?.value || "None";
  calcState.attacker._selectedTera = val;
  calcState.attacker.tera = calcState.attacker.teraActive ? val : "None";
  syncTeraToggle(true);
  runCalc();
}
function onDefenderAbilityChange(val) { if (calcState.defender) { calcState.defender.ability = val || ""; updateAbilityCheckbox(false); runCalc(); } }
function onDefenderItemChange(val)    { if (calcState.defender) { calcState.defender.item = (!val || val === "None") ? "" : val; runCalc(); } }
function onDefenderStatusChange()  { if (calcState.defender) { calcState.defender.status = document.getElementById("calc-defender-status")?.value || "Healthy"; runCalc(); } }
function onDefenderTeraChange() {
  if (!calcState.defender) return;
  const val = document.getElementById("calc-defender-tera")?.value || "None";
  calcState.defender._selectedTera = val;
  calcState.defender.tera = calcState.defender.teraActive ? val : "None";
  syncTeraToggle(false);
  runCalc();
}

function syncTeraToggle(isAttacker) {
  const prefix = isAttacker ? "calc-attacker" : "calc-defender";
  const stateKey = isAttacker ? "attacker" : "defender";
  const btn = document.getElementById(`${prefix}-tera-btn`);
  if (!btn) return;
  const st = calcState[stateKey];
  if (!st) return;
  const selected = st._selectedTera || "None";
  const isOn = st.teraActive && selected !== "None";
  btn.classList.toggle("tera-on", isOn);
  btn.setAttribute("aria-pressed", isOn);
  btn.textContent = selected !== "None" ? selected : "Tera";
}

function onTeraToggle(isAttacker) {
  const prefix = isAttacker ? "calc-attacker" : "calc-defender";
  const stateKey = isAttacker ? "attacker" : "defender";
  const st = calcState[stateKey];
  if (!st) return;
  const sel = document.getElementById(`${prefix}-tera`);
  if (!sel) return;
  // If no type selected yet, pick the Pokemon's first type
  if (!st._selectedTera || st._selectedTera === "None") {
    const fallback = st.types?.[0] || "Normal";
    st._selectedTera = fallback;
    sel.value = fallback;
  }
  // Toggle active state
  st.teraActive = !st.teraActive;
  st.tera = st.teraActive ? st._selectedTera : "None";
  syncTeraToggle(isAttacker);
  runCalc();
}

function toggleCalcExplainer() {
  const body = document.getElementById("calc-explainer-body");
  const btn = document.getElementById("calc-explainer-btn");
  if (!body) return;
  const open = body.style.display === "block";
  body.style.display = open ? "none" : "block";
  btn.classList.toggle("open", !open);
  try { localStorage.setItem("calcExplainerDismissed", open ? "1" : ""); } catch (e) {}
}

function tipHTML(text) {
  return `<span class="calc-tip">?<span class="calc-tip-text">${text}</span></span>`;
}

function toggleFieldMore(id, btn) {
  const el = document.getElementById(id);
  if (!el) return;
  const hidden = el.style.display === "none";
  el.style.display = hidden ? "" : "none";
  btn.textContent = (hidden ? t("Less") + " \u25b4" : t("More") + " \u25be");
}

function onFieldChange() {
  readFieldControls();
  runCalc();
}

function readFieldControls() {
  const checked = id => document.getElementById(id)?.checked || false;
  calcState.field.format = document.querySelector("input[name='calc-field-format-mode']:checked")?.value || "Doubles";
  calcState.field.weather = document.querySelector("input[name='calc-field-weather-mode']:checked")?.value
    || document.getElementById("calc-field-weather")?.value || "None";
  calcState.field.terrain = document.querySelector("input[name='calc-field-terrain-mode']:checked")?.value
    || document.getElementById("calc-field-terrain")?.value || "None";
  calcState.field.yourHelpingHand = checked("calc-your-helpinghand");
  calcState.field.yourReflect = checked("calc-your-reflect");
  calcState.field.yourLightScreen = checked("calc-your-lightscreen");
  calcState.field.yourAuroraVeil = checked("calc-your-auroraveil");
  calcState.field.yourTailwind = checked("calc-your-tailwind");
  calcState.field.yourFriendGuard = checked("calc-your-friendguard");
  calcState.field.oppHelpingHand = checked("calc-opp-helpinghand");
  calcState.field.oppReflect = checked("calc-opp-reflect");
  calcState.field.oppLightScreen = checked("calc-opp-lightscreen");
  calcState.field.oppAuroraVeil = checked("calc-opp-auroraveil");
  calcState.field.oppTailwind = checked("calc-opp-tailwind");
  calcState.field.oppFriendGuard = checked("calc-opp-friendguard");
  calcState.field.yourProtect = checked("calc-your-protect");
  calcState.field.oppProtect = checked("calc-opp-protect");
  calcState.field.yourBattery = checked("calc-your-battery");
  calcState.field.yourPowerSpot = checked("calc-your-powerspot");
  calcState.field.yourSteelySpirit = checked("calc-your-steelyspirit");
  calcState.field.oppBattery = checked("calc-opp-battery");
  calcState.field.oppPowerSpot = checked("calc-opp-powerspot");
  calcState.field.oppSteelySpirit = checked("calc-opp-steelyspirit");

  calcState.field.isAtkTailwind = calcState.field.yourTailwind;
  calcState.field.isDefTailwind = calcState.field.oppTailwind;
  calcState.field.isGravity = checked("calc-field-gravity");
  calcState.field.isTrickRoom = checked("calc-field-trickroom");
}

let _rulesFormat = null;  // the format applyFormatRules() last set the page up for

// Set the page up for a format: what its generation has, and singles or doubles.
// Switching only the rating keeps the choices already made on the page.
function applyFormatRules(formatCode, rules) {
  window.calcRules = rules || {};
  if (formatCode === _rulesFormat) return;
  _rulesFormat = formatCode;
  loadSmogonCalcLists();
  showGenerationControls();
  setRadioValue("calc-field-format-mode", window.calcRules.doubles === false ? "Singles" : "Doubles");
  readFieldControls();
}

// Hide what the generation does not have (data-from-gen and data-to-gen in
// index.html), and switch it off so that nothing unseen changes a result.
function showGenerationControls() {
  const generation = calcGeneration();
  document.querySelectorAll("#calc-panel [data-from-gen], #calc-panel [data-to-gen]").forEach(el => {
    el.hidden = generation < (el.dataset.fromGen || 1) || generation > (el.dataset.toGen || CURRENT_GENERATION);
    if (!el.hidden) return;
    el.querySelectorAll("input[type=checkbox]").forEach(input => { input.checked = false; });
    el.querySelectorAll("input[type=radio]:checked").forEach(input => setRadioValue(input.name, "None"));
  });
  document.querySelectorAll(".calc-iv-label").forEach(el => { el.textContent = usesDVs() ? "DV" : "IV"; });
  document.querySelectorAll("#calc-panel .calc-iv-input").forEach(el => { el.max = maxIVInput(); });
  ["atk", "def"].forEach(prefix => ["iv-hp", "iv-spd", "ev-spd"].forEach(field => {
    const el = document.getElementById(`calc-${prefix}-${field}`);
    if (el) el.disabled = usesDVs();  // filled in by syncSharedStats()
  }));
}

// ─── TAB SWITCHING ────────────────────────────────────────────────────────────
function setCalcMessage(text) {
  const resultsEl = document.getElementById("calc-results");
  if (resultsEl) resultsEl.innerHTML = `<div style="color:var(--text-dim);padding:10px 0;">${text}</div>`;
}

function resetCalcPokemonState() {
  calcState.attacker = null;
  calcState.defender = null;
  calcState.selectedMove = null;
  calcState.critByMove = {};
  calcCache = {};
  startCalcLoad("attacker");  // what is still on its way is not wanted anymore
  startCalcLoad("defender");

  const atkInput = document.getElementById("calc-attacker-input");
  const defInput = document.getElementById("calc-defender-input");
  if (atkInput) atkInput.value = "";
  if (defInput) defInput.value = "";
  renderCalcDataNote("attacker", null);
  renderCalcDataNote("defender", null);

  const atkMoves = document.getElementById("calc-atk-movelist");
  const defMoves = document.getElementById("calc-def-movelist");
  if (atkMoves) atkMoves.innerHTML = `<div style="color:var(--text-ghost-2);font-size:11px">${t("Load a Pokémon to see moves")}</div>`;
  if (defMoves) defMoves.innerHTML = `<div style="color:var(--text-ghost-2);font-size:11px">${t("Load an opponent to see moves")}</div>`;

  const atkPresetDisplay = document.getElementById("calc-attacker-preset-display");
  const atkPresetDrop = document.getElementById("calc-attacker-preset-dropdown");
  if (atkPresetDisplay) { atkPresetDisplay.textContent = t("Load a Pokémon first"); atkPresetDisplay.dataset.value = ""; }
  if (atkPresetDrop) atkPresetDrop.innerHTML = "";

  const defPresetDisplay = document.getElementById("calc-defender-preset-display");
  const defPresetDrop = document.getElementById("calc-defender-preset-dropdown");
  if (defPresetDisplay) { defPresetDisplay.textContent = t("Load a Pokémon first"); defPresetDisplay.dataset.value = ""; }
  if (defPresetDrop) defPresetDrop.innerHTML = "";

  setBaseStatDisplay({});
  setDefenderStatDisplay({}, {});
}

function resetDefenderUI() {
  const defInput = document.getElementById("calc-defender-input");
  if (defInput) defInput.value = "";

  const defMoves = document.getElementById("calc-def-movelist");
  if (defMoves) defMoves.innerHTML = `<div style="color:var(--text-ghost-2);font-size:11px">${t("Load an opponent to see moves")}</div>`;

  const defPresetDisplay = document.getElementById("calc-defender-preset-display");
  const defPresetDrop = document.getElementById("calc-defender-preset-dropdown");
  if (defPresetDisplay) { defPresetDisplay.textContent = t("Load a Pokémon first"); defPresetDisplay.dataset.value = ""; }
  if (defPresetDrop) defPresetDrop.innerHTML = "";

  setDefenderMode("average");
  setDefenderStatDisplay({}, {});
}

function populateCalcRatingSelect(formatCode, selectedRating) {
  const ratingSel = document.getElementById("calc-rating-select");
  if (!ratingSel) return selectedRating || "";
  const ratings = (window.calcFormatRatings && window.calcFormatRatings[formatCode]) || [];
  const nextRating = ratings.includes(selectedRating) ? selectedRating : (ratings[ratings.length - 1] || selectedRating || "");
  ratingSel.innerHTML = ratings.map(r => `<option value="${r}"${r === nextRating ? " selected" : ""}>${r}+</option>`).join("");
  if (!ratings.length && nextRating) ratingSel.innerHTML = `<option value="${nextRating}">${nextRating}+</option>`;
  ratingSel.value = nextRating;
  return nextRating;
}

function initCalcSourceControls() {
  const formatSel = document.getElementById("calc-format-select");
  if (formatSel) formatSel.value = window.selectedFormat || formatSel.value;
  populateCalcRatingSelect(formatSel?.value || window.selectedFormat, window.selectedRating);
}

async function reloadCalcDataSource(formatCode, ratingValue) {
  if (!formatCode || !ratingValue) return;
  const overtaken = startCalcLoad("source");
  window.selectedFormat = formatCode;
  window.selectedRating = ratingValue;

  // Clear cache only — preserve attacker, field, and (conditionally) defender state
  calcCache = {};
  msClearLoadError();
  setCalcMessage(t("Loading usage data…"));

  const monthParam = window.selectedMonth ? `?month=${encodeURIComponent(window.selectedMonth)}` : "";
  try {
    const data = await msFetchJson(`/api/${encodeURIComponent(formatCode)}/${encodeURIComponent(ratingValue)}/${monthParam}${monthParam ? "&" : "?"}calc=1`);
    if (overtaken()) return;
    window.calcPokemonOptions = (data.pokemon_names || []).map(p => ({ name: p[0], usage: p[1] }));
    window.calcPokemonNames = window.calcPokemonOptions.map(p => p.name);
    window.currentPokemonName = window.calcPokemonNames[0] || data.selected_pokemon || "";
    window.isChampions = !!data.is_champions;
    applyFormatRules(formatCode, data.battle_rules);
    toggleIVColumns(window.isChampions);
    history.replaceState(null, "", `/calc/${encodeURIComponent(formatCode)}/${encodeURIComponent(ratingValue)}/${monthParam}`);
    document.title = `Damage Calc | MunchStats | ${data.selected_format[1]}`;

    // Handle defender based on its current mode
    if (calcState.defender) {
      if (calcState.defender.defenderMode === "average") {
        // Re-fetch defender data for new format/rating
        const defName = document.getElementById("calc-defender-input")?.value.trim() || calcState.defender.name;
        const otherPick = startCalcLoad("defender");
        const defData = await fetchCalcData(defName);
        if (overtaken()) return;
        if (otherPick()) {
          // Another opponent was picked meanwhile, and loads by itself
        } else if (defData) {
          const defInput = document.getElementById("calc-defender-input");
          if (defInput) defInput.value = defName;
          // Preserve selected move source info before reloading defender
          const prevSelectedMove = calcState.selectedMove;
          await onDefenderChange();
          // Restore the selected move if it was an attacker move
          if (prevSelectedMove?.source === "attacker") {
            calcState.selectedMove = prevSelectedMove;
          }
        } else {
          // Pokemon doesn't exist in new format — clear defender
          calcState.defender = null;
          calcState.selectedMove = null;
          resetDefenderUI();
        }
      }
      // If in manual mode: preserve defender as-is (no changes needed)
    }

    // If no attacker loaded, load default
    if (!calcState.attacker) {
      const defaultName = getDefaultCalcPokemonName();
      if (defaultName) {
        const atkInput = document.getElementById("calc-attacker-input");
        if (atkInput && !atkInput.value) {
          atkInput.value = defaultName;
          await onAttackerChange();
          if (overtaken()) return;
        }
      }
    }

    // If no defender loaded, load default
    if (!calcState.defender) {
      const defaultName = getDefaultCalcPokemonName();
      if (defaultName) {
        const defInput = document.getElementById("calc-defender-input");
        if (defInput && !defInput.value) {
          defInput.value = defaultName;
          await onDefenderChange();
          if (overtaken()) return;
        }
      }
    }

    await refreshCalcTeams();
    if (overtaken()) return;
    runCalc();
  } catch (e) {
    if (overtaken()) return;
    if (e.reason && e.reason !== "missing") {
      setCalcMessage(msLoadError(e, () => reloadCalcDataSource(formatCode, ratingValue)));
    } else {
      setCalcMessage(t("No damage calc data found for that format and rating."));
    }
  }
}

function onCalcFormatChange() {
  const formatCode = document.getElementById("calc-format-select")?.value || window.selectedFormat;
  const ratingValue = populateCalcRatingSelect(formatCode, window.selectedRating);
  // Format changed — reset both Pokémon so defaults load from the new format
  resetCalcPokemonState();
  reloadCalcDataSource(formatCode, ratingValue);
}

function onCalcRatingChange() {
  const formatCode = document.getElementById("calc-format-select")?.value || window.selectedFormat;
  const ratingValue = document.getElementById("calc-rating-select")?.value || window.selectedRating;
  reloadCalcDataSource(formatCode, ratingValue);
}

function getDefaultCalcPokemonName() {
  return window.calcPokemonNames?.[0] || window.currentPokemonName || "";
}

async function loadDefaultCalcPokemon() {
  const defaultName = getDefaultCalcPokemonName();
  if (!defaultName) return;
  const loads = [];

  const atkInput = document.getElementById("calc-attacker-input");
  if (!calcState.attacker && atkInput && !atkInput.value) {
    atkInput.value = defaultName;
    loads.push(onAttackerChange());
  }

  const defInput = document.getElementById("calc-defender-input");
  if (!calcState.defender && defInput && !defInput.value) {
    defInput.value = defaultName;
    loads.push(onDefenderChange());
  }
  await Promise.all(loads);

  // Re-load the sets that were showing last visit, once per page load.
  if (!_calcTeamsApplied) {
    _calcTeamsApplied = true;
    await applyActiveCalcSets();
  }
}

function switchTab(tab) {
  const usagePanel = document.getElementById("usage-panel");
  const calcPanel = document.getElementById("calc-panel");
  const usageBtn = document.getElementById("tab-usage-btn");
  const calcBtn = document.getElementById("tab-calc-btn");
  if (!usagePanel || !calcPanel) {
    if (calcPanel) calcPanel.style.display = "block";
    if (calcBtn) calcBtn.classList.add("tab-active");
    if (usageBtn) usageBtn.classList.remove("tab-active");
    loadDefaultCalcPokemon();
    return;
  }
  if (tab === "usage") {
    usagePanel.style.display = "contents";
    calcPanel.style.display = "none";
    usageBtn.classList.add("tab-active");
    calcBtn.classList.remove("tab-active");
    sessionStorage.setItem("activeTab", "usage");
  } else {
    usagePanel.style.display = "none";
    calcPanel.style.display = "block";
    usageBtn.classList.remove("tab-active");
    calcBtn.classList.add("tab-active");
    sessionStorage.setItem("activeTab", "calc");
    loadDefaultCalcPokemon();
  }
}

// ─── TEAM IMPORT ──────────────────────────────────────────────────────────────
// A pasted team per side, so players can click between their six Pokémon
// instead of retyping a spread every time. Parsing happens server-side
// (/api/calc/import); this half owns the sprite strips and applying a set.
const CALC_TEAMS_KEY = "munchstats.calcTeams";
// Open by default; the inline script in index.html applies a stored collapse
// pre-paint so the panel doesn't flash open for people who closed it.
const CALC_IMPORT_COLLAPSED_KEY = "munchstats.calcImportCollapsed";
const CALC_SIDES = ["attacker", "defender"];

let calcTeams = { attacker: null, defender: null };  // { text, sets, active }
let _calcTeamsApplied = false;

function loadStoredCalcTeams() {
  try {
    const stored = JSON.parse(localStorage.getItem(CALC_TEAMS_KEY) || "null");
    CALC_SIDES.forEach(side => {
      const team = stored?.[side];
      if (!team?.sets?.length) return;
      const active = Number.isInteger(team.active) && team.sets[team.active] ? team.active : null;
      // Teams saved before the import could tell "no EVs on the sheet" from 0 EVs.
      if (!team.sets.some(s => s.evs?.some(Boolean))) team.sets.forEach(s => { s.hasSpread = false; });
      calcTeams[side] = { text: team.text || "", sets: team.sets, active };
    });
  } catch (e) { /* corrupt or unavailable storage — start empty */ }
}

function saveCalcTeams() {
  try { localStorage.setItem(CALC_TEAMS_KEY, JSON.stringify(calcTeams)); } catch (e) {}
}

function toggleCalcImport() {
  const body = document.getElementById("calc-import-body");
  const btn = document.getElementById("calc-import-btn");
  if (!body || !btn) return;
  const open = body.style.display !== "block";
  body.style.display = open ? "block" : "none";
  btn.classList.toggle("open", open);
  btn.setAttribute("aria-expanded", String(open));
  try { localStorage.setItem(CALC_IMPORT_COLLAPSED_KEY, open ? "" : "1"); } catch (e) {}
  if (open) document.getElementById("calc-import-text")?.focus();
}

function setCalcImportStatus(text, isError = false) {
  const el = document.getElementById("calc-import-status");
  if (!el) return;
  el.textContent = text || "";
  el.style.color = isError ? "var(--neg-soft)" : "var(--text-dim)";
}

// Parsed for the format chosen when the answer arrives.
async function fetchCalcImport(text) {
  const sourceChanged = overtakenCheck("source");
  try {
    const resp = await fetch("/api/calc/import?lang=" + document.documentElement.lang, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, format: window.selectedFormat || "" }),
    });
    const data = await resp.json().catch(() => ({}));
    if (sourceChanged()) return fetchCalcImport(text);
    if (!resp.ok) return { error: data.error || t("Couldn't import that paste.") };
    return data;
  } catch (e) {
    return { error: t("Couldn't import that paste.") };
  }
}

async function importCalcTeam(side) {
  const text = (document.getElementById("calc-import-text")?.value || "").trim();
  if (!text) { setCalcImportStatus(t("Paste a team first."), true); return; }
  setCalcImportStatus(t("Importing…"));
  const data = await fetchCalcImport(text);
  if (data.error) { setCalcImportStatus(data.error, true); return; }
  calcTeams[side] = { text, sets: data.sets, active: null };
  saveCalcTeams();
  renderCalcTeamStrips();
  const label = side === "attacker" ? t("your side") : t("the opponent");
  const notes = [`${data.sets.length} ${t("Pokémon imported to")} ${label}.`].concat(data.warnings || []);
  setCalcImportStatus(notes.join(" "));
  // Applying the first set may report its own problem — leave that message up.
  await applyCalcSet(side, 0);
}

function clearCalcTeam(side) {
  calcTeams[side] = null;
  if (calcState[side]) calcState[side].setMoves = [];
  saveCalcTeams();
  renderCalcTeamStrips();
  setCalcImportStatus("");
  runCalc();
}

// Re-parse stored pastes against the current format (Champions formats use a
// separate move table) and re-apply whatever set each side had loaded.
async function refreshCalcTeams() {
  const overtaken = overtakenCheck("source");
  for (const side of CALC_SIDES) {
    const team = calcTeams[side];
    if (!team?.text) continue;
    const data = await fetchCalcImport(team.text);
    if (overtaken()) return;
    if (data.sets?.length) team.sets = data.sets;
  }
  saveCalcTeams();
  renderCalcTeamStrips();
  await applyActiveCalcSets();
}

async function applyActiveCalcSets() {
  const overtaken = overtakenCheck("source");
  for (const side of CALC_SIDES) {
    if (overtaken()) return;  // the newer load applies them itself
    const active = calcTeams[side]?.active;
    if (active != null) await applyCalcSet(side, active);
  }
}

function calcSetTooltip(set) {
  const bits = [set.species + (set.item ? ` @ ${set.item}` : "")];
  if (set.ability) bits.push(set.ability);
  if (set.hasSpread) bits.push(formatSpreadReadable(`${set.nature || "Hardy"}:${(set.evs || []).join("/")}`));
  else if (set.nature) bits.push(set.nature);
  if (set.tera) bits.push(`Tera ${set.tera}`);
  if (set.moves?.length) bits.push(set.moves.map(m => m.name).join(" / "));
  return bits.join("\n");
}

function renderCalcTeamStrip(side) {
  const wrap = document.getElementById(`calc-team-${side}`);
  if (!wrap) return;
  const team = calcTeams[side];
  if (!team?.sets?.length) {
    wrap.style.display = "none";
    wrap.innerHTML = "";
    return;
  }
  wrap.style.display = "";
  const chips = team.sets.map((s, i) => {
    const sprite = s.sprite || [0, 0];
    const isActive = i === team.active;
    return `<button type="button" class="calc-team-chip${isActive ? " active" : ""}"
      aria-pressed="${isActive}" title="${escapeHTML(calcSetTooltip(s))}"
      onclick="applyCalcSet('${side}', ${i})">
      <span class="image-pokemon" style="background-position:${sprite[1] * -40}px ${sprite[0] * -30}px"></span>
    </button>`;
  }).join("");
  wrap.innerHTML = chips +
    `<button type="button" class="calc-team-clear" title="${escapeHTML(t("Clear imported team"))}"
      onclick="clearCalcTeam('${side}')">&times;</button>`;
}

function renderCalcTeamStrips() {
  CALC_SIDES.forEach(renderCalcTeamStrip);
}

// The panel no longer shows the imported set once a Pokémon is picked by hand.
function clearActiveCalcSet(side) {
  if (!calcTeams[side] || calcTeams[side].active == null) return;
  calcTeams[side].active = null;
  saveCalcTeams();
  renderCalcTeamStrip(side);
}

async function applyCalcSet(side, index) {
  const team = calcTeams[side];
  const set = team?.sets?.[index];
  if (!set) return;
  const input = document.getElementById(`calc-${side}-input`);
  if (input) input.value = set.species;
  msClearLoadError();
  try {
    const loaded = side === "attacker" ? await onAttackerChange({ fromImport: true })
      : await onDefenderChange({ fromImport: true, nature: sheetNature(set) });
    if (loaded === false) return;
  } catch (e) {
    if (!e.reason) throw e;
    calcPickFailed(side, set.species, e, () => applyCalcSet(side, index));
    return;
  }
  if (!calcState[side]) {
    // Nothing to calculate with — drop back to the format's default Pokémon
    // rather than leaving the panel pointing at a species it can't load.
    setCalcImportStatus(`${set.species}: ${t("no data in this format.")}`, true);
    team.active = null;
    saveCalcTeams();
    renderCalcTeamStrip(side);
    const fallback = getDefaultCalcPokemonName();
    if (!fallback) return;
    if (input) input.value = fallback;
    if (side === "attacker") await onAttackerChange({ fromImport: true });
    else await onDefenderChange({ fromImport: true });
    return;
  }
  team.active = index;
  applyImportedSet(side === "attacker", set);
  saveCalcTeams();
  renderCalcTeamStrip(side);
}

// The nature of a set from a team sheet that gives it without the EVs, else "".
function sheetNature(set) {
  return !set || set.hasSpread || usesDVs() ? "" : set.nature || "";
}

// An opponent's calc data with only the spreads that have this nature, which is
// what a sheet without EVs leaves possible. Unchanged if the ladder has none.
function withSpreadsOfNature(data, nature) {
  const possible = (data.allSpreads || []).filter(s => s.spread.startsWith(nature + ":"));
  const total = possible.reduce((sum, s) => sum + s.weight, 0);
  if (data.hasUsageData === false || !total) return data;
  const allSpreads = possible.map(s => ({ ...s, weight: s.weight / total }));
  const averageStats = {};
  STAT_KEYS.forEach(k => {
    averageStats[k] = Math.round(allSpreads.reduce((sum, s) => sum + s.stats[k] * s.weight, 0));
  });
  return {
    ...data, allSpreads, averageStats, averageNature: nature,
    defGroups: allSpreads.map(s => ({ hp: s.stats.hp, def: s.stats.def, weight: s.weight })),
    spdGroups: allSpreads.map(s => ({ hp: s.stats.hp, spd: s.stats.spd, weight: s.weight })),
  };
}

// One spread to assume for a set that gives only its nature: the EVs of the most
// used spread with that nature, or of the most used spread if none has it.
function usualEVs(poke, nature) {
  const spreads = poke.allSpreads || [];
  const usual = spreads.find(s => s.spread.startsWith(nature + ":")) || spreads[0];
  return usual ? STAT_KEYS.map(k => usual.evs[k]) : neutralEVs();
}

// Overlay a pasted set on a panel that has already loaded the species' data.
function applyImportedSet(isAttacker, set) {
  const poke = isAttacker ? calcState.attacker : calcState.defender;
  if (!poke) return;
  const side = isAttacker ? "attacker" : "defender";
  const prefix = isAttacker ? "atk" : "def";

  // The paste wins over the format's most-used ability/item.
  if (set.ability) {
    setOptionInputValue(`calc-${side}-ability`, set.ability);
    poke.ability = set.ability;
  }
  if (set.item) {
    setOptionInputValue(`calc-${side}-item`, set.item);
    poke.item = set.item;
  }
  updateAbilityCheckbox(isAttacker);

  // Tera type is loaded but left inactive — the Tera button still turns it on.
  const teraSel = document.getElementById(`calc-${side}-tera`);
  if (set.tera && teraSel && !isOldGeneration()) {
    teraSel.value = set.tera;
    poke._selectedTera = set.tera;
    poke.tera = poke.teraActive ? set.tera : "None";
    syncTeraToggle(isAttacker);
  }

  // Paste moves lead the move list; the format's top moves fill what's left.
  poke.setMoves = (set.moves || []).map(m => ({ ...m }));
  poke.customMoves = [];
  const moveSearch = document.getElementById(`calc-${prefix}-move-search`);
  if (moveSearch) moveSearch.value = "";

  // Open teamsheets carry no EVs, and not all of them the nature. Without
  // either, leave the usage-based spread in place, and for an opponent also the
  // average over the spreads with that nature.
  const nature = usesDVs() ? "Hardy" : set.nature || "Hardy";  // none before Gen 3
  if (set.hasSpread || (sheetNature(set) && !poke.averageNature)) {
    if (!isAttacker) setDefenderMode("manual");
    const evs = set.hasSpread ? set.evs || [] : usualEVs(poke, nature);
    if (isAttacker) fillEVTable(nature, evs);
    else fillDefenderEVTable(nature, evs);
    if (set.hasIvs && !poke.isChampions) {
      STAT_KEYS.forEach((k, i) => {
        const el = document.getElementById(`calc-${prefix}-iv-${k}`);
        const iv = set.ivs?.[i] ?? 31;
        if (el) el.value = usesDVs() ? Math.floor(iv / 2) : iv;
      });
    }
    if (isAttacker) onAttackerStatChange();
    else onDefenderStatChange();
  }

  // Analyze one of the set's own moves rather than a usage move it may not run.
  const selected = calcState.selectedMove;
  if (isAttacker || selected?.source === "defender") {
    const move = poke.setMoves.find(isDamagingMove) || poke.setMoves[0];
    if (move) calcState.selectedMove = { source: side, move, isCrit: isMoveCrit(side, move.id) };
  }
  runCalc();
}

// ─── INIT ─────────────────────────────────────────────────────────────────────
function initBoostSelects() {
  const opts = Array.from({length:13}, (_,i) => {
    const v = 6 - i;
    return `<option value="${v}"${v===0?" selected":""}>${v>0?"+":""}${v}</option>`;
  }).join("");
  ["calc-boost-atk","calc-boost-def","calc-boost-spa","calc-boost-spd","calc-boost-spe",
   "calc-boost-opp-atk","calc-boost-opp-spa","calc-boost-opp-def","calc-boost-opp-spd","calc-boost-opp-spe"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = opts;
  });
}

function setRadioValue(name, value) {
  const el = document.querySelector(`input[name='${name}'][value='${value}']`);
  if (el) el.checked = true;
}

document.addEventListener("DOMContentLoaded", () => {
  initCalcAutocomplete("calc-attacker-input", "calc-attacker-dropdown", () => onAttackerChange());
  initCalcAutocomplete("calc-defender-input", "calc-defender-dropdown", () => onDefenderChange());
  initOptionAutocomplete("calc-attacker-ability", "calc-attacker-ability-dropdown", onAttackerAbilityChange);
  initOptionAutocomplete("calc-attacker-item", "calc-attacker-item-dropdown", onAttackerItemChange);
  initOptionAutocomplete("calc-defender-ability", "calc-defender-ability-dropdown", onDefenderAbilityChange);
  initOptionAutocomplete("calc-defender-item", "calc-defender-item-dropdown", onDefenderItemChange);
  initPresetDropdown("calc-attacker-preset-display", "calc-attacker-preset-dropdown", onAttackerPresetChange);
  initPresetDropdown("calc-defender-preset-display", "calc-defender-preset-dropdown", onDefenderPresetChange);
  initBoostSelects();
  initCalcSourceControls();
  loadStoredCalcTeams();
  renderCalcTeamStrips();

  applyFormatRules(window.selectedFormat, window.calcRules);
  toggleIVColumns(!!window.isChampions);

  // Show explainer on first visit
  try {
    if (!localStorage.getItem("calcExplainerDismissed")) {
      const body = document.getElementById("calc-explainer-body");
      const btn = document.getElementById("calc-explainer-btn");
      if (body) { body.style.display = "block"; }
      if (btn) { btn.classList.add("open"); }
    }
  } catch (e) {}

  if (window.isCalcPage || sessionStorage.getItem("activeTab") === "calc") switchTab("calc");
});
