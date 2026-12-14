import { useEffect, useRef } from "react";

/** Call `callback` every `intervalMs` while the tab is visible, and once on each
 *  window focus. Polling pauses when the document is hidden and resumes (with an
 *  immediate call) when it becomes visible again. */
export function usePolling(callback: () => void, intervalMs: number): void {
  const saved = useRef(callback);
  saved.current = callback;

  useEffect(() => {
    let timer: number | undefined;

    const fire = () => {
      if (!document.hidden) saved.current();
    };
    const start = () => {
      stop();
      timer = window.setInterval(fire, intervalMs);
    };
    const stop = () => {
      if (timer !== undefined) {
        window.clearInterval(timer);
        timer = undefined;
      }
    };
    const onVisibility = () => {
      if (document.hidden) {
        stop();
      } else {
        saved.current();
        start();
      }
    };
    const onFocus = () => saved.current();

    start();
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("focus", onFocus);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("focus", onFocus);
    };
  }, [intervalMs]);
}
