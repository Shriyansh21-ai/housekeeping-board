import { describe, expect, it } from "vitest";
import type { RoomOut, RoomStatus } from "../api/types";
import { groupRoomsByStatus, roomActions } from "./status";

function room(number: string, status: RoomStatus): RoomOut {
  return {
    number,
    floor: 1,
    status,
    skip_cleaning_today: false,
    arrival_today: false,
    open_tasks: [],
  };
}

describe("roomActions", () => {
  it("offers the right action for each status", () => {
    expect(roomActions("occupied")).toEqual({
      canCheckout: true,
      canClean: false,
      canCheckin: false,
    });
    expect(roomActions("dirty")).toEqual({
      canCheckout: false,
      canClean: true,
      canCheckin: false,
    });
    expect(roomActions("ready")).toEqual({
      canCheckout: false,
      canClean: false,
      canCheckin: true,
    });
  });
});

describe("groupRoomsByStatus", () => {
  it("keeps the server's order within each status group", () => {
    const rooms = [
      room("104", "dirty"),
      room("101", "occupied"),
      room("106", "dirty"),
      room("109", "ready"),
      room("102", "occupied"),
      room("105", "dirty"),
    ];
    const groups = groupRoomsByStatus(rooms);
    expect(groups.dirty.map((r) => r.number)).toEqual(["104", "106", "105"]);
    expect(groups.occupied.map((r) => r.number)).toEqual(["101", "102"]);
    expect(groups.ready.map((r) => r.number)).toEqual(["109"]);
  });
});
