import { useId, useState } from "react";
import { ApiError, createGuestRequest } from "../api/client";
import { guestResult, type GuestResult } from "../lib/guestResult";
import { IconCheck } from "../components/icons";
import styles from "./GuestPage.module.css";

const MAX = 1000;
type Phase = "editing" | "submitting" | "done" | "error";

export function GuestPage({ initialRoom }: { initialRoom: string | null }) {
  const [room, setRoom] = useState(initialRoom ?? "");
  const [text, setText] = useState("");
  const [phase, setPhase] = useState<Phase>("editing");
  const [result, setResult] = useState<GuestResult | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);

  const roomId = useId();
  const textId = useId();

  const trimmedText = text.trim();
  const roomError = room.trim() === "" ? "Please enter your room number." : null;
  const textError =
    trimmedText.length === 0
      ? "Please tell us what you need."
      : trimmedText.length > MAX
        ? `Please keep it under ${MAX} characters.`
        : null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (roomError || textError) return;
    setPhase("submitting");
    setSubmitError(null);
    try {
      const response = await createGuestRequest({
        room_number: room.trim(),
        text: trimmedText,
      });
      setResult(guestResult(response));
      setPhase("done");
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Something went wrong. Please try again.";
      setSubmitError(message);
      setPhase("error");
    }
  };

  const reset = () => {
    setText("");
    setResult(null);
    setSubmitError(null);
    setTouched(false);
    setPhase("editing");
  };

  return (
    <div className={styles.page}>
      <main className={styles.card}>
        <p className={styles.brand}>Harbor Hotel</p>

        {phase === "done" && result ? (
          <div className={styles.result} role="status">
            <span className={styles.resultIcon}>
              <IconCheck size={26} />
            </span>
            <h1 className={styles.resultTitle}>{result.message}</h1>
            {result.kind === "processed" && result.summary.length > 0 && (
              <>
                <p className={styles.resultHint}>Here's what we understood:</p>
                <ul className={styles.summary}>
                  {result.summary.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              </>
            )}
            <button type="button" className={styles.primary} onClick={reset}>
              Send another request
            </button>
          </div>
        ) : (
          <>
            <h1 className={styles.title}>How can we help?</h1>
            <p className={styles.lede}>
              Send a note to housekeeping — extra towels, skip today's cleaning,
              anything at all.
            </p>
            <form className={styles.form} onSubmit={submit} noValidate>
              <div className={styles.field}>
                <label className={styles.label} htmlFor={roomId}>
                  Room number
                </label>
                <input
                  id={roomId}
                  className={styles.input}
                  inputMode="numeric"
                  autoComplete="off"
                  value={room}
                  onChange={(e) => setRoom(e.target.value)}
                  aria-invalid={touched && roomError ? true : undefined}
                  aria-describedby={touched && roomError ? `${roomId}-err` : undefined}
                  disabled={phase === "submitting"}
                />
                {touched && roomError && (
                  <p className={styles.error} id={`${roomId}-err`}>
                    {roomError}
                  </p>
                )}
              </div>

              <div className={styles.field}>
                <label className={styles.label} htmlFor={textId}>
                  Your message
                </label>
                <textarea
                  id={textId}
                  className={styles.textarea}
                  rows={4}
                  maxLength={MAX}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  aria-invalid={touched && textError ? true : undefined}
                  aria-describedby={touched && textError ? `${textId}-err` : `${textId}-count`}
                  disabled={phase === "submitting"}
                />
                <div className={styles.counterRow}>
                  {touched && textError ? (
                    <p className={styles.error} id={`${textId}-err`}>
                      {textError}
                    </p>
                  ) : (
                    <span />
                  )}
                  <span className={styles.counter} id={`${textId}-count`}>
                    {text.length}/{MAX}
                  </span>
                </div>
              </div>

              {phase === "error" && submitError && (
                <p className={styles.sendError} role="alert">
                  {submitError} Your message wasn't sent — it's still here, please try
                  again.
                </p>
              )}

              <button
                type="submit"
                className={styles.primary}
                disabled={phase === "submitting"}
              >
                {phase === "submitting" ? "Sending…" : "Send request"}
              </button>
            </form>
          </>
        )}
      </main>
    </div>
  );
}
