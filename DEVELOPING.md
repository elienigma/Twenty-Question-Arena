# Developing Twenty Questions Arena

## Get the code

Accept the GitHub collaborator invitation for a private repository, then clone it. If you are contributing from outside, fork it and clone your fork. Open a feature branch for changes and describe how you tested them in the pull request.

```cmd
git clone https://github.com/elienigma/Twenty-Question-Arena.git
cd Twenty-Question-Arena
git switch -c feature/short-name
```

## Run from source

Use Python 3.12 and Node.js 22 LTS or newer. SQLite is the default and needs no database server. To use PostgreSQL, set `DB_ENGINE=postgres` and configure the settings described in [DATABASE_SETUP.md](DATABASE_SETUP.md). You can keep your existing developer PostgreSQL data using that option. The SQLite database starts with its own accounts and rounds.

In Windows Command Prompt, run these commands from the repository root. Copy the template only when creating your local `.env` for the first time.

```cmd
copy .env.example .env
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-arena.txt
.venv\Scripts\python.exe -m twenty.api
```

On Linux, use `cp .env.example .env`, `python3.12 -m venv .venv`, and `.venv/bin/python` in place of the Windows executable. In a second terminal start Nuxt:

```cmd
cd frontend
npm ci
npm run dev
```

Open [http://127.0.0.1:3010](http://127.0.0.1:3010). The API listens on 8401. Set `LLM_PROVIDER=fake` for practice. For live model calls set `LLM_PROVIDER=openai`, `LLM_MODEL`, and `OPENAI_API_KEY` in your private `.env`. The report can be reproduced with `python -m twenty.report --runs 20` and the two per-million-token pricing settings. The existing benchmark files in `submission/` are ready to commit.

## Test

```cmd
.venv\Scripts\python.exe -m pytest -q
```

The tests use practice mode or simulated provider responses. They check game rules, first-run key validation, SQLite resume, leaderboard, and password-reset token behavior. The project owner also verified on Windows that the PostgreSQL duel resumes with the move count and history after a refresh and a server restart. That check used the earlier source version.

## Build and release

On each target operating system, use Python 3.12 and Node.js 22. Install Inno Setup 6 on Windows and `dpkg-deb` on Linux. For the Linux release, build on Ubuntu 22.04 for the target library baseline.

```cmd
.venv\Scripts\python.exe -m pip install -r requirements-arena.txt pyinstaller
cd frontend
npm ci
npm run generate
cd ..
.venv\Scripts\python.exe installer\build.py 1.0.0
```

On Linux, use `.venv/bin/python installer/build.py 1.0.0` and the Linux virtual-environment executable in the install command. Output is under `dist/`. PyInstaller bundles the Python runtime and serves the generated Nuxt assets through FastAPI.

To build without publishing, trigger **Build Arena installers** manually in GitHub Actions. After the builds and clean-machine checks pass, tag the tested commit:

```cmd
git tag -a v1.0.0 -m "Twenty Questions Arena submission"
git push origin v1.0.0
```

The tag-triggered workflow attaches the Windows executable and Linux Debian package to the same release. Confirm that both downloads open on their target systems. Test first-run setup with a real OpenAI key, **Skip email**, and live email delivery if configured. Verify persistence after closing the launcher. Keep `.env`, build output, dependency folders, and generated binaries out of Git. Commit the curated benchmark reports under `submission/`.

## Source map

| Location | Responsibility |
| --- | --- |
| `twenty/api.py`, `twenty/setup.py` | API, sessions, account management, player setup |
| `twenty/db.py`, `schema.sql`, `schema.sqlite.sql` | PostgreSQL and SQLite |
| `twenty/graph.py`, `twenty/rules.py` | Questions, guesses, hints, scoring inputs, and game state |
| `frontend/`, `twenty/arena_static/` | Nuxt project, browser interface, and original source fallback |
| `installer/`, `launcher.py`, `.github/workflows/` | Bundling, local launch, package builds, and release automation |
