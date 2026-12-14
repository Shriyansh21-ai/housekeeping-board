import { describe, expect, it } from "vitest";
import type { GuestRequestOut } from "../api/types";
import { guestResult } from "./guestResult";

function base(overrides: Partial<GuestRequestOut>): GuestRequestOut {
  return {
    id: 1,
    room_number: "103",
    raw_text: "please bring towels and skip cleaning",
    status: "processed",
    items: [],
    error: null,
    created_at: "2026-12-14T10:00:00Z",
    created_tasks: [],
    ...overrides,
  };
}

describe("guestResult", () => {
  it("lists exactly what was understood for a processed request", () => {
    const result = guestResult(
      base({
        status: "processed",
        items: [
          { kind: "task", title: "Bring extra towels" },
          { kind: "skip_cleaning", title: "skip" },
        ],
      }),
    );
    expect(result.kind).toBe("processed");
    if (result.kind === "processed") {
      expect(result.summary).toEqual(["Bring extra towels", "We'll skip cleaning today"]);
    }
  });

  it("never exposes the staff-facing error on a needs_review outcome", () => {
    const result = guestResult(
      base({
        status: "needs_review",
        room_number: null,
        items: [],
        error: "Room '999' does not exist",
      }),
    );
    expect(result.kind).toBe("review");
    // The guest must never see the cause — assert the error text is nowhere in the result.
    expect(JSON.stringify(result)).not.toContain("999");
    expect(JSON.stringify(result)).not.toContain("does not exist");
  });
});
