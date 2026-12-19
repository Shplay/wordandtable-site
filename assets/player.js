/* Word & Table audio player: one shared player bar for every play button. */
{
  const data = JSON.parse(document.getElementById('eps')?.textContent || '[]');
  const byId = Object.fromEntries(data.map(e => [e.id, e]));
  const audio = new Audio();
  audio.preload = 'none';
  const $ = s => document.querySelector(s);
  const bar = $('#player'), ttl = $('#p-title'), seek = $('#p-seek'),
        cur = $('#p-cur'), len = $('#p-len'), main = $('#p-main'),
        speed = $('#p-speed'), msg = $('#p-msg');
  const rates = [1, 1.25, 1.5, 1.75, 2];
  let now = null;

  const fmt = s => {
    s = Math.max(0, Math.floor(s || 0));
    const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0');
    return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`;
  };
  const store = (k, v) => { try { v === undefined ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} };
  const read = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };

  const sync = () => {
    const on = !audio.paused;
    document.querySelectorAll('[data-ep]').forEach(b => b.setAttribute('aria-pressed', String(on && b.dataset.ep === now)));
    main.setAttribute('aria-pressed', String(on));
    main.setAttribute('aria-label', on ? 'Pause' : 'Play');
  };

  const load = id => {
    const e = byId[id]; if (!e) return;
    now = id;
    msg.textContent = '';
    audio.src = e.audio;
    ttl.textContent = (e.num ? `E${e.num} · ` : '') + e.title;
    len.textContent = e.dur || '';
    const saved = parseFloat(read('wt-pos-' + id));
    if (saved > 5) audio.addEventListener('loadedmetadata', () => { audio.currentTime = saved; }, { once: true });
    bar.classList.add('on');
  };

  const toggle = id => {
    if (id && id !== now) load(id);
    if (!now) return;
    if (audio.paused) audio.play().catch(() => { msg.textContent = "The episode didn't start. Try the play button again."; });
    else audio.pause();
  };

  // A button with data-at plays its episode from that many seconds in (topic search results).
  const playFrom = (id, at) => {
    if (id !== now) {
      load(id);
      audio.addEventListener('loadedmetadata', () => { audio.currentTime = at; }, { once: true });
    } else if (audio.readyState > 0) audio.currentTime = at;
    if (audio.paused) audio.play().catch(() => { msg.textContent = "The episode didn't start. Try the play button again."; });
  };

  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-ep]');
    if (!b) return;
    ev.preventDefault();
    if (b.dataset.at !== undefined) playFrom(b.dataset.ep, parseFloat(b.dataset.at) || 0);
    else toggle(b.dataset.ep);
  });
  main.addEventListener('click', () => toggle());
  $('#p-back').addEventListener('click', () => { audio.currentTime = Math.max(0, audio.currentTime - 15); });
  $('#p-fwd').addEventListener('click', () => { audio.currentTime = Math.min(audio.duration || 1e9, audio.currentTime + 30); });
  const r0 = parseFloat(read('wt-rate'));
  let rate = rates.includes(r0) ? r0 : 1;
  speed.textContent = rate + '×';
  speed.addEventListener('click', () => {
    rate = rates[(rates.indexOf(rate) + 1) % rates.length];
    audio.playbackRate = rate; speed.textContent = rate + '×'; store('wt-rate', String(rate));
  });
  audio.addEventListener('play', () => { audio.playbackRate = rate; sync(); });
  audio.addEventListener('pause', sync);
  audio.addEventListener('ended', () => { store('wt-pos-' + now); sync(); });
  audio.addEventListener('timeupdate', () => {
    if (!audio.duration) return;
    seek.value = String(audio.currentTime / audio.duration * 1000);
    cur.textContent = fmt(audio.currentTime);
    len.textContent = fmt(audio.duration);
    if (Math.floor(audio.currentTime) % 5 === 0) store('wt-pos-' + now, String(audio.currentTime));
  });
  seek.addEventListener('input', () => { if (audio.duration) audio.currentTime = seek.value / 1000 * audio.duration; });
  audio.addEventListener('error', () => {
    msg.textContent = document.body.dataset.preview
      ? 'Audio plays once the site is live on wordandtablepodcast.com. This preview page is not allowed to load it.'
      : "This episode's audio didn't load. Please try again in a moment.";
    sync();
  });

  /* Episode search on the Episodes page */
  const q = document.getElementById('q');
  if (q) {
    const rows = [...document.querySelectorAll('#all .ep')];
    const count = document.getElementById('count');
    // ignore case, accents and punctuation (a phone types curly apostrophes), and match every word typed
    const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z0-9]+/g, ' ').trim();
    const texts = rows.map(r => ' ' + norm(r.dataset.text) + ' ');
    const run = () => {
      const words = norm(q.value).split(' ').filter(w => w.length > 1 || /\d/.test(w));
      let n = 0;
      rows.forEach((r, i) => { const hit = words.every(w => texts[i].includes(w)); r.hidden = !hit; if (hit) n++; });
      count.textContent = !words.length ? `${rows.length} episodes`
        : n ? `${n} of ${rows.length} episodes` : 'No episodes match that search';
    };
    q.addEventListener('input', run);
    q.addEventListener('search', run);
    q.addEventListener('keydown', ev => { if (ev.key === 'Enter') { run(); q.blur(); } });
    run();
  }

  /* Preview only: switch views on the page's hash */
  if (document.body.dataset.preview) {
    const show = () => {
      const h = location.hash.slice(1) || 'home';
      const v = document.getElementById('v-' + h) || document.getElementById('v-home');
      document.querySelectorAll('.view').forEach(x => x.classList.toggle('shown', x === v));
      document.querySelectorAll('nav.main a').forEach(a => a.toggleAttribute('aria-current', a.getAttribute('href') === '#' + (v.dataset.nav || '')));
      window.scrollTo(0, 0);
    };
    addEventListener('hashchange', show); show();
  }
}

/* Home page title card: pairs scroll in at an even pace along the ampersand's line from both edges
   of the page, change colour as they enter the season card, and pass into the ampersand. */
{
  const w = document.querySelector('[data-wheel]');
  if (w) {
    const L = [...w.querySelectorAll('.words.l li')], Rt = [...w.querySelectorAll('.words.r li')];
    const ulL = w.querySelector('.words.l'), ulR = w.querySelector('.words.r');
    const n = L.length;
    const art = w.querySelector('.lockup'), card = w.querySelector('.titlecard > .in');
    const btn = w.querySelector('.wheel-pause');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    // where the words stop short of the ampersand, as a share of the lettering's width from its centre
    const AMP_L = 0.154, AMP_R = 0.173;
    let W = 0, A = 0, inL = 0, inR = 0, wl = [], wr = [], P = [], total = 1, wmax = 0, speed = 40;
    // start with the first pair a little way out, coming in
    let T = -5000, last = 0, paused = false, hover = false, raf = 0;

    const fit = () => {
      w.style.removeProperty('--fs');
      W = w.clientWidth; A = art.offsetWidth;
      if (!W) return false;
      const box = w.getBoundingClientRect(), r = card.getBoundingClientRect();
      inL = r.left - box.left; inR = r.right - box.left; const c = W / 2;
      // the square card is narrow, so size the words by the page room each side of the ampersand
      const room = Math.min(c - A * AMP_L, W - c - A * AMP_R) * 0.75;
      const widest = Math.max(...L.concat(Rt).map(li => li.offsetWidth));
      const fs0 = parseFloat(getComputedStyle(L[0]).fontSize);
      if (widest > room) w.style.setProperty('--fs', Math.max(13, fs0 * room / widest).toFixed(2) + 'px');
      const fs = parseFloat(getComputedStyle(L[0]).fontSize);
      wl = L.map(li => li.offsetWidth); wr = Rt.map(li => li.offsetWidth);
      wmax = Math.max(...wl, ...wr);
      // each pair takes the room of its longer word plus a gap, the same on both sides, so the two words meet together
      P = []; total = 0;
      for (let i = 0; i < n; i++) { P.push(total); total += Math.max(wl[i], wr[i]) + fs * 2.2; }
      speed = A * 0.10;
      const endL = c - A * AMP_L, endR = c + A * AMP_R, soft = fs * 1.2;
      // words slip into the ampersand rather than stopping at it
      ulL.style.webkitMaskImage = ulL.style.maskImage = `linear-gradient(90deg,#000 ${endL - soft}px,transparent ${endL}px)`;
      ulR.style.webkitMaskImage = ulR.style.maskImage = `linear-gradient(90deg,transparent ${endR}px,#000 ${endR + soft}px)`;
      // dark season ink on the page, the card's light colour inside its border
      const cs = getComputedStyle(w);
      const ink = cs.getPropertyValue('--season-ink').trim(), fg = cs.getPropertyValue('--season-fg').trim();
      const wash = `linear-gradient(90deg,${ink} 0,${ink} ${inL - 2}px,${fg} ${inL + 2}px,${fg} ${inR - 2}px,${ink} ${inR + 2}px,${ink} ${W}px)`;
      L.concat(Rt).forEach(li => { li.style.backgroundImage = wash; li.style.backgroundSize = `${W}px 100%`; });
      w.classList.add('live');
      return true;
    };
    // q runs from 0 at the edge of the page to 1 where a word's leading edge meets the card:
    // words fade in and grow a little as they come closer
    const place = (li, x, q) => {
      q = Math.min(1, Math.max(0, q));
      li.style.transform = `translateX(${x.toFixed(1)}px) scale(${(0.8 + 0.2 * q).toFixed(4)})`;
      li.style.backgroundPosition = `${(-x).toFixed(1)}px 0`;
      li.style.opacity = Math.pow(q, 1.4).toFixed(3);
    };
    const draw = (frontOnly = still.matches) => {
      const c = W / 2, endL = c - A * AMP_L, endR = c + A * AMP_R;
      const s = frontOnly ? -A * 0.25 : T / 1000 * speed;
      for (let i = 0; i < n; i++) {
        // d: how far the pair's leading edges are from the ampersand
        const d = ((P[i] - s + wmax) % total + total) % total - wmax;
        const xr = endL - d, xl = endR + d;
        const show = frontOnly ? i === 0 : (xr > 0 || xl < W);
        if (!show) { L[i].style.opacity = Rt[i].style.opacity = 0; continue; }
        place(L[i], xr - wl[i], xr / inL);
        place(Rt[i], xl, (W - xl) / (W - inR));
      }
    };
    const tick = now => {
      if (!last) last = now;
      if (!paused && !hover) { T += now - last; draw(false); }
      last = now;
      raf = requestAnimationFrame(tick);
    };
    const run = () => {
      cancelAnimationFrame(raf);
      if (still.matches) { btn.hidden = true; draw(true); return; }
      btn.hidden = false; last = 0; raf = requestAnimationFrame(tick);
    };
    btn.addEventListener('click', () => {
      paused = !paused;
      btn.setAttribute('aria-pressed', paused);
      btn.setAttribute('aria-label', paused ? 'Start the words moving again' : 'Pause the moving words');
    });
    w.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') hover = true; });
    w.addEventListener('pointerleave', () => { hover = false; });
    const redo = () => { if (fit()) draw(); };
    if ('ResizeObserver' in window) new ResizeObserver(redo).observe(w); else addEventListener('resize', redo);
    new MutationObserver(redo).observe(document.documentElement, { attributes: true, attributeFilter: ['data-season'] });
    document.fonts?.ready.then(redo);
    still.addEventListener?.('change', run);
    redo(); run();
  }
}
