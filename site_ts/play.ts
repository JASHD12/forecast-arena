// The game on play.html: the visitor gives a probability, then sees the answer and the scores.
// Loaded by that page only (T621). Source of src/arena/site/static/play.js: edit this file and run
// `make site-ts`.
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
    setDeck(state.deck);
  }

  if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
    module.exports = { brier };
    return;
  }
  document.addEventListener('DOMContentLoaded', () => {
    const g = document.getElementById('game');
    if (g) initGame(g);
  });
})();
