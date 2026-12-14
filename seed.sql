-- Original sample titles make the catalog usable immediately during the demo.
INSERT OR IGNORE INTO anime (title, release_year, format, synopsis) VALUES
    ('The Lantern Map', 2024, 'Film',
        'Two friends follow a map that changes whenever they light a lantern.'),
    ('Orbit After School', 2023, 'TV series',
        'A science club discovers its homemade satellite can send messages to the past.'),
    ('Midnight Station', 2025, 'Film',
        'A late train stops at a station that vanished from the city map decades ago.'),
    ('Last Serve', 2022, 'TV series',
        'A small school volleyball team has one season left to qualify for regionals.'),
    ('Paper Moon Studio', 2024, 'OVA',
        'Two students spend their summer making a stop-motion film in a closed theater.'),
    ('Weather Wardens', 2025, 'TV series',
        'Apprentice weatherkeepers race to stop a storm that has learned to change course.');

WITH sample_genres (title, genre) AS (
    VALUES ('The Lantern Map', 'Adventure'), ('The Lantern Map', 'Fantasy'),
           ('Orbit After School', 'Comedy'), ('Orbit After School', 'Sci-fi'),
           ('Midnight Station', 'Drama'), ('Midnight Station', 'Mystery'),
           ('Last Serve', 'Drama'), ('Last Serve', 'Sports'),
           ('Paper Moon Studio', 'Romance'), ('Paper Moon Studio', 'Slice of life'),
           ('Weather Wardens', 'Action'), ('Weather Wardens', 'Fantasy')
)
INSERT OR IGNORE INTO anime_genres (anime_id, genre_id)
SELECT a.anime_id, g.genre_id
FROM sample_genres AS sg
JOIN anime AS a ON a.title = sg.title
JOIN genres AS g ON g.name = sg.genre;
