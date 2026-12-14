import { navigate } from "../router";
import styles from "./NotFoundPage.module.css";

/** Shown for any path that isn't /, /requests or /guest. Kept deliberately small. */
export function NotFoundPage() {
  return (
    <main className={styles.wrap}>
      <div className={styles.card}>
        <p className={styles.code}>404</p>
        <h1 className={styles.title}>Page not found</h1>
        <p className={styles.body}>
          That page doesn't exist. It may have moved, or the link was mistyped.
        </p>
        <button type="button" className={styles.link} onClick={() => navigate("/")}>
          Go to the board
        </button>
      </div>
    </main>
  );
}
