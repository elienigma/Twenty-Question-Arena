# Twenty Questions Arena architecture

## Run from source

```mermaid
flowchart LR
    B["Browser on port 3010"] --> N["Nuxt development server"]
    N -->|"Allow-listed API routes"| A["FastAPI on port 8401"]
    A --> D["SQLite or PostgreSQL"]
    A --> G["LangGraph and model host"]
```

Nuxt uses `frontend/server/api/[...path].ts` to enforce method and path allow-lists and validate the browser origin before proxying local API calls. The API validates its host and write origin, resolves the session, and checks round ownership.

## Installed game

```mermaid
flowchart LR
    L["Bundled launcher"] --> B["Browser on loopback"]
    B --> A["Static Nuxt page and FastAPI"]
    A --> D["Embedded SQLite"]
    A --> M["OpenAI"]
```

`launcher.py` binds to loopback, chooses a free port if 8401 is busy, and opens the browser. FastAPI serves the generated Nuxt page and the API from the same address. Local host, same-origin checks, and the API's registered routes take the place of the development proxy. Python reads environment variables before the local player settings file. The installed data lives outside the package directory, in the current player's data folder.

## What happens when a player asks a question

| Step | File | Action |
| --- | --- | --- |
| 1 | `frontend/app/app.vue`, `twenty/arena_static/app.js` | Nuxt mounts the Arena UI. The player submits **Ask**. JavaScript sends the action and text with the Arena session cookie. |
| 2 | `frontend/server/api/[...path].ts` | In development only, the Nuxt server validates the path and forwards it to FastAPI. |
| 3 | `twenty/api.py`, `twenty/db.py` | FastAPI checks the session and round ownership. The move opens a database transaction, using a row lock on PostgreSQL or a write transaction on SQLite. |
| 4 | `twenty/graph.py`, `twenty/rules.py` | LangGraph routes the action. Python validates the move and applies the 20-turn budget. |
| 5 | `twenty/llm.py`, `twenty/meter.py` | When a model is needed, the backend validates its JSON reply and can retry once. The benchmark records model latency and token usage. |
| 6 | `twenty/api.py`, `twenty/arena_static/app.js` | The backend saves the new state and returns the public view. The browser updates the history, and a correct guess triggers the celebration. |

## Browser routes

| Method and path | Use |
| --- | --- |
| `POST /api/register`, `/api/login`, `/api/logout` | Accounts and sessions |
| `GET /api/me` | Current account |
| `POST /api/account/username`, `/api/account/password`, `/api/account/email` | Account changes |
| `POST /api/forgot`, `/api/reset` | Optional password-reset email and one-time token |
| `GET /api/round`, `POST /api/round` | Resume or start a round |
| `POST /api/round/{round_id}/move` | Ask, Guess, or Hint |
| `GET /api/leaderboard` | Best winning scores |
| `GET /api/setup/status`, `POST /api/setup/test-key`, `/api/setup/test-email`, `/api/setup/save` | Local BYOK and optional SMTP configuration |

The API key stays in the backend after setup. Status responses contain only the last four key characters. Session cookies are HttpOnly; passwords are Argon2 hashes and reset tokens are stored as hashes. The public round view withholds the secret until the duel ends. The host treats player input as a question. The installed launcher disables access logs.
