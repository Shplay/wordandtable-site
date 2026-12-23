#!/usr/bin/env python3
"""Build the topic search index for the Word & Table site from a PaulBase checkout.

Run by hand whenever PaulBase gets new transcripts, then commit data/search-meta.json
and data/search-words.json:

    python3 tools/make_search_index.py /path/to/paulbase

The public Word & Table Podcast is matched to the RSS feed by title in build.py.
The members podcast is included too (Alex, Dec 19): its results point to Patreon, never to audio.
"""
import json, os, re, sys, unicodedata, glob, collections

SUB = "podcast_transcripts/Word & Table Podcast"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STOP = set("""a about above after again against all also am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having he her here
hers herself him himself his how i if in into is it its itself just let me more most my myself no nor not now of off on
once only or other our ours ourselves out over own same she should so some such than that the their theirs them themselves
then there these they this those through to too under until up very was we were what when where which while who whom why
will with would you your yours yourself yourselves yeah okay ok um uh like really kind sort thing things going gonna got get
know think say said actually right well mean one two also way lot just even much many something people time
welcome back word table podcast alex stephen father""".split())


# How the show works (Alex, Dec 19): Fr. Alex is always the host and asks the questions;
# Fr. Stephen answers them and does most of the talking. PaulBase's summaries say
# "the host", "the speaker", "Gauthier" and so on; these rules turn them into the two names.
ASKING = ("ask", "asks", "asked", "asking", "introduce", "introduces", "open", "opens", "close", "closes",
          "welcome", "welcomes", "thank", "thanks", "thanking", "invite", "invites", "wonder", "wonders",
          "raise", "raises", "pose", "poses", "prompt", "prompts", "follow", "follows", "wrap", "wraps", "return", "returns")
SPEAKING = ("says", "explains", "describes", "argues", "notes", "links", "presents", "distinguishes", "calls",
            "then", "lists", "reads", "names", "also", "suggests", "gives", "compares", "answers", "concludes",
            "ties", "identifies", "contrasts", "recalls", "warns", "summarizes", "summarises", "adds", "outlines",
            "connects", "attributes", "traces", "replies", "emphasises", "emphasizes", "offers", "cites", "points",
            "shares", "apologises", "apologizes", "covers", "defines", "observes", "recounts", "mentions", "treats",
            "agrees", "thinks", "holds", "insists", "stresses", "admits", "uses", "quotes", "refers", "reflects",
            "remarks", "responds", "clarifies", "finds", "reports", "relates", "tells", "draws", "sees", "speaks",
            "recommends", "urges", "closes", "maintains", "proposes", "corrects", "doubts", "returns", "turns",
            "asks", "introduces", "thanks", "opens", "wonders", "raises", "invites", "prefers", "associates",
            "counts", "grounds", "states", "likens", "jokes", "illustrates", "walks", "considers", "frames",
            "comments", "understands", "places")
ALEX, STEPHEN, DANNY = "Fr. Alex", "Fr. Stephen", "Danny Linton"


def tidy(t, host=None):
    if not t:
        return t
    HOST = host or ALEX
    v = "|".join(sorted(set(SPEAKING) | set(ASKING), key=len, reverse=True))
    ask = "|".join(ASKING)
    # full names first
    t = re.sub(r"\b(?:Fr\.?|Father)\s+Stephen\s+Gauthier\b|\bStephen\s+Gauthier\b|\b(?:Fr\.?|Father)\s+Gauthier\b|\bFather\s+Stephen\b|\bFr\s+Stephen\b", STEPHEN, t)
    t = re.sub(r"(?<!Fr\. )(?<!Father )\bAlex\s+Wilgus\b|\b(?:Fr\.?|Father)\s+Alex\b", ALEX, t)
    t = re.sub(r"(?<!Fr\. )\bWilgus\b", ALEX, t)
    t = re.sub(r"(?<!Fr\. )(?<!Father )\bAlex\b(?!andria|ander)", ALEX, t)
    t = re.sub(r"\bGauthier\b", STEPHEN, t)
    # a bare "Stephen" only where he is speaking; St. Stephen and Pope Stephen stay
    t = re.sub(r"(?<!Fr\. )(?<!St\. )(?<!Saint )(?<!Pope )(?<!of )\bStephen\b(?='?s? (?:" + v + r")\b)", STEPHEN, t)
    # roles: the host asks, Fr. Stephen answers
    t = re.sub(r"\bDanny\s+Linton\b|(?<!Danny )\bLinton\b", DANNY, t)
    both = HOST + " and " + STEPHEN
    t = re.sub(r"\b(?:[Tt]he|[Bb]oth)\s+(?:hosts|speakers),?\s+(?=" + re.escape(both) + ")", "", t)
    t = re.sub(r"\b(?:[Tt]he|[Bb]oth)\s+(?:hosts|speakers)\b(?=\s+(?:[a-z]+))", both, t)
    t = re.sub(r"\b[Tt]he speakers\b", both, t)
    t = re.sub(r"\b[Tt]he (?:host|interviewer)\b(?=,?\s+(?:" + v + r"|and|then|also|" + re.escape(HOST) + r")\b)", HOST, t)
    t = re.sub(r"\b[Tt]he host,?\s+(?=" + re.escape(HOST) + ")", "", t)
    t = re.sub(r"\b[Tt]he (?:speaker|guest)\b(?=\s+(?:" + ask + r")\b)", HOST, t)
    t = re.sub(r"\b[Tt]he (?:speaker|guest)\b(?='s\b|\s+(?:" + v + r")\b)", STEPHEN, t)
    t = re.sub(r"(?<=thanks )the guest\b", STEPHEN, t)
    t = re.sub(r"\b(?:[Tt]he )?[Ss]peaker\b(?= Fr\.)", "", t)
    t = t.replace(DANNY + " " + DANNY, DANNY)
    t = re.sub(r"\b[Hh]ost,? (?=" + re.escape(ALEX) + "|" + re.escape(DANNY) + ")", "", t)
    t = t.replace(ALEX + " " + ALEX, ALEX).replace(STEPHEN + " " + STEPHEN, STEPHEN)
    return t[0].upper() + t[1:] if t[0].islower() and t.startswith(("fr.",)) else t


def fold(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def stem(w):
    if w.endswith("'s"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w.endswith("us") and not w.endswith("is"):
        return w[:-1]
    return w


def words(text):
    out = []
    for w in re.findall(r"[a-z0-9']+", fold(text)):
        w = w.strip("'")
        if len(w) < 3 and not w.isdigit():
            continue
        if w in STOP:
            continue
        out.append(stem(w))
    return out


def secs(ts):
    h, m, s = ts.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


MEMBERS = "podcast_transcripts/Word & Table Members Podcast"
# Members seasons: folder start -> (name on the site, host). Danny Linton hosts the Old Testament seasons.
SEASONS = {"Season 1": ("The Gospel of John", ALEX), "Season 2": ("Exodus", DANNY), "Season 3": ("Hebrews", ALEX),
           "Season 4": ("Ecclesiastes", DANNY), "Season 5": ("Ruth", DANNY),
           "Season 6": ("1 Corinthians", DANNY)}


def members_label(name):
    """The episode label in a members file name ("John_16_mixdown" -> "16"), or None."""
    if re.search(r"intro", name, re.I):
        return "Introduction"
    m = re.search(r"(?:Episode\s*|_\s*|\s|^[A-Za-z]+)(\d+(?:-\d+)?)", name)
    return m.group(1) if m else None


def members_files(pb):
    """[(metadata path, season name, episode label, host)], one per members episode (later edits win)."""
    picked = {}
    for mf in sorted(glob.glob(os.path.join(pb, "metadata", MEMBERS, "**", "*.json"), recursive=True)):
        rel = os.path.relpath(mf, os.path.join(pb, "metadata", MEMBERS))
        season = next((v for k, v in SEASONS.items() if rel.startswith(k + " ")), None)
        if not season:
            continue
        name = os.path.basename(mf).split(" (transcribed")[0]
        ep = members_label(name)
        if not ep:
            continue
        key = (season[0], ep)
        better = re.search(r"edited|fixed|basic", name, re.I)
        if key not in picked or better:
            picked[key] = (mf, season[0], ep, season[1])
    def order(k):
        n = re.match(r"\d+", k[1])
        return (list(s[0] for s in SEASONS.values()).index(k[0]), int(n.group()) if n else 0)
    return [picked[k] for k in sorted(picked, key=order)]


def read_ep(pb, meta, host=None):
    src = os.path.join(pb, "content", meta["source"])
    lines = open(src, encoding="utf-8", errors="replace").read().split("\n") if os.path.exists(src) else []
    at, t = [], 0.0
    for ln in lines:  # time at each file line: the start of the cue the line belongs to
        if "-->" in ln:
            try:
                t = secs(ln.split("-->")[0].strip())
            except ValueError:
                pass
        at.append(t)
    secs_out, texts = [], []
    for s in meta.get("sections", []):
        a, b = s.get("lines", [1, 1])
        txt = " ".join(ln for ln in lines[a - 1:b] if ln.strip() and "-->" not in ln and not ln.strip().isdigit())
        start = int(at[min(max(a - 1, 0), len(at) - 1)]) if at else 0
        texts.append(txt + " " + s.get("heading", "") + " " + s.get("summary", ""))
        secs_out.append([tidy(s.get("heading", ""), host), tidy(s.get("summary", ""), host), start, s.get("topics", [])])
    return secs_out, texts


def main(pb):
    metas = sorted(glob.glob(os.path.join(pb, "metadata", SUB, "*.json")))
    eps, sections, sec_words = [], [], []
    names = {os.path.basename(m).split(" (transcribed")[0] for m in metas}

    def add(row, meta, texts):
        for txt in texts:
            sections.append(len(sections))
            sec_words.append(set(words(txt)))
        row.update({"tp": meta.get("topics", []), "kt": meta.get("key_terms", []), "sc": meta.get("scripture", []),
                    "wc": [x.get("work") or x.get("author") for x in meta.get("works_cited", []) if x.get("work") or x.get("author")]})
        eps.append(row)

    for mf in metas:
        meta = json.load(open(mf, encoding="utf-8"))
        name = os.path.basename(mf).split(" (transcribed")[0]
        if name.endswith("(1)") and name[:-3].rstrip() in names:
            continue  # a second copy of the same transcript
        m = re.match(r"(\d+(?:\.\d+)?)\s*-\s*(.+)", name)
        num, title = (m.group(1), m.group(2).strip()) if m else ("", name)
        secs_out, texts = read_ep(pb, meta)
        add({"n": num, "t": meta.get("title") or title, "file": title, "sum": tidy(meta.get("summary", "")), "sec": secs_out},
            meta, texts)
    # Members podcast: searchable on the site, but each result sends people to Patreon to listen
    for mf, season, ep, host in members_files(pb):
        meta = json.load(open(mf, encoding="utf-8"))
        secs_out, texts = read_ep(pb, meta, host)
        title = (f"{season}: Introduction" if ep == "Introduction" else
                 f"{season}, Episodes {ep.replace('-', '–')}" if "-" in ep else f"{season}, Episode {ep}")
        add({"members": True, "season": season, "ep": ep, "t": title, "sum": tidy(meta.get("summary", ""), host),
             "sec": secs_out}, meta, texts)
    # inverted index: word -> section ids, delta-encoded in base 36
    post = collections.defaultdict(list)
    for sid, ws in enumerate(sec_words):
        for w in ws:
            post[w].append(sid)
    limit = len(sec_words) * 0.3
    vocab = {}
    for w, ids in post.items():
        if len(ids) > limit:
            continue
        prev, parts = 0, []
        for i in ids:
            parts.append(format(i - prev, "x"))
            prev = i
        vocab[w] = ".".join(parts)
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    with open(os.path.join(HERE, "data", "search-meta.json"), "w", encoding="utf-8") as f:
        json.dump({"eps": eps}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(HERE, "data", "search-words.json"), "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"{len(eps)} episodes, {len(sections)} sections, {len(vocab)} words")


if __name__ == "__main__":
    main(sys.argv[1])
