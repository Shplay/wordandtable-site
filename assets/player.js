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
