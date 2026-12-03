from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from twenty import localweb
from twenty.game import Store
from twenty.rules import BadMove

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
localweb.protect(app)
store = Store()


class MoveText(BaseModel):
    text: str


@app.exception_handler(BadMove)
async def bad_move(request: Request, error: BadMove):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(KeyError)
async def missing_game(request: Request, error: KeyError):
    return JSONResponse({"detail": "Game not found."}, status_code=404)


@app.post("/games")
def create_game():
    return store.view(store.create())


@app.get("/games/latest")
def latest_game():
    return store.latest()


@app.get("/games/{game_id}")
def get_game(game_id: str):
    return store.view(game_id)


@app.post("/games/{game_id}/ask")
def ask(game_id: str, move: MoveText):
    return store.play(game_id, {"action": "ask", "text": move.text})


@app.post("/games/{game_id}/guess")
def guess(game_id: str, move: MoveText):
    return store.play(game_id, {"action": "guess", "text": move.text})


@app.post("/games/{game_id}/hint")
def hint(game_id: str):
    return store.play(game_id, {"action": "hint"})


localweb.serve_page(app)

if __name__ == "__main__":
    localweb.run(app, 8401)
