// Maps a room status to its icon. Colour is applied by the caller via CSS; the
// icon is always paired with a visible text label, so it's aria-hidden.

import type { ReactElement } from "react";
import type { RoomStatus } from "../api/types";
import { IconBed, IconSparkle, IconCheck, type IconProps } from "./icons";

const ICONS: Record<RoomStatus, (p: IconProps) => ReactElement> = {
  occupied: IconBed,
  dirty: IconSparkle,
  ready: IconCheck,
};

export function StatusIcon({
  status,
  size = 18,
  className,
}: {
  status: RoomStatus;
  size?: number;
  className?: string;
}) {
  const Icon = ICONS[status];
  return <Icon size={size} className={className} />;
}
