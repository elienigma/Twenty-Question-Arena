from threading import Lock
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from twenty import rules
from twenty.graph import build_graph


class Store:
    def __init__(self):
        self.graph = build_graph(InMemorySaver())
        self.games = {}
        self.latest_id = None
        self.lock = Lock()

    def create(self, secret_id=None):
        secret_id = rules.SECRET_BY_ID[secret_id]["id"] if secret_id else rules.pick_secret()["id"]
        game_id = uuid4().hex
        with self.lock:
            self.games[game_id] = (secret_id, Lock())
            self.latest_id = game_id
        return game_id

    def latest(self):
        with self.lock:
            game_id = self.latest_id
        return self.view(game_id) if game_id else None

    @staticmethod
    def config(game_id):
        return {"configurable": {"thread_id": game_id}}

    def check(self, game_id, turn):
        state = self.graph.get_state(self.config(game_id)).values
        if state.get("status", "playing") != "playing":
            raise rules.BadMove("This game is over.")
        action = turn.get("action")
        if action in ("ask", "guess"):
            return {"action": action, "text": rules.clean_line(turn.get("text", ""))}
        if action != "hint":
            raise rules.BadMove("Choose ask, guess or hint.")
        if state.get("hinted"):
            raise rules.BadMove("You already used your hint.")
        if state.get("used", 0) < rules.HINT_AFTER:
            raise rules.BadMove("The hint unlocks after 10 moves.")
        return {"action": "hint"}

    def play(self, game_id, turn):
        secret_id, lock = self.games[game_id]
        with lock:
            turn = self.check(game_id, turn)
            state = self.graph.invoke(
                {"turn": turn, "secret_id": secret_id}, self.config(game_id)
            )
            return self._view(game_id, secret_id, state)

    def view(self, game_id):
        secret_id, lock = self.games[game_id]
        with lock:
            state = self.graph.get_state(self.config(game_id)).values
            return self._view(game_id, secret_id, state)

    @staticmethod
    def _view(game_id, secret_id, state):
        secret = rules.SECRET_BY_ID[secret_id]
        status = state.get("status", "playing")
        used = state.get("used", 0)
        history = state.get("history", [])
        if status == "playing":
            history = [
                {**entry, "text": "[hidden]"}
                if "text" in entry and rules.mentions_secret(secret_id, entry["text"])
                else entry
                for entry in history
            ]
        view = {
            "id": game_id, "category": secret["category"], "history": history,
            "used": used, "max": rules.MAX_QUESTIONS, "status": status,
            "hint_ready": status == "playing" and used >= rules.HINT_AFTER and not state.get("hinted"),
        }
        if status != "playing":
            view["answer"] = secret["name"]
        return view
