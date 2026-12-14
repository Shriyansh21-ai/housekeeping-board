import type { RoomOut } from "../api/types";
import { STATUS_LABEL, cleaningTask, requestTasks } from "../lib/status";
import { StatusIcon } from "./StatusIcon";
import { Badge } from "./Badge";
import { IconArrow, IconUser } from "./icons";
import styles from "./RoomCard.module.css";

/** The whole card is one button. The room number is the hero; status and badges
 *  summarise the rest. Tapping opens the RoomSheet. */
export function RoomCard({
  room,
  onOpen,
}: {
  room: RoomOut;
  onOpen: (room: RoomOut) => void;
}) {
  const reqs = requestTasks(room);
  const cleaner =
    room.status === "dirty" ? cleaningTask(room)?.assigned_cleaner ?? null : null;

  const label = `Room ${room.number}, ${STATUS_LABEL[room.status].toLowerCase()}, floor ${room.floor}. Open details.`;

  return (
    <button
      type="button"
      className={styles.card}
      data-status={room.status}
      onClick={() => onOpen(room)}
      aria-label={label}
    >
      <span className={styles.number}>{room.number}</span>
      <span className={styles.body}>
        <span className={styles.statusRow}>
          <span className={styles.statusChip} data-status={room.status}>
            <StatusIcon status={room.status} size={15} />
            {STATUS_LABEL[room.status]}
          </span>
          <span className={styles.floor}>Floor {room.floor}</span>
        </span>
        <span className={styles.badges}>
          {room.arrival_today && <Badge tone="arriving">Arriving today</Badge>}
          {room.skip_cleaning_today && <Badge tone="skip">Skip cleaning today</Badge>}
          {reqs.length === 1 && <Badge tone="info">{reqs[0].title}</Badge>}
          {reqs.length > 1 && <Badge tone="info">{reqs.length} requests</Badge>}
          {room.status === "dirty" && (
            <Badge tone="neutral" icon={<IconUser size={13} />}>
              {cleaner ? cleaner.name : "Unassigned"}
            </Badge>
          )}
        </span>
      </span>
      <span className={styles.chevron} aria-hidden="true">
        <IconArrow size={18} />
      </span>
    </button>
  );
}
