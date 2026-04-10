"""Tests for the FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from notification_engine.api.app import create_app
from notification_engine.config import Settings


@pytest.fixture
def client():
    settings = Settings()
    settings.db_path = ":memory:"
    app = create_app(settings)
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] in ("healthy", "degraded")


def test_register_device(client):
    r = client.post("/devices", json={"user_id": "u1", "token": "tok1", "platform": "ios"})
    assert r.status_code == 200
    assert r.json()["status"] == "registered"


def test_send_notification(client):
    # Register first
    client.post("/devices", json={"user_id": "u1", "token": "ios-tok", "platform": "ios"})
    # Send
    r = client.post("/notify", json={"user_id": "u1", "title": "Hello", "body": "World"})
    assert r.status_code == 200
    data = r.json()
    assert data["devices_targeted"] == 1
    assert data["results"][0]["status"] == "sent"


def test_send_no_devices(client):
    r = client.post("/notify", json={"user_id": "nobody", "title": "T", "body": "B"})
    assert r.status_code == 200
    assert r.json()["devices_targeted"] == 0


def test_get_notification_status(client):
    client.post("/devices", json={"user_id": "u1", "token": "tok1", "platform": "ios"})
    send = client.post("/notify", json={"user_id": "u1", "title": "T", "body": "B"})
    nid = send.json()["notification_id"]
    r = client.get(f"/notifications/{nid}")
    assert r.status_code == 200
    assert len(r.json()["attempts"]) == 1


def test_get_notification_not_found(client):
    r = client.get("/notifications/nonexistent")
    assert r.status_code == 404


def test_stats(client):
    r = client.get("/stats")
    assert r.status_code == 200
    assert "metrics" in r.json()


def test_track_open(client):
    client.post("/devices", json={"user_id": "u1", "token": "tok1", "platform": "ios"})
    send = client.post("/notify", json={"user_id": "u1", "title": "T", "body": "B"})
    nid = send.json()["notification_id"]
    r = client.post("/track/open", json={"notification_id": nid, "device_token": "tok1"})
    assert r.status_code == 200
