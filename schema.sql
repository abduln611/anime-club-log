CREATE TABLE IF NOT EXISTS members (
    member_id INTEGER PRIMARY KEY,
    username TEXT COLLATE NOCASE NOT NULL UNIQUE
        CHECK (length(username) BETWEEN 3 AND 24),
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS anime (
    anime_id INTEGER PRIMARY KEY,
    title TEXT COLLATE NOCASE NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
    release_year INTEGER NOT NULL CHECK (
        typeof(release_year) = 'integer' AND release_year BETWEEN 1900 AND 2100
    ),
    format TEXT NOT NULL CHECK (format IN ('TV series', 'Film', 'OVA')),
    synopsis TEXT NOT NULL DEFAULT '' CHECK (length(synopsis) <= 600),
    UNIQUE (title, release_year, format)
);

CREATE TABLE IF NOT EXISTS genres (
    genre_id INTEGER PRIMARY KEY,
    name TEXT COLLATE NOCASE NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS anime_genres (
    anime_id INTEGER NOT NULL REFERENCES anime (anime_id) ON DELETE CASCADE,
    genre_id INTEGER NOT NULL REFERENCES genres (genre_id) ON DELETE CASCADE,
    PRIMARY KEY (anime_id, genre_id)
);

CREATE TABLE IF NOT EXISTS watchlist (
    member_id INTEGER NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    anime_id INTEGER NOT NULL REFERENCES anime (anime_id) ON DELETE CASCADE,
    PRIMARY KEY (member_id, anime_id)
);

CREATE TABLE IF NOT EXISTS watch_entries (
    member_id INTEGER NOT NULL REFERENCES members (member_id) ON DELETE CASCADE,
    anime_id INTEGER NOT NULL REFERENCES anime (anime_id) ON DELETE CASCADE,
    watched_on TEXT NOT NULL
        CHECK (length(watched_on) = 10 AND date(watched_on, '+0 days') IS watched_on),
    rating INTEGER CHECK (rating IN (1, 2, 3, 4, 5)),
    review TEXT CHECK (length(review) <= 1200),
    PRIMARY KEY (member_id, anime_id)
);

CREATE INDEX IF NOT EXISTS idx_anime_genres_genre ON anime_genres (genre_id, anime_id);
CREATE INDEX IF NOT EXISTS idx_watch_entries_anime ON watch_entries (anime_id);

-- The club selects from this shared genre vocabulary.
INSERT OR IGNORE INTO genres (name) VALUES
    ('Action'), ('Adventure'), ('Comedy'), ('Drama'), ('Fantasy'),
    ('Mystery'), ('Romance'), ('Sci-fi'), ('Slice of life'), ('Sports'),
    ('Horror'), ('Supernatural');
