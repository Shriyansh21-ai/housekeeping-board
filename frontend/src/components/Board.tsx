import { useState } from "react";
import type { RoomOut, RoomStatus } from "../api/types";
import { STATUS_LABEL, STATUS_ORDER, type RoomGroups } from "../lib/status";
import { RoomCard } from "./RoomCard";
import { SegmentedTabs, type TabItem } from "./SegmentedTabs";
import { EmptyState } from "./EmptyState";
import { StatusIcon } from "./StatusIcon";
import styles from "./Board.module.css";

const EMPTY_MESSAGE: Record<RoomStatus, string> = {
  dirty: "No dirty rooms. Nice work.",
  occupied: "No occupied rooms right now.",
  ready: "No rooms ready yet.",
};

function Column({
  status,
  rooms,
  onOpen,
}: {
  status: RoomStatus;
  rooms: RoomOut[];
  onOpen: (room: RoomOut) => void;
}) {
  if (rooms.length === 0) {
    return (
      <EmptyState
        icon={<StatusIcon status={status} size={22} />}
        title={EMPTY_MESSAGE[status]}
      />
    );
  }
  return (
    <div className={styles.cards}>
      {rooms.map((room) => (
        <RoomCard key={room.number} room={room} onOpen={onOpen} />
      ))}
    </div>
  );
}

export function Board({
  groups,
  isDesktop,
  onOpen,
}: {
  groups: RoomGroups;
  isDesktop: boolean;
  onOpen: (room: RoomOut) => void;
}) {
  const [active, setActive] = useState<RoomStatus>("dirty");

  if (isDesktop) {
    return (
      <div className={styles.columns}>
        {STATUS_ORDER.map((status) => (
          <section key={status} className={styles.column} aria-label={STATUS_LABEL[status]}>
            <h2 className={styles.columnHead}>
              <span className={styles.columnTitle} data-status={status}>
                <StatusIcon status={status} size={16} />
                {STATUS_LABEL[status]}
              </span>
              <span className={styles.columnCount}>{groups[status].length}</span>
            </h2>
            <Column status={status} rooms={groups[status]} onOpen={onOpen} />
          </section>
        ))}
      </div>
    );
  }

  const tabs: TabItem<RoomStatus>[] = STATUS_ORDER.map((status) => ({
    id: status,
    label: STATUS_LABEL[status],
    count: groups[status].length,
  }));

  return (
    <div className={styles.phone}>
      <div className={styles.tabsBar}>
        <SegmentedTabs
          label="Rooms by status"
          tabs={tabs}
          value={active}
          onChange={setActive}
        />
      </div>
      <div
        role="tabpanel"
        id={`panel-${active}`}
        aria-labelledby={`tab-${active}`}
        tabIndex={0}
        className={styles.panel}
      >
        <Column status={active} rooms={groups[active]} onOpen={onOpen} />
      </div>
    </div>
  );
}
