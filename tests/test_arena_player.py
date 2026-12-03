import sqlite3
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from twenty import api, setup, rules

ORIGIN = "http://127.0.0.1:8401"
PASSWORD = "test-password-only"


@pytest.fixture
def local_data(monkeypatch, tmp_path):
    monkeypatch.setenv("ARENA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_ENGINE", "sqlite")
    monkeypatch.setenv("ARENA_PLAYER", "0")
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(rules, "pick_secret", lambda: rules.SECRET_BY_ID["pizza"])
    return tmp_path


def client():
    return TestClient(api.app, base_url=ORIGIN, headers={"Origin": ORIGIN}, client=("127.0.0.1", 5555))


def test_account_and_round_survive_restart(local_data):
    account = {"username": "Pilot", "password": PASSWORD, "email": "one@example.org"}
    with client() as first:
        created = first.post("/api/register", json=account)
        assert created.status_code == 201
        player_id = created.json()["player_id"]
        assert first.post("/api/register", json={**account, "username": "pilot"}).status_code == 409
        assert first.post("/api/register", json={**account, "username": "Other",
                                               "email": "ONE@example.org"}).status_code == 409
        before = first.post("/api/round").json()
        url = f"/api/round/{before['id']}/move"
        hit = first.post(url, json={"action": "guess", "text": "banana"}).json()
        assert (hit["used"], hit["hits"], hit["status"]) == (1, 1, "playing")
        assert first.get("/api/round").json() == hit
    with client() as restarted:
        assert restarted.post("/api/login", json=account).json()["player_id"] == player_id
        assert restarted.get("/api/round").json() == hit
        won = restarted.post(url, json={"action": "guess", "text": "pizza"}).json()
        assert (won["status"], won["score"]) == ("won", 280)
        assert restarted.get("/api/leaderboard").json()[0]["best_score"] == 280
    with sqlite3.connect(local_data / "arena.sqlite3") as conn:
        with pytest.raises(sqlite3.IntegrityError, match="cannot change"):
            conn.execute("UPDATE arena_players SET player_id='another-id'")


def test_first_run_bring_your_own_key(local_data, monkeypatch):
    monkeypatch.setenv("ARENA_PLAYER", "1")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    key = "mock-key-for-testing"
    monkeypatch.setattr(setup, "OpenAI", lambda **kwargs: FakeOpenAI(kwargs["api_key"]))
    with client() as session:
        assert session.get("/api/setup/status").json()["required"] is True
        assert session.post("/api/register", json={"username": "Pilot", "password": PASSWORD}).status_code == 428
        assert session.post("/api/setup/test-key", json={"key": "rejected"}).status_code == 400
        ticket = session.post("/api/setup/test-key", json={"key": key}).json()["ticket"]
        assert session.post("/api/setup/save", json={"key": "different", "ticket": ticket}).status_code == 400
        assert session.post("/api/setup/save", json={"key": key, "ticket": ticket, "skip_email": True}).status_code == 200
        status = session.get("/api/setup/status")
        assert status.json()["last_four"] == key[-4:]
        assert status.json()["required"] is False
        assert key not in status.text
        assert session.post("/api/forgot", json={"username": "Pilot"}).status_code == 409
        assert session.post("/api/setup/test-key", headers={"Origin": "http://example.org"},
                            json={"key": key}).status_code == 403


class FakeOpenAI:
    def __init__(self, key):
        self.key = key
        self.responses = SimpleNamespace(create=self.respond)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def respond(self, **_):
        if self.key != "mock-key-for-testing":
            raise ValueError("Rejected")


def test_password_reset_link_is_single_use(local_data, monkeypatch):
    sent = []
    monkeypatch.setattr(setup, "configured_mail", lambda: {"address": "sender@example.org"})
    monkeypatch.setattr(setup, "deliver", lambda *args: sent.append(args))
    with client() as session:
        account = {"username": "Pilot", "password": PASSWORD, "email": "pilot@example.org"}
        assert session.post("/api/register", json=account).status_code == 201
        assert session.post("/api/forgot", json={"username": "Pilot"}).status_code == 200
        assert sent[0][1] == account["email"]
        token = sent[0][-1].split("#reset=", 1)[1]
        payload = {"token": token, "password": "new-test-password"}
        assert session.post("/api/reset", json=payload).status_code == 200
        assert session.post("/api/reset", json=payload).status_code == 400
        assert session.get("/api/me").status_code == 401
        assert session.post("/api/login", json={**account, "password": payload["password"]}).status_code == 200
