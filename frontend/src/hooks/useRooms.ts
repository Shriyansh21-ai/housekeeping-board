import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getRooms } from "../api/client";
import type { RoomOut } from "../api/types";

export interface UseRooms {
  rooms: RoomOut[] | null;
  /** First load in flight with no data yet (show skeletons). */
  loading: boolean;
  /** First-load failure with no data to show (full error banner + retry). */
  error: ApiError | null;
  /** A refetch failed while data is still on screen (slim "couldn't refresh"). */
  refreshError: ApiError | null;
  refetch: () => void;
  /** Replace one room from a mutation response, keyed by number. */
  applyRoom: (room: RoomOut) => void;
}

function toApiError(err: unknown): ApiError {
  return err instanceof ApiError
    ? err
    : new ApiError("network", "Something went wrong. Please try again.", null);
}

export function useRooms(): UseRooms {
  const [rooms, setRooms] = useState<RoomOut[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [refreshError, setRefreshError] = useState<ApiError | null>(null);

  // Race control. `mutationVersion` bumps on every mutation that writes state; a
  // fetch that started at an older version must not clobber the newer result.
  // `requestSeq` lets the newest fetch win over an older concurrent one.
  const mutationVersion = useRef(0);
  const requestSeq = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const roomsRef = useRef<RoomOut[] | null>(null);
  roomsRef.current = rooms;

  const refetch = useCallback(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const mySeq = ++requestSeq.current;
    const startedAtVersion = mutationVersion.current;
    if (roomsRef.current === null) setLoading(true);

    getRooms(controller.signal)
      .then((data) => {
        if (mySeq !== requestSeq.current) return; // a newer fetch superseded us
        if (mutationVersion.current !== startedAtVersion) return; // mutation landed first
        setRooms(data);
        setError(null);
        setRefreshError(null);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (mySeq !== requestSeq.current) return;
        const apiErr = toApiError(err);
        if (roomsRef.current === null) {
          setError(apiErr);
          setLoading(false);
        } else {
          setRefreshError(apiErr);
        }
      });
  }, []);

  const applyRoom = useCallback((room: RoomOut) => {
    mutationVersion.current += 1;
    setRooms((prev) =>
      prev === null
        ? [room]
        : prev.map((r) => (r.number === room.number ? room : r)),
    );
    setRefreshError(null);
  }, []);

  useEffect(() => {
    refetch();
    return () => abortRef.current?.abort();
  }, [refetch]);

  return { rooms, loading, error, refreshError, refetch, applyRoom };
}
