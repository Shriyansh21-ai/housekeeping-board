import type { ReactNode } from "react";
import type { GuestRequestOut } from "../api/types";
import { relativeTime } from "../lib/time";
import styles from "./requests.module.css";

/** Shared visual shell for a guest request in the inbox: who/when, the raw text,
 *  and — for needs_review with a matched room — why it needs review. The action
 *  area (editor, or a read-only item list) is passed as children. */
export function RequestCard({
  request,
  children,
}: {
  request: GuestRequestOut;
  children?: ReactNode;
}) {
  const noRoom = request.room_number === null;
  return (
    <article className={styles.card}>
      <header className={styles.cardHead}>
        <div className={styles.roomLine}>
          {noRoom ? (
            <span className={styles.noRoom}>No room matched</span>
          ) : (
            <span className={styles.room}>Room {request.room_number}</span>
          )}
          <time className={styles.time}>{relativeTime(request.created_at)}</time>
        </div>
        {noRoom && request.error && (
          <p className={styles.staffNote}>{request.error}</p>
        )}
      </header>

      <blockquote className={styles.raw}>{request.raw_text}</blockquote>

      {request.status === "needs_review" && !noRoom && request.error && (
        <p className={styles.why}>
          <span className={styles.whyLabel}>Why it needs review:</span>{" "}
          {request.error}
        </p>
      )}

      {children}
    </article>
  );
}
