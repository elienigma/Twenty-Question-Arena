CREATE TABLE IF NOT EXISTS arena_players (
    player_id TEXT PRIMARY KEY NOT NULL,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    email TEXT COLLATE NOCASE UNIQUE,
    CHECK (length(username) BETWEEN 3 AND 24 AND username NOT GLOB '*[^A-Za-z0-9_]*')
);
CREATE TRIGGER IF NOT EXISTS arena_player_id_immutable
BEFORE UPDATE OF player_id ON arena_players
WHEN OLD.player_id <> NEW.player_id
BEGIN
    SELECT RAISE(ABORT, 'Player ID cannot change');
END;
CREATE TABLE IF NOT EXISTS arena_sessions (
    token_hash TEXT PRIMARY KEY NOT NULL,
    player_id TEXT NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS arena_sessions_player ON arena_sessions(player_id);
CREATE TABLE IF NOT EXISTS arena_rounds (
    round_id TEXT PRIMARY KEY NOT NULL,
    player_id TEXT NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    state TEXT NOT NULL CHECK (json_valid(state)),
    score INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now'))
);
CREATE INDEX IF NOT EXISTS arena_rounds_player ON arena_rounds(player_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS arena_one_active_round
ON arena_rounds(player_id) WHERE json_extract(state, '$.status') = 'playing';
CREATE TABLE IF NOT EXISTS arena_password_resets (
    token_hash TEXT PRIMARY KEY NOT NULL,
    player_id TEXT NOT NULL REFERENCES arena_players ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
