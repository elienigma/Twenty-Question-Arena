# Arena database setup

Arena uses embedded SQLite by default. Follow these steps only to run the developer version against PostgreSQL. Install Python 3.12 and PostgreSQL. pgAdmin is optional and can be used to create and inspect the database.

1. Use the root-level `schema.sql`. The connection and schema loader are in `twenty/db.py`.
2. Start PostgreSQL and create a database named `twenty_questions`.
3. Copy `.env.example` to `.env` for a new installation. Set `DB_ENGINE=postgres`, then set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` to your PostgreSQL connection details. Your database user needs permission to create the tables and indexes.
4. Install the Python dependencies and start Arena from the project folder.

```cmd
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-arena.txt
.venv\Scripts\python.exe arena.py
```

Use your existing virtual environment if you already have one.

Arena applies `schema.sql` automatically on startup. You can also open the file in pgAdmin's Query Tool while connected to the `twenty_questions` database and execute it as a single script. The schema uses `IF NOT EXISTS` so it can be reapplied without recreating existing tables. `twenty/api.py` issues runtime SQL for sign-in, gameplay, and scores.
