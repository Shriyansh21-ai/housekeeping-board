import { navigate } from "../router";
import styles from "./StaffHeader.module.css";

const DATE_FMT = new Intl.DateTimeFormat("en", {
  weekday: "short",
  month: "short",
  day: "numeric",
});

export function StaffHeader({
  active,
  reviewCount,
}: {
  active: "board" | "requests";
  reviewCount: number | null;
}) {
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <div className={styles.brand}>
          <span className={styles.hotel}>Harbor Hotel</span>
          <span className={styles.section}>Housekeeping</span>
          <span className={styles.date}>{DATE_FMT.format(new Date())}</span>
        </div>
        <nav className={styles.nav} aria-label="Primary">
          <button
            type="button"
            className={styles.navItem}
            aria-current={active === "board" ? "page" : undefined}
            onClick={() => navigate("/")}
          >
            Board
          </button>
          <button
            type="button"
            className={styles.navItem}
            aria-current={active === "requests" ? "page" : undefined}
            onClick={() => navigate("/requests")}
          >
            Requests
            {reviewCount !== null && reviewCount > 0 && (
              <span className={styles.count} aria-label={`${reviewCount} needs review`}>
                {reviewCount}
              </span>
            )}
          </button>
          <button
            type="button"
            className={styles.guestLink}
            onClick={() => navigate("/guest")}
          >
            Guest page
            <span className={styles.demo}>demo</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
