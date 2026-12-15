# Deploy to Render — step by step (Windows)

This deploys the whole product as **one free Docker web service** on Render, in the
**Frankfurt** region, from your GitHub repo using the `render.yaml` Blueprint. You do the
account and click steps; I can't do them for you. Commands are PowerShell (your machine);
they also work in bash if you prefer.

Before you start you need: a GitHub account, a Render account (free — sign up with GitHub),
and your Anthropic API key with **credits** on it (see step 5).

---

## 1. Push the code to GitHub

First prove the secret is **not** tracked — this must print nothing:

```powershell
git ls-files | Select-String -Pattern "^backend/\.env$|(^|/)\.env$"
```

(If it prints a line, stop and tell me — do not push.) Also confirm the working tree is clean:

```powershell
git status
```

Create a new GitHub repo (private is fine) at <https://github.com/new>. **Do not** let GitHub
add a README/.gitignore/license (keep it empty), and copy the repo URL it shows you
(e.g. `https://github.com/<you>/housekeeping-board.git`).

Then, from the project folder, add the remote and push the current `master` branch:

```powershell
git remote add origin https://github.com/<you>/housekeeping-board.git
git push -u origin master
```

If GitHub asks you to authenticate, use the browser pop-up or a Personal Access Token.
After pushing, refresh the repo page — you should see `render.yaml` and the `Dockerfile` at
the top level, and **no** `backend/.env` anywhere.

> Your `master` branch becomes the repo's default branch, which is the branch Render reads
> `render.yaml` from.

---

## 2. Create the Blueprint on Render

1. Go to <https://dashboard.render.com> and log in (use "Sign in with GitHub").
2. Click **New +** (top right) → **Blueprint**.
3. **Connect** your GitHub account if asked, then pick the `housekeeping-board` repo.
   Grant Render access to just that repo if prompted.
4. Render reads `render.yaml` and shows one service: **housekeeping-board** (Docker, free,
   Frankfurt). Click **Apply** / **Create**.
5. You'll be prompted for the one secret marked `sync: false`: **`LLM_API_KEY`**. Paste your
   Anthropic key (`sk-ant-...`) into that box. It's stored encrypted on Render and is never in
   the repo. Leave the other variables at their pre-filled values.

---

## 3. Watch the build and get your URL

- Render starts the first build immediately. Open the service → **Logs** (or **Events**) tab.
- The build runs the Dockerfile: **Stage 1** runs `npm ci` + `vite build` (front end), then
  **Stage 2** installs Python deps and copies everything. This first build takes a few minutes.
- **Success looks like:** the log ends with the container starting and a line like
  `Startup: database ready (seeded 10 rooms)` followed by Uvicorn `Application startup complete`,
  and the service badge turns **Live** (green).
- Your URL is shown at the top of the service page, like
  `https://housekeeping-board.onrender.com`. Open it — you should see the board with 10 rooms.

**If the build fails:** copy the last ~30 lines of the build log and send them to me. Common
first-build issues are a missing `package-lock.json` (it's committed) or a pin that won't
resolve — the log will say which.

---

## 4. Keep it warm (free tier sleeps)

Free services **spin down after ~15 minutes** of no traffic, and the next request then waits
**~1 minute** while the container wakes (a cold start). To keep the demo link snappy, add a free
external uptime monitor that pings the health endpoint:

1. Sign up at **UptimeRobot** (<https://uptimerobot.com>) or **cron-job.org** (free).
2. Create an **HTTP(s)** monitor pointing at:
   `https://<your-url>.onrender.com/api/health`
3. Set the interval to **every 5–10 minutes** (must be **≤ 10 min** to stay ahead of the 15-min
   spin-down). The endpoint is cheap and returns `{"status":"ok"}`.

**Free-hours math:** Render's free web services share **750 instance-hours per month**. One
always-on service runs about **744 hours** in a 31-day month, so keeping this one warm uses
nearly the whole allowance — make sure it is your **only** running free web service, or Render
will suspend it partway through the month.

---

## 5. Cap spend and protect the key (Anthropic)

1. In the Anthropic console (<https://console.anthropic.com>) → **Billing / Limits**, set a
   **low monthly spend limit** (e.g. $5). The app's own daily cap (`LLM_DAILY_CALL_LIMIT=300`)
   is a second guardrail, but the console limit is the hard ceiling.
2. Make sure the key has a little credit on it (inference needs credits; listing models is free).
3. **Plan to revoke the key** after the review window closes. If you ever see it was committed
   anywhere, revoke it immediately and issue a new one.

---

## 6. Keep the link live for the review

The demo link must stay up **at least 2 weeks after you submit**. Put a calendar reminder for
**14 days out** to (a) confirm the link still loads and (b) only then consider revoking the key /
deleting the service. Don't delete it early.

---

## 7. Reset the demo data

State is **ephemeral** — it resets whenever the container restarts. To deliberately reset to the
clean seed (10 rooms, 4 dirty with one task each, no guest requests):

- Service page → **Manual Deploy** → **Deploy latest commit** (or **Restart service**).
- After it comes back Live, the board is the fresh seed again. Do this right before a demo so the
  board looks clean.

---

## 8. Troubleshooting

| Symptom | What it means / what to do |
|---|---|
| **Build fails** | Copy the last ~30 log lines and send them to me. |
| **502 / 503 for ~1 minute, then works** | Cold start after spin-down. Expected on free tier; the keep-warm monitor (step 4) hides it. Open the site yourself ~10 min before any demo to wake it. |
| **503 `{"error":"unavailable"}`** | The health check can't reach the database. Usually transient on boot; if it persists, Restart the service and check logs. |
| **Guest requests all go to "staff review"** | The LLM key is missing, invalid, or out of credit. Check the `LLM_API_KEY` env var on Render and your Anthropic balance. The app is working as designed — it never loses a request. |
| **"You're sending requests too quickly" (429)** | The per-IP rate limit (6/min). Wait a minute. Your typed message is preserved. |
| **Board looks different than expected / stale** | Data is ephemeral and resets on restart (step 7). Nothing is persisted between deploys. |
| **Site is slow on the first hit after a while** | Cold start (step 4). Subsequent requests are fast until it sleeps again. |
