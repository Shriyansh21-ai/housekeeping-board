import { useEffect } from "react";
import styles from "./Toast.module.css";

/** A single transient success message. Lives in a role="status" region so screen
 *  readers announce it politely. Auto-dismisses; no action required. */
export function Toast({
  message,
  onDismiss,
}: {
  message: string | null;
  onDismiss: () => void;
}) {
  useEffect(() => {
    if (message === null) return;
    const id = window.setTimeout(onDismiss, 3400);
    return () => window.clearTimeout(id);
  }, [message, onDismiss]);

  return (
    <div className={styles.region} role="status" aria-live="polite">
      {message !== null && <div className={styles.toast}>{message}</div>}
    </div>
  );
}
