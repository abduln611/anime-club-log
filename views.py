"""HTML for the club's pages. Database values and form values are escaped."""

from datetime import date
from html import escape

FORMATS = ("TV series", "Film", "OVA")


def h(value):
    return escape(str(value), quote=True)


def display_date(value):
    return date.fromisoformat(value).strftime("%b %d, %Y").replace(" 0", " ")


def hidden(name, value):
    return f'<input type="hidden" name="{h(name)}" value="{h(value)}">'


def form(action, csrf, fields, form_class="stack"):
    return (
        f'<form action="{h(action)}" method="post" class="{form_class}">'
        f'{hidden("csrf", csrf)}{fields}</form>'
    )


def layout(title, content, member, csrf, section="", notice=""):
    links = []
    for label, url in (("Browse", "/"), ("My log", "/my-log")):
        state = ' aria-current="page"' if section == url else ""
        links.append(f'<a href="{url}"{state}>{label}</a>')
    if member:
        account = (
            f'<span class="account-name">{h(member["username"])}</span>'
            + form("/sign-out", csrf, '<button class="text-button">Sign out</button>', "inline")
        )
    else:
        account = '<a href="/sign-in">Sign in</a>'
    feedback = f'<p class="notice" role="status">{h(notice)}</p>' if notice else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{h(title)} | Anime Club Log</title>
  <link rel="stylesheet" href="/styles.css">
</head>
<body>
  <header class="site-header">
    <div class="header-wrap">
      <a class="brand" href="/"><span class="brand-mark" aria-hidden="true">A</span>Anime Club Log</a>
      <nav aria-label="Main navigation">{''.join(links)}</nav>
      <div class="account">{account}</div>
    </div>
  </header>
  <main>{feedback}{content}</main>
</body>
</html>"""


def catalog(anime, genres, search, selected_genre, member):
    options = ['<option value="">All genres</option>']
    for genre in genres:
        selected = " selected" if str(genre["genre_id"]) == selected_genre else ""
        options.append(
            f'<option value="{genre["genre_id"]}"{selected}>{h(genre["name"])}</option>'
        )

    cards = []
    for title in anime:
        title_id = title["anime_id"]
        names = sorted((title["genre_names"] or "").split("|"))
        tags = "".join(f'<span class="tag">{h(name)}</span>' for name in names if name)
        accent = ("violet", "teal", "coral")[title_id % 3]
        cards.append(f"""
        <article class="anime-card">
          <div class="card-accent {accent}"></div>
          <div class="card-body">
            <p class="meta">{title['release_year']} · {h(title['format'])}</p>
            <h2><a href="/anime/{title_id}">{h(title['title'])}</a></h2>
            <p class="synopsis">{h(title['synopsis']) or 'Synopsis unavailable.'}</p>
            <div class="tags">{tags}</div>
          </div>
        </article>""")

    if cards:
        results = '<div class="catalog-grid">' + "".join(cards) + "</div>"
    else:
        results = '<p class="empty">No titles match. Try another search or clear the filters.</p>'
    add_link = "/anime/new" if member else "/sign-in"
    return f"""
    <div class="page-heading catalog-heading">
      <div><h1>Anime catalog</h1><p>Find your next watch and see what the club is watching.</p></div>
      <a class="button" href="{add_link}">Add anime</a>
    </div>
    <form class="filter-bar" action="/" method="get">
      <label class="search-field">Search by title
        <input name="q" type="search" value="{h(search)}" placeholder="Enter a title" maxlength="120">
      </label>
      <label>Genre<select name="genre">{''.join(options)}</select></label>
      <button type="submit">Filter</button>
      <a class="reset" href="/">Clear</a>
    </form>
    <p class="results-count">{len(anime)} {'title' if len(anime) == 1 else 'titles'}</p>
    {results}"""


def auth_page(register, csrf):
    title = "Create a profile" if register else "Sign in"
    password_mode = "new-password" if register else "current-password"
    hint = (
        '<p class="hint">Use a club nickname with 3–24 letters, numbers, dots, underscores, or hyphens.</p>'
        if register else ""
    )
    alternate = (
        'Already have a profile? <a href="/sign-in">Sign in</a>'
        if register else 'New to the club log? <a href="/register">Create a profile</a>'
    )
    fields = f"""
      <label>Username
        <input name="username" autocomplete="username" required minlength="3" maxlength="24"
               pattern="[A-Za-z0-9_.\\-]+">
      </label>
      {hint}
      <label>Password
        <input name="password" type="password" autocomplete="{password_mode}"
               minlength="8" maxlength="128" required>
      </label>
      {'<p class="hint">Use at least 8 characters.</p>' if register else ''}
      <button type="submit">{title}</button>"""
    action = "/register" if register else "/sign-in"
    return f"""
      <section class="panel narrow">
        <h1>{title}</h1>
        {form(action, csrf, fields)}
        <p class="muted">{alternate}</p>
      </section>"""


def add_anime(genres, csrf):
    formats = "".join(f"<option>{option}</option>" for option in FORMATS)
    options = "".join(
        f'<label><input type="checkbox" name="genre_id" value="{genre["genre_id"]}">'
        f'{h(genre["name"])}</label>'
        for genre in genres
    )
    fields = f"""
      <label>Title<input name="title" required maxlength="120"></label>
      <div class="field-row">
        <label>Release year<input name="release_year" type="number" min="1900" max="2100" required></label>
        <label>Format<select name="format">{formats}</select></label>
      </div>
      <fieldset><legend>Genres (choose at least one)</legend><div class="check-grid">{options}</div></fieldset>
      <label>Synopsis (optional)<textarea name="synopsis" rows="4" maxlength="600"></textarea></label>
      <button type="submit">Add to catalog</button>"""
    return f"""
      <a class="back-link" href="/">← Anime catalog</a>
      <section class="panel narrow"><h1>Add anime</h1>{form('/anime/new', csrf, fields)}</section>"""


def anime_detail(anime, genres, summary, reviews, entry, on_watchlist, member, csrf):
    anime_id = anime["anime_id"]
    tags = "".join(f'<span class="tag">{h(genre["name"])}</span>' for genre in genres)
    if summary["count"]:
        count = summary["count"]
        score = f'{summary["average"]:.1f}/5 from {count} club {"rating" if count == 1 else "ratings"}'
    else:
        score = "No club ratings yet"
    review_cards = []
    for review in reviews:
        rating = f' · {review["rating"]}/5' if review["rating"] is not None else ""
        review_cards.append(
            f'<article class="review"><strong>{h(review["username"])}</strong>'
            f'<p class="meta">{display_date(review["watched_on"])}{rating}</p>'
            f'<p class="review-text">{h(review["review"])}</p></article>'
        )
    review_list = "".join(review_cards) or '<p class="muted">No written reviews yet.</p>'

    if member:
        action = f"/anime/{anime_id}/entry"
        watchlist = ""
        remove = ""
        status = ""
        if entry or on_watchlist:
            status_label = "Watched" if entry else "On your watchlist"
            status = f'<p class="entry-status">{status_label}</p>'
            remove = form(
                action, csrf,
                hidden("action", "remove") + '<button class="text-button">Remove entry</button>',
                "inline remove",
            )
        else:
            watchlist = form(
                action, csrf,
                hidden("action", "watchlist") + '<button class="secondary">Add to watchlist</button>',
                "inline",
            )
        today = date.today().isoformat()
        watched_on = entry["watched_on"] if entry else today
        rating = entry["rating"] if entry else None
        review_text = (entry["review"] or "") if entry else ""
        ratings = ['<option value="">No rating</option>']
        for score_value in range(1, 6):
            selected = " selected" if rating == score_value else ""
            ratings.append(f'<option value="{score_value}"{selected}>{score_value}/5</option>')
        entry_form = form(action, csrf, f"""
          {hidden("action", "watched")}
          <div class="field-row">
            <label>Date watched<input type="date" name="watched_on" required max="{today}"
                     value="{h(watched_on)}"></label>
            <label>Rating (optional)<select name="rating">{''.join(ratings)}</select></label>
          </div>
          <label>Review (optional, visible to the club)
            <textarea name="review" rows="4" maxlength="1200">{h(review_text)}</textarea>
          </label>
          <button type="submit">{'Save changes' if entry else 'Log as watched'}</button>""")
        tools = f'<h2>Your log</h2>{status}{watchlist}{entry_form}{remove}'
    else:
        tools = '<h2>Your log</h2><p><a href="/sign-in">Sign in</a> to save or review this title.</p>'

    return f"""
      <a class="back-link" href="/">← Anime catalog</a>
      <div class="detail-grid">
        <section class="panel title-detail">
          <div class="tags">{tags}</div>
          <h1>{h(anime['title'])}</h1>
          <p class="meta">{anime['release_year']} · {h(anime['format'])}</p>
          <p>{h(anime['synopsis']) or 'Synopsis unavailable.'}</p>
          <p class="rating-summary">{h(score)}</p>
        </section>
        <section class="panel log-panel">{tools}</section>
      </div>
      <section class="panel reviews-panel"><h2>Club reviews</h2>{review_list}</section>"""


def log_item(entry, date_and_rating=""):
    return (
        f'<li><a href="/anime/{entry["anime_id"]}">{h(entry["title"])}</a>'
        f'<p class="meta">{entry["release_year"]} · {h(entry["format"])}</p>'
        f'{date_and_rating}</li>'
    )


def my_log(watchlist, history):
    watched = []
    for entry in history:
        rating = f' · {entry["rating"]}/5' if entry["rating"] is not None else ""
        date_and_rating = f'<p class="meta">{display_date(entry["watched_on"])}{rating}</p>'
        watched.append(log_item(entry, date_and_rating))
    queued = (
        '<ul class="log-list">' + "".join(log_item(entry) for entry in watchlist) + "</ul>"
        if watchlist else '<p class="muted">Add a title from the catalog to start your watchlist.</p>'
    )
    diary = (
        '<ul class="log-list">' + "".join(watched) + "</ul>"
        if watched else '<p class="muted">Titles you mark as watched will appear here.</p>'
    )
    return f"""
      <div class="page-heading"><h1>My log</h1><a class="button secondary" href="/">Browse anime</a></div>
      <div class="detail-grid">
        <section class="panel"><h2>Watchlist <span class="count">{len(watchlist)}</span></h2>{queued}</section>
        <section class="panel"><h2>Watched <span class="count">{len(watched)}</span></h2>{diary}</section>
      </div>"""


def error_page(title, message):
    return f"""
      <section class="panel narrow">
        <h1>{h(title)}</h1><p>{h(message)}</p>
        <a class="button secondary" href="/">Back to catalog</a>
      </section>"""
