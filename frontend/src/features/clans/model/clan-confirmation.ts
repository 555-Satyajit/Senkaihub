export const BAN_REASON_MAX = 200;

/** A question asked before something that can't be undone, or that shows what was hidden. */
export interface ClanConfirmation {
  title: string;
  text: string;
  confirmLabel: string;
  /** Nothing is lost by it, so the button isn't red. */
  isHarmless?: boolean;
  /** An optional line to send along, such as the reason for a ban. */
  note?: { label: string; maxLength: number };
  /** The button only works once exactly this has been typed. */
  mustType?: string;
  /** Gets the typed text. Resolves to true once the dialog can close. */
  onConfirm: (text: string) => Promise<boolean>;
}

/** Asked from the member list and from the danger zone. */
export function transferConfirmation(
  memberName: string,
  clanName: string,
  onConfirm: () => Promise<boolean>,
): ClanConfirmation {
  return {
    title: `Hand ${clanName} to ${memberName}?`,
    text: "They become the leader and you step down. Only they can hand it back.",
    confirmLabel: "Hand over",
    onConfirm,
  };
}
