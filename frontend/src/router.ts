// A tiny hand-written router: pathname + popstate, no library. Three routes.
// `navigate` uses pushState; useRoute re-renders on back/forward and navigation.

import { useSyncExternalStore } from "react";

export type Route =
  | { name: "board" }
  | { name: "requests" }
  | { name: "guest"; room: string | null }
  | { name: "notfound" };

function urlKey(): string {
  return window.location.pathname + window.location.search;
}

function parse(): Route {
  const { pathname, search } = window.location;
  if (pathname === "/") return { name: "board" };
  if (pathname === "/requests") return { name: "requests" };
  if (pathname === "/guest") {
    return { name: "guest", room: new URLSearchParams(search).get("room") };
  }
  return { name: "notfound" };
}

// Cache the snapshot so useSyncExternalStore sees a stable reference until the URL
// actually changes (returning a fresh object every read would loop forever).
let snapshot: Route = parse();
let snapshotKey = urlKey();
const listeners = new Set<() => void>();

function getSnapshot(): Route {
  const key = urlKey();
  if (key !== snapshotKey) {
    snapshotKey = key;
    snapshot = parse();
  }
  return snapshot;
}

function subscribe(cb: () => void): () => void {
  listeners.add(cb);
  window.addEventListener("popstate", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("popstate", cb);
  };
}

export function navigate(to: string): void {
  if (to === urlKey()) return;
  window.history.pushState(null, "", to);
  listeners.forEach((l) => l());
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, getSnapshot, getSnapshot);
}
