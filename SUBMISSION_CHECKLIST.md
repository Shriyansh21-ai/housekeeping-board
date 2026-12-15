# Submission checklist

Tick every box before replying to their email.

## The live site
- [ ] Opened the public link in a **private/incognito window on my real phone** — it loads and
      the board shows 10 rooms.
- [ ] Walked every required feature on the live site: board + tabs + arrival badge; checkout →
      dirty → assign → mark cleaned → ready; a request task completed without changing the room;
      guest `/guest?room=103` → processed → shows on the board; an unclear message → staff review
      → resolve.
- [ ] The AI feature works live (towels + skip on 103), and the degrade/review path works.

## Secrets
- API key expiry date: ____, credit balance checked on: ____, send a test message on the live site before submitting and before any interview.
- [ ] `git ls-files` shows **no** `.env` and no key anywhere in the repo.
- [ ] The key is not in the built JS bundle, the Docker image, any log, or any of the docs/report.
- [ ] A **low monthly spend limit** is set in the Anthropic console; plan to revoke the key after review.

## Quality
- [ ] Backend `pytest` green; `pytest -m live` green on real credits; frontend typecheck/test/build green.
- [ ] `curl -I` on the live URL shows HTTPS, security headers, immutable asset cache, no-cache index.
- [ ] No `localhost`/`127.0.0.1` in the live bundle; no CSP violations in the browser console.

## Keep it reachable
- [ ] Keep-warm uptime monitor is **active**, hitting `/api/health` every ≤ 10 minutes.
- [ ] Calendar reminder set: the link must stay **live 14+ days** after submission.
- [ ] This is my **only** running free Render web service (750 free hours/month).

## The submission
- [ ] Demo video recorded **on the live site**, phone viewport, **≤ 5 minutes** (per DEMO_SCRIPT.md).
- [ ] Short note written (SUBMISSION_NOTE.md, ≤ 350 words).
- [ ] Email contains: the **live link**, the **video**, and the **note**.
- [ ] README's "Live demo" line is filled in with the real URL.

## Before any interview
- [ ] Open the site myself **~10 minutes before** to wake it from spin-down.
