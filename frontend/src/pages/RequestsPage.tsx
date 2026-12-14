import { useState } from "react";
import type { GuestRequestOut, GuestRequestStatus } from "../api/types";
import { useGuestRequests } from "../hooks/useGuestRequests";
import { RequestCard } from "../components/RequestCard";
import { RequestEditor } from "../components/RequestEditor";
import { ErrorBanner } from "../components/ErrorBanner";
import { EmptyState } from "../components/EmptyState";
import { Skeleton } from "../components/Skeleton";
import { IconInbox } from "../components/icons";
import styles from "./RequestsPage.module.css";

const CHIPS: { id: GuestRequestStatus; label: string }[] = [
  { id: "needs_review", label: "Needs review" },
  { id: "processed", label: "Processed" },
  { id: "dismissed", label: "Dismissed" },
];

const EMPTY: Record<GuestRequestStatus, string> = {
  needs_review: "Nothing waiting for review.",
  processed: "No processed requests yet.",
  dismissed: "No dismissed requests.",
};

/** Read-only item list shown for processed requests (the tasks that were created,
 *  from the stored parsed_result — the list endpoint doesn't resend created_tasks). */
function CreatedItems({ request }: { request: GuestRequestOut }) {
  if (request.items.length === 0) return null;
  return (
    <ul className={styles.createdList}>
      {request.items.map((item, i) => (
        <li key={i} className={styles.createdItem}>
          {item.kind === "skip_cleaning" ? "Skip cleaning today" : item.title}
        </li>
      ))}
    </ul>
  );
}

export function RequestsPage({
  onResolved,
  showToast,
}: {
  onResolved: () => void;
  showToast: (message: string) => void;
}) {
  const [filter, setFilter] = useState<GuestRequestStatus>("needs_review");
  const inbox = useGuestRequests(filter);

  const onSettled = (id: number, message: string) => {
    inbox.removeById(id);
    onResolved();
    showToast(message);
  };

  const list = inbox.requests;

  return (
    <div>
      <div className={styles.headRow}>
        <h1 className={styles.heading}>Requests</h1>
      </div>

      <div className={styles.chips} role="tablist" aria-label="Request status">
        {CHIPS.map((chip) => {
          const selected = chip.id === filter;
          const count = selected && list ? list.length : null;
          return (
            <button
              key={chip.id}
              type="button"
              role="tab"
              aria-selected={selected}
              className={styles.chip}
              onClick={() => setFilter(chip.id)}
            >
              {chip.label}
              {count !== null && <span className={styles.chipCount}>{count}</span>}
            </button>
          );
        })}
      </div>

      {list === null && inbox.error && (
        <ErrorBanner message={inbox.error.message} onRetry={inbox.refetch} variant="page" />
      )}

      {list === null && !inbox.error && (
        <div className={styles.skeletons} aria-hidden="true">
          {Array.from({ length: 3 }, (_, i) => (
            <div key={i} className={styles.skelCard}>
              <Skeleton height={14} width="30%" />
              <Skeleton height={14} width="80%" />
              <Skeleton height={36} width="100%" />
            </div>
          ))}
        </div>
      )}

      {list !== null && (
        <>
          {inbox.refreshError && (
            <div className={styles.refresh}>
              <ErrorBanner
                message={inbox.refreshError.message}
                onRetry={inbox.refetch}
                variant="refresh"
              />
            </div>
          )}
          {list.length === 0 ? (
            <EmptyState icon={<IconInbox size={24} />} title={EMPTY[filter]} />
          ) : (
            <div className={styles.list}>
              {list.map((request) => (
                <RequestCard key={request.id} request={request}>
                  {request.status === "needs_review" ? (
                    <RequestEditor request={request} onSettled={onSettled} />
                  ) : request.status === "processed" ? (
                    <CreatedItems request={request} />
                  ) : null}
                </RequestCard>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
