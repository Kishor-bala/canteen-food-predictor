"""Tests for Vercel production hardening, SPA fallback, stateless override, and deliverables."""

from fastapi.testclient import TestClient


def test_spa_fallback_and_deliverables_and_stateless_override(monkeypatch):
    import app.api as api_mod

    client = TestClient(api_mod.app)

    # 1. Deliverables download works (including PDF)
    pdf_resp = client.get("/api/deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")

    # 2. Unknown /api route and missing static asset return 404 (never text/html index)
    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
    missing_js = client.get("/assets/missing-bundle.js")
    assert missing_js.status_code == 404
    missing_ico = client.get("/favicon.ico")
    assert missing_ico.status_code == 404

    # 3. Client SPA route (/predict) returns index.html when build exists
    spa_resp = client.get("/predict")
    assert spa_resp.status_code == 200
    assert "text/html" in spa_resp.headers["content-type"]

    # 4. Stateless override succeeds even if _ORCHESTRA_CACHE was evicted (cold Vercel instance)
    tok = client.post("/api/auth/demo").json()["token"]
    api_mod._ORCHESTRA_CACHE.clear()
    ov_resp = client.post(
        "/api/override",
        json={
            "source_cache_key": "evicted-key",
            "service_date": "2026-08-02",
            "meal_slot": "Lunch",
            "item_id": "SOUTH_INDIAN_MEALS",
            "recommended_qty": 140,
            "overridden_qty": 150,
            "point_forecast": 135.0,
            "reason": "Campus fest",
        },
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert ov_resp.status_code == 200
    assert ov_resp.json()["status"] == "saved"
    assert ov_resp.json()["tradeoff"]["overridden_qty"] == 150

    # 5. Vercel production mode disables local SQLite demo/login/register
    monkeypatch.setattr(api_mod, "IS_VERCEL", True)
    monkeypatch.setattr(api_mod, "is_firebase_configured", lambda: False)
    health = client.get("/api/health").json()
    assert health["status"] == "degraded"
    assert health["environment"] == "vercel"
    assert health["firebase_configured"] is False
    assert client.post("/api/auth/demo").status_code == 403
    assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "secret"}).status_code == 403
