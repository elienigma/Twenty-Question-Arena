import pytest
from fastapi.testclient import TestClient

from twenty import llm
from twenty import main
from twenty import rules
from twenty.game import Store


@pytest.fixture
def game(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    store = Store()
    monkeypatch.setattr(main, "store", store)
    client = TestClient(main.app, base_url="http://127.0.0.1:8401")
    game_id = store.create("elephant")
    return client, f"/games/{game_id}"


def test_page_and_local_protection(game):
    client, _ = game
    assert "Twenty Questions" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/", headers={"Host": "example.com"}).status_code == 400
    assert client.post("/games", headers={"Origin": "https://example.com"}).status_code == 403
    assert client.post("/games", headers={"Origin": "http://127.0.0.1:8401"}).status_code == 200


def test_guess_normalization():
    assert rules.is_correct("elephant", "an Elephant!")
    assert rules.is_correct("bicycle", "the bike")
    assert rules.is_correct("bicycle", "bicycles")
    assert not rules.is_correct("elephant", "elephant seal")


def test_question_and_public_view(game):
    client, url = game
    view = client.post(url + "/ask", json={"text": "Does it have a trunk?"}).json()
    assert view["history"][-1]["reply"] == "yes"
    assert view["used"] == 1
    assert "elephant" not in str(view).casefold()
    view = client.post(url + "/ask", json={"text": "Is it an elephant?"}).json()
    assert "elephant" not in str(view).casefold()


def test_guesses(game):
    client, url = game
    wrong = client.post(url + "/guess", json={"text": "elephant seal"}).json()
    assert wrong["status"] == "playing" and wrong["used"] == 1
    assert wrong["history"][-1]["reply"] == "No, that is not it."
    won = client.post(url + "/guess", json={"text": "an Elephant!"}).json()
    assert won["status"] == "won" and won["used"] == 2
    assert won["answer"] == "elephant"


@pytest.mark.parametrize("win", [False, True])
def test_move_twenty(game, win):
    client, url = game
    for _ in range(19):
        assert client.post(url + "/ask", json={"text": "Does it swim?"}).json()["status"] == "playing"
    if win:
        view = client.post(url + "/guess", json={"text": "elephant"}).json()
    else:
        view = client.post(url + "/ask", json={"text": "Does it swim?"}).json()
        assert view["history"][-1]["action"] == "reveal"
    assert view["status"] == ("won" if win else "lost")
    assert view["used"] == 20 and view["answer"] == "elephant"
    assert client.post(url + "/guess", json={"text": "elephant"}).status_code == 409


def test_hint(game, monkeypatch):
    client, url = game
    assert client.post(url + "/hint").status_code == 409
    for _ in range(10):
        view = client.post(url + "/ask", json={"text": "Does it swim?"}).json()
    assert view["hint_ready"]
    monkeypatch.setattr(llm, "ask", lambda *_: '{"hint": "It is an elephant."}')
    view = client.post(url + "/hint").json()
    assert view["history"][-1]["reply"] == rules.fallback_hint("elephant")
    assert view["used"] == 11 and not view["hint_ready"]
    assert client.post(url + "/hint").status_code == 409


def test_question_fallback(game, monkeypatch):
    client, url = game
    calls = []

    def bad_answer(*args):
        calls.append(args)
        return '{"answer": "maybe"}'

    monkeypatch.setattr(llm, "ask", bad_answer)
    response = client.post(url + "/ask", json={"text": "Does it swim?"})
    assert response.json()["history"][-1]["reply"] == "unclear"
    assert len(calls) == 2


@pytest.mark.parametrize("text", ["a", " " * 2, "a" * 201])
def test_invalid_question(game, text):
    client, url = game
    assert client.post(url + "/ask", json={"text": text}).status_code == 409
    assert client.get(url).json()["used"] == 0


def test_independent_sessions(game):
    client, url = game
    latest = client.post("/games").json()
    client.post(url + "/ask", json={"text": "Does it have a trunk?"})
    assert client.get("/games/latest").json() == latest
    assert client.get(url).json()["used"] == 1
