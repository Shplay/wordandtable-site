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

/* Home page wheel: pairs turn either side of the Word & Table art, one notch at a time. */
{
  const w = document.querySelector('[data-wheel]');
  if (w) {
    const drums = [...w.querySelectorAll('.drum')];
    const rows = drums.map(d => [...d.children]);
    const n = rows[0].length;
    const btn = w.querySelector('.wheel-pause');
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    const HOLD = 2600, MOVE = 1000;
    const ease = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
    let R = 120, step = 18, t = 0, at = 0, el = 0, last = 0, paused = false, hover = false, raf = 0;

    let shown = drums;
    const fit = () => {
      w.style.removeProperty('--fs');
      shown = drums.filter(d => d.offsetWidth > 0);
      if (!shown.length) return;
      const base = parseFloat(getComputedStyle(shown[0]).fontSize);
      let ratio = 1;
      shown.forEach(d => {
        const li = d.children[0], cs = getComputedStyle(li);
        const room = li.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 4;
        [...d.children].forEach(x => { const wd = x.firstElementChild.offsetWidth; if (wd > room) ratio = Math.min(ratio, room / wd); });
      });
      if (ratio < 1) w.style.setProperty('--fs', (base * ratio).toFixed(2) + 'px');
      const row = parseFloat(getComputedStyle(shown[0]).fontSize) * 1.3;
      R = shown[0].clientHeight * 0.42;
      step = Math.max(2 * Math.atan(row / (2 * R)) * 180 / Math.PI * 1.15, 180 / n);
    };
    const draw = () => {
      for (let i = 0; i < n; i++) {
        let p = ((i - t) % n + n) % n;
        if (p > n / 2) p -= n;
        const a = -p * step;
        const o = Math.abs(a) < 88 ? Math.pow(Math.cos(a * Math.PI / 180), 2.4) : 0;
        const tf = `translateZ(${-R}px) rotateX(${a}deg) translateZ(${R}px)`;
        rows.forEach(list => { list[i].style.transform = tf; list[i].style.opacity = o.toFixed(3); });
      }
    };
    const tick = now => {
      if (!last) last = now;
      if (!paused && !hover) {
        el += now - last;
        if (el >= HOLD + MOVE) { at = (at + 1) % n; el = 0; t = at; draw(); }
        else if (el > HOLD) { t = at + ease((el - HOLD) / MOVE); draw(); }
      }
      last = now;
      raf = requestAnimationFrame(tick);
    };
    const run = () => {
      cancelAnimationFrame(raf);
      if (still.matches) { btn.hidden = true; t = at; draw(); return; }
      btn.hidden = false; last = 0; raf = requestAnimationFrame(tick);
    };
    btn.addEventListener('click', () => {
      paused = !paused;
      btn.setAttribute('aria-pressed', paused);
      btn.setAttribute('aria-label', paused ? 'Turn the words again' : 'Pause the turning words');
    });
    w.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') hover = true; });
    w.addEventListener('pointerleave', () => { hover = false; });
    const redo = () => { fit(); draw(); };
    if ('ResizeObserver' in window) new ResizeObserver(redo).observe(w); else addEventListener('resize', redo);
    document.fonts?.ready.then(redo);
    still.addEventListener?.('change', run);
    redo(); run();
  }
}
