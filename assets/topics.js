/* Search episodes page: the full search (the PaulBase-built index, loaded on first use, searches titles,
   topics, key terms, Scripture, section summaries and the words of every transcript), the topic buttons
   that narrow the episode list to one topic, and the list of every episode. */
{
  const box = document.getElementById('tsearch');
  if (box) {
    const q = document.getElementById('tq'), hits = document.getElementById('hits'),
          count = document.getElementById('tcount'), list = document.getElementById('all'),
          more = document.getElementById('tmore'), clear = document.getElementById('tclear'),
          nav = document.getElementById('topicnav');
    const rows = list ? [...list.querySelectorAll('.ep')] : [];
    const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
    const rowText = rows.map(r => ' ' + norm(r.dataset.text) + ' ');
    let topic = null;

    // the episode list, all of it or one topic's episodes
    const showList = () => {
      hits.hidden = true; more.hidden = true; list.hidden = false;
      let n = 0;
      rows.forEach(r => { const on = !topic || (' ' + r.dataset.topics + ' ').includes(' ' + topic + ' '); r.hidden = !on; if (on) n++; });
      const link = topic && nav.querySelector(`[data-topic="${topic}"]`);
      nav.querySelectorAll('[data-topic]').forEach(a => a.toggleAttribute('aria-current', a === link));
      count.textContent = link ? `${link.dataset.name}: ${n} episode${n === 1 ? '' : 's'}` : `${rows.length} episodes`;
      clear.hidden = !link;
    };
    const setUrl = (k, v) => history.replaceState(null, '', v ? `${location.pathname}?${k}=${encodeURIComponent(v)}` : location.pathname);
    const STOP = new Set(('a about after all also am an and any are as at be because been before but by can could did do does ' +
      'for from had has have he her here him his how i if in into is it its just me more most my no not now of on or other our ' +
      'out over she should so some such than that the their them then there these they this those to too up very was we were ' +
      'what when where which while who why will with would you your episode episodes').split(' '));
    const fold = s => (s || '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
    const stem = w => {
      if (w.endsWith("'s")) w = w.slice(0, -2);
      if (w.length > 4 && w.endsWith('ies')) return w.slice(0, -3) + 'y';
      if (w.length > 3 && w.endsWith('s') && !/(ss|us|is)$/.test(w)) return w.slice(0, -1);
      return w;
    };
    const words = s => (fold(s).match(/[a-z0-9']+/g) || []).map(w => w.replace(/^'+|'+$/g, ''))
      .filter(w => (w.length >= 3 || /^\d+$/.test(w)) && !STOP.has(w)).map(stem);
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    const fmt = s => { s = Math.floor(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0');
      return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };

    let data = null, W = null, keys = null, loading = null, secs = [], fields = [];
    const load = () => !box.dataset.src ? Promise.resolve() : loading || (loading = Promise.all([
      fetch(box.dataset.src).then(r => r.json()), fetch(box.dataset.words).then(r => r.json())
    ]).then(([d, w]) => {
      data = d; W = w; keys = Object.keys(w).sort();
      d.forEach((ep, i) => {
        ep.s.forEach(([h, s, at]) => secs.push({ ep: i, h, s, at, hw: new Set(words(h)), sw: new Set(words(s)) }));
        fields[i] = {
          t: new Set(words(ep.t)), k: new Set(words([...ep.kt, ...ep.wc, ...ep.sc, ...ep.tp.map(x => x.replace(/-/g, ' '))].join(' '))),
          sum: new Set(words(ep.sum)), txt: fold([ep.t, ep.sum, ...ep.kt, ...ep.sc, ...ep.wc].join(' | '))
        };
      });
    }).catch(() => { loading = null; count.textContent = "The search didn't load. Check your connection and try again."; }));

    const cache = new Map();
    const post = w => {
      if (cache.has(w)) return cache.get(w);
      const ids = new Set();
      const add = k => { let n = 0; for (const p of W[k].split('.')) { n += parseInt(p, 16); ids.add(n); } };
      if (W[w]) add(w);
      if (w.length >= 4) { // also words that start with what was typed: "athanas" finds Athanasius
        let lo = 0, hi = keys.length;
        while (lo < hi) { const m = (lo + hi) >> 1; if (keys[m] < w) lo = m + 1; else hi = m; }
        for (let i = lo, c = 0; i < keys.length && keys[i].startsWith(w) && c < 25; i++, c++) if (keys[i] !== w) add(keys[i]);
      }
      cache.set(w, ids); return ids;
    };
    const has = (set, w) => { if (set.has(w)) return true; if (w.length >= 4) for (const x of set) if (x.startsWith(w)) return true; return false; };

    let shown = 0, ranked = [], terms = [];
    const mark = (text, max) => {
      let t = text;
      if (max && t.length > max) t = t.slice(0, max).replace(/\s+\S*$/, '') + '…';
      t = esc(t);
      if (!terms.length) return t;
      const re = new RegExp('\\b(' + terms.map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')[a-z]*', 'gi');
      return t.replace(re, '<mark>$&</mark>');
    };

    const search = () => {
      const raw = q.value.trim();
      if (raw) { topic = null; setUrl('q', raw); } else setUrl(topic ? 'topic' : '', topic);
      terms = [...new Set(words(raw))];
      if (!terms.length) { showList(); if (raw) count.textContent = 'Type a longer word to search.'; return; }
      nav.querySelectorAll('[data-topic]').forEach(a => a.removeAttribute('aria-current')); clear.hidden = true;
      if (!data && box.dataset.src) { count.textContent = 'Loading the index…'; load().then(() => { if (data) search(); }); return; }
      if (!data) { data = []; W = W || {}; keys = keys || []; }
      const phrase = terms.length > 1 ? fold(raw).replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim() : '';
      const per = terms.map(post);
      const best = new Map();
      secs.forEach((s, sid) => {
        let n = 0, sc = 0;
        terms.forEach((w, i) => {
          const inH = has(s.hw, w), inS = has(s.sw, w), inT = per[i].has(sid);
          if (inH || inS || inT) { n++; sc += inH ? 3 : inS ? 2 : 1; }
        });
        if (!n) return;
        if (phrase && fold(s.h + ' ' + s.s).includes(phrase)) sc += 4;
        const cur = best.get(s.ep) || { found: new Set(), list: [] };
        terms.forEach((w, i) => { if (has(s.hw, w) || has(s.sw, w) || per[i].has(sid)) cur.found.add(i); });
        cur.list.push({ s, n, sc });
        best.set(s.ep, cur);
      });
      ranked = [];
      data.forEach((ep, i) => {
        if (!ep.id && !ep.members) return;
        const f = fields[i], b = best.get(i) || { found: new Set(), list: [] };
        let score = 0;
        terms.forEach((w, k) => {
          if (has(f.t, w)) { score += 12; b.found.add(k); }
          else if (has(f.k, w)) { score += 6; b.found.add(k); }
          else if (has(f.sum, w)) { score += 3; b.found.add(k); }
        });
        if (b.found.size < terms.length) return; // every word has to turn up somewhere in the episode
        b.list.sort((x, y) => y.n - x.n || y.sc - x.sc || x.s.at - y.s.at);
        const whole = b.list.length && b.list[0].n === terms.length; // one part of the episode has every word
        const inFields = terms.every(w => has(f.t, w) || has(f.k, w) || has(f.sum, w));
        if (terms.length > 1 && !whole && !inFields) return; // words scattered across unrelated parts
        if (phrase && f.txt.includes(phrase)) score += 15;
        if (whole) score += 8 * terms.length;
        score += b.list.slice(0, 3).reduce((a, x) => a + x.sc * x.n, 0);
        ranked.push({ ep, score, parts: b.list });
      });
      ranked.sort((a, b) => b.score - a.score);
      // episodes not in the index yet (the newest ones) still turn up by their title and description
      const have = new Set(ranked.map(r => r.ep.id).filter(Boolean));
      const plain = norm(raw).split(' ').filter(w => w.length > 1 || /\d/.test(w));
      rows.forEach((r, i) => { if (!have.has(r.dataset.id) && plain.length && plain.every(w => rowText[i].includes(w))) ranked.push({ row: r, parts: [] }); });
      list.hidden = true; hits.hidden = false; shown = 0; hits.innerHTML = '';
      count.textContent = ranked.length ? `${ranked.length} episode${ranked.length > 1 ? 's' : ''} found` : 'No episodes match that search. Try fewer or different words.';
      show();
    };

    const show = () => {
      const next = ranked.slice(shown, shown + 25);
      hits.insertAdjacentHTML('beforeend', next.map(({ ep, parts, row }) => {
        if (row) {
          const a = row.querySelector('h3 a'), num = row.querySelector('.num').textContent.replace(/^Episode/, 'Episode ');
          return `<li class="hit"><div class="hn">${esc(num)}</div><h3><a href="${esc(a.getAttribute('href'))}">${mark(a.textContent)}</a></h3>
<p class="sec">${mark(row.querySelector('p').textContent, 260)}</p><div class="acts">
<button class="btn solid sm" type="button" data-ep="${esc(row.dataset.id)}" data-at="0">Play</button></div></li>`;
        }
        const top = parts[0], others = parts.slice(1, 4).sort((a, b) => a.s.at - b.s.at);
        const head = top
          ? `<p class="sec"><strong>${mark(top.s.h)}.</strong> ${mark(top.s.s, 260)}</p>`
          : `<p class="sec">${mark(ep.sum, 260)}</p>`;
        if (ep.members) {
          // members episodes live on Patreon: send people to the episode there to subscribe and listen
          return `<li class="hit members"><div class="hn">Members podcast</div>
<h3><a href="${esc(ep.url)}" rel="noopener">${mark(ep.t)}</a></h3>${head}<div class="acts">
<a class="btn solid sm" href="${esc(ep.url)}" rel="noopener">Listen on Patreon</a></div></li>`;
        }
        const play = top
          ? `<button class="btn solid sm" type="button" data-ep="${esc(ep.id)}" data-at="${top.s.at}">Play from ${fmt(top.s.at)}</button>`
          : `<button class="btn solid sm" type="button" data-ep="${esc(ep.id)}" data-at="0">Play</button>`;
        const also = others.length ? `<span class="also">Also at ${others.map(o =>
          `<button type="button" class="at" data-ep="${esc(ep.id)}" data-at="${o.s.at}" title="${esc(o.s.h)}">${fmt(o.s.at)}</button>`).join(' ')}</span>` : '';
        return `<li class="hit"><div class="hn">${ep.n ? 'Episode ' + esc(ep.n) : 'Bonus'}</div>
<h3><a href="/episodes/${esc(ep.slug)}/">${mark(ep.t)}</a></h3>${head}<div class="acts">${play}${also}</div></li>`;
      }).join(''));
      shown += next.length;
      more.hidden = shown >= ranked.length;
    };
    more.addEventListener('click', show);

    let timer;
    q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(search, 160); });
    q.addEventListener('focus', () => { load(); }, { once: true });
    q.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); q.blur(); search(); } });
    nav.addEventListener('click', ev => {
      const a = ev.target.closest('[data-topic]'); if (!a) return;
      ev.preventDefault(); q.value = ''; terms = [];
      topic = topic === a.dataset.topic ? null : a.dataset.topic;
      setUrl('topic', topic); showList();
      list.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    clear.addEventListener('click', () => { topic = null; q.value = ''; setUrl(); showList(); });

    const params = new URLSearchParams(location.search), start = params.get('q');
    if (start) { q.value = start; search(); }
    else { topic = params.get('topic'); if (topic && !nav.querySelector(`[data-topic="${topic}"]`)) topic = null; showList(); }
  }
}
