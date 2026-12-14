// Maps a GuestRequestOut (the response to a guest submission) into what the GUEST
// is allowed to see. Critical rule: the staff-facing `error` field is NEVER
// exposed to a guest; every needs_review outcome shows the same friendly message.

import type { GuestRequestOut } from "../api/types";

export interface GuestResultProcessed {
  kind: "processed";
  message: string;
  summary: string[];
}

export interface GuestResultReview {
  kind: "review";
  message: string;
}

export type GuestResult = GuestResultProcessed | GuestResultReview;

const PROCESSED_MESSAGE = "Thanks, we've passed this to housekeeping.";
const REVIEW_MESSAGE =
  "Thanks, we've received your request. A member of our team will take it from here.";

export function guestResult(response: GuestRequestOut): GuestResult {
  if (response.status === "processed") {
    const summary = response.items.map((item) =>
      item.kind === "skip_cleaning" ? "We'll skip cleaning today" : item.title,
    );
    return { kind: "processed", message: PROCESSED_MESSAGE, summary };
  }
  // needs_review (and any other non-processed outcome): identical, cause never shown.
  return { kind: "review", message: REVIEW_MESSAGE };
}
