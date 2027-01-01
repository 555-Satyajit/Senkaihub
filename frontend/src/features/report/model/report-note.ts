import { z } from "zod";

export const NOTE_MAX_LENGTH = 500;

/** Mirrors the server's limit, which checks it again. */
export const reportNote = z
  .string()
  .trim()
  .max(NOTE_MAX_LENGTH, `Keep the note to ${NOTE_MAX_LENGTH} characters.`);
