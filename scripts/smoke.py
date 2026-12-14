#!/usr/bin/env python3
"""End-to-end smoke test for the single-origin product.

Safe to run against a live site: it walks a real occupied room through its full
lifecycle and checks it back in, so the room ends in the same state it started.
The one guest request it files targets a non-existent room, lands in staff review,
and is then dismissed (the record stays, as a dismissed "[smoke test]" entry —
nothing is ever deleted). With --llm it also files one real request on an occupied
room; that leaves a processed record behind (and is printed as such).

Usage (works the same in PowerShell and bash):
    python scripts/smoke.py                         # default http://127.0.0.1:8000
    python scripts/smoke.py http://127.0.0.1:8000
    python scripts/smoke.py --llm                   # also exercise the real AI path

Prints PASS/FAIL per step and exits non-zero if any step fails.
"""

import argparse
import sys

import httpx

_results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    _results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" - {detail}" if detail else ""))
    return ok


def _is_html(resp: httpx.Response) -> bool:
    return resp.status_code == 200 and resp.headers.get("content-type", "").startswith(
        "text/html"
    )


def run(base: str, with_llm: bool) -> int:
    client = httpx.Client(base_url=base, timeout=20.0)

    # --- Static pages + API error shape ------------------------------------
    for path in ("/", "/requests", "/guest"):
        r = client.get(path)
        check(f"GET {path} serves HTML 200", _is_html(r), f"status={r.status_code}")

    health = client.get("/api/health")
    check(
        "GET /api/health ok",
        health.status_code == 200 and health.json().get("status") == "ok",
        f"status={health.status_code}",
    )

    nope = client.get("/api/nope")
    check(
        "GET /api/nope is JSON 404",
        nope.status_code == 404
        and nope.headers.get("content-type", "").startswith("application/json")
        and nope.json().get("error") == "not_found",
        f"status={nope.status_code}",
    )

    # --- Lifecycle journey on a real occupied room (restored at the end) ----
    rooms = client.get("/api/rooms").json()
    occupied = next((r for r in rooms if r["status"] == "occupied"), None)
    if not check("Found an occupied room to drive", occupied is not None):
        return _summary()  # can't continue the journey

    number = occupied["number"]

    co = client.post(f"/api/rooms/{number}/checkout")
    cleaning = next(
        (t for t in co.json().get("open_tasks", []) if t["type"] == "cleaning"), None
    ) if co.status_code == 200 else None
    check(
        f"Checkout {number}: occupied -> dirty + cleaning task",
        co.status_code == 200 and co.json()["status"] == "dirty" and cleaning is not None,
        f"status={co.status_code}",
    )

    if cleaning is not None:
        cleaners = client.get("/api/cleaners").json()
        if cleaners:
            asg = client.patch(
                f"/api/tasks/{cleaning['id']}",
                json={"assigned_cleaner_id": cleaners[0]["id"]},
            )
            check(
                f"Assign cleaner {cleaners[0]['name']} to the cleaning task",
                asg.status_code == 200,
                f"status={asg.status_code}",
            )
        else:
            check("Cleaners available to assign", False, "GET /api/cleaners was empty")

        done = client.patch(f"/api/tasks/{cleaning['id']}", json={"status": "done"})
        check(
            f"Complete cleaning task: dirty -> ready",
            done.status_code == 200 and done.json()["status"] == "ready",
            f"status={done.status_code}",
        )

    ci = client.post(f"/api/rooms/{number}/checkin")
    check(
        f"Check in {number}: ready -> occupied (state restored)",
        ci.status_code == 200 and ci.json()["status"] == "occupied",
        f"status={ci.status_code}",
    )

    # --- Guest request for a non-existent room -> review -> dismiss ---------
    gr = client.post(
        "/api/guest-requests",
        json={"room_number": "0000", "text": "[smoke test] please ignore"},
    )
    gr_ok = gr.status_code == 201 and gr.json()["status"] == "needs_review"
    check("Guest request for unknown room -> needs_review", gr_ok, f"status={gr.status_code}")
    if gr_ok:
        rid = gr.json()["id"]
        dis = client.post(f"/api/guest-requests/{rid}/dismiss")
        check(
            "Dismiss the smoke-test request",
            dis.status_code == 200 and dis.json()["status"] == "dismissed",
            f"status={dis.status_code}",
        )

    # --- Optional: real AI path on an occupied room ------------------------
    if with_llm:
        llm = client.post(
            "/api/guest-requests",
            json={"room_number": number, "text": "Please bring extra towels."},
        )
        processed = llm.status_code == 201 and llm.json()["status"] == "processed"
        check("[--llm] Real guest request -> processed", processed, f"status={llm.status_code}")
        if processed:
            body = llm.json()
            print(
                f"       NOTE: leaves a processed guest-request record (id={body['id']}) "
                f"and created tasks: {[t['title'] for t in body.get('created_tasks', [])]}"
            )

    client.close()
    return _summary()


def _summary() -> int:
    passed = sum(1 for _, ok, _ in _results if ok)
    failed = [name for name, ok, _ in _results if not ok]
    print(f"\n{passed}/{len(_results)} checks passed.")
    if failed:
        print("FAILURES:")
        for name in failed:
            print(f"  - {name}")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "base", nargs="?", default="http://127.0.0.1:8000", help="Base URL of the running app"
    )
    parser.add_argument(
        "--llm", action="store_true", help="Also exercise the real AI path (needs a live LLM key)"
    )
    args = parser.parse_args()
    print(f"Smoke testing {args.base}  (--llm={'on' if args.llm else 'off'})\n")
    try:
        return run(args.base, args.llm)
    except httpx.HTTPError as exc:
        print(f"[FAIL] could not reach {args.base}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
