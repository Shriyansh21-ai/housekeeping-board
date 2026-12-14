import { afterEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { RoomOut } from "../api/types";

// Mock only getRooms; keep the real ApiError so the hook's error handling is intact.
vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return { ...actual, getRooms: vi.fn() };
});

import { getRooms } from "../api/client";
import { useRooms } from "./useRooms";

const getRoomsMock = vi.mocked(getRooms);

function room(status: RoomOut["status"]): RoomOut {
  return {
    number: "104",
    floor: 1,
    status,
    skip_cleaning_today: false,
    arrival_today: false,
    open_tasks: [],
  };
}

afterEach(() => {
  getRoomsMock.mockReset();
});

describe("useRooms stale-refetch guard", () => {
  it("does not let an in-flight refetch overwrite a newer mutation result", async () => {
    // Each getRooms() call parks a resolver so the test controls timing.
    const resolvers: ((rooms: RoomOut[]) => void)[] = [];
    getRoomsMock.mockImplementation(
      () => new Promise<RoomOut[]>((resolve) => resolvers.push(resolve)),
    );

    const { result } = renderHook(() => useRooms());

    // 1. Initial load resolves with a dirty room.
    await act(async () => {
      resolvers[0]([room("dirty")]);
    });
    await waitFor(() => expect(result.current.rooms).not.toBeNull());
    expect(result.current.rooms?.[0].status).toBe("dirty");

    // 2. A refetch starts (before any mutation)...
    act(() => {
      result.current.refetch();
    });
    // 3. ...then a mutation completes and updates the room to ready.
    act(() => {
      result.current.applyRoom(room("ready"));
    });
    expect(result.current.rooms?.[0].status).toBe("ready");

    // 4. The stale refetch (started at step 2) now resolves with old data.
    await act(async () => {
      resolvers[1]([room("dirty")]);
    });

    // The newer mutation must win — the stale response is ignored.
    expect(result.current.rooms?.[0].status).toBe("ready");
  });
});
