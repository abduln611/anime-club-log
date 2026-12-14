# Anime Club Log

Anime Club Log is a small browser app for a school anime club. Members browse and add titles, keep a personal watchlist and diary, and share ratings and reviews.

## Run it locally

Use Python 3.10 or newer. From the folder containing this file, run

```sh
python3 app.py
```

On Windows, use `py -3 app.py`. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and choose **Sign in** then **Create a profile**. Use a club nickname. No extra Python packages are required. The app creates `anime_club.db` next to the source on first launch and includes six fictional anime titles for practice. To add your own titles, sign in and select **Add anime**.

If port 8000 is occupied, run `python3 app.py --port 8001` and open [http://127.0.0.1:8001](http://127.0.0.1:8001).

For a separate catalog with just the genre list, start with a new database.

```sh
python3 app.py --database club_live.db --no-sample-titles
```

Use one server and one database for a shared club catalog. The default server address works on the computer running it. Anyone with access to the server can read the catalog and club reviews. Profiles keep each member's watchlist and diary separate. When running behind an HTTPS reverse proxy, use `--secure-cookie` and set `ANIME_CLUB_SESSION_SECRET` to a persistent random value on the host.

## Source files

| File | What it does |
| --- | --- |
| app.py | Runs the web server and handles forms, sessions, and SQLite queries |
| database.py | Sets up the SQLite database and enables foreign keys |
| schema.sql | Defines all six tables, their constraints, and the initial genres |
| seed.sql | Adds the fictional sample titles and their genres |
| views.py | Renders escaped HTML for the catalog, watch log, and profiles |
| styles.css | Styles the interface for desktop and small screens |

A watchlist entry and a watched entry each use member and anime as a composite primary key. The watchlist links members to titles they plan to see. A watched entry records the date with an optional rating and review. Marking a title as watched saves the watched entry and clears the watchlist entry in one transaction.

If you used the original version, stop that server and launch the revised app with the same database file. The app keeps your profiles, catalog, watchlist, dates, ratings, and reviews. It saves a copy of the original database as an `*.before-v2-*.db` file before upgrading.

## Six-minute demo

Before presenting, launch the app, sign into two demo profiles in separate browser windows, and open the schema PDF. Use a fresh demo database if you intend to repeat the same steps.

| Time | Show |
| --- | --- |
| 0:00–0:40 | Explain how the club uses the shared catalog, personal watchlists, and member reviews. |
| 0:40–1:40 | Filter by Fantasy, search for a title, and add a title with two genres. |
| 1:40–3:10 | Add it to the watchlist, show it in My log, and mark it watched with a date, rating, and review. Show the review and average on the title page. |
| 3:10–4:50 | Use the second profile to rate and review the same title. Show the updated club average and each profile's own watch history. |
| 4:50–6:10 | Show the HTML → Python → SQLite flow. Use the diagram to explain how a title moves from the watchlist to watch history and how genres link to titles. |

## Finish the course submission

Put the contents of this source folder in your GitHub repository. If it is private, grant `@mjhoefer` view access as required by the brief. Add the repository URL to `source.txt`.

Use the four supplied files in the submission folder and add your group's one-page `reflection.pdf`. Write it in your own words based on your experience. Cover how the group divided work and collaborated, how you used and reviewed AI assistance, what happened during integration, and how you checked the requirements and tested the system. Add any later AI interactions to the AI log. The final Canvas ZIP contains `schema.pdf`, `source.txt`, `annotatedRequirements.pdf`, `AIprompts.pdf`, and `reflection.pdf`.

For the peer-review handout, print three copies of the schema and requirements.
