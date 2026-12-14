import main


def test_healthcheck_ok(client, monkeypatch):
    monkeypatch.setattr(main, "check_db", lambda: True)
    r = client.get("/healthcheck")
    assert r.status_code == 200
    assert r.json()["database"] == "connected"


def test_healthcheck_returns_503_when_database_is_down(client, monkeypatch):
    monkeypatch.setattr(main, "check_db", lambda: False)
    r = client.get("/healthcheck")
    assert r.status_code == 503
    assert r.json()["database"] == "disconnected"
    