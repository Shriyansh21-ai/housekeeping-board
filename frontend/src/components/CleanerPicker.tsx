import type { Cleaner } from "../api/types";
import styles from "./CleanerPicker.module.css";

export type CleanerValue = number | null; // null = Unassigned

/** A row of selectable chips: the cleaners plus "Unassigned". One tap assigns.
 *  `pending` is the value currently being saved (so its chip shows a spinner). */
export function CleanerPicker({
  cleaners,
  selected,
  pending,
  disabled,
  onSelect,
}: {
  cleaners: Cleaner[];
  selected: CleanerValue;
  pending: CleanerValue | "idle";
  disabled: boolean;
  onSelect: (value: CleanerValue) => void;
}) {
  const options: { value: CleanerValue; name: string }[] = [
    { value: null, name: "Unassigned" },
    ...cleaners.map((c) => ({ value: c.id as CleanerValue, name: c.name })),
  ];

  return (
    <div className={styles.group} role="group" aria-label="Assign a cleaner">
      {options.map((opt) => {
        const isSelected = opt.value === selected;
        const isPending = pending !== "idle" && pending === opt.value;
        return (
          <button
            key={opt.value === null ? "unassigned" : opt.value}
            type="button"
            className={styles.chip}
            aria-pressed={isSelected}
            disabled={disabled}
            onClick={() => onSelect(opt.value)}
          >
            {isPending ? "Saving…" : opt.name}
          </button>
        );
      })}
    </div>
  );
}
