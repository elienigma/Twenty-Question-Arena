import hashlib
import json
import secrets
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from twenty import db, setup
from twenty.paths import ROOT
from twenty import localweb
from twenty import rules
from twenty.game import Store
from twenty.llm import PlayerKeyRejected
from twenty.graph import build_graph

STATIC = Path(__file__).with_name("arena_static")
COOKIE = "twenty_arena_session"
SESSION_SECONDS = 7 * 24 * 60 * 60
HASHER = PasswordHasher()
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
GRAPH = build_graph(None)


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
localweb.protect(app)
app.include_router(setup.router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    return JSONResponse({"detail": "Check the form fields and try again."}, status_code=422)



@app.middleware("http")
async def protect_writes(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin != f"{request.url.scheme}://{request.headers.get('host')}":
            return JSONResponse({"detail": "Open the Arena page on this server."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(rules.BadMove)
async def bad_move(request, error):
    return JSONResponse({"detail": str(error)}, status_code=409)


class Login(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,24}$")
    password: str = Field(min_length=1, max_length=128)


class Registration(Login):
    email: str = Field(default="", max_length=254)
    password: str = Field(min_length=12, max_length=128)


class EmailChange(BaseModel):
    email: str = Field(max_length=254)


class UsernameChange(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,24}$")


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class Move(BaseModel):
    action: Literal["ask", "guess", "hint"]
    text: str = Field(default="", max_length=200)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def read_token(request):
    token = request.cookies.get(COOKIE, "")
    return token_hash(token) if 0 < len(token) <= 100 else ""


def public_player(row):
    return {"player_id": str(row["player_id"]), "username": row["username"]}


def signed_in(request: Request):
    if setup.needs_setup():
        raise HTTPException(428, "Set up your OpenAI key first.")
    key = read_token(request)
    if key:
        with db.connect() as conn:
            row = conn.execute(
                """SELECT p.player_id, p.username FROM arena_players p
                   JOIN arena_sessions s USING (player_id)
                   WHERE s.token_hash = %s AND s.expires_at > %s""",
                (key, db.now()),
            ).fetchone()
        if row:
            return row
    raise HTTPException(401, "Sign in to continue.")


def start_session(conn, player_id, old_token):
    conn.execute("DELETE FROM arena_sessions WHERE token_hash = %s OR expires_at <= %s", (old_token, db.now()))
    token = secrets.token_urlsafe(32)
    conn.execute(
        """INSERT INTO arena_sessions VALUES (%s, %s, %s)""",
        (token_hash(token), player_id, db.now() + timedelta(seconds=SESSION_SECONDS)),
    )
    return token


def send_cookie(response, token):
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict")


@app.post("/api/register", status_code=201)
def register(data: Registration, request: Request, response: Response):
    if setup.needs_setup():
        raise HTTPException(428, "Set up your OpenAI key first.")
    if data.email and not setup.EMAIL.fullmatch(data.email):
        raise HTTPException(422, "Enter a valid email address.")
    password_hash = HASHER.hash(data.password)
    try:
        with db.connect(write=True) as conn:
            row = conn.execute(
                """INSERT INTO arena_players (player_id, username, password_hash, email) VALUES (%s, %s, %s, %s)
                   RETURNING player_id, username""",
                (uuid4(), data.username, password_hash, data.email or None),
            ).fetchone()
            token = start_session(conn, row["player_id"], read_token(request))
    except db.UNIQUE_ERRORS:
        raise HTTPException(409, "That username or email is already taken.") from None
    send_cookie(response, token)
    return public_player(row)


@app.post("/api/login")
def login(data: Login, request: Request, response: Response):
    if setup.needs_setup():
        raise HTTPException(428, "Set up your OpenAI key first.")
    with db.connect(write=True) as conn:
        row = conn.execute(
            """SELECT * FROM arena_players WHERE lower(username) = lower(%s)""",
            (data.username,), lock=True,
        ).fetchone()
        try:
            HASHER.verify(row["password_hash"] if row else DUMMY_HASH, data.password)
        except VerifyMismatchError:
            raise HTTPException(401, "Incorrect username or password.") from None
        if row is None:
            raise HTTPException(401, "Incorrect username or password.")
        token = start_session(conn, row["player_id"], read_token(request))
    send_cookie(response, token)
    return public_player(row)


@app.post("/api/logout")
def logout(request: Request, response: Response):
    with db.connect(write=True) as conn:
        conn.execute("DELETE FROM arena_sessions WHERE token_hash = %s", (read_token(request),))
    response.delete_cookie(COOKIE)
    return {"ok": True}


class ForgotPassword(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,24}$")


class ResetPassword(BaseModel):
    token: str = Field(min_length=30, max_length=100, repr=False)
    password: str = Field(min_length=12, max_length=128, repr=False)


def email_reset(mail, recipient, link):
    try:
        setup.deliver(mail, recipient, "Reset your Arena password", f"Open this link within 30 minutes: {link}")
    except (OSError, setup.smtplib.SMTPException):
        pass


@app.post("/api/forgot")
def forgot(data: ForgotPassword, request: Request, tasks: BackgroundTasks):
    mail = setup.configured_mail()
    if not mail:
        raise HTTPException(409, "Password reset is off. Add an email in Settings.")
    with db.connect(write=True) as conn:
        user = conn.execute(
            "SELECT player_id, email FROM arena_players WHERE lower(username) = lower(%s)",
            (data.username,), lock=True,
        ).fetchone()
        if user and user["email"]:
            token = secrets.token_urlsafe(32)
            conn.execute("DELETE FROM arena_password_resets WHERE player_id = %s", (user["player_id"],))
            conn.execute(
                "INSERT INTO arena_password_resets VALUES (%s, %s, %s)",
                (token_hash(token), user["player_id"], db.now() + timedelta(minutes=30)),
            )
            link = f"{request.base_url}#reset={token}"
            tasks.add_task(email_reset, mail, user["email"], link)
    return {"ok": True}


@app.post("/api/reset")
def reset(data: ResetPassword):
    with db.connect(write=True) as conn:
        key = token_hash(data.token)
        reset_row = conn.execute(
            "SELECT player_id FROM arena_password_resets WHERE token_hash = %s AND expires_at > %s",
            (key, db.now()), lock=True,
        ).fetchone()
        if reset_row is None:
            raise HTTPException(400, "That reset link is invalid or expired.")
        player_id = reset_row["player_id"]
        conn.execute("UPDATE arena_players SET password_hash = %s WHERE player_id = %s",
                     (HASHER.hash(data.password), player_id))
        conn.execute("DELETE FROM arena_password_resets WHERE player_id = %s", (player_id,))
        conn.execute("DELETE FROM arena_sessions WHERE player_id = %s", (player_id,))
    return {"ok": True}


@app.get("/api/me")
def me(player=Depends(signed_in)):
    return public_player(player)


@app.post("/api/account/username")
def rename(data: UsernameChange, player=Depends(signed_in)):
    try:
        with db.connect(write=True) as conn:
            row = conn.execute(
                "UPDATE arena_players SET username = %s WHERE player_id = %s RETURNING player_id, username",
                (data.username, player["player_id"]),
            ).fetchone()
    except db.UNIQUE_ERRORS:
        raise HTTPException(409, "That username is already taken.") from None
    return public_player(row)


@app.post("/api/account/email")
def change_email(data: EmailChange, player=Depends(signed_in)):
    if data.email and not setup.EMAIL.fullmatch(data.email):
        raise HTTPException(422, "Enter a valid email address.")
    try:
        with db.connect(write=True) as conn:
            conn.execute("UPDATE arena_players SET email = %s WHERE player_id = %s",
                         (data.email or None, player["player_id"]))
    except db.UNIQUE_ERRORS:
        raise HTTPException(409, "That email address is already in use.") from None
    return {"ok": True}


@app.post("/api/account/password")
def change_password(data: PasswordChange, response: Response, player=Depends(signed_in)):
    player_id = player["player_id"]
    with db.connect(write=True) as conn:
        row = conn.execute(
            "SELECT password_hash FROM arena_players WHERE player_id = %s",
            (player_id,), lock=True,
        ).fetchone()
        try:
            HASHER.verify(row["password_hash"], data.current_password)
        except VerifyMismatchError:
            raise HTTPException(400, "The current password is incorrect.") from None
        conn.execute("UPDATE arena_players SET password_hash = %s WHERE player_id = %s",
                     (HASHER.hash(data.new_password), player_id))
        conn.execute("DELETE FROM arena_sessions WHERE player_id = %s", (player_id,))
        token = start_session(conn, player_id, "")
    send_cookie(response, token)
    return {"ok": True}


def round_view(row):
    state = row["state"] if isinstance(row["state"], dict) else json.loads(row["state"])
    view = Store._view(str(row["round_id"]), state["secret_id"], state)
    view["hits"] = sum(entry["action"] == "guess" and entry["reply"] != "Correct!"
                       for entry in state["history"])
    view["score"] = row["score"]
    return view


@app.get("/api/round")
def latest_round(player=Depends(signed_in)):
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM arena_rounds WHERE player_id = %s ORDER BY created_at DESC LIMIT 1",
            (player["player_id"],),
        ).fetchone()
    return round_view(row) if row else None


@app.post("/api/round")
def start_round(player=Depends(signed_in)):
    player_id = player["player_id"]
    with db.connect(write=True) as conn:
        conn.execute("SELECT player_id FROM arena_players WHERE player_id = %s", (player_id,), lock=True)
        row = conn.execute(
            "SELECT * FROM arena_rounds WHERE player_id = %s AND state->>'status' = 'playing'",
            (player_id,),
        ).fetchone()
        if row is None:
            state = {"secret_id": rules.pick_secret()["id"], "history": [], "used": 0,
                     "hinted": False, "status": "playing"}
            row = conn.execute(
                """INSERT INTO arena_rounds (round_id, player_id, state)
                   VALUES (%s, %s, %s) RETURNING *""",
                (uuid4(), player_id, Jsonb(state)),
            ).fetchone()
    return round_view(row)


@app.post("/api/round/{round_id}/move")
def move(round_id: UUID, data: Move, player=Depends(signed_in)):
    with db.connect(write=True) as conn:
        row = conn.execute(
            "SELECT * FROM arena_rounds WHERE round_id = %s AND player_id = %s",
            (round_id, player["player_id"]), lock=True,
        ).fetchone()
        if not row:
            raise HTTPException(404, "Round not found.")
        state = row["state"] if isinstance(row["state"], dict) else json.loads(row["state"])
        if state["status"] != "playing":
            raise rules.BadMove("This round is over.")
        turn = {"action": data.action}
        if data.action == "hint":
            if state["hinted"] or state["used"] < rules.HINT_AFTER:
                raise rules.BadMove("The hint is available once, after 10 moves.")
        else:
            turn["text"] = rules.clean_line(data.text)
        try:
            result = GRAPH.invoke({**state, "turn": turn})
        except PlayerKeyRejected:
            raise HTTPException(428, "OpenAI rejected the key or its billing. Check Settings.") from None
        result.pop("turn", None)
        score = 100 + 10 * (rules.MAX_QUESTIONS - result["used"]) if result["status"] == "won" else 0
        row = conn.execute(
            "UPDATE arena_rounds SET state = %s, score = %s WHERE round_id = %s RETURNING *",
            (Jsonb(result), score, round_id),
        ).fetchone()
    return round_view(row)


@app.get("/api/leaderboard")
def leaderboard(player=Depends(signed_in)):
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT p.player_id, p.username, max(r.score) AS best_score
               FROM arena_rounds r JOIN arena_players p USING (player_id)
               WHERE r.score > 0 GROUP BY p.player_id, p.username
               ORDER BY best_score DESC, lower(p.username) LIMIT 50"""
        ).fetchall()
    return [{**public_player(row), "best_score": row["best_score"]} for row in rows]


@app.get("/")
def index():
    return FileResponse((BUILT_STATIC if BUILT_STATIC.is_dir() else STATIC) / "index.html")


BUILT_STATIC = ROOT / "web"
if not BUILT_STATIC.is_dir():
    BUILT_STATIC = ROOT / "frontend" / ".output" / "public"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
if (BUILT_STATIC / "_nuxt").is_dir():
    app.mount("/_nuxt", StaticFiles(directory=BUILT_STATIC / "_nuxt"), name="nuxt")

if __name__ == "__main__":
    localweb.run(app, 8401)
