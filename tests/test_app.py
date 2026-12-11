import asyncio
import importlib
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "a-long-test-password")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("TELEGRAM_API_ID", raising=False)
    monkeypatch.delenv("TELEGRAM_API_HASH", raising=False)
    import app
    importlib.reload(app)

    async def fake_authorized():
        return object()

    async def fake_groups(_):
        return [{"id": -100123, "title": "مجموعة تجريبية"}]

    monkeypatch.setattr(app, "authorized_client", fake_authorized)
    monkeypatch.setattr(app, "list_groups", fake_groups)
    with TestClient(app.app) as c:
        c.auth = ("admin", "a-long-test-password")
        yield c, app


def test_auth_and_csrf(web):
    c, _ = web
    assert c.get("/", auth=("admin", "wrong")).status_code == 401
    assert c.get("/").status_code == 200
    assert c.post("/api/schedules", json={"group_id": -100123, "message": "hello"}).status_code == 403


def test_schedule_lifecycle(web):
    c, app = web
    headers = {"X-Requested-With": "SendAuto"}
    assert c.post("/api/schedules", json={"group_id": 42, "message": "hello"}, headers=headers).status_code == 400
    before = time.time()
    r = c.post("/api/schedules", json={"group_id": -100123, "message": " hello "}, headers=headers)
    assert r.status_code == 200
    row = c.get("/api/schedules").json()[0]
    assert row["message"] == "hello"
    assert before + 3600 <= row["next_run"] <= time.time() + 3600
    assert c.patch("/api/schedules/-100123", json={"enabled": False}, headers=headers).status_code == 200
    assert c.get("/api/schedules").json()[0]["enabled"] == 0
    assert c.request("DELETE", "/api/schedules/-100123", json={}, headers=headers).status_code == 200
    assert c.get("/api/schedules").json() == []


def test_scheduler_sends_due_once_and_advances(web, monkeypatch):
    _, app = web
    class FakeClient:
        sent = []
        async def is_user_authorized(self):
            return True
        async def send_message(self, group_id, message):
            self.sent.append((group_id, message))
    fake = FakeClient()
    async def connected():
        return fake
    async def stop(_):
        raise asyncio.CancelledError()
    monkeypatch.setattr(app, "client", fake)
    monkeypatch.setattr(app, "connected_client", connected)
    monkeypatch.setattr(app.asyncio, "sleep", stop)
    with app.database() as db:
        db.execute("INSERT INTO schedules(group_id, group_title, message, next_run) VALUES (?, ?, ?, ?)", (-100123, "Group", "hello", time.time()-1))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(app.scheduler_loop())
    assert fake.sent == [(-100123, "hello")]
    with app.database() as db:
        row = db.execute("SELECT * FROM schedules").fetchone()
    assert row["next_run"] > time.time() + 3590
    assert row["last_sent"] is not None
    monkeypatch.setattr(app, "client", None)
