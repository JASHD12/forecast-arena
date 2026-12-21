// Forecast Arena: progressive enhancement for the static site (T130, TypeScript since T296).
// One self-hosted file, no dependencies, no storage, no network requests: the data the
// game needs is embedded in the page as a JSON data block. Every page works without it.
// Source of src/arena/site/static/app.js: edit this file and run `make site-ts`.
(function (): void {
  'use strict';

  interface SeriesRow { day: string; value: number | null }
  interface GameItem {
    topic: string; title: string; rule: string; unit: string;
    threshold?: number | null; series?: SeriesRow[]; url?: string;
    outcome: 0 | 1; forecasts: Record<string, number>;
  }
  interface GameData {
    names?: Record<string, string>; live: GameItem[]; practice: GameItem[];
    [deck: string]: GameItem[] | Record<string, string> | undefined;
  }
  interface Played { p: number; y: number; f: Record<string, number> }
  interface Totals { s: number; n: number }
  interface FoldHeading extends HTMLElement { _open?: () => void }

  function brier(p: number, y: number): number { return (p - y) * (p - y); }
  function pct(p: number): string { return Math.round(p * 100) + '%'; }
  function el(tag: string, attrs?: Record<string, string>, text?: string): HTMLElement {
    const e = document.createElement(tag);
    Object.keys(attrs || {}).forEach((k) => { e.setAttribute(k, (attrs as Record<string, string>)[k]); });
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function shuffle<T>(a: T[]): T[] {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1)); const t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  function must<T extends Element>(root: ParentNode, sel: string): T {
    const node = root.querySelector<T>(sel);
    if (!node) throw new Error('missing element ' + sel);
    return node;
  }

  function initGame(root: HTMLElement): void {
    const dataEl = document.getElementById('game-data');
    if (!dataEl) return;
    const data = JSON.parse(dataEl.textContent || '{}') as GameData;
    const names = data.names || {};
    const q = <T extends HTMLElement = HTMLElement>(sel: string): T => must<T>(root, sel);
    const slider = q<HTMLInputElement>('#game-p');
    const out = q('#game-out');
    const lockBtn = q<HTMLButtonElement>('.game-lock');
    const nextBtn = q<HTMLButtonElement>('.game-next');
    const state = { deck: data.live.length ? 'live' : 'practice', order: [] as number[], i: 0, played: [] as Played[] };

    function deckItems(): GameItem[] { return (data[state.deck] as GameItem[] | undefined) || []; }
    function current(): GameItem | undefined { return deckItems()[state.order[state.i]]; }

    function setDeck(name: string): void {
      state.deck = name; state.i = 0; state.played = [];
      state.order = shuffle(deckItems().map((_, k) => k));
      root.querySelectorAll<HTMLElement>('.deck').forEach((b) => {
        b.setAttribute('aria-pressed', String(b.getAttribute('data-deck') === name));
      });
      root.querySelectorAll<HTMLElement>('.game-deck-note').forEach((n) => {
        n.hidden = n.getAttribute('data-for') !== name;
      });
      renderScore(); show();
    }

    function show(): void {
      const g = current();
      const card = q('.game-card');
      q('.game-reveal').textContent = '';
      nextBtn.hidden = true; lockBtn.hidden = false; slider.disabled = false;
      if (!g) {
        q('.game-title').textContent = deckItems().length
          ? 'You have played every question in this deck.' : 'No questions in this deck yet.';
        q('.game-topic').textContent = ''; q('.game-rule').textContent = '';
        q('.game-series').textContent = '';
        lockBtn.hidden = true; slider.disabled = true;
        return;
      }
      card.hidden = false;
      q('.game-topic').textContent = g.topic + (state.deck === 'practice' ? ' · practice' : '');
      q('.game-title').textContent = g.title;
      q('.game-rule').textContent = g.rule;
      const s = q('.game-series'); s.textContent = '';
      if (g.series && g.series.length) {
        const t = el('table', { 'class': 'game-mini' });
        const cap = el('caption', {}, 'Known before the forecast (' + g.unit + ')' +
          (g.threshold !== null && g.threshold !== undefined ? ', threshold ' + g.threshold : ''));
        t.appendChild(cap);
        const tb = el('tbody');
        g.series.forEach((r) => {
          const tr = el('tr'); tr.appendChild(el('th', { scope: 'row' }, r.day));
          tr.appendChild(el('td', { 'class': 'num' }, r.value === null ? '–' : String(r.value)));
          tb.appendChild(tr);
        });
        t.appendChild(tb); s.appendChild(t);
      } else if (g.url) {
        const a = el('a', { href: (root.getAttribute('data-root') || '') + g.url }, 'See the data on the question page');
        a.setAttribute('target', '_blank'); a.setAttribute('rel', 'noopener');
        s.appendChild(a);
      }
      slider.value = '50'; out.textContent = '50%';
      slider.focus();
    }

    function reveal(): void {
      const g = current(); if (!g) return;
      const p = Number(slider.value) / 100, y = g.outcome;
      state.played.push({ p, y, f: g.forecasts });
      const box = q('.game-reveal'); box.textContent = '';
      box.appendChild(el('p', { 'class': 'game-answer ' + (y ? 'yes' : 'no') },
        'The answer was ' + (y ? 'YES' : 'NO') + '. Your score on this question: ' +
        brier(p, y).toFixed(3) + ' (lower is better).'));
      const ul = el('ul', { 'class': 'plain' });
      Object.keys(g.forecasts).sort().forEach((fid) => {
        const fp = g.forecasts[fid];
        ul.appendChild(el('li', {}, (names[fid] || fid) + ' said ' + pct(fp) + ': score ' +
          brier(fp, y).toFixed(3) + (brier(p, y) < brier(fp, y) ? ' (you were closer)' : '')));
      });
      box.appendChild(ul);
      lockBtn.hidden = true; nextBtn.hidden = false; slider.disabled = true;
      nextBtn.focus();
      renderScore();
    }

    function renderScore(): void {
      const box = q('.game-score'); box.textContent = '';
      if (!state.played.length) {
        box.appendChild(el('p', { 'class': 'empty' }, 'Play a question to see your score.'));
        return;
      }
      const rows: Record<string, Totals> = { you: { s: 0, n: 0 } };
      state.played.forEach((r) => {
        rows.you.s += brier(r.p, r.y); rows.you.n += 1;
        Object.keys(r.f).forEach((fid) => {
          rows[fid] = rows[fid] || { s: 0, n: 0 };
          rows[fid].s += brier(r.f[fid], r.y); rows[fid].n += 1;
        });
      });
      const t = el('table');
      t.appendChild(el('caption', {}, 'Mean Brier score over ' + state.played.length + ' question(s)'));
      const tb = el('tbody');
      Object.keys(rows).sort((a, b) => rows[a].s / rows[a].n - rows[b].s / rows[b].n)
        .forEach((k) => {
          const tr = el('tr');
          tr.appendChild(el('th', { scope: 'row' }, k === 'you' ? 'You' : (names[k] || k)));
          tr.appendChild(el('td', { 'class': 'num' }, (rows[k].s / rows[k].n).toFixed(3)));
          tb.appendChild(tr);
        });
      t.appendChild(tb); box.appendChild(t);
    }

    slider.addEventListener('input', () => { out.textContent = slider.value + '%'; });
    lockBtn.addEventListener('click', reveal);
    nextBtn.addEventListener('click', () => { state.i += 1; show(); });
    root.querySelectorAll<HTMLElement>('.deck').forEach((b) => {
      b.addEventListener('click', () => { setDeck(b.getAttribute('data-deck') || 'live'); });
    });
    root.hidden = false;
    const stat = document.querySelector<HTMLElement>('.game-static');
    if (stat) stat.hidden = true;
    setDeck(state.deck);
  }

  // Sortable tables (T134): header buttons sort by the cell's data-sort or its text.
  function initSortable(table: HTMLTableElement): void {
    const heads = table.querySelectorAll<HTMLTableCellElement>('thead th');
    heads.forEach((th, col) => {
      // The bar column repeats the adjacent numeric Brier value.
      if (table.classList.contains('board') && th.cellIndex === 3 && th.querySelector('.sr-only')) return;
      const b = el('button', { type: 'button' }, th.textContent || '');
      th.textContent = ''; th.appendChild(b);
      b.addEventListener('click', () => {
        const asc = th.getAttribute('aria-sort') !== 'ascending';
        heads.forEach((h) => { h.removeAttribute('aria-sort'); });
        th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
        const tb = table.tBodies[0];
        const rows = Array.prototype.slice.call(tb.rows) as HTMLTableRowElement[];
        const key = (r: HTMLTableRowElement): string | number | null => {
          const c = r.cells[col]; let v = c.getAttribute('data-sort');
          if (v === null) v = (c.textContent || '').trim();
          const n = parseFloat(v);
          return v === '' ? null : (isNaN(n) ? v.toLowerCase() : n);
        };
        rows.sort((x, y) => {
          const a = key(x), b2 = key(y);
          if (a === null) return 1;
          if (b2 === null) return -1;
          return (a < b2 ? -1 : a > b2 ? 1 : 0) * (asc ? 1 : -1);
        });
        rows.forEach((r) => { tb.appendChild(r); });
      });
    });
  }

  // Theme toggle (T137): auto -> light -> dark, in memory only (no storage).
  function initTheme(btns: HTMLElement[]): void {
    const modes = ['auto', 'light', 'dark'];
    btns.forEach((btn) => {
      btn.hidden = false;
      btn.addEventListener('click', () => {
        const cur = document.documentElement.getAttribute('data-theme') || 'auto';
        const next = modes[(modes.indexOf(cur) + 1) % modes.length];
        if (next === 'auto') document.documentElement.removeAttribute('data-theme');
        else document.documentElement.setAttribute('data-theme', next);
        btns.forEach((x) => { x.textContent = 'Theme: ' + next; });
      });
    });
  }

  // Countdown to the next daily lock (T137), from the visitor's own clock.
  function initCountdown(node: HTMLElement): void {
    const hm = (node.getAttribute('data-lock-utc') || '09:30').split(':');
    function tick(): void {
      const now = new Date();
      let lock = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(),
        Number(hm[0]), Number(hm[1])));
      const past = now >= lock;
      if (past) lock = new Date(lock.getTime() + 864e5);
      const mins = Math.max(0, Math.round((lock.getTime() - now.getTime()) / 6e4));
      const h = Math.floor(mins / 60), m = mins % 60;
      node.textContent = '';
      node.appendChild(document.createTextNode(past
        ? "Today's forecasts are locked. The next lock is in "
        : "Today's forecasts lock in "));
      node.appendChild(el('strong', {}, h + ' h ' + m + ' min'));
      node.appendChild(document.createTextNode(' (' + hm.join(':') + ' UTC).'));
    }
    tick();
    setInterval(tick, 30000);
  }

  // Estimates never leave this page or affect the official forecast record.
  function initForecast(): void {
    const demos = document.querySelectorAll<HTMLElement>('.fa-demo');
    const picker = document.querySelector<HTMLElement>('.fa-switch');
    if (picker) {
      picker.hidden = false;
      const buttons = picker.querySelectorAll<HTMLButtonElement>('[data-example]');
      buttons.forEach((button, index) => button.addEventListener('click', () => {
        buttons.forEach((b) => b.setAttribute('aria-pressed', String(b === button)));
        demos.forEach((demo, i) => { demo.hidden = i !== index; });
      }));
    }
    demos.forEach((demo, i) => {
      const pick = must<HTMLElement>(demo, '.fa-pick');
      const result = must<HTMLDetailsElement>(demo, '.fa-result');
      const estimate = must<HTMLInputElement>(pick, 'input');
      const feedback = must<HTMLElement>(result, '.fa-feedback');
      const mini = must<HTMLElement>(result, '.fa-mini');
      const trial = must<HTMLInputElement>(mini, 'input');
      const loss = must<HTMLElement>(mini, '.fa-loss');
      const again = must<HTMLButtonElement>(demo, '.fa-again');
      function describe(slider: HTMLInputElement, parent: HTMLElement): number {
        slider.setAttribute('aria-valuetext', slider.value + '% chance of YES');
        must(parent, 'output').textContent = slider.value + '%';
        return slider.valueAsNumber / 100;
      }
      function illustrate(): void {
        const p = describe(trial, mini);
        loss.textContent = 'If YES · ' + brier(p, 1).toFixed(4) + '     If NO · ' + brier(p, 0).toFixed(4);
      }
      function start(): void {
        result.open = false;
        result.hidden = true;
        pick.hidden = false;
        estimate.value = '50';
        describe(estimate, pick);
      }

      demo.hidden = i !== 0;
      start();
      estimate.addEventListener('input', () => describe(estimate, pick));
      trial.addEventListener('input', illustrate);
      must(pick, '.fa-reveal').addEventListener('click', () => {
        const p = describe(estimate, pick);
        const y = demo.dataset.y;
        const score = y === '1' || y === '0' ? ' · Your Brier score ' + brier(p, Number(y)).toFixed(4) : '';
        feedback.textContent = 'Your estimate ' + estimate.value + '% YES' + score;
        trial.value = estimate.value;
        illustrate();
        pick.hidden = true;
        mini.hidden = again.hidden = result.hidden = false;
        result.open = true;
        must<HTMLElement>(result, 'summary').focus();
      });
      again.addEventListener('click', () => { start(); estimate.focus(); });
    });
  }

  // The static topic pages contain every link, including when JavaScript is disabled.
  function initSearch(input: HTMLInputElement): void {
    const tools = must<HTMLElement>(document, '.fa-search');
    const count = must<HTMLElement>(tools, '.qsearch-count');
    const filters = tools.querySelectorAll<HTMLButtonElement>('button[data-state]');
    const share = must<HTMLButtonElement>(tools, '.fa-share');
    const copy = must<HTMLInputElement>(tools, '.fa-copy');
    const topics = document.querySelectorAll<HTMLAnchorElement>('.fa-topics a');
    const nav = must<HTMLElement>(document, '.fa-pages');
    const prev = must<HTMLButtonElement>(nav, '.fa-prev');
    const next = must<HTMLButtonElement>(nav, '.fa-next');
    const select = must<HTMLSelectElement>(nav, 'select');
    const days = document.querySelectorAll<HTMLDetailsElement>('details.day');
    const items = Array.from(document.querySelectorAll<HTMLLIElement>('.qlist li'), (li) => {
      const day = li.closest<HTMLDetailsElement>('details.day');
      const href = must(li, 'a').getAttribute('href') || '';
      const index = [li.textContent, href, decodeURIComponent(href), day?.dataset.batch].join(' ').toLowerCase();
      return { li, index };
    });
    const params = new URLSearchParams(location.search);
    const size = 25;
    input.value = (params.get('q') || '').slice(0, input.maxLength);
    let state = Array.from(filters).find((b) => b.dataset.state === params.get('state'))?.dataset.state || 'all';
    let page = 1;
    let url = location.href;
    function run(requested: number, jump = false): void {
      const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      const hits = items.filter(({ li, index }) => (state === 'all' || li.dataset.state === state) &&
        words.every((word) => index.includes(word)));
      const pages = Math.ceil(hits.length / size);
      page = Number.isSafeInteger(requested) ? Math.max(1, Math.min(requested, pages)) : 1;
      const from = (page - 1) * size;
      const visible = new Set(hits.slice(from, from + size));
      items.forEach((item) => { item.li.hidden = !visible.has(item); });
      days.forEach((day) => {
        const n = day.querySelectorAll('.qlist li:not([hidden])').length;
        day.hidden = n === 0;
        day.open = n !== 0;
        must(day, '.day-head .muted').textContent = '· ' + n + ' on this page';
      });
      filters.forEach((b) => {
        const on = b.dataset.state === state;
        b.classList.toggle('active', on);
        b.setAttribute('aria-pressed', String(on));
      });
      count.textContent = hits.length
        ? (from + 1) + '–' + (from + visible.size) + ' of ' + hits.length + ' questions'
        : 'No matches. Try a different topic or clear the search.';
      nav.hidden = pages < 2;
      if (select.length !== pages) {
        select.length = 0;
        for (let i = 1; i <= pages; i++) select.add(new Option(i + ' of ' + pages, String(i)));
      }
      select.value = String(page);
      prev.disabled = page === 1;
      next.disabled = page >= pages;
      const query = new URLSearchParams();
      if (input.value.trim()) query.set('q', input.value.trim());
      if (state !== 'all') query.set('state', state);
      topics.forEach((link) => { link.search = query.toString(); });
      if (page > 1) query.set('page', String(page));
      const target = new URL(location.href);
      target.search = query.toString();
      url = target.href;
      // Some browsers restrict changing query parameters on local file URLs.
      try { if (url !== location.href) history.replaceState(null, '', url); } catch { /* copy still works */ }
      copy.hidden = true;
      share.textContent = 'Copy link';
      if (jump) { count.focus(); count.scrollIntoView({ block: 'center' }); }
    }
    tools.hidden = false;
    input.addEventListener('input', () => run(1));
    filters.forEach((b) => b.addEventListener('click', () => { state = b.dataset.state || 'all'; run(1); }));
    must(tools, '.fa-reset').addEventListener('click', () => {
      input.value = ''; state = 'all'; run(1); input.focus();
    });
    share.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(url);
        share.textContent = 'Link copied';
      } catch {
        copy.value = url;
        copy.hidden = false;
        copy.select();
      }
    });
    prev.addEventListener('click', () => run(page - 1, true));
    next.addEventListener('click', () => run(page + 1, true));
    select.addEventListener('change', () => run(Number(select.value), true));
    run(Number(params.get('page')));
  }

  // Long reference pages: on phones each section heading becomes a button that folds its section.
  function initFold(): void {
    const heads = Array.prototype.slice.call(document.querySelectorAll('main h2, main h3')) as FoldHeading[];
    heads.forEach((h, i) => {
      const body: HTMLElement[] = [];
      for (let n = h.nextElementSibling as HTMLElement | null; n && n.tagName !== 'H2' && n.tagName !== h.tagName;
        n = n.nextElementSibling as HTMLElement | null) body.push(n);
      if (!body.length) return;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'fold-btn';
      const set = (open: boolean): void => {
        b.setAttribute('aria-expanded', open ? 'true' : 'false');
        body.forEach((n) => { n.hidden = !open; });
      };
      while (h.firstChild) b.appendChild(h.firstChild);
      h.appendChild(b);
      b.addEventListener('click', () => { set(b.getAttribute('aria-expanded') !== 'true'); });
      h._open = () => { set(true); };
      set(i === 0 && h.tagName === 'H2');
    });
    document.querySelectorAll<HTMLAnchorElement>('.toc a[href^="#"]').forEach((a) => {
      a.addEventListener('click', () => {
        const t = document.getElementById((a.getAttribute('href') || '').slice(1)) as FoldHeading | null;
        if (t && t._open) t._open();
      });
    });
  }
  document.addEventListener('DOMContentLoaded', () => {
    const g = document.getElementById('game');
    if (g) initGame(g);
    initForecast();
    document.querySelectorAll<HTMLTableElement>('table.sortable').forEach(initSortable);
    const t = document.querySelectorAll<HTMLElement>('.theme-toggle');
    if (t.length) initTheme(Array.prototype.slice.call(t) as HTMLElement[]);
    const c = document.querySelector<HTMLElement>('.lock-countdown');
    if (c) initCountdown(c);
    // the contents list starts closed on phones, where it would push the page down
    const toc = document.querySelector<HTMLDetailsElement>('.toc details');
    if (toc && window.matchMedia('(max-width: 640px)').matches) toc.open = false;
    if (document.querySelector('main[data-fold]') && window.matchMedia('(max-width: 640px)').matches) initFold();
    const s = document.getElementById('qsearch') as HTMLInputElement | null;
    if (s) initSearch(s);
  });
})();
