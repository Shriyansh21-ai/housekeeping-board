import styles from "./ErrorBanner.module.css";

/** Two shapes of error:
 *   - "page": first load failed, no data — a full banner with the message + Retry.
 *   - "refresh": a background refresh failed but data is still shown — slim strip. */
export function ErrorBanner({
  message,
  onRetry,
  variant = "page",
  retrying = false,
}: {
  message: string;
  onRetry: () => void;
  variant?: "page" | "refresh";
  retrying?: boolean;
}) {
  return (
    <div
      className={variant === "page" ? styles.page : styles.refresh}
      role="alert"
    >
      <span className={styles.message}>
        {variant === "refresh" ? "Couldn't refresh. Showing last data." : message}
      </span>
      <button
        type="button"
        className={styles.retry}
        onClick={onRetry}
        disabled={retrying}
      >
        {retrying ? "Retrying…" : "Retry"}
      </button>
    </div>
  );
}
