# Demo script (≤ 5 minutes, phone viewport, live site)

Record this on the **live URL** in a **phone-sized** view (real phone, or a desktop browser at
~390×844 / device-mode). Open the site ~10 minutes before recording so it's warm (free tier
sleeps after ~15 min). **Rehearse once end-to-end before the real take** — the AI step depends
on the live model, and one dry run catches a cold start or a typo in the room number.

Timings are a guide; the whole thing should land under 5:00.

---

**0:00 — Intro (one sentence).**
> "This is a small hotel housekeeping board — staff manage rooms, and guests send requests that
> an AI turns into tasks, with a human review fallback."

**0:15 — The board.** Show the board on the phone. Point out the **tabs** (Dirty / Occupied /
Ready) and the **"arriving today" badge** on a room. One line: "Dirty rooms are the work queue;
arrivals float to the top."

**0:45 — Clean a room end to end.** On the **Occupied** tab, tap a room → **Check out guest**.
It moves to **Dirty** with a cleaning task. Open it → **assign a cleaner** → **Mark cleaned** →
it becomes **Ready**. One line: "That's the full lifecycle — occupied, dirty, ready."

**1:45 — A request task that doesn't change the room.** Open an occupied room with an open
request task (or create one via the guest step first) and **mark the request task done** — note
the room **stays occupied**. "Requests are separate from the clean/dirty state."

**2:15 — The AI feature (the headline).** Go to **`/guest?room=103`** (the room is prefilled).
Type: *"Can I have extra towels, and please skip cleaning today."* → **Send**. Show the
**processed** screen listing what was understood. Go back to the board → room **103** now shows a
**towels task** and a **"Skip cleaning today"** badge. "The guest's words became exactly those
two things — nothing invented."

**3:30 — The fallback (why it's safe).** On `/guest`, send something vague like *"it's weird in
here."* Show the friendly "sent to staff" message. Go to **`/requests`** → the request is in the
review inbox with a reason → **resolve** it into a task. "When the AI isn't sure, a human decides
— nothing is lost or made up."

**4:30 — One honest trade-off.** One sentence, pick one:
> "This is a demo deploy, so the data is ephemeral — it resets on restart — and there's no login
> yet; both are written up in the notes as the first things I'd change."

**4:50 — Close.**
> "That's the board, the full room lifecycle, and the AI feature with its review fallback. Thanks
> for watching."

---

**Recording tip:** use your phone's built-in screen recorder (iOS Control Center / Android
Quick Settings) in portrait, or a desktop browser in device-mode with its recorder. Keep taps
deliberate and pause half a second after each so the viewer can follow.
