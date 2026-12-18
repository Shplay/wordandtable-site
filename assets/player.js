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

  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-ep]');
    if (b) { ev.preventDefault(); toggle(b.dataset.ep); }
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
    const run = () => {
      const t = q.value.trim().toLowerCase();
      let n = 0;
      rows.forEach(r => { const hit = !t || r.dataset.text.includes(t); r.hidden = !hit; if (hit) n++; });
      count.textContent = t ? `${n} of ${rows.length} episodes` : `${rows.length} episodes`;
    };
    q.addEventListener('input', run); run();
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

/* Home page title card: pairs come in from the edges of the page and meet at the ampersand,
   changing colour as they cross onto the season card. */
{
  const w = document.querySelector('[data-wheel]');
  if (w) {
    const L = [...w.querySelectorAll('.words.l li')], Rt = [...w.querySelectorAll('.words.r li')];
    const n = L.length;
    const art = w.querySelector('.lockup');
    const btn = w.querySelector('.wheel-pause');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    const D = 3400, TRAVEL = 2 * D, HOLD = 0.45 * D, EXIT = 0.3 * D, CYCLE = Math.max(n, 4) * D;
    let W = 0, A = 0, row = 40, wl = [], wr = [], T = 0, last = 0, paused = false, hover = false, raf = 0;

    const lane = i => (i % 2 ? 1 : -1) * (1.3 + (i % 3) * 0.55);
    const fit = () => {
      w.style.removeProperty('--fs');
      W = w.clientWidth; A = art.offsetWidth;
      if (!W) return false;
      const room = W / 2 - A * 0.196 - 6;
      const widest = Math.max(...L.concat(Rt).map(li => li.offsetWidth));
      const fs = parseFloat(getComputedStyle(L[0]).fontSize);
      if (widest > room) w.style.setProperty('--fs', (fs * room / widest).toFixed(2) + 'px');
      row = parseFloat(getComputedStyle(L[0]).fontSize) * 1.3;
      wl = L.map(li => li.offsetWidth); wr = Rt.map(li => li.offsetWidth);
      // colour wash: ink on the page, the card's light lettering colour on the card
      const cs = getComputedStyle(w);
      const ink = cs.getPropertyValue('--season-ink').trim(), fg = cs.getPropertyValue('--season-fg').trim();
      const f = w.querySelector('.field').offsetWidth / 2, c = W / 2, inA = f * 0.62, outA = f * 0.85;
      const wash = `linear-gradient(90deg,${ink} 0,${ink} ${c - outA}px,${fg} ${c - inA}px,${fg} ${c + inA}px,${ink} ${c + outA}px,${ink} ${W}px)`;
      L.concat(Rt).forEach(li => { li.style.backgroundImage = wash; li.style.backgroundSize = `${W}px 100%`; });
      w.classList.add('live');
      return true;
    };
    const place = (li, x, y, o) => {
      li.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;
      li.style.backgroundPosition = `${(-x).toFixed(1)}px 0`;
      li.style.opacity = o.toFixed(3);
    };
    const draw = (heldOnly = still.matches) => {
      const c = W / 2, endL = c - A * 0.176, endR = c + A * 0.196;
      for (let i = 0; i < n; i++) {
        const ph = ((T - i * D) % CYCLE + CYCLE) % CYCLE;
        let xl, xr, y, o;
        if (ph < TRAVEL && !heldOnly) {
          const s = ph / TRAVEL, e = Math.pow(s, 1.15);
          xl = (endL - wl[i]) * e; xr = (W - wr[i]) + (endR - (W - wr[i])) * e;
          y = lane(i) * row * (1 - e); o = Math.min(1, s / 0.18);
        } else if (ph < TRAVEL) { L[i].style.opacity = Rt[i].style.opacity = '0'; continue;
        } else if (ph < TRAVEL + HOLD + EXIT && !(heldOnly && ph >= TRAVEL + HOLD)) {
          const u = Math.max(0, (ph - TRAVEL - HOLD) / EXIT);
          xl = endL - wl[i]; xr = endR; y = -u * row * 0.6; o = 1 - u;
        } else { L[i].style.opacity = Rt[i].style.opacity = '0'; continue; }
        place(L[i], xl, y, o); place(Rt[i], xr, y, o);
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
      if (still.matches) { btn.hidden = true; T = TRAVEL + 1; draw(true); return; }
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
    T = TRAVEL + 1;
    redo(); run();
  }
}
