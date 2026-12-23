#!/usr/bin/env python3
"""Build the Word & Table website from the Simplecast RSS feed.

  python3 build.py                      # read the live feed, write the site to ./_site
  python3 build.py --feed sample/feed-sample.xml --out _site
  python3 build.py --feed sample/feed-sample.xml --preview preview.html

Uses only the Python standard library, so it runs anywhere (including GitHub Actions).
Every run rewrites the whole site, so new episodes show up on the next build.
"""
import argparse, datetime as dt, email.utils, html, json, os, re, shutil, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

FEED = "https://feeds.simplecast.com/0iZBiX_3"
DOMAIN = "wordandtablepodcast.com"
HERE = os.path.dirname(os.path.abspath(__file__))
NS = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
      "content": "http://purl.org/rss/1.0/modules/content/"}

LINKS = {
    "apple": "https://itunes.apple.com/us/podcast/word-table/id1161203280?mt=2",
    "spotify": "https://open.spotify.com/show/5rBuXKwfZr2vQ8GoOErt23",
    "rss": FEED,
    "patreon": "https://www.patreon.com/wordandtable",
    "members": "https://www.patreon.com/c/wordandtable/membership",
    "facebook": "https://www.facebook.com/wordandtablepodcast",
    "index": "/topics/",
    "sphf": "https://saintpaulshouseofformation.com/",
    "email": "wordtablepodcast@gmail.com",
}

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Chicago")
except Exception:  # pragma: no cover
    TZ = dt.timezone.utc

e = html.escape


# ---------- reading the feed ----------

class Clean(HTMLParser):
    """Keep only simple formatting and links from the show notes, and repair two known bad links."""
    OK = {"p", "br", "a", "strong", "em", "b", "i", "ul", "ol", "li"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.OK:
            return
        if tag == "a":
            href = fix_link(dict(attrs).get("href") or "")
            if not re.match(r"^(https?:|mailto:)", href):
                self.out.append("<a>")
                return
            self.out.append(f'<a href="{e(href)}" rel="noopener">')
        elif tag == "br":
            self.out.append("<br>")
        else:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in self.OK and tag != "br":
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        self.out.append(e(data))


def fix_link(href):
    href = href.strip()
    if href.startswith("https://dashboard.simplecast.com") and href.rstrip("/").endswith("saintpaulshouseofformation.com"):
        return LINKS["sphf"]
    if href.startswith("http://mailto:") or href.startswith("https://mailto:"):
        return "mailto:" + href.split("mailto:", 1)[1].strip("/")
    return href


def clean_notes(raw):
    c = Clean()
    c.feed(raw or "")
    return "".join(c.out).replace("<p></p>", "")


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower().replace("&", " and ")).strip("-")
    return s or "episode"


def hms(text):
    parts = [int(p) for p in (text or "0").split(":") if p.strip().isdigit()]
    secs = 0
    for p in parts:
        secs = secs * 60 + p
    return secs


def nice_len(secs):
    h, m = divmod(round(secs / 60), 60)
    return f"{h} hr {m} min" if h else f"{m} min"


def read_feed(src):
    if re.match(r"^https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "word-and-table-site-builder"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    else:
        with open(src, "rb") as f:
            data = f.read()
    root = ET.fromstring(data)
    ch = root.find("channel")
    show = {"title": ch.findtext("title", "Word & Table"), "about": ch.findtext("description", "")}
    eps, seen = [], set()
    for it in ch.findall("item"):
        enc = it.find("enclosure")
        if enc is None:
            continue
        title = (it.findtext("title") or "").strip()
        num = (it.findtext("itunes:episode", "", NS) or "").strip()
        kind = (it.findtext("itunes:episodeType", "full", NS) or "full").strip()
        slug = slugify(title)
        if slug in seen:
            slug = f"{slug}-{num or len(seen)}"
        seen.add(slug)
        when = email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ)
        secs = hms(it.findtext("itunes:duration", "", NS))
        notes = it.findtext("content:encoded", "", NS) or it.findtext("description", "")
        eps.append({
            "id": (it.findtext("guid") or slug).strip(),
            "title": title, "slug": slug, "num": num, "kind": kind,
            "date": when.strftime("%B %-d, %Y"), "iso": when.date().isoformat(),
            "secs": secs, "len": nice_len(secs),
            "summary": (it.findtext("itunes:summary", "", NS) or "").strip(),
            "keywords": [k.strip() for k in (it.findtext("itunes:keywords", "", NS) or "").split(",") if k.strip()],
            "notes": clean_notes(notes),
            "audio": enc.get("url"),
        })
    return show, eps


# ---------- the liturgical season ----------
# season.txt holds one word: auto, purple, green, gold or red.
# "auto" picks the art from the church calendar on the day the site is built (it rebuilds every morning).
# Days the calendar marks white use the gold art.

SEASON_COLOURS = ("purple", "green", "gold", "red")


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e_ = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e_ + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


def advent_sunday(year):
    xmas = dt.date(year, 12, 25)
    back = xmas.isoweekday() % 7 or 7          # days back to the Sunday before Christmas
    return xmas - dt.timedelta(days=back + 21)


# Fixed feast days: (month, day): (colour, name). "gold" stands for the calendar's white.
FEASTS = {
    (1, 1): ("gold", "The Holy Name"), (1, 6): ("gold", "The Epiphany"),
    (1, 18): ("gold", "The Confession of St. Peter"), (1, 25): ("gold", "The Conversion of St. Paul"),
    (2, 2): ("gold", "The Presentation"), (2, 24): ("red", "St. Matthias"),
    (3, 19): ("gold", "St. Joseph"), (3, 25): ("gold", "The Annunciation"),
    (4, 25): ("red", "St. Mark"), (5, 1): ("red", "St. Philip and St. James"),
    (5, 31): ("gold", "The Visitation"), (6, 11): ("red", "St. Barnabas"),
    (6, 24): ("gold", "The Nativity of St. John the Baptist"), (6, 29): ("red", "St. Peter and St. Paul"),
    (7, 22): ("gold", "St. Mary Magdalene"), (7, 25): ("red", "St. James"),
    (8, 6): ("gold", "The Transfiguration"), (8, 15): ("gold", "St. Mary the Virgin"),
    (8, 24): ("red", "St. Bartholomew"), (9, 14): ("red", "Holy Cross Day"),
    (9, 21): ("red", "St. Matthew"), (9, 29): ("gold", "St. Michael and All Angels"),
    (10, 18): ("red", "St. Luke"), (10, 23): ("red", "St. James of Jerusalem"),
    (10, 28): ("red", "St. Simon and St. Jude"), (11, 1): ("gold", "All Saints' Day"),
    (11, 30): ("red", "St. Andrew"), (12, 21): ("red", "St. Thomas"),
    (12, 26): ("red", "St. Stephen"), (12, 27): ("gold", "St. John"), (12, 28): ("red", "The Holy Innocents"),
}


def season_for(day):
    """(colour, name) for a date. Edit this function or FEASTS to change which art shows when."""
    y = day.year
    ea = easter(y)
    ash, palm = ea - dt.timedelta(days=46), ea - dt.timedelta(days=7)
    pent, trin = ea + dt.timedelta(days=49), ea + dt.timedelta(days=56)
    adv = advent_sunday(y)
    sunday = day.isoweekday() == 7

    # The season
    if day >= dt.date(y, 12, 25) or day <= dt.date(y, 1, 5):
        season = ("gold", "Christmas")
    elif day >= adv:
        season = ("purple", "Advent")
    elif day < ash:
        season = ("green", "Season after Epiphany")
    elif day < palm:
        season = ("purple", "Lent")
    elif day < ea:
        return ("red", "Holy Week")                      # nothing replaces Holy Week
    elif day < ea + dt.timedelta(days=7):
        return ("gold", "Easter")                        # nor Easter Week
    elif day < pent:
        season = ("gold", "Eastertide")
    elif day == pent:
        return ("red", "The Day of Pentecost")
    elif day == trin:
        return ("gold", "Trinity Sunday")
    else:
        season = ("green", "Season after Pentecost")

    # Movable feasts
    if day == ea + dt.timedelta(days=39):
        return ("gold", "Ascension Day")
    if day == ash - dt.timedelta(days=3):
        return ("gold", "The Transfiguration")            # Last Sunday after the Epiphany
    if day == adv - dt.timedelta(days=7):
        return ("gold", "Christ the King")
    epiphany = dt.date(y, 1, 6)
    if sunday and epiphany < day <= epiphany + dt.timedelta(days=7):
        return ("gold", "The Baptism of Our Lord")

    # Fixed feasts, except on Sundays of Advent, Lent and Eastertide, which come first
    feast = FEASTS.get((day.month, day.day))
    if feast and not (sunday and season[0] in ("purple",) or sunday and season[1] == "Eastertide"):
        return feast
    return season


def pick_season(override=None):
    setting = (override or "").strip().lower()
    if not setting:
        try:
            with open(os.path.join(HERE, "season.txt"), encoding="utf-8") as f:
                setting = f.read().strip().lower()
        except FileNotFoundError:
            setting = "auto"
    today = dt.datetime.now(TZ).date()
    colour, name = season_for(today)
    if setting in SEASON_COLOURS and setting != colour:
        return setting, ""
    return colour, name


# ---------- page pieces ----------

_ASSET_V = None


def asset_version():
    # short hash of the stylesheet and script, so a phone never pairs a new page with an old cached stylesheet
    global _ASSET_V
    if _ASSET_V is None:
        import hashlib
        h = hashlib.sha1()
        for f in ("site.css", "player.js", "topics.js"):
            with open(os.path.join(HERE, "assets", f), "rb") as fh:
                h.update(fh.read())
        _ASSET_V = h.hexdigest()[:10]
    return _ASSET_V

PLAY = ('<svg class="i-play" width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 4.5v15l13-7.5z"/></svg>'
        '<svg class="i-pause" width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6 4h4.5v16H6zM13.5 4H18v16h-4.5z"/></svg>')



def frame(inner, label="", cls="", tag="div", attrs=""):
    lab = f'<span class="label plate">{label}</span>' if label else ""
    return f'<{tag} class="frame {cls}"{attrs}><div class="in">{lab}{inner}</div></{tag}>'



MEMBER_SERIES = ["John", "Exodus", "Hebrews", "Ecclesiastes", "Ruth", "1 Corinthians"]


def member_covers():
    """Cover art for the members podcast, from assets/members/ (file name order)."""
    d = os.path.join(HERE, "assets", "members")
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))


def patreon_logo():
    """Patreon's logo file, if one has been added to assets/brand/ (patreon.svg or patreon.png)."""
    for f in ("patreon.svg", "patreon.png"):
        if os.path.exists(os.path.join(HERE, "assets", "brand", f)):
            return f
    return ""


def members_card():
    covers = member_covers()
    if covers:
        imgs = "".join(f'<li><img src="/assets/members/{e(f)}" alt="" width="180" height="180"></li>' for f in covers)
        # the row is written twice so the scroll can loop without a seam; the second copy is hidden from screen readers
        art = (f'<div class="covers" aria-label="Members podcast series: {e(", ".join(MEMBER_SERIES))}">'
               f'<ul class="track">{imgs}{imgs.replace("<li>", "<li aria-hidden=\"true\">")}</ul></div>')
    else:
        art = "<ul class=\"series\">" + "".join(f"<li>{e(x)}</li>" for x in MEMBER_SERIES) + "</ul>"
    logo = patreon_logo()
    mark = f'<img class="patreon-logo" src="/assets/brand/{e(logo)}?v={asset_version()}" alt="Patreon" width="30" height="30">' if logo else ""
    return frame(f"""<div class="members"><div class="copy">
{mark}<h2>Word &amp; Table Members</h2>
<p>A special podcast series with Fr. Stephen going book by book through the Bible. Members on Patreon get every season and the full archive.</p>
<div class="listen"><a class="btn solid" href="{LINKS['members']}">Join on Patreon</a></div></div>
{art}</div>""", label="Members", cls="patreon")

def fleuron():
    return '<div class="fleuron" aria-hidden="true"><span class="amp">&amp;</span></div>'


def play_btn(ep, label=None):
    return (f'<button class="play" type="button" data-ep="{e(ep["id"])}" aria-pressed="false" '
            f'aria-label="{e(label or "Play " + ep["title"])}">{PLAY}</button>')


def ep_num(ep):
    return f'<small>Episode</small>{e(ep["num"])}' if ep["num"] else "<small>Bonus</small>"


def ep_row(ep, link, topics=None):
    text = " ".join([ep["title"], ep["summary"], " ".join(ep["keywords"]), ep["num"]]).lower()
    # on the search page each row carries its id and topics, for the search and the topic buttons
    extra = f' data-id="{e(ep["id"])}" data-topics="{e(topics)}"' if topics is not None else ""
    return f"""<li class="ep" data-text="{e(text)}"{extra}>
<div class="num">{ep_num(ep)}</div>
<div><h3><a href="{link('ep', ep['slug'])}">{e(ep['title'])}</a></h3>
<p>{e(ep['summary'])}</p>
<div class="meta">{e(ep['date'])} · {e(ep['len'])}</div></div>
{play_btn(ep)}</li>"""


def listen_row():
    return f"""<div class="listen">
<a class="btn solid" href="{LINKS['apple']}">Apple Podcasts</a>
<a class="btn solid" href="{LINKS['spotify']}">Spotify</a>
<a class="btn" href="{LINKS['rss']}">RSS feed</a>
<a class="btn" href="{LINKS['members']}">Members podcast</a>
</div>"""


def read_antinomies():
    """Pairs for the home page wheel, from antinomies.txt ("First & Second" per line)."""
    pairs = []
    try:
        with open(os.path.join(HERE, "antinomies.txt"), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "&" not in line:
                    continue
                a, b = line.split("&", 1)
                if a.strip() and b.strip():
                    pairs.append((a.strip(), b.strip()))
    except FileNotFoundError:
        pass
    return pairs or [("Word", "Table")]


PAUSE_ICONS = ('<svg class="i-pause" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>'
               '<svg class="i-play" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M8 5.5v13l11-6.5z"/></svg>')


def wheel_card(mark, season_name=""):
    pairs = read_antinomies()
    left = "".join(f"<li>{e(x)}</li>" for x, _ in pairs)
    right = "".join(f"<li>{e(y)}</li>" for _, y in pairs)
    spoken = "; ".join(f"{e(x)} and {e(y)}" for x, y in pairs)
    inner = (f'<div class="wheel" data-wheel>'
             + frame(f'<div class="lockup" aria-hidden="true" style="--mark:url({mark})"></div>',
                     label=e(season_name) if season_name else "", cls="art titlecard") +
             f'<ul class="words l" aria-hidden="true">{left}</ul>'
             f'<ul class="words r" aria-hidden="true">{right}</ul>'
             f'<button class="wheel-pause" type="button" aria-pressed="false" aria-label="Pause the moving words" hidden>{PAUSE_ICONS}</button>'
             f'</div><p class="sr">Word &amp; Table, between {spoken}.</p>')
    return f'<div class="wheelcard">{inner}</div>'


# What the home page shows above its headline.
# "logo": the season's square Word & Table logo (on for now, Dec 19).
# "wheel": the title card with the scrolling word pairs from antinomies.txt. Set it back to "wheel" to bring it back.
TITLE_CARD = "logo"


def logo_card(art, season_name=""):
    src = art if art.startswith("data:") else f"{art}?v={asset_version()}"
    img = f'<img src="{src}" alt="Word &amp; Table" width="900" height="900">'
    return f'<div class="logocard">{frame(img, cls="art")}</div>'


def home(show, eps, link, art, season_name, mark="/assets/wordmark-mask.png"):
    latest = eps[0]
    recent = "".join(ep_row(x, link) for x in eps[1:7])
    kicker = "A weekly podcast" + (f" · {e(season_name)}" if season_name else "")
    latest_card = frame(f"""<div class="row">{play_btn(latest)}
<div><h3><a href="{link('ep', latest['slug'])}">{e(latest['title'])}</a></h3>
<div class="meta">{('Episode ' + e(latest['num'])) if latest['num'] else 'Bonus episode'} · {e(latest['date'])} · {e(latest['len'])}</div></div></div>
<p class="sum">{e(latest['summary'])}</p>""", label="Newest episode", cls="latest")
    return f"""<section class="hero hero-wheel"><div class="wrap">
{wheel_card(mark, season_name) if TITLE_CARD == "wheel" else logo_card(art, season_name)}
<div class="hero-text">
<p class="plate">{kicker}</p>
<h1>Liturgy, sacrament <em>&amp;</em> the great tradition</h1>
<p class="subhead">With Fr. Alex Wilgus and Fr. Stephen Gauthier.</p>
{listen_row()}
</div>
</div></section>
<section class="band" style="padding-top:0"><div class="wrap" style="max-width:820px">{latest_card}</div></section>
{fleuron()}
<section class="band"><div class="wrap">
<div class="head"><h2>Recent episodes</h2><a href="{link('episodes')}">Search episodes</a></div>
<ul class="eps">{recent}</ul>
</div></section>
<section class="band" style="padding-top:0"><div class="wrap">
{members_card()}
</div></section>
<section class="band" style="padding-top:0"><div class="wrap">
<div class="tiles">
{frame(f'<h3>Search episodes</h3><p>Looking for baptism, the Eucharist, the Daily Office or the councils? Search every episode by topic, or by any word said on the show.</p><a class="more" href="{link("episodes")}">Search episodes</a>', label="Index", cls="tile")}
{frame(f'<h3>Saint Paul&#39;s House of Formation</h3><p>Courses in Scripture, theology and worship for Anglicans who want to go deeper.</p><a class="more" href="{LINKS["sphf"]}">See the courses</a>', label="Courses", cls="tile")}
{frame(f'<h3>Write to the show</h3><p>Questions, ideas for an episode, or a note about something we said.</p><a class="more" href="mailto:{LINKS["email"]}">Email us</a>', label="Letters", cls="tile")}
</div></div></section>"""


def topic_slug(head):
    return slugify(head)


def search_box(ver, placeholder="Try purgatory, Athanasius or John 6"):
    return (f'<div class="search tsearch" id="tsearch" data-src="/topics/search.json?v={ver}" data-words="/topics/words.json?v={ver}">'
            '<label class="sr" for="tq">Search every episode</label>'
            f'<input id="tq" type="search" placeholder="{e(placeholder)}" autocomplete="off" enterkeyhint="search">'
            '</div>')


def episodes_page(eps, link, groups, has_search, ver):
    """Search episodes: the full search, the topic buttons, then every episode."""
    tops = {}
    for h, _, items in groups:
        for x in items:
            tops.setdefault(x["slug"], []).append(topic_slug(h))
    rows = "".join(ep_row(x, link, " ".join(tops.get(x["slug"], []))) for x in eps)
    nav = "".join(f'<a href="{link("episodes")}?topic={topic_slug(h)}" data-topic="{topic_slug(h)}" data-name="{e(h)}">{e(h)}<span>{len(items)}</span></a>'
                  for h, _, items in groups if items)
    box = search_box(ver) if has_search else (
        '<div class="search" id="tsearch"><label class="sr" for="tq">Search episodes</label>'
        '<input id="tq" type="search" placeholder="Search by title or topic" autocomplete="off"></div>')
    lede = ("Search every episode by subject, person, book of the Bible or any word said on the show. "
            "Each result plays from the moment it comes up.")
    return f"""<section class="band"><div class="wrap">
<p class="plate">The archive</p>
<h1>Search episodes</h1>
<p class="lede">{lede}</p>
{box}
<nav class="topicnav" id="topicnav" aria-label="Topics">{nav}<a class="browse" href="{link("topics")}">Browse by topic</a></nav>
<div class="listhead" id="listhead"><p class="count" id="tcount" role="status">{len(eps)} episodes</p>
<button class="btn sm" id="tclear" type="button" hidden>Show all episodes</button></div>
<ol class="hits" id="hits" hidden></ol>
<button class="btn" id="tmore" type="button" hidden>Show more</button>
<ul class="eps" id="all">{rows}</ul>
</div></section>"""


def episode_page(ep, prev, nxt, link):
    num = f'Episode {e(ep["num"])}' if ep["num"] else "Bonus episode"
    tags = "".join(f"<li>{e(k)}</li>" for k in ep["keywords"])
    pager = ""
    if nxt or prev:
        pager = '<nav class="pager">' + (
            f'<a href="{link("ep", nxt["slug"])}">Newer: {e(nxt["title"])}</a>' if nxt else "<span></span>") + (
            f'<a href="{link("ep", prev["slug"])}">Older: {e(prev["title"])}</a>' if prev else "") + "</nav>"
    head = (f'<p class="plate">{num} · {e(ep["date"])} · {e(ep["len"])}</p>\n<h1>{e(ep["title"])}</h1>\n'
            f'<div class="row">{play_btn(ep)}<span>Listen now, or <a href="{e(ep["audio"])}">download the MP3</a></span></div>')
    return f"""<section class="ephead"><div class="wrap">
{frame(head, cls="art")}
</div></section>
<section class="band"><div class="wrap"><div class="notes">
{ep['notes']}
{('<ul class="tags" aria-label="Topics">' + tags + '</ul>') if tags else ''}
{pager}
</div></div></section>"""


def about_page(show, link):
    return f"""<section class="band"><div class="wrap"><div class="notes">
<p class="plate">About the show</p>
<h1>Word &amp; Table</h1>
<p>{e(show['about'])}</p>
</div>
<div class="hosts">
<div class="host"><h3>Fr. Alex Wilgus</h3><p>Host. Rector at Redemption Anglican Church in The Colony, Texas.</p></div>
<div class="host"><h3>Fr. Stephen Gauthier</h3><p>Canon Theologian of the Diocese of the Upper Midwest in the Anglican Church in North America.</p></div>
</div>
<div class="notes" style="margin-top:40px">
<h2>Get in touch</h2>
<p>Questions, ideas for episodes, or a note about something we said: write to us at <a href="mailto:{LINKS['email']}">{LINKS['email']}</a>.</p>
<h2>Support the show</h2>
<p>Word &amp; Table is listener supported. Members on <a href="{LINKS['patreon']}">Patreon</a> get our members podcast and its full archive.</p>
<p class="meta">Music by Richard Proulx and the Cathedral Singers from <i>Sublime Chant</i>. Copyright GIA Publications.</p>
</div></div></section>"""


def layout(title, body, link, art, season, eps_json, desc, current="", preview=None, canonical=""):
    """preview: None for the real site, or a dict with css, js, favicon and a bar of extra HTML."""
    nav = [("episodes", "Search episodes"), ("about", "About"), ("members", "Members")]
    links = "".join(
        f'<a href="{LINKS["members"] if k == "members" else link(k)}"{" aria-current=\"page\"" if k == current else ""}>{t}</a>'
        for k, t in nav)
    if preview:
        head_assets = f"<style>{preview['css']}</style>"
        tail = f"<script>{preview['js']}</script>"
        icons = ""
    else:
        head_assets = f'<link rel="stylesheet" href="/assets/site.css?v={asset_version()}">'
        tail = f'<script src="/assets/player.js?v={asset_version()}"></script>' + CF_ANALYTICS
        icons = (f'<link rel="icon" type="image/png" href="/assets/seasons/{season}/favicon-64.png">'
                 f'<link rel="apple-touch-icon" href="/assets/seasons/{season}/icon-180.png">'
                 f'<meta property="og:image" content="https://{DOMAIN}/assets/seasons/{season}/share-1200x630.png">'
                 '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
                 '<meta name="twitter:card" content="summary_large_image">')
    canon = f'<link rel="canonical" href="https://{DOMAIN}{canonical}">' if canonical else ""
    theme = {"purple": "#4A1466", "green": "#115442", "gold": "#987D5B", "red": "#E53023"}[season]
    return f"""<!DOCTYPE html>
<html lang="en" data-season="{season}"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="claude:search" content="A podcast website for Word &amp; Table, a weekly show on Anglican liturgy and sacrament. Visitors play episodes in a built-in player, search the full episode list and read show notes. Parchment and brass with classic serif capitals; the colours and wordmark change with the liturgical season.">
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="{theme}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
{canon}{icons}
<link rel="alternate" type="application/rss+xml" title="Word &amp; Table" href="{FEED}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+SC:wght@500;700&family=Cormorant:ital,wght@0,500;0,600;0,700;1,500&family=Rubik:wght@400;500&display=swap" rel="stylesheet">
{head_assets}
</head><body{' data-preview="1"' if preview else ''}>
<header class="top"><div class="ribbon" aria-hidden="true"><span class="r1"></span><span class="r5"></span><span class="r3"></span><span class="r4"></span></div>
<div class="wrap">
<a class="mark" href="{link('home')}"><img class="season-art" src="{art}{"" if art.startswith("data:") else "?v=" + asset_version()}" alt="" width="44" height="44">Word &amp; Table</a>
<nav class="main" aria-label="Main">{links}</nav>
</div></header>
{preview['bar'] if preview else ''}
<main>{body}</main>
<footer><div class="ribbon" aria-hidden="true"><span class="r1"></span><span class="r5"></span><span class="r3"></span><span class="r4"></span></div>
<div class="wrap">
<div><a class="mark" href="{link('home')}">Word &amp; Table</a><p class="plate" style="margin-top:10px">Liturgy · Sacrament · The great tradition</p></div>
<div><a href="{LINKS['apple']}">Apple Podcasts</a> · <a href="{LINKS['spotify']}">Spotify</a> · <a href="{LINKS['rss']}">RSS</a> · <a href="{LINKS['patreon']}">Patreon</a> · <a href="{LINKS['facebook']}">Facebook</a><br>
<a href="mailto:{LINKS['email']}">{LINKS['email']}</a><br>
A ministry connected with <a href="{LINKS['sphf']}">Saint Paul's House of Formation</a></div>
</div></footer>
<div id="player" aria-label="Audio player"><div class="wrap">
<button id="p-main" class="play" type="button" aria-pressed="false" aria-label="Play">{PLAY}</button>
<div><div class="title" id="p-title"></div>
<div class="bar"><span id="p-cur">0:00</span><label class="sr" for="p-seek">Position</label><input id="p-seek" type="range" min="0" max="1000" value="0"><span id="p-len"></span></div></div>
<div class="ctl"><button class="sm" id="p-back" type="button" aria-label="Back 15 seconds">−15</button><button class="sm" id="p-fwd" type="button" aria-label="Forward 30 seconds">+30</button><button class="sm" id="p-speed" type="button" aria-label="Playback speed">1×</button></div>
<p class="msg" id="p-msg" role="status"></p>
</div></div>
<script type="application/json" id="eps">{eps_json}</script>
{tail}
</body></html>"""


def player_json(eps):
    data = [{"id": x["id"], "title": x["title"], "num": x["num"], "audio": x["audio"],
             "dur": "%d:%02d:%02d" % (x["secs"] // 3600, x["secs"] % 3600 // 60, x["secs"] % 60) if x["secs"] >= 3600
             else "%d:%02d" % (x["secs"] // 60, x["secs"] % 60)} for x in eps]
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


# ---------- topic index and search ----------

def fold(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


NUMWORDS = {"1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "5th": "fifth", "st": "saint"}


def title_key(t):
    """Loose key for matching one title to another: case, punctuation, 'the' and 1st/first don't matter."""
    t = re.sub(r"['\u2019]", "", fold(t).replace("&", " and "))
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t).replace("five thousand", "5000").replace("four thousand", "4000")
    ws = [NUMWORDS.get(w, w) for w in re.findall(r"[a-z0-9]+", t)]
    return "".join(w for w in ws if w not in ("the", "a", "an"))


def read_topics():
    """[(heading, note, [episode page names])] from topics.txt."""
    out = []
    try:
        with open(os.path.join(HERE, "topics.txt"), encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n").strip()
                if not line or line.startswith("# "):
                    continue
                if line.startswith("## "):
                    out.append([line[3:].strip(), "", []])
                elif out and line.startswith("> "):
                    out[-1][1] = line[2:].strip()
                elif out:
                    out[-1][2].append(line.strip("/ "))
    except FileNotFoundError:
        pass
    return out


def topic_groups(eps):
    """Topics with their feed episodes, and the page names that matched nothing."""
    by_slug = {x["slug"]: x for x in eps}
    by_key = {}
    for x in eps:
        by_key.setdefault(title_key(x["title"]), x)
    groups, missing = [], []
    for head, note, slugs in read_topics():
        items, seen = [], set()
        for sl in slugs:
            ep = by_slug.get(sl) or by_key.get(title_key(sl.replace("-", " ")))
            if not ep:
                missing.append(f"{head}: {sl}")
                continue
            if ep["slug"] not in seen:
                seen.add(ep["slug"])
                items.append(ep)
        groups.append((head, note, items))
    return groups, missing


def search_data(eps):
    """The PaulBase index (data/search-meta.json) matched to feed episodes, plus a report of what matched."""
    path = os.path.join(HERE, "data", "search-meta.json")
    if not os.path.exists(path):
        return None, ["No data/search-meta.json yet."]
    meta = json.load(open(path, encoding="utf-8"))["eps"]
    import difflib

    def tkey(t):
        t = re.sub(r"^\((guest|mini|mailbag)\)\s*", "", (t or "").strip(), flags=re.I)
        return title_key(t.replace("_", "'"))

    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    keys = {}
    for x in eps:
        keys.setdefault(title_key(x["title"]), []).append(x)
    used, match = set(), {}
    # 1: same title. Where two episodes share a title, the closest episode number wins.
    for i, m in enumerate(meta):
        if m.get("members"):
            continue
        cands = []
        for t in (m.get("t"), m.get("file")):
            cands += [x for x in keys.get(tkey(t), []) if x["id"] not in used and x not in cands]
        n = num(m["n"])
        if n is not None and not float(n).is_integer():  # PaulBase's 192.5-style numbers are bonus episodes
            cands = [x for x in cands if not x["num"]]
        if cands:
            ep = min(cands, key=lambda x: abs((num(x["num"]) or 1e6) - (n or 0)))
            used.add(ep["id"]); match[i] = ep
    # 2: a close title with a nearby episode number (the feed's numbers run a few behind PaulBase's)
    for i, m in enumerate(meta):
        if i in match or m.get("members"):
            continue
        n, k = num(m["n"]), tkey(m.get("file") or m.get("t"))
        best, score = None, 0
        for x in eps:
            if x["id"] in used:
                continue
            xn = num(x["num"])
            if n is not None and float(n).is_integer():
                if xn is None or abs(xn - n) > 3:
                    continue
                need = 0.6
            else:  # PaulBase's 192.5-style numbers are bonus episodes
                if xn is not None:
                    continue
                need = 0.8
            r = difflib.SequenceMatcher(None, k, title_key(x["title"])).ratio()
            if r >= need and r > score:
                best, score = x, r
        if best:
            used.add(best["id"]); match[i] = best
    out, report = [], []
    links = members_links()
    for i, m in enumerate(meta):
        row = {"s": m["sec"], "sum": m["sum"], "tp": m["tp"], "kt": m["kt"], "sc": m["sc"], "wc": m["wc"]}
        if m.get("members"):
            # members episodes: no audio here, the result sends people to the episode's Patreon post
            url = links.get((m["season"].lower(), m["ep"].lower()))
            row.update({"members": 1, "t": m["t"], "url": url or LINKS["members"]})
            report.append(f"members {m['t']}  ->  {'its Patreon post' if url else 'the Patreon membership page'}")
            out.append(row)
            continue
        ep = match.get(i)
        if ep:
            row.update({"id": ep["id"], "slug": ep["slug"], "t": ep["title"], "n": ep["num"]})
            report.append(f"ok     {m['n']:>5} {m.get('file')}  ->  {ep['num'] or 'bonus'} {ep['title']}")
        else:
            row["s"] = [[h, "", 0, []] for h, *_ in m["sec"]]  # keep the numbering of sections, drop the text
            row.update({"sum": "", "kt": [], "sc": [], "wc": []})
            report.append(f"NO MATCH {m['n']:>5} {m.get('file')}")
        out.append(row)
    matched = sum(1 for r in out if "id" in r)
    public = sum(1 for r in out if not r.get("members"))
    report.insert(0, f"{matched} of {public} PaulBase transcripts matched to feed episodes; "
                     f"{len(out) - public} members episodes, {sum(1 for r in out if r.get('members') and r['url'] != LINKS['members'])} with their own Patreon post")
    return out, report


def members_links():
    """{(season, episode): Patreon post address} from members-links.txt ("Exodus | 34 | https://www.patreon.com/posts/...")."""
    out = {}
    try:
        with open(os.path.join(HERE, "members-links.txt"), encoding="utf-8") as f:
            for line in f:
                parts = [x.strip() for x in line.split("|")]
                if len(parts) == 3 and not line.startswith("#") and parts[2].startswith("https://www.patreon.com/"):
                    out[(parts[0].lower(), parts[1].lower())] = parts[2]
    except FileNotFoundError:
        pass
    return out


# Cloudflare Web Analytics, as Alex pasted it (Dec 21). The token is a public site token. Live pages only, not the preview.
CF_ANALYTICS = """<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "048c7d1c3ae44ca1884ba518e89579f9"}'></script><!-- End Cloudflare Web Analytics -->"""


def file_version(*paths):
    import hashlib
    h = hashlib.sha1()
    for p in paths:
        if os.path.exists(p):
            with open(p, "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:10]


def topics_page(eps, link, groups):
    """Browse by topic: a card of episodes for each topic."""
    def tid(h):
        return "t-" + slugify(h)
    nav = "".join(f'<a href="#{tid(h)}">{e(h)}<span>{len(items)}</span></a>' for h, _, items in groups if items)
    cards = []
    for h, note, items in groups:
        if not items:
            continue
        lis = "".join(f'<li><a href="{link("ep", x["slug"])}"><span class="n">{e(x["num"]) if x["num"] else "Bonus"}</span>{e(x["title"])}</a></li>'
                      for x in items)
        body = (f'<h2 id="{tid(h)}">{e(h)}</h2>' + (f'<p class="note">{e(note)}</p>' if note else "") +
                f'<ul class="tlist">{lis}</ul>')
        cards.append(frame(body, label=f"{len(items)} episode{'' if len(items) == 1 else 's'}", cls="topic"))
    # old topic index links with a search (/topics/?q=...) now open the search page
    redirect = ('<script>(()=>{const q=new URLSearchParams(location.search).get("q");'
                f'if(q)location.replace("{link("episodes")}?q="+encodeURIComponent(q));}})()</script>')
    return f"""{redirect}<section class="band"><div class="wrap">
<p class="plate">Topic index</p>
<h1>Browse by topic</h1>
<p class="lede">Every episode, sorted by subject. To search by any word said on the show, use <a href="{link("episodes")}">Search episodes</a>.</p>
<nav class="topicnav" aria-label="Topics">{nav}</nav>
<div class="topics">{"".join(cards)}</div>
</div></section>"""


# ---------- writing ----------

def build_site(show, eps, out, season_setting=None, base=""):
    season, season_name = pick_season(season_setting)
    art = f"/assets/seasons/{season}/wordmark.png"

    def link(kind, slug=""):
        return {"home": "/", "episodes": "/episodes/", "about": "/about/", "topics": "/topics/"}.get(kind, f"/episodes/{slug}/")

    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "assets"))
    for f in ("site.css", "player.js", "topics.js", "wordmark-mask.png"):
        shutil.copy(os.path.join(HERE, "assets", f), os.path.join(out, "assets", f))
    shutil.copytree(os.path.join(HERE, "assets", "seasons", season), os.path.join(out, "assets", "seasons", season),
                    ignore=shutil.ignore_patterns("preview.png"))
    if member_covers():
        shutil.copytree(os.path.join(HERE, "assets", "members"), os.path.join(out, "assets", "members"))
    if patreon_logo():
        shutil.copytree(os.path.join(HERE, "assets", "brand"), os.path.join(out, "assets", "brand"))

    def write(path, text):
        full = os.path.join(out, path.strip("/"), "index.html") if not path.endswith(".html") else os.path.join(out, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if base:
            # served from a sub-folder (the github.io address before the domain is connected): prefix site paths
            text = re.sub(r'((?:href|src)=")/(?!/)', r'\1' + base + '/', text).replace("url(/assets/", f"url({base}/assets/")
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def page(title, body, eps_json, d, current="", canonical=""):
        return layout(title, body, link, art, season, eps_json, d, current, canonical=canonical)

    allj = player_json(eps)
    desc = "Word & Table: a weekly podcast on liturgy, sacrament and the great tradition of Christian worship."
    write("/", page("Word & Table podcast", home(show, eps, link, art, season_name), player_json(eps[:7]), desc, canonical="/"))
    write("/about/", page("About · Word & Table", about_page(show, link), "[]", desc, "about", "/about/"))
    groups, missing = topic_groups(eps)
    sdata, report = search_data(eps)
    ver = file_version(os.path.join(HERE, "data", "search-meta.json"), os.path.join(HERE, "data", "search-words.json"),
                       os.path.join(HERE, "topics.txt"), os.path.join(HERE, "members-links.txt"))
    os.makedirs(os.path.join(out, "topics"), exist_ok=True)
    if sdata is not None:
        with open(os.path.join(out, "topics", "search.json"), "w", encoding="utf-8") as f:
            json.dump(sdata, f, ensure_ascii=False, separators=(",", ":"))
        shutil.copy(os.path.join(HERE, "data", "search-words.json"), os.path.join(out, "topics", "words.json"))
    with open(os.path.join(out, "topics", "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report + ["", f"{len(missing)} topic list entries with no episode:"] + missing) + "\n")
    spage = page("Search episodes · Word & Table", episodes_page(eps, link, groups, sdata is not None, ver), allj,
                 "Search every Word & Table episode by topic, person, book of the Bible or any word said on the show.",
                 "episodes", "/episodes/")
    spage = spage.replace("</body>", f'<script src="/assets/topics.js?v={asset_version()}"></script>\n</body>', 1)
    write("/episodes/", spage)
    write("/topics/", page("Browse by topic · Word & Table", topics_page(eps, link, groups), "[]",
                           "Every Word & Table episode, sorted by topic.", "episodes", "/topics/"))
    for i, ep in enumerate(eps):
        prev = eps[i + 1] if i + 1 < len(eps) else None
        nxt = eps[i - 1] if i > 0 else None
        write(f"/episodes/{ep['slug']}/", page(f"{ep['title']} · Word & Table", episode_page(ep, prev, nxt, link),
                                               player_json([ep]), ep["summary"] or desc, "episodes", f"/episodes/{ep['slug']}/"))
    write("404.html", page("Page not found · Word & Table",
                           '<section class="band"><div class="wrap"><h1>That page isn\'t here</h1><p>Try <a href="/episodes/">searching the episodes</a> or the <a href="/">home page</a>.</p></div></section>',
                           "[]", desc))
    with open(os.path.join(out, "CNAME"), "w") as f:
        f.write(DOMAIN + "\n")
    with open(os.path.join(out, "episodes.json"), "w", encoding="utf-8") as f:
        json.dump([{k: x[k] for k in ("title", "slug", "num", "iso", "len", "summary", "audio")} for x in eps], f, ensure_ascii=False)
    print(f"Built {len(eps)} episodes into {out} in the {season} season ({season_name or 'set by hand'})")


def build_preview(show, eps, path, season_setting=None):
    import base64
    season, season_name = pick_season(season_setting)

    def link(kind, slug=""):
        return {"home": "#home", "episodes": "#episodes", "about": "#about", "topics": "#episodes"}.get(kind, f"#ep-{slug}")

    with open(os.path.join(HERE, "assets", "site.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(HERE, "assets", "player.js"), encoding="utf-8") as f:
        js = f.read()
    arts = {}
    for c in SEASON_COLOURS:
        with open(os.path.join(HERE, "assets", "seasons", c, "preview.png"), "rb") as f:
            arts[c] = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    with open(os.path.join(HERE, "assets", "wordmark-mask.png"), "rb") as f:
        mark = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    names = {"purple": "Purple", "green": "Green", "red": "Red", "gold": "Gold"}
    buttons = "".join(f'<button type="button" data-season-pick="{c}" aria-pressed="{str(c == season).lower()}">{names[c]}</button>'
                      for c in ("purple", "gold", "green", "red"))
    bar = (f'<div class="pv"><div class="wrap"><span>Preview with the five newest episodes. '
           f'Try each season\'s art:</span>{buttons}</div></div>')
    switch = ("const ART=" + json.dumps(arts) + ";"
              "document.addEventListener('click',ev=>{const b=ev.target.closest('[data-season-pick]');if(!b)return;"
              "const c=b.dataset.seasonPick;document.documentElement.dataset.season=c;"
              "document.querySelectorAll('img.season-art,.frame.art img').forEach(i=>i.src=ART[c]);"
              "document.querySelectorAll('[data-season-pick]').forEach(x=>x.setAttribute('aria-pressed',x===b));"
              "document.querySelectorAll('.art-col .label,.wheelcard .label,.logocard .label').forEach(l=>l.hidden=true);});")
    views = [f'<div class="view" id="v-home" data-nav="">{home(show, eps, link, arts[season], season_name, mark)}</div>',
             f'<div class="view" id="v-episodes" data-nav="episodes">{episodes_page(eps, link, topic_groups(eps)[0], False, "")}</div>',
             f'<div class="view" id="v-about" data-nav="about">{about_page(show, link)}</div>']
    for i, ep in enumerate(eps):
        prev = eps[i + 1] if i + 1 < len(eps) else None
        nxt = eps[i - 1] if i > 0 else None
        views.append(f'<div class="view" id="v-ep-{ep["slug"]}" data-nav="episodes">{episode_page(ep, prev, nxt, link)}</div>')
    page = layout("Word & Table website preview", "".join(views), link, arts[season], season, player_json(eps),
                  "Preview of the new Word & Table website.", preview={"css": css, "js": js + "\n" + switch, "bar": bar})
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Wrote preview {path} in the {season} season")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", default=FEED)
    ap.add_argument("--out", default="_site")
    ap.add_argument("--preview")
    ap.add_argument("--season", help="purple, green, gold, red or auto (default: what season.txt says)")
    ap.add_argument("--base", default="", help="path the site is served under, e.g. /wordandtable-site; empty on its own domain")
    a = ap.parse_args()
    show, eps = read_feed(a.feed)
    if not eps:
        raise SystemExit("The feed had no episodes, so nothing was built.")
    if a.preview:
        build_preview(show, eps, a.preview, a.season)
    else:
        build_site(show, eps, a.out, a.season, a.base.rstrip("/"))
        if not a.base.strip("/"):
            # Safety net: pages cached from the github.io test address point at /wordandtable-site/...,
            # so keep a working copy there too; a phone holding an old page still gets styles and links.
            build_site(show, eps, os.path.join(a.out, "wordandtable-site"), a.season, "/wordandtable-site")
