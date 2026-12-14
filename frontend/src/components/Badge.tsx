import type { ReactNode } from "react";
import styles from "./Badge.module.css";

export type BadgeTone = "arriving" | "neutral" | "info" | "skip";

/** A small pill. Tone carries emphasis; "arriving" is the most prominent. */
export function Badge({
  tone = "neutral",
  icon,
  children,
}: {
  tone?: BadgeTone;
  icon?: ReactNode;
  children: ReactNode;
}) {
  return (
    <span className={`${styles.badge} ${styles[tone]}`}>
      {icon && <span className={styles.icon}>{icon}</span>}
      {children}
    </span>
  );
}
