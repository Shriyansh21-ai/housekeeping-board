import styles from "./Skeleton.module.css";

/** A shimmering placeholder block. Group several to stand in for a card. */
export function Skeleton({
  height = 16,
  width = "100%",
  radius = "var(--radius-sm)",
}: {
  height?: number | string;
  width?: number | string;
  radius?: string;
}) {
  return (
    <span
      className={styles.skeleton}
      style={{ height, width, borderRadius: radius }}
      aria-hidden="true"
    />
  );
}

/** A full room-card-shaped skeleton used while the board first loads. */
export function RoomCardSkeleton() {
  return (
    <div className={styles.card}>
      <Skeleton height={40} width={64} radius="var(--radius-sm)" />
      <div className={styles.lines}>
        <Skeleton height={14} width="55%" />
        <Skeleton height={12} width="35%" />
      </div>
    </div>
  );
}
