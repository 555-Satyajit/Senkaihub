import type { War, WarEntry, WarResultEntry, WarResultMatch, WarStanding } from "./war";

export const clan = (slug: string) => ({
  slug,
  name: slug[0].toUpperCase() + slug.slice(1),
  tag: slug.slice(0, 3).toUpperCase(),
  crest_url: "",
});

export const war = (fields: Partial<War> = {}): War => ({
  id: 1,
  season: 1,
  number: 2,
  theme: { title: "Rain", description: "" },
  status: "registration",
  starts_at: "2027-01-04T00:00:00Z",
  registration_closes_at: "2027-01-05T00:00:00Z",
  submissions_close_at: "2027-01-08T00:00:00Z",
  voting_closes_at: "2027-01-10T00:00:00Z",
  results_at: "2027-01-11T00:00:00Z",
  server_time: "2027-01-04T12:00:00Z",
  matches: [],
  viewer: null,
  ...fields,
});

export const match = { id: 5, clan_a: clan("alpha"), clan_b: clan("beta"), is_bye: false, result: null };

export const viewer = (fields: Partial<NonNullable<War["viewer"]>> = {}) => ({
  clan_slug: "alpha",
  registered: false,
  match_id: null,
  has_bye: false,
  can_manage: false,
  can_register: false,
  can_withdraw: false,
  can_submit: false,
  can_set_lineup: false,
  ...fields,
});

export const entry = (id: number, slot: number | null = null): WarEntry => ({
  id,
  artist: { username: `artist${id}`, display_name: "", avatar_url: "" },
  is_mine: false,
  post_id: `p${id}`,
  title: `Art ${id}`,
  caption: "",
  image_url: "",
  thumbnail_url: "",
  blur_data_url: "",
  slot,
  created_at: "2027-01-05T00:00:00Z",
});

export const resultEntry = (votes: number): WarResultEntry => ({
  votes,
  artist: null,
  private_creator: false,
  post: null,
});

export const resultMatch = (fields: Partial<WarResultMatch> = {}): WarResultMatch => ({
  ...match,
  result: "a",
  duels: [],
  ...fields,
});

export const standing = (rank: number, slug: string | null): WarStanding => ({
  rank,
  clan: slug ? clan(slug) : null,
  vp: 10 - rank,
  wins: 1,
  draws: 0,
  losses: 0,
  byes: 0,
  duels_won: 2,
});
