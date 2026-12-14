// Pure helpers for the board's status model. No React, no I/O — easy to unit test.

import type { RoomOut, RoomStatus } from "../api/types";

// The order the board shows groups in: dirty first (the work), then occupied, then ready.
export const STATUS_ORDER: readonly RoomStatus[] = ["dirty", "occupied", "ready"];

export const STATUS_LABEL: Record<RoomStatus, string> = {
  occupied: "Occupied",
  dirty: "Dirty",
  ready: "Ready",
};

export type RoomGroups = Record<RoomStatus, RoomOut[]>;

/** Split rooms into status groups, preserving the server's order within each
 *  group (the server already puts arrival_today first). Never re-sorts. */
export function groupRoomsByStatus(rooms: readonly RoomOut[]): RoomGroups {
  const groups: RoomGroups = { dirty: [], occupied: [], ready: [] };
  for (const room of rooms) {
    groups[room.status].push(room);
  }
  return groups;
}

/** Which actions the RoomSheet should offer for a room in this status. */
export interface RoomActions {
  canCheckout: boolean;
  canCheckin: boolean;
  canClean: boolean;
}

export function roomActions(status: RoomStatus): RoomActions {
  return {
    canCheckout: status === "occupied",
    canClean: status === "dirty",
    canCheckin: status === "ready",
  };
}

/** The open cleaning task for a dirty room (the one "Mark cleaned" completes). */
export function cleaningTask(room: RoomOut) {
  return room.open_tasks.find((t) => t.type === "cleaning") ?? null;
}

/** Open guest-request tasks (towels etc.) — each gets its own "Done" button. */
export function requestTasks(room: RoomOut) {
  return room.open_tasks.filter((t) => t.type === "request");
}

/** One-line board summary, e.g. "4 dirty · 2 arriving today". */
export function boardSummary(rooms: readonly RoomOut[]): string {
  const dirty = rooms.filter((r) => r.status === "dirty").length;
  const arriving = rooms.filter((r) => r.arrival_today).length;
  const parts = [`${dirty} dirty`];
  if (arriving > 0) parts.push(`${arriving} arriving today`);
  return parts.join(" · ");
}
