"""Run the Anime Club Log web app with Python's standard library and SQLite."""

import argparse
import hashlib
import hmac
import os
import re
import secrets
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import views
from database import ROOT, connect, initialize

SESSION_NAME = "anime_club_session"
SESSION_AGE = 12 * 60 * 60
USERNAME = re.compile(r"[A-Za-z0-9_.-]{3,24}\Z")
STYLES = (ROOT / "styles.css").read_text(encoding="utf-8")
NOTICES = {
    "registered": "Profile created.",
    "signed-in": "Signed in.",
    "signed-out": "Signed out.",
    "sign-in": "Sign in to continue.",
    "created": "Title added to the catalog.",
    "watchlist": "Added to your watchlist.",
    "watched": "Watch entry saved.",
    "removed": "Entry removed.",
}


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@dataclass
class Redirect:
    location: str


def hash_password(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def iso_date(value, label):
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise Problem(f"Enter a valid {label}.") from None
    if parsed.isoformat() != value:
        raise Problem(f"Enter a valid {label}.")
    return parsed


def positive_id(value):
    if not re.fullmatch(r"[1-9][0-9]{0,11}", value):
        raise Problem("Choose an item from the list.")
    return int(value)


class ClubHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def dispatch(self, method):
        self.new_cookie = None
        self.member = None
        self.query = {}
        try:
            url = urlsplit(self.path)
            if method == "GET" and url.path == "/styles.css":
                self.send_content(STYLES, content_type="text/css; charset=utf-8")
                return
            self.query = parse_qs(url.query, keep_blank_values=True, max_num_fields=40)
            member_id = self.restore_session()
            with closing(connect(self.server.database_path)) as db, db:
                self.db = db
                if method == "GET":
                    # Keep ratings, reviews, and personal entries on one read snapshot.
                    db.execute("BEGIN")
                if member_id:
                    self.member = db.execute(
                        "SELECT member_id, username FROM members WHERE member_id = ?", (member_id,)
                    ).fetchone()
                    if self.member is None:
                        self.set_session(0)
                if method == "POST":
                    self.fields = self.read_form()
                    if not hmac.compare_digest(self.field("csrf").encode(), self.csrf.encode()):
                        raise Problem("This form has expired. Reopen the page and try again.", 403)
                result = self.route(method, url.path)
        except Problem as problem:
            title = HTTPStatus(problem.status).phrase
            self.send_content(
                self.page(title, views.error_page(title, str(problem))), status=problem.status
            )
            return
        except ValueError:
            self.send_content(
                self.page("Invalid request", views.error_page("Invalid request", "Check the form and try again.")),
                status=400,
            )
            return

        if isinstance(result, Redirect):
            self.send_content("", status=303, location=result.location)
        else:
            self.send_content(result)

    def route(self, method, path):
        if method == "GET":
            pages = {
                "/": self.catalog,
                "/sign-in": lambda: self.auth_page(False),
                "/register": lambda: self.auth_page(True),
                "/anime/new": self.new_anime,
                "/my-log": self.my_log,
            }
            pattern_routes = (
                (r"/anime/([1-9][0-9]{0,11})", self.anime_detail),
            )
        else:
            pages = {
                "/sign-in": self.sign_in,
                "/register": self.register,
                "/sign-out": self.sign_out,
                "/anime/new": self.add_anime,
            }
            pattern_routes = (
                (r"/anime/([1-9][0-9]{0,11})/entry", self.save_entry),
            )
        if path in pages:
            return pages[path]()
        for pattern, handler in pattern_routes:
            match = re.fullmatch(pattern, path)
            if match:
                return handler(int(match[1]))
        raise Problem("This page could not be found.", 404)

    def read_form(self):
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            raise Problem("Unsupported form type.", 415)
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 16000:
            raise Problem("The form is missing or too large.")
        body = self.rfile.read(length).decode("utf-8")
        fields = parse_qs(body, keep_blank_values=True, max_num_fields=40, errors="strict")
        if any("\x00" in value for values in fields.values() for value in values):
            raise Problem("The form contains an invalid character.")
        return fields

    def set_session(self, member_id):
        self.csrf = secrets.token_urlsafe(24)
        payload = f"{member_id}.{int(time.time()) + SESSION_AGE}.{self.csrf}"
        cookie = SimpleCookie()
        cookie[SESSION_NAME] = f"{payload}.{self.sign(payload)}"
        item = cookie[SESSION_NAME]
        item["path"] = "/"
        item["httponly"] = True
        item["samesite"] = "Lax"
        item["max-age"] = SESSION_AGE
        if self.server.secure_cookie:
            item["secure"] = True
        self.new_cookie = item.OutputString()

    def sign(self, payload):
        return hmac.new(self.server.session_secret, payload.encode("ascii"), "sha256").hexdigest()

    def restore_session(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
            token = cookie[SESSION_NAME].value
            payload, signature = token.rsplit(".", 1)
            member_id, expires, csrf = payload.split(".")
            if hmac.compare_digest(self.sign(payload), signature) and int(expires) > time.time():
                self.csrf = csrf
                return int(member_id)
        except (KeyError, ValueError, UnicodeError, TypeError, CookieError):
            pass
        self.set_session(0)
        return 0

    def field(self, name):
        return self.fields.get(name, [""])[0]

    def required_text(self, name, label, limit):
        value = self.field(name).strip()
        if not 1 <= len(value) <= limit:
            raise Problem(f"Enter {label} using 1–{limit} characters.")
        return value

    def require_member(self):
        if self.member is None:
            raise Problem("Sign in before changing club data.", 403)
        return self.member["member_id"]

    def page(self, title, content, section=""):
        notice = NOTICES.get(self.query.get("notice", [""])[0], "")
        return views.layout(title, content, self.member, getattr(self, "csrf", ""), section, notice)

    def send_content(self, content, status=200, content_type="text/html; charset=utf-8", location=None):
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        if self.new_cookie:
            self.send_header("Set-Cookie", self.new_cookie)
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(body)

    def auth_page(self, register):
        if self.member:
            return Redirect("/")
        title = "Create a profile" if register else "Sign in"
        return self.page(title, views.auth_page(register, self.csrf))

    def register(self):
        username = self.field("username").strip()
        password = self.field("password")
        if not USERNAME.fullmatch(username):
            raise Problem("Use a username with 3–24 allowed characters.")
        if not 8 <= len(password) <= 128:
            raise Problem("Use a password with 8–128 characters.")
        result = self.db.execute(
            """INSERT INTO members (username, password_hash) VALUES (?, ?)
               ON CONFLICT (username) DO NOTHING""",
            (username, hash_password(password)),
        )
        if not result.rowcount:
            raise Problem("That username is already in use.", 409)
        self.set_session(result.lastrowid)
        return Redirect("/?notice=registered")

    def sign_in(self):
        username = self.field("username").strip()
        password = self.field("password")
        if not USERNAME.fullmatch(username) or not 8 <= len(password) <= 128:
            raise Problem("The username or password is incorrect.", 401)
        member = self.db.execute(
            "SELECT member_id, password_hash FROM members WHERE username = ?", (username,)
        ).fetchone()
        if member is None:
            raise Problem("The username or password is incorrect.", 401)
        saved = member["password_hash"]
        salt = bytes.fromhex(saved.split(":")[0])
        if not hmac.compare_digest(hash_password(password, salt), saved):
            raise Problem("The username or password is incorrect.", 401)
        self.set_session(member["member_id"])
        return Redirect("/?notice=signed-in")

    def sign_out(self):
        self.set_session(0)
        return Redirect("/?notice=signed-out")

    def genres(self):
        return self.db.execute("SELECT genre_id, name FROM genres ORDER BY name").fetchall()

    def catalog(self):
        search = self.query.get("q", [""])[0].strip()[:120]
        genre = self.query.get("genre", [""])[0]
        # Treat LIKE metacharacters as literal characters in title searches.
        pattern = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        anime = self.db.execute(
            """SELECT a.*, GROUP_CONCAT(g.name, '|') AS genre_names
               FROM anime AS a
               LEFT JOIN anime_genres AS ag ON ag.anime_id = a.anime_id
               LEFT JOIN genres AS g ON g.genre_id = ag.genre_id
               WHERE a.title LIKE ? ESCAPE '\\'
                 AND (? = '' OR EXISTS (
                     SELECT 1
                     FROM anime_genres AS filter_genre
                     WHERE filter_genre.anime_id = a.anime_id AND filter_genre.genre_id = ?
                 ))
               GROUP BY a.anime_id
               ORDER BY a.title, a.release_year, a.format""",
            (f"%{pattern}%", genre, genre),
        ).fetchall()
        return self.page("Anime catalog", views.catalog(anime, self.genres(), search, genre, self.member), "/")

    def new_anime(self):
        if not self.member:
            return Redirect("/sign-in?notice=sign-in")
        return self.page("Add anime", views.add_anime(self.genres(), self.csrf), "/")

    def add_anime(self):
        self.require_member()
        title = self.required_text("title", "a title", 120)
        year = positive_id(self.field("release_year"))
        anime_format = self.field("format")
        synopsis = self.field("synopsis").strip()
        genre_ids = {positive_id(value) for value in self.fields.get("genre_id", [])}
        valid_ids = {row["genre_id"] for row in self.genres()}
        if not 1900 <= year <= 2100 or anime_format not in views.FORMATS:
            raise Problem("Choose a release year from 1900 to 2100 and a valid format.")
        if len(synopsis) > 600:
            raise Problem("Keep the synopsis within 600 characters.")
        if not genre_ids or not genre_ids.issubset(valid_ids):
            raise Problem("Choose at least one genre from the list.")
        result = self.db.execute(
            """INSERT INTO anime (title, release_year, format, synopsis)
               VALUES (?, ?, ?, ?) ON CONFLICT (title, release_year, format) DO NOTHING""",
            (title, year, anime_format, synopsis),
        )
        if not result.rowcount:
            raise Problem("This title, year, and format are already in the catalog.", 409)
        anime_id = result.lastrowid
        self.db.executemany(
            "INSERT INTO anime_genres (anime_id, genre_id) VALUES (?, ?)",
            [(anime_id, genre_id) for genre_id in sorted(genre_ids)],
        )
        return Redirect(f"/anime/{anime_id}?notice=created")

    def get_anime(self, anime_id):
        anime = self.db.execute("SELECT * FROM anime WHERE anime_id = ?", (anime_id,)).fetchone()
        if anime is None:
            raise Problem("This title is unavailable.", 404)
        return anime

    def anime_detail(self, anime_id):
        anime = self.get_anime(anime_id)
        genres = self.db.execute(
            """SELECT g.name FROM anime_genres AS ag JOIN genres AS g USING (genre_id)
               WHERE ag.anime_id = ? ORDER BY g.name""",
            (anime_id,),
        ).fetchall()
        summary = self.db.execute(
            "SELECT COUNT(rating) AS count, AVG(rating) AS average FROM watch_entries WHERE anime_id = ?",
            (anime_id,),
        ).fetchone()
        reviews = self.db.execute(
            """SELECT m.username, w.watched_on, w.rating, w.review
               FROM watch_entries AS w JOIN members AS m USING (member_id)
               WHERE w.anime_id = ? AND w.review IS NOT NULL
               ORDER BY w.watched_on DESC, m.username""",
            (anime_id,),
        ).fetchall()
        entry = None
        on_watchlist = False
        if self.member:
            key = (self.member["member_id"], anime_id)
            entry = self.db.execute(
                "SELECT * FROM watch_entries WHERE member_id = ? AND anime_id = ?",
                key,
            ).fetchone()
            on_watchlist = self.db.execute(
                "SELECT 1 FROM watchlist WHERE member_id = ? AND anime_id = ?", key
            ).fetchone() is not None
        content = views.anime_detail(
            anime, genres, summary, reviews, entry, on_watchlist, self.member, self.csrf
        )
        return self.page(anime["title"], content, "/")

    def save_entry(self, anime_id):
        member_id = self.require_member()
        self.get_anime(anime_id)
        action = self.field("action")
        key = (member_id, anime_id)
        if action == "remove":
            self.db.execute("DELETE FROM watchlist WHERE member_id = ? AND anime_id = ?", key)
            self.db.execute("DELETE FROM watch_entries WHERE member_id = ? AND anime_id = ?", key)
            return Redirect(f"/anime/{anime_id}?notice=removed")
        if action == "watchlist":
            # Repeated submissions leave an existing watched entry intact.
            self.db.execute(
                """INSERT INTO watchlist (member_id, anime_id)
                   SELECT ?, ?
                   WHERE NOT EXISTS (
                       SELECT 1 FROM watch_entries WHERE member_id = ? AND anime_id = ?
                   )
                   ON CONFLICT (member_id, anime_id) DO NOTHING""",
                (*key, *key),
            )
            return Redirect(f"/anime/{anime_id}?notice=watchlist")
        if action != "watched":
            raise Problem("Choose a watch action.")
        watched_on = iso_date(self.field("watched_on"), "watch date")
        rating_text = self.field("rating")
        review = self.field("review").strip() or None
        if watched_on > date.today():
            raise Problem("The watch date must be today or earlier.")
        if rating_text and rating_text not in ("1", "2", "3", "4", "5"):
            raise Problem("Select a rating from 1 to 5 or leave it blank.")
        if review and len(review) > 1200:
            raise Problem("Keep the review within 1,200 characters.")
        rating = int(rating_text) if rating_text else None
        self.db.execute(
            """INSERT INTO watch_entries (member_id, anime_id, watched_on, rating, review)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (member_id, anime_id) DO UPDATE SET
                   watched_on = excluded.watched_on, rating = excluded.rating, review = excluded.review""",
            (*key, watched_on.isoformat(), rating, review),
        )
        # Moving a title to watched updates both tables in one transaction.
        self.db.execute("DELETE FROM watchlist WHERE member_id = ? AND anime_id = ?", key)
        return Redirect(f"/anime/{anime_id}?notice=watched")

    def my_log(self):
        if not self.member:
            return Redirect("/sign-in?notice=sign-in")
        member_id = self.member["member_id"]
        watchlist = self.db.execute(
            """SELECT a.anime_id, a.title, a.release_year, a.format
               FROM watchlist AS w JOIN anime AS a USING (anime_id)
               WHERE w.member_id = ? ORDER BY a.title""",
            (member_id,),
        ).fetchall()
        history = self.db.execute(
            """SELECT a.anime_id, a.title, a.release_year, a.format, w.watched_on, w.rating
               FROM watch_entries AS w JOIN anime AS a USING (anime_id)
               WHERE w.member_id = ? ORDER BY w.watched_on DESC, a.title""",
            (member_id,),
        ).fetchall()
        return self.page("My log", views.my_log(watchlist, history), "/my-log")


def main():
    parser = argparse.ArgumentParser(description="Run the Anime Club Log web server.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--database", type=Path, default=ROOT / "anime_club.db")
    parser.add_argument("--no-sample-titles", action="store_true")
    parser.add_argument("--secure-cookie", action="store_true", help="Use when served over HTTPS.")
    args = parser.parse_args()

    initialize(args.database, sample_titles=not args.no_sample_titles)
    with ThreadingHTTPServer((args.host, args.port), ClubHandler) as server:
        server.database_path = args.database
        configured_secret = os.environ.get("ANIME_CLUB_SESSION_SECRET")
        server.session_secret = configured_secret.encode("utf-8") if configured_secret else secrets.token_bytes(32)
        server.secure_cookie = args.secure_cookie
        print(f"Anime Club Log is running at http://{args.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
