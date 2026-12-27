def test_health(app):
    response = app.test_client().get("/api/v1/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok", "database": "connected"}


def test_cors_allows_only_the_frontend(app):
    client = app.test_client()
    good = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    bad = client.get("/api/v1/health", headers={"Origin": "http://evil.test"})
    assert good.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    assert "Access-Control-Allow-Origin" not in bad.headers
