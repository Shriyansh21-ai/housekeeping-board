import { useCallback, useEffect, useId, useRef, type ReactNode } from "react";
import { IconClose } from "./icons";
import styles from "./Sheet.module.css";

const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Accessible modal: bottom sheet on phone, centred dialog on desktop (CSS).
 *  Traps focus, closes on Esc / backdrop / hardware Back, and returns focus to
 *  the element that opened it. Rendered only while open (parent controls that). */
export function Sheet({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  // All intentional closes (Esc, backdrop, X) go through Back so one history
  // entry maps to one open sheet, and the hardware Back button closes it too.
  const requestClose = useCallback(() => {
    if (window.history.state?.sheet) window.history.back(); // -> popstate -> onClose
    else onCloseRef.current();
  }, []);
  const requestCloseRef = useRef(requestClose);
  requestCloseRef.current = requestClose;

  // Focus management + trap + Esc. Runs once for the sheet's lifetime.
  useEffect(() => {
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const dialog = dialogRef.current;
    const focusables = () =>
      Array.from(dialog?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []);
    (focusables()[0] ?? dialog)?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        requestCloseRef.current();
        return;
      }
      if (e.key !== "Tab") return;
      const items = focusables();
      if (items.length === 0) {
        e.preventDefault();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey, true);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey, true);
      document.body.style.overflow = prevOverflow;
      previouslyFocused?.focus?.();
    };
  }, []);

  // Hardware / browser Back closes the sheet instead of leaving the page. The
  // cleanup only removes the listener — it must NOT call history.back(), or
  // StrictMode's mount→unmount→mount in dev would fire a popstate that the
  // remounted listener catches and uses to close the just-opened sheet.
  useEffect(() => {
    window.history.pushState({ sheet: true }, "");
    const onPop = () => onCloseRef.current();
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  return (
    <div className={styles.backdrop} onMouseDown={requestClose}>
      <div
        className={styles.sheet}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        ref={dialogRef}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <header className={styles.header}>
          <div className={styles.heading}>
            <h2 className={styles.title} id={titleId}>
              {title}
            </h2>
            {subtitle && <p className={styles.subtitle}>{subtitle}</p>}
          </div>
          <button
            type="button"
            className={styles.close}
            onClick={requestClose}
            aria-label="Close"
          >
            <IconClose size={22} />
          </button>
        </header>
        <div className={styles.body}>{children}</div>
      </div>
    </div>
  );
}
