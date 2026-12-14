import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, listGuestRequests } from "../api/client";
import type { GuestRequestOut, GuestRequestStatus } from "../api/types";

export interface UseGuestRequests {
  requests: GuestRequestOut[] | null;
  loading: boolean;
  error: ApiError | null;
  refreshError: ApiError | null;
  refetch: () => void;
  /** Drop a request from the current list (it no longer matches the filter). */
  removeById: (id: number) => void;
}

function toApiError(err: unknown): ApiError {
  return err instanceof ApiError
    ? err
    : new ApiError("network", "Something went wrong. Please try again.", null);
}

/** Loads the review inbox for one status filter. Reloads when `status` changes. */
export function useGuestRequests(status: GuestRequestStatus): UseGuestRequests {
  const [requests, setRequests] = useState<GuestRequestOut[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [refreshError, setRefreshError] = useState<ApiError | null>(null);

  const requestSeq = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const dataRef = useRef<GuestRequestOut[] | null>(null);
  dataRef.current = requests;

  const refetch = useCallback(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const mySeq = ++requestSeq.current;
    if (dataRef.current === null) setLoading(true);

    listGuestRequests(status, controller.signal)
      .then((data) => {
        if (mySeq !== requestSeq.current) return;
        setRequests(data);
        setError(null);
        setRefreshError(null);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (mySeq !== requestSeq.current) return;
        const apiErr = toApiError(err);
        if (dataRef.current === null) {
          setError(apiErr);
          setLoading(false);
        } else {
          setRefreshError(apiErr);
        }
      });
  }, [status]);

  const removeById = useCallback((id: number) => {
    setRequests((prev) => (prev === null ? prev : prev.filter((r) => r.id !== id)));
  }, []);

  useEffect(() => {
    // Reset to the loading state when the filter changes so we don't show the
    // previous status's cards under the new chip.
    setRequests(null);
    dataRef.current = null;
    setLoading(true);
    setError(null);
    setRefreshError(null);
    refetch();
    return () => abortRef.current?.abort();
  }, [refetch]);

  return { requests, loading, error, refreshError, refetch, removeById };
}
