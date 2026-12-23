#!/usr/bin/env python3
"""Swap better transcripts into the search index, without a PaulBase checkout.

    python3 tools/update_transcripts.py /path/to/folder [--dry-run]

The folder holds the new .srt files, named as in PaulBase (members episodes inside their
"Season N - ..." folder). Each one replaces the spoken words of the episode it belongs to.
Section headings, summaries, topics and start times stay as they are, and so does the way
the search works. An .srt for an episode that is not in the index yet is reported and
skipped: it needs headings and summaries first, which come from make_search_index.py.
"""
import argparse, collections, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_search_index import HERE, SEASONS, members_label, secs, words

META = os.path.join(HERE, "data", "search-meta.json")
WORDS = os.path.join(HERE, "data", "search-words.json")
# make_search_index.py leaves out words found in over 30% of sections. These are the ones it left out.
TOO_COMMON = set("""alway basically call can't christian church come day different doesn't don't example explain first give god
good great happen he i'm idea it jesus let life look make mean point put remember say saying see sense take
talk talking tell that there they're want we're what world you're""".split())
# Names the older summaries used before make_search_index.py tidied them. Searching for them should still work.
NAMES = {"gauthier", "wilgus", "danny", "linton"}


def cues(path):
    """[(start in seconds, text)] from an .srt file."""
    out = []
    for block in re.split(r"\n\s*\n", open(path, encoding="utf-8-sig", errors="replace").read().replace("\r", "")):
        lines = block.strip().split("\n")
        at = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if at is not None:
            out.append((secs(lines[at].split("-->")[0].strip()), " ".join(lines[at + 1:])))
    return out


def find_episode(path, eps):
    """The index of the episode an .srt belongs to, or None."""
    name = os.path.basename(path).split(" (transcribed")[0]
    name = re.sub(r"\.srt$", "", name, flags=re.I).strip()
    season = next((v[0] for part in path.split(os.sep) for k, v in SEASONS.items() if part.startswith(k + " ")), None)
    if season:
        label = members_label(name)
        return next((i for i, e in enumerate(eps) if e.get("season") == season and e["ep"] == label), None)
    m = re.match(r"(\d+(?:\.\d+)?)\s*-\s*(.+)", name)
    if not m:
        return None
    same = [i for i, e in enumerate(eps) if not e.get("members") and e["n"] == m.group(1)]
    return same[0] if len(same) == 1 else None


def decode(vocab, n):
    out = [set() for _ in range(n)]
    for w, ids in vocab.items():
        at = 0
        for d in ids.split("."):
            at += int(d, 16)
            out[at].add(w)
    return out


def encode(sec_words):
    post = collections.defaultdict(list)
    for sid, ws in enumerate(sec_words):
        for w in ws:
            post[w].append(sid)
    return {w: ".".join(format(b - a, "x") for a, b in zip([0] + ids, ids)) for w, ids in post.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    args = ap.parse_args()
    eps = json.load(open(META, encoding="utf-8"))["eps"]
    vocab = json.load(open(WORDS, encoding="utf-8"))
    first, n = [], 0
    for e in eps:
        first.append(n)
        n += len(e["sec"])
    sec_words = decode(vocab, n)
    seen, done = {}, 0
    for root, dirs, files in os.walk(args.folder):
        dirs.sort()
        for f in sorted(files):
            if not f.lower().endswith(".srt"):
                continue
            path = os.path.join(root, f)
            i = find_episode(os.path.relpath(path, args.folder), eps)
            if i is None:
                print(f"NEW      {f}: not in the index yet, skipped")
                continue
            if i in seen:
                sys.exit(f"Two files for the same episode: {seen[i]} and {f}. Keep one and run again.")
            seen[i] = f
            script, sec = cues(path), eps[i]["sec"]
            if not script:
                print(f"EMPTY    {f}: no cues, skipped")
                continue
            starts = [s[2] for s in sec[1:]] + [float("inf")]
            texts, k = [[] for _ in sec], 0
            for t, text in script:
                while t >= starts[k]:
                    k += 1
                texts[k].append(text)
            kept = []
            for j, (heading, summary, *_) in enumerate(sec):
                new = set(words(" ".join(texts[j]) + " " + heading + " " + summary)) - TOO_COMMON
                old = sec_words[first[i] + j]
                new |= old & NAMES
                kept.append(len(new & old) / max(len(old), 1))
                sec_words[first[i] + j] = new
            done += 1
            # A new recording or a shifted start would put words in the wrong sections, so few would be shared.
            flag = "CHECK    " if min(kept) < 0.5 else "ok       "
            print(f"{flag}{f}: {sum(kept) / len(kept):.0%} of the old words kept, lowest section {min(kept):.0%}")
    print(f"{done} episodes updated")
    if done and not args.dry_run:
        with open(WORDS, "w", encoding="utf-8") as fh:
            json.dump(encode(sec_words), fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


if __name__ == "__main__":
    main()
