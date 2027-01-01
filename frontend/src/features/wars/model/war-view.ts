import type {
  War,
  WarClan,
  WarDuel,
  WarMatch,
  WarResultEntry,
  WarResultMatch,
  WarResults,
} from "./war";

/** `none` stands for no war at all and for a cancelled one. */
export type WarPhase = "none" | "registration" | "submission" | "voting" | "review" | "published";

export const PHASE_LABELS: Record<WarPhase, string> = {
  none: "No war right now",
  registration: "Registration is open",
  submission: "Drawing time",
  voting: "Voting is open",
  review: "Votes are being checked",
  published: "Results are in",
};

/** What the countdown counts down to. */
export const COUNTDOWN_LABELS: Record<WarPhase, string> = {
  none: "The next war opens in",
  registration: "Registration closes in",
  submission: "Entries close in",
  voting: "Voting closes in",
  review: "Results in",
  published: "The next war opens in",
};

export function warPhase(war: War | null): WarPhase {
  return !war || war.status === "cancelled" ? "none" : war.status;
}

const slugsOf = (match: WarMatch) => [match.clan_a?.slug, match.clan_b?.slug];

export function matchOf<Match extends WarMatch>(matches: Match[], slug: string): Match | null {
  return matches.find((match) => slugsOf(match).includes(slug)) ?? null;
}

/** What one clan's page shows of the war, for whoever is looking. */
export interface WarFrontView {
  phase: WarPhase;
  /** One sentence about this clan in this war. */
  text: string;
  opponent: WarClan | null;
  canRegister: boolean;
  canWithdraw: boolean;
  canSubmit: boolean;
  /** Their own entry, or all of them for those who choose the lineup. */
  showsEntries: boolean;
  canSetLineup: boolean;
  /** Other clans' drawings can be judged on the voting page. */
  linksToVoting: boolean;
}

const WATCHING = {
  canRegister: false,
  canWithdraw: false,
  canSubmit: false,
  showsEntries: false,
  canSetLineup: false,
};

function registrationText(war: War, isOwn: boolean): string {
  const viewer = war.viewer;
  if (!isOwn || !viewer) return "Clans are signing up for this war.";
  if (viewer.registered) return "Your clan is registered. You'll see your opponent once this closes.";
  if (viewer.can_register) return "Your clan isn't registered yet.";
  if (viewer.can_manage) return "Your clan needs more members before it can register.";
  return "Your clan isn't registered yet. Its leader or a co-leader can register it.";
}

function matchText(phase: WarPhase, match: WarMatch | null, name: string): string {
  if (!match) return `${name} isn't in this war.`;
  if (match.is_bye) return `${name} has no opponent this time and gets a point for it.`;
  switch (phase) {
    case "submission":
      return "Each clan sends up to three drawings. They stay hidden until the results.";
    case "voting":
      return "Everyone outside the two clans can vote now, without knowing who drew what.";
    case "review":
      return "Voting is over. The results come out on Monday.";
    default:
      return "The results are below.";
  }
}

/** `slug` is the clan whose page this is. Every control comes from the API's `viewer`. */
export function warFrontView(war: War | null, slug: string, clanName: string): WarFrontView {
  const phase = warPhase(war);
  const linksToVoting = phase === "voting";
  if (!war || phase === "none") {
    const text = war ? "This week's war was cancelled." : "Clans fight a new war every week.";
    return { ...WATCHING, phase, text, opponent: null, linksToVoting };
  }
  const viewer = war.viewer;
  const isOwn = viewer?.clan_slug === slug;
  const match = matchOf(war.matches, slug);
  const opponent = match?.clan_a?.slug === slug ? match.clan_b : (match?.clan_a ?? null);
  const fights = match !== null && !match.is_bye;
  const text =
    phase === "registration"
      ? registrationText(war, isOwn)
      : matchText(phase, match, isOwn ? "Your clan" : clanName);
  if (!isOwn || !viewer) return { ...WATCHING, phase, text, opponent, linksToVoting };
  return {
    phase,
    text,
    opponent,
    linksToVoting,
    canRegister: viewer.can_register,
    canWithdraw: viewer.can_withdraw,
    canSubmit: viewer.can_submit,
    showsEntries: phase === "submission" && fights,
    canSetLineup: viewer.can_set_lineup,
  };
}

export type Outcome = "win" | "loss" | "draw" | "bye";

export const OUTCOME_LABELS: Record<Outcome, string> = {
  win: "Won",
  loss: "Lost",
  draw: "Draw",
  bye: "No opponent",
};

export interface DuelView {
  slot: number;
  left: WarResultEntry | null;
  right: WarResultEntry | null;
  winner: "left" | "right" | null;
  /** A drawing was missing or didn't count, so the votes didn't decide. */
  isWalkover: boolean;
}

export interface MatchView {
  id: number;
  left: WarClan | null;
  right: WarClan | null;
  isBye: boolean;
  winner: "left" | "right" | null;
  /** Duels won on each side. */
  score: [number, number];
  duels: DuelView[];
}

const sideOf = (result: string, isSwapped: boolean): "left" | "right" | null =>
  result === "a" || result === "b" ? ((result === "a") !== isSwapped ? "left" : "right") : null;

function duelView(duel: WarDuel, isSwapped: boolean): DuelView {
  return {
    slot: duel.slot,
    left: isSwapped ? duel.entry_b : duel.entry_a,
    right: isSwapped ? duel.entry_a : duel.entry_b,
    winner: sideOf(duel.result, isSwapped),
    isWalkover: duel.is_walkover,
  };
}

/** A match with its sides in reading order: on a clan's own page that clan comes first. */
export function matchView(match: WarResultMatch, firstSlug?: string): MatchView {
  const isSwapped = firstSlug !== undefined && match.clan_b?.slug === firstSlug;
  const duels = match.duels.map((duel) => duelView(duel, isSwapped));
  const won = (side: "left" | "right") => duels.filter((duel) => duel.winner === side).length;
  return {
    id: match.id,
    left: isSwapped ? match.clan_b : match.clan_a,
    right: isSwapped ? match.clan_a : match.clan_b,
    isBye: match.is_bye,
    winner: sideOf(match.result, isSwapped),
    score: [won("left"), won("right")],
    duels,
  };
}

/** The last war's match on a clan's page, or null when it didn't take part. */
export function lastMatchOf(results: WarResults, slug: string): MatchView | null {
  const match = matchOf(results.matches, slug);
  return match && matchView(match, slug);
}

/** Who won, in words. Hidden and disbanded clans have no name. */
export function matchOutcomeText(match: MatchView): string {
  const name = (clan: WarClan | null) => clan?.name ?? "A clan that is gone";
  if (match.isBye) return `${name(match.left ?? match.right)} had no opponent`;
  if (!match.winner) return "A draw";
  return `${name(match[match.winner])} won`;
}
