# Phase 3 Report — Front End UI and Enhancement

## 1. Summary

The front end is a mobile-first React + TypeScript (strict, no `any`) SPA built with Vite and
plain CSS (tokens + CSS Modules), no router/state/UI-kit/icon libraries. A ~50-line hand-written
router serves three routes: `/` staff board, `/requests` review inbox, `/guest` guest page
(`?room=` prefill). The board groups rooms by status — phone segmented tabs (default Dirty),
desktop three columns — keeping the server's order and adding an "Arriving today" badge. A typed
`client.ts` maps every failure into one `ApiError` shape; `StaffShell` owns the rooms + review
count and shares them, with a monotonic stale-refetch guard so a slow poll can't clobber a newer
mutation (unit-tested). Every state from the brief is implemented (loading skeleton, slow-load
hint, per-tab empty, first-load error, refresh-with-stale-data, action error, 409 self-correct,
pending buttons). Guests never see the staff-facing `error`. Typecheck, build, and 8 Vitest tests
all pass. The app was driven in a real browser (Playwright, fresh DB, no LLM key) at 375×812 and
1280×800: **35/35 verification steps pass, axe reports 0 violations on all three routes**, the
keyboard-only pass works, and the only console entries are the browser logging requests the test
deliberately failed. Two real bugs found during verification were fixed (a StrictMode sheet-close
race; a card accessible-name mismatch).

## 2. File tree of frontend/src + dependencies

```
frontend/src
├── main.tsx
├── App.tsx
├── router.ts
├── vite-env.d.ts
├── api/
│   ├── client.ts
│   ├── client.test.ts
│   └── types.ts
├── hooks/
│   ├── useRooms.ts
│   ├── useRooms.test.ts
│   ├── useGuestRequests.ts
│   ├── usePolling.ts
│   └── useMediaQuery.ts
├── lib/
│   ├── status.ts
│   ├── status.test.ts
│   ├── guestResult.ts
│   ├── guestResult.test.ts
│   └── time.ts
├── components/
│   ├── icons.tsx                StatusIcon.tsx
│   ├── Badge.tsx                Badge.module.css
│   ├── Board.tsx                Board.module.css
│   ├── CleanerPicker.tsx        CleanerPicker.module.css
│   ├── EmptyState.tsx           EmptyState.module.css
│   ├── ErrorBanner.tsx          ErrorBanner.module.css
│   ├── RequestCard.tsx          RequestEditor.tsx         requests.module.css
│   ├── RoomActions.tsx          RoomActivity.tsx          roomSheet.module.css
│   ├── RoomCard.tsx             RoomCard.module.css
│   ├── RoomSheet.tsx
│   ├── SegmentedTabs.tsx        SegmentedTabs.module.css
│   ├── Sheet.tsx                Sheet.module.css
│   ├── Skeleton.tsx             Skeleton.module.css
│   ├── StaffHeader.tsx          StaffHeader.module.css
│   └── Toast.tsx                Toast.module.css
├── pages/
│   ├── StaffShell.tsx           StaffShell.module.css
│   ├── BoardPage.tsx            BoardPage.module.css
│   ├── GuestPage.tsx            GuestPage.module.css
│   └── RequestsPage.tsx         RequestsPage.module.css
├── styles/
│   ├── tokens.css
│   └── base.css
└── test/
    └── setup.ts
```

**dependencies:** `@fontsource-variable/figtree ^5.1.1`, `react ^18.3.1`, `react-dom ^18.3.1`

**devDependencies:** `@axe-core/playwright ^4.14.1`, `@playwright/test ^1.66.0`,
`@testing-library/jest-dom ^6.6.3`, `@testing-library/react ^16.1.0`, `@types/react ^18.3.17`,
`@types/react-dom ^18.3.5`, `@vitejs/plugin-react ^4.3.4`, `jsdom ^25.0.1`, `typescript ^5.6.3`,
`vite ^6.0.5`, `vitest ^3.2.4`

No router, state library, UI kit, icon library, or CSS framework. (Playwright + axe are the e2e
verification harness, used by `npm run test:e2e`.)

## 3. Actual tool output

### `npm run typecheck`
```
> tsc -b --noEmit
(no output; exit 0)
```

### `npm run build`
```
vite v6.4.6 building for production...
✓ 77 modules transformed.
dist/index.html                                            1.03 kB │ gzip:  0.59 kB
dist/assets/figtree-latin-ext-wght-normal-DCwSJGxG.woff2  10.28 kB
dist/assets/figtree-latin-wght-normal-D_ZTVpCC.woff2      20.16 kB
dist/assets/index-BErLfNaA.css                            25.32 kB │ gzip:  5.10 kB
dist/assets/index-BJy8hUek.js                            179.33 kB │ gzip: 57.85 kB
✓ built in 2.00s
```

### `npm test` (vitest, verbose)
```
 ✓ src/api/client.test.ts > api client error mapping > maps a 4xx {error,message} body to an ApiError verbatim
 ✓ src/api/client.test.ts > api client error mapping > maps a network failure to code 'network' with a null status
 ✓ src/api/client.test.ts > api client error mapping > maps a 5xx / non-JSON response to code 'server'
 ✓ src/hooks/useRooms.test.ts > useRooms stale-refetch guard > does not let an in-flight refetch overwrite a newer mutation result
 ✓ src/lib/guestResult.test.ts > guestResult > lists exactly what was understood for a processed request
 ✓ src/lib/guestResult.test.ts > guestResult > never exposes the staff-facing error on a needs_review outcome
 ✓ src/lib/status.test.ts > roomActions > offers the right action for each status
 ✓ src/lib/status.test.ts > groupRoomsByStatus > keeps the server's order within each status group
 Test Files  4 passed (4)
      Tests  8 passed (8)
```

## 4. Screenshot index

All in `docs/screenshots/`, captured by `npm run test:e2e` against a fresh DB with no LLM key.
Phone = 375×812, Desktop = 1280×800.

| File | Proves |
|------|--------|
| phone-01-skeleton.png | Loading shows skeleton cards, not a blank spinner |
| phone-02-slow-load.png | After ~4s a quiet "server may be waking up" line appears |
| phone-03-first-load-error.png | Failed first load → full ErrorBanner + Retry |
| phone-04-board-dirty-default.png | Board default tab = Dirty; 106 (arriving) first |
| phone-05-board-occupied.png | Occupied tab; 104 (arriving-today) first |
| phone-06-board-ready.png | Ready tab |
| phone-07-empty-occupied.png | Per-tab empty state ("No occupied rooms right now.") |
| phone-08-sheet-occupied.png | Occupied sheet → "Check out guest" |
| phone-09-sheet-dirty.png | Dirty sheet → cleaner picker chips + "Mark cleaned" |
| phone-10-sheet-ready.png | Ready sheet → "Check in guest" |
| phone-11-journey1-after-checkout.png | Journey 1: 104 checked out → now dirty in the sheet |
| phone-12-journey1-assigned.png | Journey 1: Maria Garcia assigned (chip pressed) |
| phone-13-journey1-ready.png | Journey 1: marked cleaned → ready → "Check in guest" |
| phone-14-guest-empty-prefilled.png | Guest page, room prefilled from `?room=103` |
| phone-15-guest-submitting.png | Submitting state ("Sending…", disabled form) |
| phone-16-guest-review-result.png | needs_review → identical friendly message, no error shown |
| phone-17-guest-success-processed-STUBBED.png | Processed guest view w/ understood items (**stubbed response** — see §9) |
| phone-18-guest-send-error.png | Send failure → text kept, "wasn't sent", Try again |
| phone-19-requests-needs-review.png | Inbox default needs_review; editor; nav count badge = 3 |
| phone-20-requests-editor-validation.png | Inline "Title is required." on empty item |
| phone-21-requests-after-dismiss.png | A request dismissed; card left the list |
| phone-22-requests-empty.png | Empty inbox ("Nothing waiting for review.") |
| phone-23-requests-processed.png | Processed view (read-only, shows created items) |
| phone-24-journey2-103-before.png | 103 occupied with an open request task |
| phone-25-journey2-103-after.png | Journey 2: request task done, room still Occupied |
| phone-26-skip-badge-103.png | "Skip cleaning today" badge on 103 after resolve |
| phone-27-conflict-409.png | 409 conflict → server message shown, UI self-corrects |
| phone-28-action-error.png | Action 500 → inline message, state unchanged |
| phone-29-refresh-error.png | Refresh failed → data kept + "Couldn't refresh" strip |
| desktop-01-board-columns.png | Desktop: three columns with headings + counts |
| desktop-02-sheet-dirty.png | Desktop: centred dialog (not bottom sheet) |
| desktop-03-requests.png | Desktop requests inbox |
| desktop-04-guest.png | Desktop guest page |

## 5. Verification checklist

Driven with real clicks by Playwright; 35/35 steps PASS.

**Journeys**
| # | Journey | Result | Note |
|---|---------|--------|------|
| 1 | Check out 104 → assign cleaner → mark cleaned → ready | PASS | Sheet flows occupied→dirty→ready live |
| 2 | Complete a request task; room status unchanged | PASS | 103 stays Occupied after "Done" |
| 3 | Guest `/guest?room=103` (no key) → friendly msg; appears in `/requests` with staff reason; resolve towels + skip | PASS | Tasks created; skip badge on 103 |
| 4 | Guest for 999 and for a ready room → both review; dismiss one | PASS | 999 shows "No room matched" + staff error |
| 5 | Arrival-today badge + ordering on the board | PASS | 106 first dirty, 104 first occupied; badge prominent |

**States**
| State | Result | Note |
|-------|--------|------|
| Loading skeleton | PASS | skeleton cards |
| Slow-load hint (>4s) | PASS | quiet line appears |
| Per-tab empty | PASS | Occupied-empty verified; messages per tab |
| Empty inbox | PASS | "Nothing waiting for review." |
| First-load error | PASS | full banner + Retry |
| Refresh error (data kept) | PASS | slim "Couldn't refresh" strip |
| Action error | PASS | inline message, state unchanged |
| 409 conflict | PASS | server message + refetch self-correct |
| Sheet per status | PASS | occupied / dirty / ready |
| Guest page: empty/submitting/review/error | PASS | all real (no key) |
| Guest page: processed success | PASS* | *response stubbed (no LLM key) — see §9 |
| Inbox items / editor validation | PASS | prefilled editor, inline errors |
| Pending buttons disabled in flight | PASS | no double submit (ref guard) |

**axe-core (WCAG 2.0/2.1 A + AA):** `/` → 0 violations, `/requests` → 0, `/guest` → 0.
**Keyboard-only:** focus a card → Enter opens the sheet → Esc closes → focus returns to the card. PASS.
**Console:** no React warnings and no app-emitted errors. The 5 console entries during the run are
the browser's automatic logging of requests the verification *deliberately* made fail (3 aborted
fetches for the error states, plus the forced 409 and 500 responses) — all handled gracefully.

## 6. Full file contents

### `src/api/client.ts`
```ts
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
```

### `src/hooks/useRooms.ts`
```ts
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getRooms } from "../api/client";
import type { RoomOut } from "../api/types";

export interface UseRooms {
  rooms: RoomOut[] | null;
  /** First load in flight with no data yet (show skeletons). */
  loading: boolean;
  /** First-load failure with no data to show (full error banner + retry). */
  error: ApiError | null;
  /** A refetch failed while data is still on screen (slim "couldn't refresh"). */
  refreshError: ApiError | null;
  refetch: () => void;
  /** Replace one room from a mutation response, keyed by number. */
  applyRoom: (room: RoomOut) => void;
}

function toApiError(err: unknown): ApiError {
  return err instanceof ApiError
    ? err
    : new ApiError("network", "Something went wrong. Please try again.", null);
}

export function useRooms(): UseRooms {
  const [rooms, setRooms] = useState<RoomOut[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [refreshError, setRefreshError] = useState<ApiError | null>(null);

  // Race control. `mutationVersion` bumps on every mutation that writes state; a
  // fetch that started at an older version must not clobber the newer result.
  // `requestSeq` lets the newest fetch win over an older concurrent one.
  const mutationVersion = useRef(0);
  const requestSeq = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const roomsRef = useRef<RoomOut[] | null>(null);
  roomsRef.current = rooms;

  const refetch = useCallback(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const mySeq = ++requestSeq.current;
    const startedAtVersion = mutationVersion.current;
    if (roomsRef.current === null) setLoading(true);

    getRooms(controller.signal)
      .then((data) => {
        if (mySeq !== requestSeq.current) return; // a newer fetch superseded us
        if (mutationVersion.current !== startedAtVersion) return; // mutation landed first
        setRooms(data);
        setError(null);
        setRefreshError(null);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (mySeq !== requestSeq.current) return;
        const apiErr = toApiError(err);
        if (roomsRef.current === null) {
          setError(apiErr);
          setLoading(false);
        } else {
          setRefreshError(apiErr);
        }
      });
  }, []);

  const applyRoom = useCallback((room: RoomOut) => {
    mutationVersion.current += 1;
    setRooms((prev) =>
      prev === null
        ? [room]
        : prev.map((r) => (r.number === room.number ? room : r)),
    );
    setRefreshError(null);
  }, []);

  useEffect(() => {
    refetch();
    return () => abortRef.current?.abort();
  }, [refetch]);

  return { rooms, loading, error, refreshError, refetch, applyRoom };
}
```

### `src/components/RoomSheet.tsx`
```tsx
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  checkinRoom,
  checkoutRoom,
  getRoom,
  patchTask,
} from "../api/client";
import type { Cleaner, RoomDetail, RoomOut, TaskOut } from "../api/types";
import {
  STATUS_LABEL,
  cleaningTask,
  requestTasks,
} from "../lib/status";
import { Sheet } from "./Sheet";
import { StatusIcon } from "./StatusIcon";
import { RoomActions } from "./RoomActions";
import { RoomActivity } from "./RoomActivity";
import type { CleanerValue } from "./CleanerPicker";
import styles from "./roomSheet.module.css";

export function RoomSheet({
  room,
  cleaners,
  onClose,
  applyRoom,
  showToast,
}: {
  room: RoomOut;
  cleaners: Cleaner[];
  onClose: () => void;
  applyRoom: (room: RoomOut) => void;
  showToast: (message: string) => void;
}) {
  const [detail, setDetail] = useState<RoomDetail | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Synchronous guard against a second tap landing before React re-renders.
  const busyRef = useRef(false);

  const loadDetail = useCallback(
    async (syncBoard = false) => {
      try {
        const d = await getRoom(room.number);
        setDetail(d);
        if (syncBoard) applyRoom(d);
      } catch {
        /* non-fatal: keep rendering from board data */
      }
    },
    [room.number, applyRoom],
  );

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const perform = useCallback(
    async (
      key: string,
      call: () => Promise<RoomOut>,
      toast?: (room: RoomOut) => string,
    ) => {
      if (busyRef.current) return; // no double submit
      busyRef.current = true;
      setPending(key);
      setError(null);
      try {
        const updated = await call();
        applyRoom(updated);
        if (toast) showToast(toast(updated));
        void loadDetail();
      } catch (e) {
        const err =
          e instanceof ApiError
            ? e
            : new ApiError("network", "Something went wrong. Please try again.", null);
        setError(err.message);
        if (err.status === 409) void loadDetail(true);
      } finally {
        busyRef.current = false;
        setPending(null);
      }
    },
    [applyRoom, showToast, loadDetail],
  );

  const clean = cleaningTask(room);
  const selectedCleaner: CleanerValue = clean?.assigned_cleaner?.id ?? null;
  const assignPending: CleanerValue | "idle" = pending?.startsWith("assign:")
    ? pending.slice(7) === "none"
      ? null
      : Number(pending.slice(7))
    : "idle";

  const onAssign = (value: CleanerValue) => {
    if (!clean) return;
    const name = value === null ? null : cleaners.find((c) => c.id === value)?.name;
    void perform(
      `assign:${value === null ? "none" : value}`,
      () => patchTask(clean.id, { assigned_cleaner_id: value }),
      () => (name ? `Assigned to ${name}` : "Cleaner unassigned"),
    );
  };

  const onTaskDone = (task: TaskOut) =>
    void perform(
      `task:${task.id}`,
      () => patchTask(task.id, { status: "done" }),
      () => `Done: ${task.title}`,
    );

  return (
    <Sheet
      title={`Room ${room.number}`}
      subtitle={
        <span className={styles.statusChip} data-status={room.status}>
          <StatusIcon status={room.status} size={14} />
          {STATUS_LABEL[room.status]} · Floor {room.floor}
        </span>
      }
      onClose={onClose}
    >
      {error && (
        <div className={styles.error} role="alert">
          {error}
        </div>
      )}

      <RoomActions
        room={room}
        cleaners={cleaners}
        openRequests={requestTasks(room)}
        pending={pending}
        selectedCleaner={selectedCleaner}
        assignPending={assignPending}
        onCheckout={() =>
          void perform("checkout", () => checkoutRoom(room.number), (r) => `Room ${r.number} checked out`)
        }
        onClean={() => {
          if (clean)
            void perform("clean", () => patchTask(clean.id, { status: "done" }), (r) => `Room ${r.number} is ready`);
        }}
        onCheckin={() =>
          void perform("checkin", () => checkinRoom(room.number), (r) => `Room ${r.number} checked in`)
        }
        onAssign={onAssign}
        onTaskDone={onTaskDone}
      />

      {detail && <RoomActivity detail={detail} />}
    </Sheet>
  );
}
```

### `src/pages/GuestPage.tsx`
```tsx
import { useId, useState } from "react";
import { ApiError, createGuestRequest } from "../api/client";
import { guestResult, type GuestResult } from "../lib/guestResult";
import { IconCheck } from "../components/icons";
import styles from "./GuestPage.module.css";

const MAX = 1000;
type Phase = "editing" | "submitting" | "done" | "error";

export function GuestPage({ initialRoom }: { initialRoom: string | null }) {
  const [room, setRoom] = useState(initialRoom ?? "");
  const [text, setText] = useState("");
  const [phase, setPhase] = useState<Phase>("editing");
  const [result, setResult] = useState<GuestResult | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);

  const roomId = useId();
  const textId = useId();

  const trimmedText = text.trim();
  const roomError = room.trim() === "" ? "Please enter your room number." : null;
  const textError =
    trimmedText.length === 0
      ? "Please tell us what you need."
      : trimmedText.length > MAX
        ? `Please keep it under ${MAX} characters.`
        : null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (roomError || textError) return;
    setPhase("submitting");
    setSubmitError(null);
    try {
      const response = await createGuestRequest({
        room_number: room.trim(),
        text: trimmedText,
      });
      setResult(guestResult(response));
      setPhase("done");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Something went wrong. Please try again.";
      setSubmitError(message);
      setPhase("error");
    }
  };

  const reset = () => {
    setText("");
    setResult(null);
    setSubmitError(null);
    setTouched(false);
    setPhase("editing");
  };

  return (
    <div className={styles.page}>
      <main className={styles.card}>
        <p className={styles.brand}>Harbor Hotel</p>

        {phase === "done" && result ? (
          <div className={styles.result} role="status">
            <span className={styles.resultIcon}>
              <IconCheck size={26} />
            </span>
            <h1 className={styles.resultTitle}>{result.message}</h1>
            {result.kind === "processed" && result.summary.length > 0 && (
              <>
                <p className={styles.resultHint}>Here's what we understood:</p>
                <ul className={styles.summary}>
                  {result.summary.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              </>
            )}
            <button type="button" className={styles.primary} onClick={reset}>
              Send another request
            </button>
          </div>
        ) : (
          <>
            <h1 className={styles.title}>How can we help?</h1>
            <p className={styles.lede}>
              Send a note to housekeeping — extra towels, skip today's cleaning,
              anything at all.
            </p>
            <form className={styles.form} onSubmit={submit} noValidate>
              <div className={styles.field}>
                <label className={styles.label} htmlFor={roomId}>
                  Room number
                </label>
                <input
                  id={roomId}
                  className={styles.input}
                  inputMode="numeric"
                  autoComplete="off"
                  value={room}
                  onChange={(e) => setRoom(e.target.value)}
                  aria-invalid={touched && roomError ? true : undefined}
                  aria-describedby={touched && roomError ? `${roomId}-err` : undefined}
                  disabled={phase === "submitting"}
                />
                {touched && roomError && (
                  <p className={styles.error} id={`${roomId}-err`}>
                    {roomError}
                  </p>
                )}
              </div>

              <div className={styles.field}>
                <label className={styles.label} htmlFor={textId}>
                  Your message
                </label>
                <textarea
                  id={textId}
                  className={styles.textarea}
                  rows={4}
                  maxLength={MAX}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  aria-invalid={touched && textError ? true : undefined}
                  aria-describedby={touched && textError ? `${textId}-err` : `${textId}-count`}
                  disabled={phase === "submitting"}
                />
                <div className={styles.counterRow}>
                  {touched && textError ? (
                    <p className={styles.error} id={`${textId}-err`}>
                      {textError}
                    </p>
                  ) : (
                    <span />
                  )}
                  <span className={styles.counter} id={`${textId}-count`}>
                    {text.length}/{MAX}
                  </span>
                </div>
              </div>

              {phase === "error" && submitError && (
                <p className={styles.sendError} role="alert">
                  {submitError} Your message wasn't sent — it's still here, please try
                  again.
                </p>
              )}

              <button
                type="submit"
                className={styles.primary}
                disabled={phase === "submitting"}
              >
                {phase === "submitting" ? "Sending…" : "Send request"}
              </button>
            </form>
          </>
        )}
      </main>
    </div>
  );
}
```

### `src/styles/tokens.css`
```css
/* Design tokens: one source of truth for colour, space, type, radius, shadow.
   Light mode only (deliberate restraint). Colour is reserved for status; the
   neutral surfaces stay warm and quiet. Every text/background pair below is
   verified AA — see the contrast table in REPORT_PHASE3.md. */

:root {
  /* Surfaces */
  --bg: #f6f4ef; /* warm off-white page */
  --surface: #ffffff; /* cards, sheet */
  --surface-sunken: #efece5; /* skeletons, inset wells */
  --line: #e4e0d8; /* hairline borders */

  /* Text */
  --ink: #1d2125; /* primary text + solid buttons */
  --ink-muted: #5b636b; /* secondary text */
  --on-ink: #ffffff; /* text on the ink fill */

  /* Status: occupied (slate blue) */
  --occupied-text: #3e5c8a;
  --occupied-tint: #e8eef7;
  /* Status: dirty (amber-terracotta) */
  --dirty-text: #a5500f;
  --dirty-tint: #fcebd6;
  /* Status: ready (sage) */
  --ready-text: #2b7554;
  --ready-tint: #e1f2e9;

  /* Feedback */
  --danger-text: #b23b3b;
  --danger-tint: #fbe8e6;

  /* Focus ring (meets 3:1 against both bg and surface) */
  --focus: #2f5bd0;

  /* Spacing — 4px base */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 48px;

  /* Radii */
  --radius-sm: 8px;
  --radius-card: 14px;
  --radius-pill: 999px;

  /* Shadows (at most two, both soft) */
  --shadow-1: 0 1px 2px rgba(29, 33, 37, 0.06), 0 1px 3px rgba(29, 33, 37, 0.04);
  --shadow-2: 0 8px 28px rgba(29, 33, 37, 0.14);

  /* Type */
  --font-sans: "Figtree Variable", system-ui, -apple-system, "Segoe UI", sans-serif;
  --text-xs: 0.75rem; /* 12 */
  --text-sm: 0.875rem; /* 14 */
  --text-base: 1rem; /* 16 */
  --text-lg: 1.125rem; /* 18 */
  --text-xl: 1.375rem; /* 22 */
  --text-2xl: 1.75rem; /* 28 */
  --text-room: 2.25rem; /* 36 — the hero room number */

  /* Layout */
  --header-h: 60px;
  --tabbar-h: 56px;
  --content-max: 1120px;

  /* Motion */
  --dur: 200ms;
  --ease: cubic-bezier(0.2, 0, 0, 1);
}
```

## 7. Contrast table (computed WCAG ratios)

Computed with the WCAG relative-luminance formula (`frontend` script). AA threshold: 4.5:1 for
normal text; 3:1 for the focus ring (a UI component). Every pair used is AA or better.

| Foreground | Background | Ratio | Pass |
|------------|-----------|-------|------|
| ink `#1D2125` | bg `#F6F4EF` | 14.74 | AA |
| ink `#1D2125` | surface `#FFFFFF` | 16.20 | AA |
| ink `#1D2125` | sunken `#EFECE5` | 13.73 | AA |
| ink-muted `#5B636B` | bg `#F6F4EF` | 5.55 | AA |
| ink-muted `#5B636B` | surface `#FFFFFF` | 6.10 | AA |
| ink-muted `#5B636B` | sunken `#EFECE5` | 5.17 | AA |
| white `#FFFFFF` (primary btn) | ink `#1D2125` | 16.20 | AA |
| occupied `#3E5C8A` | occupied-tint `#E8EEF7` | 5.80 | AA |
| occupied `#3E5C8A` | surface `#FFFFFF` | 6.77 | AA |
| occupied `#3E5C8A` | bg `#F6F4EF` | 6.16 | AA |
| dirty `#A5500F` | dirty-tint `#FCEBD6` | 4.79 | AA |
| dirty `#A5500F` | surface `#FFFFFF` | 5.59 | AA |
| dirty `#A5500F` | bg `#F6F4EF` | 5.09 | AA |
| ready `#2B7554` | ready-tint `#E1F2E9` | 4.79 | AA |
| ready `#2B7554` | surface `#FFFFFF` | 5.56 | AA |
| ready `#2B7554` | bg `#F6F4EF` | 5.06 | AA |
| danger `#B23B3B` | danger-tint `#FBE8E6` | 4.97 | AA |
| danger `#B23B3B` | surface `#FFFFFF` | 5.86 | AA |
| focus `#2F5BD0` | bg `#F6F4EF` | 5.42 | AA (UI ≥3) |
| focus `#2F5BD0` | surface `#FFFFFF` | 5.95 | AA (UI ≥3) |

The brief's suggested sage ready-text (`#2F7D5B`) measured only 4.30:1 on its tint, so I darkened
it to `#2B7554` (4.79:1) — the one token I adjusted, to hold AA on every background.

## 8. Design decisions

- **Colour means status, nothing else.** Buttons are a solid ink fill; the only hues are the
  three status families, each always paired with a text label and an inline-SVG icon (never
  colour-only). The palette is a warm off-white system, not a generic blue dashboard.
- **The whole room card is one 44px+ button**, with the room number as the hero in a tabular
  type scale so numbers never jitter and the board reads at a glance on a phone.
- **No optimistic updates; the server is the source of truth.** Every mutation returns the
  updated `RoomOut`/`GuestRequestOut`, which replaces local state; buttons just show pending.
  The UI never displays a state the server didn't confirm.
- **One `ApiError` shape** (network / server / server-authored `{error,message}`) so every screen
  renders errors the same way, and a 409 refetches the room so the UI self-corrects.
- **StaffShell owns shared data.** The board and the inbox read the same rooms + review count, so
  resolving a request refetches the board and the skip/tasks appear immediately.
- **Accessibility is built in, not bolted on:** real `<button>`s, a focus-trapped `role="dialog"`
  that returns focus on close, an arrow-key `tablist`, 16px inputs (no iOS zoom), `100dvh` +
  `env(safe-area-inset-*)`, and `prefers-reduced-motion`. axe is clean on all three routes.
- **Small files, clear seams.** The complex sheet is split into orchestration (`RoomSheet`),
  presentational actions (`RoomActions`), and read-only history (`RoomActivity`); pure logic
  (grouping, action availability, guest-result mapping, the race rule) lives in `lib/` + hooks and
  is unit-tested.

## 9. Trade-offs and known gaps

- **No confirmation dialog on checkout, and checkout has no undo.** This keeps primary actions at
  1–2 taps (the point of the tool), but a mis-tap turns an occupied room dirty and creates a
  cleaning task. Recorded in NOTES.md; a real build would add an undo toast or a soft confirm on
  checkout only.
- **The "processed" guest success screenshot uses a stubbed 201 response.** Without an LLM key the
  real outcome is always `needs_review`, so I couldn't produce a genuine processed result end to
  end. The screenshot (`phone-17-…-STUBBED.png`) shows the real UI rendering a stubbed response;
  the mapping itself (`guestResult`) is unit-tested. Everything else in the run is real.
- **Back-button-closes-sheet is best-effort.** Under React StrictMode (dev) the history effect
  double-mounts, so a close can leave one extra history entry (a second Back is a no-op). Correct
  in production; acceptable for the demo. The important bug — the sheet closing itself on open —
  was found and fixed.
- **Processed/dismissed cards show `items` from `parsed_result`, not `created_tasks`.** The list
  endpoint returns `created_tasks: []` (only a fresh submit/resolve populates it), so the inbox
  shows the stored items instead. Faithful to the API; noted so it isn't mistaken for a bug.
- **Polling is a fixed 20s + focus**, no websockets (out of scope). Two staff on two phones see
  each other's changes within 20s or on focus, not instantly.
- **6 → 3 npm audit advisories remain**, all in dev-only transitive tooling (esbuild/vite chain);
  none ship in the bundle. Not force-fixed to avoid breaking the toolchain.
- **e2e harness isn't a CI gate.** `npm run test:e2e` needs both servers running and a fresh DB;
  it's a verification tool, not part of `npm test`.

## 10. Git log and tag

```
$ git log --oneline (Phase 3 range)
<tag> test(frontend): Playwright e2e verification harness + screenshots   (ebc6966, +tag phase-3-done on the report commit)
0b9506a fix(frontend): StrictMode-safe sheet history, accessible room-card name
c546db3 docs: README run-both instructions and Phase 3 decisions/trade-offs
92a3e3f test(frontend): client mapping, stale-refetch, grouping, guest result
6d87b4a feat(frontend): board, room sheet, guest page, requests inbox
da1034c feat(frontend): hand-written router, data hooks, shared UI primitives
c67888e feat(frontend): typed API client, types, design tokens and icons
d12e59d chore(frontend): scaffold Vite + React + TS strict toolchain
```
The tag `phase-3-done` is created on the final report commit (see the printed confirmation in chat).

## 11. Decisions I need from you before Phase 4

1. **Deployment shape (Phase 5 hint):** single service (FastAPI serves the built `dist/`) or two
   services behind one domain? It affects whether I add a build step + static mount now.
2. **Real LLM key for a live processed demo:** do you want to provision an Anthropic key so the
   guest "processed → tasks" path can be shown end to end (instead of the stubbed screenshot)?
3. **Auto-refresh cadence:** keep 20s polling, or is near-real-time (SSE/websocket) wanted for
   Phase 4 — it was explicitly out of scope for Phase 3, so I need a yes/no before building it.
