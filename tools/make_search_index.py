#!/usr/bin/env python3
"""Build the topic search index for the Word & Table site from a PaulBase checkout.

Run by hand whenever PaulBase gets new transcripts, then commit data/search-meta.json
and data/search-words.json:

    python3 tools/make_search_index.py /path/to/paulbase

Only the public Word & Table Podcast is read. The members podcast is never included.
The site build (build.py) matches these episodes to the RSS feed by title.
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
ALEX, STEPHEN = "Fr. Alex", "Fr. Stephen"


def tidy(t):
    if not t:
        return t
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
    # roles
    both = ALEX + " and " + STEPHEN
    t = re.sub(r"\b(?:[Tt]he|[Bb]oth)\s+(?:hosts|speakers)\b(?=\s+(?:[a-z]+))", both, t)
    t = re.sub(r"\b(?:[Tt]he|[Bb]oth)\s+(?:hosts|speakers),?\s+(?=" + re.escape(both) + ")", "", t)
    t = re.sub(r"\b[Tt]he speakers\b", both, t)
    t = re.sub(r"\b[Tt]he (?:host|interviewer)\b(?=,?\s+(?:" + v + r"|and|then|also|" + re.escape(ALEX) + r")\b)", ALEX, t)
    t = re.sub(r"\b[Tt]he host,?\s+(?=" + re.escape(ALEX) + ")", "", t)
    t = re.sub(r"\b[Tt]he (?:speaker|guest)\b(?=\s+(?:" + ask + r")\b)", ALEX, t)
    t = re.sub(r"\b[Tt]he (?:speaker|guest)\b(?='s\b|\s+(?:" + v + r")\b)", STEPHEN, t)
    t = re.sub(r"(?<=thanks )the guest\b", STEPHEN, t)
    t = re.sub(r"\b(?:[Tt]he )?[Ss]peaker\b(?= Fr\.)", "", t)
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


def main(pb):
    metas = sorted(glob.glob(os.path.join(pb, "metadata", SUB, "*.json")))
    eps, sections, sec_words = [], [], []
    names = {os.path.basename(m).split(" (transcribed")[0] for m in metas}
    for mf in metas:
        meta = json.load(open(mf, encoding="utf-8"))
        name = os.path.basename(mf).split(" (transcribed")[0]
        if name.endswith("(1)") and name[:-3].rstrip() in names:
            continue  # a second copy of the same transcript
        m = re.match(r"(\d+(?:\.\d+)?)\s*-\s*(.+)", name)
        num, title = (m.group(1), m.group(2).strip()) if m else ("", name)
        src = os.path.join(pb, "content", meta["source"])
        lines = open(src, encoding="utf-8", errors="replace").read().split("\n") if os.path.exists(src) else []
        # time at each file line: the start of the cue the line belongs to
        at, t = [], 0.0
        for ln in lines:
            if "-->" in ln:
                try:
                    t = secs(ln.split("-->")[0].strip())
                except ValueError:
                    pass
            at.append(t)
        ep_secs = []
        for s in meta.get("sections", []):
            a, b = s.get("lines", [1, 1])
            txt = " ".join(ln for ln in lines[a - 1:b] if ln.strip() and "-->" not in ln and not ln.strip().isdigit())
            start = int(at[min(max(a - 1, 0), len(at) - 1)]) if at else 0
            sid = len(sections)
            sections.append(sid)
            sec_words.append(set(words(txt + " " + s.get("heading", "") + " " + s.get("summary", ""))))
            ep_secs.append([tidy(s.get("heading", "")), tidy(s.get("summary", "")), start, s.get("topics", [])])
        eps.append({"n": num, "t": meta.get("title") or title, "file": title,
                    "sum": tidy(meta.get("summary", "")), "tp": meta.get("topics", []),
                    "kt": meta.get("key_terms", []), "sc": meta.get("scripture", []),
                    "wc": [x.get("work") or x.get("author") for x in meta.get("works_cited", []) if x.get("work") or x.get("author")],
                    "sec": ep_secs})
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
