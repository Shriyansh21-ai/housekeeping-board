// Mirrors backend/app/schemas.py exactly. Field names and unions are copied from
// the real response models — do not drift from the server shapes.

export type RoomStatus = "occupied" | "dirty" | "ready";
export type TaskType = "cleaning" | "request";
export type TaskStatus = "open" | "done";
export type TaskSource = "checkout" | "guest_request";
export type GuestRequestStatus = "processed" | "needs_review" | "dismissed";
export type ItemKind = "task" | "skip_cleaning";

export interface Item {
  kind: ItemKind;
  title: string;
}

export interface Cleaner {
  id: number;
  name: string;
}

export interface TaskOut {
  id: number;
  room_number: string;
  type: TaskType;
  title: string;
  status: TaskStatus;
  source: TaskSource;
  assigned_cleaner: Cleaner | null;
  created_at: string;
  completed_at: string | null;
  guest_request_id: number | null;
}

export interface RoomOut {
  number: string;
  floor: number;
  status: RoomStatus;
  skip_cleaning_today: boolean;
  arrival_today: boolean;
  open_tasks: TaskOut[];
}

export interface RoomDetail extends RoomOut {
  recent_tasks: TaskOut[];
  guest_requests: GuestRequestOut[];
}

export interface GuestRequestOut {
  id: number;
  room_number: string | null;
  raw_text: string;
  status: GuestRequestStatus;
  items: Item[];
  error: string | null;
  created_at: string;
  created_tasks: TaskOut[];
}

// Request bodies.
export interface GuestRequestCreate {
  room_number: string;
  text: string;
}

export interface TaskPatch {
  assigned_cleaner_id?: number | null;
  status?: "done";
}

export interface ResolveRequest {
  room_number?: string;
  items: Item[];
}
