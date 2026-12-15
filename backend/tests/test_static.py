"""Single-origin serving: the app serves the built SPA and /api from one origin.

We build a throwaway dist/ in a temp folder (index.html + a hashed asset + a real
favicon), point the app at it, and assert the SPA fallback, the JSON-only API, and
the cache headers. A final test proves the app still boots API-only with no dist.
"""

import pytest
from fastapi.testclient import TestClient

import app.config as config_module
import app.db as db_module
import app.main as main_module
from app.db import get_db
from app.llm import get_llm_client

INDEX_HTML = "<!doctype html><html><body><div id=\"root\">BOARD APP</div></body></html>"


def _build_app(engine, session_factory, fake_llm, monkeypatch, dist_dir):
    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", session_factory)
    monkeypatch.setattr(main_module, "SessionLocal", session_factory)
    monkeypatch.setattr(config_module.settings, "frontend_dist_dir", str(dist_dir))

    app = main_module.create_app()

    def _get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_llm_client] = lambda: fake_llm
    return app


@pytest.fixture
def dist(tmp_path):
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    # A hashed build asset (content kept over 500 bytes so gzip would apply).
    (d / "assets" / "index-abc123.js").write_text("export const x = 1;\n" * 60, encoding="utf-8")
    (d / "favicon.ico").write_bytes(b"\x00\x01\x02\x03favicon")
    return d


@pytest.fixture
def spa_client(engine, session_factory, fake_llm, monkeypatch, dist):
    app = _build_app(engine, session_factory, fake_llm, monkeypatch, dist)
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("path", ["/", "/requests", "/guest", "/guest?room=103", "/something-unknown"])
def test_client_routes_serve_index_html(spa_client, path):
    resp = spa_client.get(path)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "BOARD APP" in resp.text


def test_index_html_is_no_cache(spa_client):
    resp = spa_client.get("/")
    assert resp.headers["cache-control"] == "no-cache"


def test_unknown_api_path_returns_json_404(spa_client):
    resp = spa_client.get("/api/nope")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/json")
    assert resp.json() == {"error": "not_found", "message": "Not found."}


def test_wrong_method_on_api_returns_json_405(spa_client):
    # GET-only endpoint hit with DELETE -> standard JSON 405, never HTML.
    resp = spa_client.delete("/api/rooms")
    assert resp.status_code == 405
    assert resp.headers["content-type"].startswith("application/json")
    assert resp.json()["error"] == "method_not_allowed"


def test_docs_still_served(spa_client):
    resp = spa_client.get("/docs")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    # The OpenAPI schema is JSON, not the SPA shell.
    schema = spa_client.get("/openapi.json")
    assert schema.status_code == 200
    assert schema.json()["info"]["title"] == "Housekeeping Board API"


def test_asset_has_immutable_cache_header(spa_client):
    resp = spa_client.get("/assets/index-abc123.js")
    assert resp.status_code == 200
    assert resp.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_real_file_served_from_dist(spa_client):
    resp = spa_client.get("/favicon.ico")
    assert resp.status_code == 200
    assert resp.content == b"\x00\x01\x02\x03favicon"


def test_api_still_json_and_working(spa_client):
    assert spa_client.get("/api/health").json() == {"status": "ok"}
    rooms = spa_client.get("/api/rooms")
    assert rooms.status_code == 200
    assert isinstance(rooms.json(), list)


def test_csp_on_spa_html_only(spa_client):
    # The SPA shell carries a strict CSP...
    root = spa_client.get("/")
    csp = root.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "form-action 'self'" in csp
    # 'unsafe-inline' is permitted for styles but there is no inline-script allowance.
    assert "style-src 'self' 'unsafe-inline'" in csp
    assert "script-src" not in csp  # scripts fall back to default-src 'self'


def test_no_csp_on_docs_but_baseline_headers_present(spa_client):
    # /docs loads Swagger assets from a CDN, so it must NOT get the 'self' CSP...
    docs = spa_client.get("/docs")
    assert docs.status_code == 200
    header_keys = {k.lower() for k in docs.headers}
    assert "content-security-policy" not in header_keys
    # ...but the baseline security headers still apply.
    assert docs.headers["x-frame-options"] == "DENY"
    assert docs.headers["x-content-type-options"] == "nosniff"


def test_security_headers_on_spa_html(spa_client):
    root = spa_client.get("/")
    assert root.headers["x-content-type-options"] == "nosniff"
    assert root.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert root.headers["x-frame-options"] == "DENY"


def test_boots_api_only_when_dist_missing(engine, session_factory, fake_llm, monkeypatch, tmp_path):
    missing = tmp_path / "no-dist"
    app = _build_app(engine, session_factory, fake_llm, monkeypatch, missing)
    with TestClient(app) as c:
        # API works...
        assert c.get("/api/health").json() == {"status": "ok"}
        # ...but with no SPA mounted, an unknown route is a JSON 404, not HTML.
        root = c.get("/")
        assert root.status_code == 404
        assert root.headers["content-type"].startswith("application/json")
        assert root.json()["error"] == "not_found"
