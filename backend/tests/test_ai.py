"""AI feature and staff review. Driven through the FakeLLMClient so no real
provider is needed. The core promise under test: nothing is ever lost — every
non-success path lands in needs_review with the raw text intact and no tasks."""

from sqlalchemy import func, select

from app.llm import LLMError, NullLLMClient, build_llm_client
from app.models import GuestRequest, GuestRequestStatus, Task


def _submit(client, room, text):
    return client.post("/api/guest-requests", json={"room_number": room, "text": text})


def _task_count(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(Task))


# --- success ---------------------------------------------------------------

def test_valid_output_creates_task_and_sets_skip_flag(client, session_factory, fake_llm):
    # The brief's example: "extra towels, and please skip cleaning today" on 103.
    fake_llm.response = {
        "items": [
            {"kind": "task", "title": "Bring extra towels"},
            {"kind": "skip_cleaning", "title": "Guest asked to skip cleaning today"},
        ],
        "unclear": False,
        "reason": None,
    }
    resp = _submit(client, "103", "Can I have extra towels, and please skip cleaning today.")
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "processed"
    assert len(body["created_tasks"]) == 1  # only the "task" item becomes a Task
    assert body["created_tasks"][0]["type"] == "request"
    assert body["created_tasks"][0]["guest_request_id"] == body["id"]

    # The skip flag is set and the request task shows on the room board.
    room = client.get("/api/rooms/103").json()
    assert room["skip_cleaning_today"] is True
    assert any(t["title"] == "Bring extra towels" for t in room["open_tasks"])


# --- every needs_review cause: no tasks, raw text kept --------------------

def _assert_needs_review_no_tasks(resp, session_factory, raw):
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "needs_review"
    assert body["raw_text"] == raw
    assert body["created_tasks"] == []
    assert _task_count(session_factory) == 4  # only the 4 seeded cleaning tasks


def test_garbage_non_dict_output(client, session_factory, fake_llm):
    fake_llm.response = {"totally": "wrong shape"}
    raw = "something"
    resp = _submit(client, "103", raw)
    _assert_needs_review_no_tasks(resp, session_factory, raw)


def test_unclear_true(client, session_factory, fake_llm):
    fake_llm.response = {"items": [], "unclear": True, "reason": "ambiguous"}
    resp = _submit(client, "103", "hmm")
    _assert_needs_review_no_tasks(resp, session_factory, "hmm")


def test_empty_items(client, session_factory, fake_llm):
    fake_llm.response = {"items": [], "unclear": False, "reason": None}
    resp = _submit(client, "103", "hello there")
    _assert_needs_review_no_tasks(resp, session_factory, "hello there")


def test_unknown_item_kind(client, session_factory, fake_llm):
    fake_llm.response = {
        "items": [{"kind": "nonsense", "title": "x"}],
        "unclear": False,
        "reason": None,
    }
    resp = _submit(client, "103", "do something weird")
    _assert_needs_review_no_tasks(resp, session_factory, "do something weird")


def test_llm_error_timeout(client, session_factory, fake_llm):
    fake_llm.error = LLMError("LLM request timed out")
    resp = _submit(client, "103", "extra pillows")
    _assert_needs_review_no_tasks(resp, session_factory, "extra pillows")


def test_no_api_key_falls_back(client, session_factory, fake_llm):
    # Simulate NullLLMClient (no provider/key) via its real error.
    fake_llm.error = LLMError("LLM is not configured")
    resp = _submit(client, "103", "extra pillows")
    _assert_needs_review_no_tasks(resp, session_factory, "extra pillows")


def test_unknown_room_is_not_sent_to_llm(client, session_factory, fake_llm):
    raw = "towels please"
    resp = _submit(client, "999", raw)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "needs_review"
    assert body["room_number"] is None
    assert "999" in body["error"]
    assert body["created_tasks"] == []
    assert fake_llm.calls == []  # LLM never called


def test_non_occupied_room_is_not_sent_to_llm(client, session_factory, fake_llm):
    resp = _submit(client, "109", "towels please")  # 109 seeded ready
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "needs_review"
    assert "no checked-in guest" in body["error"]
    assert fake_llm.calls == []


def test_request_persisted_even_if_llm_raises(client, session_factory, fake_llm):
    fake_llm.error = LLMError("boom")
    _submit(client, "103", "keep this")
    with session_factory() as db:
        rows = db.scalars(select(GuestRequest).where(GuestRequest.raw_text == "keep this")).all()
    assert len(rows) == 1
    assert rows[0].status == GuestRequestStatus.needs_review


# --- staff review ----------------------------------------------------------

def test_resolve_creates_tasks_and_marks_processed(client, session_factory, fake_llm):
    fake_llm.error = LLMError("down")  # force needs_review
    req_id = _submit(client, "103", "please bring a toothbrush").json()["id"]

    resolve = client.post(
        f"/api/guest-requests/{req_id}/resolve",
        json={"items": [{"kind": "task", "title": "Bring a toothbrush"}]},
    )
    assert resolve.status_code == 200
    body = resolve.json()
    assert body["status"] == "processed"
    assert len(body["created_tasks"]) == 1
    assert body["created_tasks"][0]["guest_request_id"] == req_id


def test_resolve_twice_conflicts(client, fake_llm):
    fake_llm.error = LLMError("down")
    req_id = _submit(client, "103", "toothbrush").json()["id"]
    items = {"items": [{"kind": "task", "title": "Bring a toothbrush"}]}
    assert client.post(f"/api/guest-requests/{req_id}/resolve", json=items).status_code == 200
    second = client.post(f"/api/guest-requests/{req_id}/resolve", json=items)
    assert second.status_code == 409
    assert second.json()["error"] == "request_not_pending"


def test_dismiss_keeps_record_and_blocks_second_action(client, fake_llm):
    fake_llm.error = LLMError("down")
    req_id = _submit(client, "103", "nonsense message").json()["id"]

    dismissed = client.post(f"/api/guest-requests/{req_id}/dismiss")
    assert dismissed.status_code == 200
    assert dismissed.json()["status"] == "dismissed"

    # Still visible via GET with the dismissed filter.
    listed = client.get("/api/guest-requests", params={"status": "dismissed"}).json()
    assert any(r["id"] == req_id for r in listed)

    # Dismissing again is a conflict.
    again = client.post(f"/api/guest-requests/{req_id}/dismiss")
    assert again.status_code == 409


def test_build_llm_client_is_null_when_unconfigured(monkeypatch):
    # Control the config here so the test is hermetic — it must not depend on
    # whether a developer happens to have a real key in backend/.env.
    import app.llm as llm_module

    monkeypatch.setattr(llm_module.settings, "llm_provider", None)
    monkeypatch.setattr(llm_module.settings, "llm_api_key", None)
    assert isinstance(build_llm_client(), NullLLMClient)


def test_build_llm_client_is_anthropic_when_configured(monkeypatch):
    # With a provider + key present, the factory wires up the real client.
    from app.llm import AnthropicLLMClient

    import app.llm as llm_module

    monkeypatch.setattr(llm_module.settings, "llm_provider", "anthropic")
    monkeypatch.setattr(llm_module.settings, "llm_api_key", "sk-ant-test-not-real")
    monkeypatch.setattr(llm_module.settings, "llm_model", "claude-haiku-5-5")
    assert isinstance(build_llm_client(), AnthropicLLMClient)
