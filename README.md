# Word & Table website

A small static site for wordandtablepodcast.com. Episodes come straight from the
Simplecast RSS feed (feeds.simplecast.com/0iZBiX_3), so publishing an episode in
Simplecast is all it takes; the site picks it up on its next daily build.

- `build.py` reads the feed and writes the site into `_site/` (home, all episodes with
  search, one page per episode, about, 404). Standard-library Python only.
- `assets/site.css`, `assets/player.js` are the look (after PaulBase) and the audio player.
- `assets/seasons/<colour>/` holds each season's wordmark art: purple, gold, green, red. (The red-on-white art is out of the rotation.)
- `.github/workflows/build.yml` rebuilds and publishes every day on GitHub Pages.
- `python3 build.py --feed sample/feed-sample.xml --preview preview.html` makes the one-file preview.

## Better transcripts for the search
`python3 tools/update_transcripts.py FOLDER` swaps the new `.srt` files in FOLDER into the episode search
(add `--dry-run` to only see the report). Headings, summaries and the search itself stay as they are.
Commit `data/search-words.json` afterwards.

## Changing the season
`season.txt` holds one word. `auto` (the default) picks the art from the church calendar
each morning: Advent and Lent purple; Christmas, Easter and the calendar's white feasts gold;
the seasons after Epiphany and Pentecost green; Holy Week, Pentecost and the red feasts
(apostles, martyrs, Holy Cross) red. To fix a colour by hand, write `purple`, `green`,
`gold` or `red` instead and commit; the site
rebuilds within a few minutes. To change which colour goes with which season, edit
`season_for()` or the `FEASTS` list in `build.py`. To replace a season's art, replace the files in its folder
(same names and sizes: wordmark.png 900px, icon-180.png, favicon-64.png, original-1600.png).

## The turning pairs on the home page

The pairs that come in from both sides and meet at the ampersand of the Word & Table lettering (Reformed & Catholic, Scripture & Tradition and so on) live in `antinomies.txt`, one pair per line, written `First & Second`. Edit that file on GitHub to add, remove or reorder pairs; the next build picks them up. Visitors who ask their device for less motion see the pairs standing still, and anyone can pause them with the small button in the card's corner.

## Going live (GitHub Pages, free)
1. Put these files in a GitHub repository (branch `main`).
2. Repository Settings > Pages > Source: GitHub Actions. The first build runs on the next push.
3. In Simplecast, remove wordandtablepodcast.com as the website's custom domain, so the
   mini site goes back to wordandtable.simplecast.com. The feed and audio stay on Simplecast.
4. At the domain registrar, set DNS:
   - `@` A records: 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153
   - `www` CNAME: shplay.github.io
5. Settings > Pages > Custom domain: wordandtablepodcast.com, then tick Enforce HTTPS once offered.
