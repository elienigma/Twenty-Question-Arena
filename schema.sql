-- Twenty Questions Arena: run against the project PostgreSQL database.
SELECT pg_advisory_xact_lock(8401001);

CREATE TABLE IF NOT EXISTS arena_players (
    player_id uuid PRIMARY KEY,
    username text NOT NULL,
    password_hash text NOT NULL,
    CHECK (username ~ '^[A-Za-z0-9_]{3,24}$')
);

CREATE UNIQUE INDEX IF NOT EXISTS arena_username_unique
ON arena_players (lower(username));

CREATE TABLE IF NOT EXISTS arena_sessions (
    token_hash text PRIMARY KEY,
    player_id uuid NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS arena_sessions_player ON arena_sessions (player_id);

CREATE TABLE IF NOT EXISTS arena_rounds (
    round_id uuid PRIMARY KEY,
    player_id uuid NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    state jsonb NOT NULL,
    score integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS arena_rounds_player ON arena_rounds (player_id, created_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS arena_one_active_round
ON arena_rounds (player_id) WHERE state->>'status' = 'playing';

ALTER TABLE arena_players ADD COLUMN IF NOT EXISTS email text;
CREATE UNIQUE INDEX IF NOT EXISTS arena_email_unique ON arena_players (lower(email));

CREATE TABLE IF NOT EXISTS arena_password_resets (
    token_hash text PRIMARY KEY,
    player_id uuid NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

CREATE OR REPLACE FUNCTION prevent_arena_player_id_change()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.player_id <> OLD.player_id THEN
        RAISE EXCEPTION 'Player ID cannot change';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS arena_player_id_immutable ON arena_players;
CREATE TRIGGER arena_player_id_immutable
BEFORE UPDATE OF player_id ON arena_players
FOR EACH ROW EXECUTE FUNCTION prevent_arena_player_id_change();
