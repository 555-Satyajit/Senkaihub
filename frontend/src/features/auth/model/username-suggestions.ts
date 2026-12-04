/** Anime/gaming inspired parts for generating a suggested handle during onboarding. */
const PREFIXES = [
  "Shadow", "Crimson", "Void", "Solar", "Phantom",
  "Astral", "Echo", "Frost", "Rogue", "Zenith",
  "Nexus", "Nova", "Kuro", "Shiro", "Ryu",
  "Akuma", "Hikari", "Vortex", "Slayer", "Apex",
];

const NOUNS = [
  "Shinobi", "Ronin", "Valkyrie", "Blade", "Titan",
  "Specter", "Kitsune", "Phoenix", "Cipher", "Samurai",
  "Reaper", "Striker", "Wraith", "Sentinel", "Drifter",
  "Ghost", "Sage", "Raven", "Hunter", "Wanderer",
];

function pick<T>(items: readonly T[], random: () => number): T {
  return items[Math.floor(random() * items.length)];
}

/** e.g. "ShadowRonin_42". Always satisfies the username rules (letters, digits, underscore, <= 24). */
export function suggestUsername(random: () => number = Math.random): string {
  const num = Math.floor(10 + random() * 90); // 10-99
  return `${pick(PREFIXES, random)}${pick(NOUNS, random)}_${num}`;
}
