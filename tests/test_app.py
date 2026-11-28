import importlib

import pytest


@pytest.fixture()
def client():
    from app import main
    main.app.config["TESTING"] = True
    return main.app.test_client()


def test_add_function():
    from app.main import add
    assert add(2, 3) == 5


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.get_json()
    assert {"message", "env", "version"} <= body.keys()


def test_health_and_ready(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_api_add(client):
    r = client.get("/api/add/4/6")
    assert r.status_code == 200
    assert r.get_json()["result"] == 10


def test_fail_health_flag(monkeypatch):
    monkeypatch.setenv("FAIL_HEALTH", "true")
    from app import main
    importlib.reload(main)
    c = main.app.test_client()
    assert c.get("/healthz").status_code == 500
    assert c.get("/readyz").status_code == 503
    monkeypatch.setenv("FAIL_HEALTH", "false")
    importlib.reload(main)
