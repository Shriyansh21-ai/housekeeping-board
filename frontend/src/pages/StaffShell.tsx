import { useCallback, useEffect, useState } from "react";
import { getCleaners, listGuestRequests } from "../api/client";
import type { Cleaner } from "../api/types";
import { useRooms } from "../hooks/useRooms";
import { usePolling } from "../hooks/usePolling";
import { useMediaQuery } from "../hooks/useMediaQuery";
import type { Route } from "../router";
import { StaffHeader } from "../components/StaffHeader";
import { Toast } from "../components/Toast";
import { BoardPage } from "./BoardPage";
import { RequestsPage } from "./RequestsPage";
import styles from "./StaffShell.module.css";

type StaffRoute = Extract<Route, { name: "board" | "requests" }>;

/** Owns the data shared by the two staff screens: the rooms, the cleaner list,
 *  the needs_review count, polling, and the toast. Resolving a request here
 *  triggers a rooms refetch so the board reflects the new tasks. */
export function StaffShell({ route }: { route: StaffRoute }) {
  const rooms = useRooms();
  const isDesktop = useMediaQuery("(min-width: 900px)");
  const [cleaners, setCleaners] = useState<Cleaner[]>([]);
  const [reviewCount, setReviewCount] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = useCallback((message: string) => setToast(message), []);

  const refreshReviewCount = useCallback(() => {
    listGuestRequests("needs_review")
      .then((list) => setReviewCount(list.length))
      .catch(() => {
        /* a failed count is not worth interrupting the board */
      });
  }, []);

  useEffect(() => {
    let active = true;
    getCleaners()
      .then((list) => {
        if (active) setCleaners(list);
      })
      .catch(() => {
        /* picker falls back to Unassigned-only; non-fatal */
      });
    refreshReviewCount();
    return () => {
      active = false;
    };
  }, [refreshReviewCount]);

  // Refetch rooms + review count on focus and every 20s while visible.
  usePolling(() => {
    rooms.refetch();
    refreshReviewCount();
  }, 20000);

  const onRequestResolved = useCallback(() => {
    rooms.refetch();
    refreshReviewCount();
  }, [rooms, refreshReviewCount]);

  return (
    <div className={styles.shell}>
      <StaffHeader active={route.name} reviewCount={reviewCount} />
      <main className={styles.main}>
        {route.name === "board" ? (
          <BoardPage
            rooms={rooms}
            cleaners={cleaners}
            isDesktop={isDesktop}
            showToast={showToast}
          />
        ) : (
          <RequestsPage
            onResolved={onRequestResolved}
            showToast={showToast}
          />
        )}
      </main>
      <Toast message={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
