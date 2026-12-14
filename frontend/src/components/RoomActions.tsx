import type { Cleaner, RoomOut, TaskOut } from "../api/types";
import { roomActions } from "../lib/status";
import { CleanerPicker, type CleanerValue } from "./CleanerPicker";
import styles from "./roomSheet.module.css";

/** The actionable part of the sheet: status-specific buttons, the cleaner picker,
 *  and a Done button per open request task. All state lives in RoomSheet. */
export function RoomActions({
  room,
  cleaners,
  openRequests,
  pending,
  selectedCleaner,
  assignPending,
  onCheckout,
  onClean,
  onCheckin,
  onAssign,
  onTaskDone,
}: {
  room: RoomOut;
  cleaners: Cleaner[];
  openRequests: TaskOut[];
  pending: string | null;
  selectedCleaner: CleanerValue;
  assignPending: CleanerValue | "idle";
  onCheckout: () => void;
  onClean: () => void;
  onCheckin: () => void;
  onAssign: (value: CleanerValue) => void;
  onTaskDone: (task: TaskOut) => void;
}) {
  const actions = roomActions(room.status);
  const busy = pending !== null;

  return (
    <>
      <div className={styles.actions}>
        {actions.canCheckout && (
          <button type="button" className={styles.primary} disabled={busy} onClick={onCheckout}>
            {pending === "checkout" ? "Checking out…" : "Check out guest"}
          </button>
        )}

        {actions.canClean && (
          <>
            <div className={styles.field}>
              <span className={styles.fieldLabel}>Cleaner</span>
              <CleanerPicker
                cleaners={cleaners}
                selected={selectedCleaner}
                pending={assignPending}
                disabled={busy}
                onSelect={onAssign}
              />
            </div>
            <button type="button" className={styles.primary} disabled={busy} onClick={onClean}>
              {pending === "clean" ? "Marking cleaned…" : "Mark cleaned"}
            </button>
          </>
        )}

        {actions.canCheckin && (
          <button type="button" className={styles.secondary} disabled={busy} onClick={onCheckin}>
            {pending === "checkin" ? "Checking in…" : "Check in guest"}
          </button>
        )}
      </div>

      {openRequests.length > 0 && (
        <section className={styles.section}>
          <h3 className={styles.sectionTitle}>Open requests</h3>
          <ul className={styles.list}>
            {openRequests.map((task) => (
              <li key={task.id} className={styles.taskRow}>
                <span className={styles.taskTitle}>{task.title}</span>
                <button
                  type="button"
                  className={styles.doneBtn}
                  disabled={busy}
                  onClick={() => onTaskDone(task)}
                >
                  {pending === `task:${task.id}` ? "…" : "Done"}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
