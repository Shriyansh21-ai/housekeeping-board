# Submission note

Thanks for reviewing this. A short, honest note on how I built it.

## Decisions I made

- **One service, one origin.** FastAPI serves both the API and the built React SPA, so there's
  no CORS and a single thing to deploy. Unknown non-API routes fall back to `index.html` so the
  board, `/requests`, and `/guest` deep-link and survive a hard refresh.
- **SQLite, seeded on startup.** No external database to stand up. On the free host the disk is
  ephemeral, so the board resets to a clean demo seed on each restart — I leaned into that as a
  demo feature rather than fighting it.
- **In-service cost controls.** The one endpoint that spends money (guest requests) has a per-IP
  rate limit and a daily LLM budget, both in-memory, that degrade gracefully.
- **Validation-first AI with a review fallback.** The guest message is treated as untrusted data;
  the model only fills a constrained tool schema, I re-validate with Pydantic, and anything
  unclear or failed goes to a staff review inbox instead of inventing tasks. Nothing is lost.
- **Polling, not websockets**, and **no confirm/undo on checkout** — kept deliberately simple.

## What I'd do next

Postgres with real migrations; auth for the staff board and a separate, truly public guest
surface; an undo on checkout; real-time updates instead of polling; per-hotel configuration; and
better booking-event reconciliation (today a check-in on a dirty room is ignored).

## How I used AI tools

I built this phase by phase with Claude Code against a plan I wrote up front. I reviewed each
phase's report and the key files, ran the tests myself, and tested the UI on my phone. I can
explain the architecture, the data model, the lifecycle rules, and how the AI feature is
contained and falls back. Where I'm still shallow: the finer points of the SQLAlchemy event
wiring and some of the Playwright harness internals — I've read them and they pass, but I
wouldn't claim I could rewrite them unaided yet. I've tried not to claim anything I can't back up.
