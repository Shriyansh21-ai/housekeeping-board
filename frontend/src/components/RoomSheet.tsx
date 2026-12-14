import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  checkinRoom,
  checkoutRoom,
  getRoom,
  patchTask,
} from "../api/client";
import type { Cleaner, RoomDetail, RoomOut, TaskOut } from "../api/types";
import {
  STATUS_LABEL,
  cleaningTask,
  requestTasks,
} from "../lib/status";
import { Sheet } from "./Sheet";
import { StatusIcon } from "./StatusIcon";
import { RoomActions } from "./RoomActions";
import { RoomActivity } from "./RoomActivity";
import type { CleanerValue } from "./CleanerPicker";
import styles from "./roomSheet.module.css";

export function RoomSheet({
  room,
  cleaners,
  onClose,
  applyRoom,
  showToast,
}: {
  room: RoomOut;
  cleaners: Cleaner[];
  onClose: () => void;
  applyRoom: (room: RoomOut) => void;
  showToast: (message: string) => void;
}) {
  const [detail, setDetail] = useState<RoomDetail | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Synchronous guard against a second tap landing before React re-renders.
  const busyRef = useRef(false);

  const loadDetail = useCallback(
    async (syncBoard = false) => {
      try {
        const d = await getRoom(room.number);
        setDetail(d);
        if (syncBoard) applyRoom(d);
      } catch {
        /* non-fatal: keep rendering from board data */
      }
    },
    [room.number, applyRoom],
  );

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const perform = useCallback(
    async (
      key: string,
      call: () => Promise<RoomOut>,
      toast?: (room: RoomOut) => string,
    ) => {
      if (busyRef.current) return; // no double submit
      busyRef.current = true;
      setPending(key);
      setError(null);
      try {
        const updated = await call();
        applyRoom(updated);
        if (toast) showToast(toast(updated));
        void loadDetail();
      } catch (e) {
        const err =
          e instanceof ApiError
            ? e
            : new ApiError("network", "Something went wrong. Please try again.", null);
        setError(err.message);
        if (err.status === 409) void loadDetail(true);
      } finally {
        busyRef.current = false;
        setPending(null);
      }
    },
    [applyRoom, showToast, loadDetail],
  );

  const clean = cleaningTask(room);
  const selectedCleaner: CleanerValue = clean?.assigned_cleaner?.id ?? null;
  const assignPending: CleanerValue | "idle" = pending?.startsWith("assign:")
    ? pending.slice(7) === "none"
      ? null
      : Number(pending.slice(7))
    : "idle";

  const onAssign = (value: CleanerValue) => {
    if (!clean) return;
    const name = value === null ? null : cleaners.find((c) => c.id === value)?.name;
    void perform(
      `assign:${value === null ? "none" : value}`,
      () => patchTask(clean.id, { assigned_cleaner_id: value }),
      () => (name ? `Assigned to ${name}` : "Cleaner unassigned"),
    );
  };

  const onTaskDone = (task: TaskOut) =>
    void perform(
      `task:${task.id}`,
      () => patchTask(task.id, { status: "done" }),
      () => `Done: ${task.title}`,
    );

  return (
    <Sheet
      title={`Room ${room.number}`}
      subtitle={
        <span className={styles.statusChip} data-status={room.status}>
          <StatusIcon status={room.status} size={14} />
          {STATUS_LABEL[room.status]} · Floor {room.floor}
        </span>
      }
      onClose={onClose}
    >
      {error && (
        <div className={styles.error} role="alert">
          {error}
        </div>
      )}

      <RoomActions
        room={room}
        cleaners={cleaners}
        openRequests={requestTasks(room)}
        pending={pending}
        selectedCleaner={selectedCleaner}
        assignPending={assignPending}
        onCheckout={() =>
          void perform("checkout", () => checkoutRoom(room.number), (r) => `Room ${r.number} checked out`)
        }
        onClean={() => {
          if (clean)
            void perform("clean", () => patchTask(clean.id, { status: "done" }), (r) => `Room ${r.number} is ready`);
        }}
        onCheckin={() =>
          void perform("checkin", () => checkinRoom(room.number), (r) => `Room ${r.number} checked in`)
        }
        onAssign={onAssign}
        onTaskDone={onTaskDone}
      />

      {detail && <RoomActivity detail={detail} />}
    </Sheet>
  );
}
