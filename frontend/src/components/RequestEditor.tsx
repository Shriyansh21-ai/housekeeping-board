import { useId, useRef, useState } from "react";
import {
  ApiError,
  dismissGuestRequest,
  resolveGuestRequest,
} from "../api/client";
import type { GuestRequestOut, Item, ItemKind } from "../api/types";
import { IconClose } from "./icons";
import styles from "./requests.module.css";

const MAX_ITEMS = 5;
const MAX_TITLE = 120;

function initialItems(request: GuestRequestOut): Item[] {
  if (request.items.length > 0) return request.items.map((i) => ({ ...i }));
  return [{ kind: "task", title: "" }];
}

/** Inline editor for a needs_review request: edit the proposed items, add a room
 *  if none was matched, then Create tasks or Dismiss. */
export function RequestEditor({
  request,
  onSettled,
}: {
  request: GuestRequestOut;
  onSettled: (id: number, message: string) => void;
}) {
  const [items, setItems] = useState<Item[]>(() => initialItems(request));
  const [roomNumber, setRoomNumber] = useState("");
  const [pending, setPending] = useState<"resolve" | "dismiss" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const busyRef = useRef(false);
  const roomId = useId();

  const needsRoom = request.room_number === null;
  const roomError = needsRoom && roomNumber.trim() === "" ? "Room number is required." : null;
  const itemErrors = items.map((it) => {
    const t = it.title.trim();
    if (t.length === 0) return "Title is required.";
    if (t.length > MAX_TITLE) return `Max ${MAX_TITLE} characters.`;
    return null;
  });
  const valid = !roomError && itemErrors.every((e) => e === null);

  const setItem = (index: number, patch: Partial<Item>) =>
    setItems((prev) => prev.map((it, i) => (i === index ? { ...it, ...patch } : it)));
  const addItem = () =>
    setItems((prev) => (prev.length >= MAX_ITEMS ? prev : [...prev, { kind: "task", title: "" }]));
  const removeItem = (index: number) =>
    setItems((prev) => (prev.length <= 1 ? prev : prev.filter((_, i) => i !== index)));

  const run = async (kind: "resolve" | "dismiss", call: () => Promise<GuestRequestOut>, message: string) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setPending(kind);
    setError(null);
    try {
      await call();
      onSettled(request.id, message);
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError("network", "Something went wrong. Please try again.", null);
      if (err.status === 409) {
        // Someone already handled it — drop the card and refresh.
        onSettled(request.id, "This request was already handled.");
        return;
      }
      setError(err.message);
    } finally {
      busyRef.current = false;
      setPending(null);
    }
  };

  const onCreate = () => {
    setTouched(true);
    if (!valid) return;
    const cleaned = items.map((it) => ({ kind: it.kind, title: it.title.trim() }));
    void run(
      "resolve",
      () =>
        resolveGuestRequest(request.id, {
          items: cleaned,
          ...(needsRoom ? { room_number: roomNumber.trim() } : {}),
        }),
      "Tasks created",
    );
  };

  return (
    <div className={styles.editor}>
      {needsRoom && (
        <div className={styles.field}>
          <label className={styles.editorLabel} htmlFor={roomId}>
            Room number
          </label>
          <input
            id={roomId}
            className={styles.roomInput}
            inputMode="numeric"
            value={roomNumber}
            onChange={(e) => setRoomNumber(e.target.value)}
            aria-invalid={touched && roomError ? true : undefined}
            disabled={pending !== null}
          />
          {touched && roomError && <p className={styles.itemError}>{roomError}</p>}
        </div>
      )}

      <ul className={styles.itemList}>
        {items.map((item, i) => (
          <li key={i} className={styles.itemRow}>
            <select
              className={styles.kind}
              value={item.kind}
              onChange={(e) => setItem(i, { kind: e.target.value as ItemKind })}
              aria-label={`Item ${i + 1} kind`}
              disabled={pending !== null}
            >
              <option value="task">Task</option>
              <option value="skip_cleaning">Skip cleaning</option>
            </select>
            <input
              className={styles.title}
              value={item.title}
              maxLength={MAX_TITLE}
              placeholder="e.g. Bring extra towels"
              onChange={(e) => setItem(i, { title: e.target.value })}
              aria-label={`Item ${i + 1} title`}
              aria-invalid={touched && itemErrors[i] ? true : undefined}
              disabled={pending !== null}
            />
            <button
              type="button"
              className={styles.removeItem}
              onClick={() => removeItem(i)}
              disabled={items.length <= 1 || pending !== null}
              aria-label={`Remove item ${i + 1}`}
            >
              <IconClose size={18} />
            </button>
            {touched && itemErrors[i] && <p className={styles.itemError}>{itemErrors[i]}</p>}
          </li>
        ))}
      </ul>

      <button
        type="button"
        className={styles.addItem}
        onClick={addItem}
        disabled={items.length >= MAX_ITEMS || pending !== null}
      >
        + Add item
      </button>

      {error && (
        <p className={styles.editorError} role="alert">
          {error}
        </p>
      )}

      <div className={styles.editorActions}>
        <button type="button" className={styles.create} onClick={onCreate} disabled={pending !== null}>
          {pending === "resolve" ? "Creating…" : "Create tasks"}
        </button>
        <button
          type="button"
          className={styles.dismiss}
          onClick={() => run("dismiss", () => dismissGuestRequest(request.id), "Request dismissed")}
          disabled={pending !== null}
        >
          {pending === "dismiss" ? "Dismissing…" : "Dismiss"}
        </button>
      </div>
    </div>
  );
}
