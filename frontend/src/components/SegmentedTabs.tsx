import { useRef } from "react";
import styles from "./SegmentedTabs.module.css";

export interface TabItem<T extends string> {
  id: T;
  label: string;
  count: number;
}

/** A segmented control implemented as a WAI-ARIA tablist with arrow-key support
 *  and roving tabindex. The parent renders the matching role="tabpanel" with
 *  id `panel-<id>`. */
export function SegmentedTabs<T extends string>({
  label,
  tabs,
  value,
  onChange,
}: {
  label: string;
  tabs: TabItem<T>[];
  value: T;
  onChange: (id: T) => void;
}) {
  const buttonsRef = useRef<(HTMLButtonElement | null)[]>([]);

  const move = (index: number) => {
    const next = (index + tabs.length) % tabs.length;
    onChange(tabs[next].id);
    buttonsRef.current[next]?.focus();
  };

  const onKeyDown = (e: React.KeyboardEvent, index: number) => {
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      move(index + 1);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      move(index - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      move(0);
    } else if (e.key === "End") {
      e.preventDefault();
      move(tabs.length - 1);
    }
  };

  return (
    <div className={styles.tablist} role="tablist" aria-label={label}>
      {tabs.map((tab, i) => {
        const selected = tab.id === value;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              buttonsRef.current[i] = el;
            }}
            type="button"
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={selected}
            aria-controls={`panel-${tab.id}`}
            tabIndex={selected ? 0 : -1}
            className={styles.tab}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => onKeyDown(e, i)}
          >
            <span className={styles.label}>{tab.label}</span>
            <span className={styles.count}>{tab.count}</span>
          </button>
        );
      })}
    </div>
  );
}
