import { useEffect, useState } from "react";
import type { Cleaner, RoomOut } from "../api/types";
import type { UseRooms } from "../hooks/useRooms";
import { boardSummary, groupRoomsByStatus } from "../lib/status";
import { Board } from "../components/Board";
import { RoomSheet } from "../components/RoomSheet";
import { ErrorBanner } from "../components/ErrorBanner";
import { RoomCardSkeleton } from "../components/Skeleton";
import styles from "./BoardPage.module.css";

export function BoardPage({
  rooms,
  cleaners,
  isDesktop,
  showToast,
}: {
  rooms: UseRooms;
  cleaners: Cleaner[];
  isDesktop: boolean;
  showToast: (message: string) => void;
}) {
  const [selectedNumber, setSelectedNumber] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);

  const firstLoading = rooms.loading && rooms.rooms === null;
  useEffect(() => {
    if (!firstLoading) {
      setSlow(false);
      return;
    }
    const id = window.setTimeout(() => setSlow(true), 4000);
    return () => window.clearTimeout(id);
  }, [firstLoading]);

  const openRoom = (room: RoomOut) => setSelectedNumber(room.number);

  if (rooms.rooms === null) {
    if (rooms.error) {
      return (
        <ErrorBanner
          message={rooms.error.message}
          onRetry={rooms.refetch}
          variant="page"
        />
      );
    }
    return (
      <div>
        <h1 className="sr-only">Housekeeping board</h1>
        <div className={styles.skeletons} aria-hidden="true">
          {Array.from({ length: 6 }, (_, i) => (
            <RoomCardSkeleton key={i} />
          ))}
        </div>
        {slow && (
          <p className={styles.slow} role="status">
            Still loading. The server may be waking up.
          </p>
        )}
      </div>
    );
  }

  const groups = groupRoomsByStatus(rooms.rooms);
  const current =
    selectedNumber !== null
      ? rooms.rooms.find((r) => r.number === selectedNumber) ?? null
      : null;

  return (
    <div>
      <div className={styles.summaryRow}>
        <h1 className={styles.heading}>Board</h1>
        <p className={styles.summary}>{boardSummary(rooms.rooms)}</p>
      </div>
      {rooms.refreshError && (
        <div className={styles.refresh}>
          <ErrorBanner
            message={rooms.refreshError.message}
            onRetry={rooms.refetch}
            variant="refresh"
          />
        </div>
      )}
      <Board groups={groups} isDesktop={isDesktop} onOpen={openRoom} />
      {current && (
        <RoomSheet
          room={current}
          cleaners={cleaners}
          onClose={() => setSelectedNumber(null)}
          applyRoom={rooms.applyRoom}
          showToast={showToast}
        />
      )}
    </div>
  );
}
