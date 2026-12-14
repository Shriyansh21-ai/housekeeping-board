// Typed fetch wrapper. Every failure becomes an ApiError with a stable `code` and
// a human `message`, so the UI never has to parse raw responses or guess.
//
//   - network failure            -> code "network"
//   - 5xx or non-JSON response   -> code "server"
//   - a 4xx with {error,message} -> code = error, message = message (server-authored)
//
// AbortError is re-thrown unchanged so callers can cancel a request and ignore it.

import type {
  Cleaner,
  GuestRequestCreate,
  GuestRequestOut,
  GuestRequestStatus,
  ResolveRequest,
  RoomDetail,
  RoomOut,
  TaskPatch,
} from "./types";

export class ApiError extends Error {
  readonly code: string;
  /** HTTP status, or null when the request never reached the server. */
  readonly status: number | null;

  constructor(code: string, message: string, status: number | null) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

const NETWORK_MESSAGE =
  "Can't reach the server. Check your connection and try again.";
const SERVER_MESSAGE = "The server had a problem. Please try again.";

interface ErrorBody {
  error: string;
  message: string;
}

function isErrorBody(value: unknown): value is ErrorBody {
  return (
    typeof value === "object" &&
    value !== null &&
    typeof (value as Record<string, unknown>).error === "string" &&
    typeof (value as Record<string, unknown>).message === "string"
  );
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  signal?: AbortSignal;
}

export async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { method = "GET", body, signal } = options;

  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (err) {
    // A deliberate cancellation is not a failure — let the caller ignore it.
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError("network", NETWORK_MESSAGE, null);
  }

  const text = await response.text();
  let data: unknown = undefined;
  if (text.length > 0) {
    try {
      data = JSON.parse(text);
    } catch {
      data = undefined; // non-JSON body
    }
  }

  if (!response.ok) {
    if (response.status >= 500) {
      const message = isErrorBody(data) ? data.message : SERVER_MESSAGE;
      throw new ApiError("server", message, response.status);
    }
    if (isErrorBody(data)) {
      throw new ApiError(data.error, data.message, response.status);
    }
    throw new ApiError("server", SERVER_MESSAGE, response.status);
  }

  // A 2xx with a body we couldn't parse is still a server problem.
  if (text.length > 0 && data === undefined) {
    throw new ApiError("server", SERVER_MESSAGE, response.status);
  }
  return data as T;
}

// --- endpoint wrappers -----------------------------------------------------

export function getRooms(signal?: AbortSignal): Promise<RoomOut[]> {
  return request<RoomOut[]>("/api/rooms", { signal });
}

export function getRoom(number: string, signal?: AbortSignal): Promise<RoomDetail> {
  return request<RoomDetail>(`/api/rooms/${encodeURIComponent(number)}`, { signal });
}

export function checkoutRoom(number: string): Promise<RoomOut> {
  return request<RoomOut>(`/api/rooms/${encodeURIComponent(number)}/checkout`, {
    method: "POST",
  });
}

export function checkinRoom(number: string): Promise<RoomOut> {
  return request<RoomOut>(`/api/rooms/${encodeURIComponent(number)}/checkin`, {
    method: "POST",
  });
}

export function getCleaners(signal?: AbortSignal): Promise<Cleaner[]> {
  return request<Cleaner[]>("/api/cleaners", { signal });
}

export function patchTask(taskId: number, patch: TaskPatch): Promise<RoomOut> {
  return request<RoomOut>(`/api/tasks/${taskId}`, { method: "PATCH", body: patch });
}

export function createGuestRequest(
  body: GuestRequestCreate,
): Promise<GuestRequestOut> {
  return request<GuestRequestOut>("/api/guest-requests", { method: "POST", body });
}

export function listGuestRequests(
  status: GuestRequestStatus,
  signal?: AbortSignal,
): Promise<GuestRequestOut[]> {
  return request<GuestRequestOut[]>(
    `/api/guest-requests?status=${encodeURIComponent(status)}`,
    { signal },
  );
}

export function resolveGuestRequest(
  id: number,
  body: ResolveRequest,
): Promise<GuestRequestOut> {
  return request<GuestRequestOut>(`/api/guest-requests/${id}/resolve`, {
    method: "POST",
    body,
  });
}

export function dismissGuestRequest(id: number): Promise<GuestRequestOut> {
  return request<GuestRequestOut>(`/api/guest-requests/${id}/dismiss`, {
    method: "POST",
  });
}
