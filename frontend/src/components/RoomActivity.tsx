import type { RoomDetail } from "../api/types";
import { relativeTime } from "../lib/time";
import { IconCheck } from "./icons";
import styles from "./roomSheet.module.css";

const GUEST_STATUS_LABEL: Record<string, string> = {
  needs_review: "Needs review",
  processed: "Processed",
  dismissed: "Dismissed",
};

/** Read-only history for a room: recent guest requests and recently done tasks.
 *  Empty sections are hidden. */
export function RoomActivity({ detail }: { detail: RoomDetail }) {
  return (
    <>
      {detail.guest_requests.length > 0 && (
        <section className={styles.section}>
          <h3 className={styles.sectionTitle}>Guest requests</h3>
          <ul className={styles.list}>
            {detail.guest_requests.map((gr) => (
              <li key={gr.id} className={styles.grRow}>
                <p className={styles.grText}>{gr.raw_text}</p>
                <span className={styles.grMeta}>
                  <span className={styles.grStatus} data-status={gr.status}>
                    {GUEST_STATUS_LABEL[gr.status]}
                  </span>
                  <span>{relativeTime(gr.created_at)}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {detail.recent_tasks.length > 0 && (
        <section className={styles.section}>
          <h3 className={styles.sectionTitle}>Recently done</h3>
          <ul className={styles.list}>
            {detail.recent_tasks.map((task) => (
              <li key={task.id} className={styles.doneRow}>
                <IconCheck size={16} className={styles.doneIcon} />
                <span className={styles.taskTitle}>{task.title}</span>
                {task.completed_at && (
                  <span className={styles.grMeta}>{relativeTime(task.completed_at)}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
