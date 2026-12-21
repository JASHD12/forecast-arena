// Forecast Arena: progressive enhancement for the static site (T130, TypeScript since T296).
// Loaded by every page. No dependencies, no storage, no network requests; every page works without
// it. The functions without page access are exported for the Node tests (module.exports).
// Source of src/arena/site/static/app.js: edit this file and run `make site-ts`.
(function (): void {
  'use strict';

  interface FoldHeading extends HTMLElement { _open?: () => void }

  function brier(p: number, y: number): number { return (p - y) * (p - y); }
  function el(tag: string, attrs?: Record<string, string>, text?: string): HTMLElement {
    const e = document.createElement(tag);
    Object.keys(attrs || {}).forEach((k) => { e.setAttribute(k, (attrs as Record<string, string>)[k]); });
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function must<T extends Element>(root: ParentNode, sel: string): T {
    const node = root.querySelector<T>(sel);
    if (!node) throw new Error('missing element ' + sel);
    return node;
  }

  /** The sort value of a table cell: a number where the text starts with one, a date as text. */
  function sortKey(text: string): string | number | null {
    const v = text.trim();
    if (v === '') return null;
    const n = parseFloat(v);
    return isNaN(n) || /^\d{4}-\d\d/.test(v) ? v.toLowerCase() : n;
  }
  /** Order of two sort values; empty cells stay at the end in both directions. */
  function compareKeys(a: string | number | null, b: string | number | null, asc: boolean): number {
    if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1;
    return (a < b ? -1 : a > b ? 1 : 0) * (asc ? 1 : -1);
  }
  /** The next lock (`hm` in UTC) after `now`: whether today's has passed, and how long to wait. */
  function untilLock(now: Date, hm: string): { past: boolean; hours: number; minutes: number } {
    const [h, m] = hm.split(':').map(Number);
    let lock = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), h, m);
    const past = now.getTime() >= lock;
    if (past) lock += 864e5;
    const mins = Math.max(0, Math.round((lock - now.getTime()) / 6e4));
    return { past, hours: Math.floor(mins / 60), minutes: mins % 60 };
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
          const c = r.cells[col];
          return sortKey(c.getAttribute('data-sort') ?? (c.textContent || ''));
        };
        rows.sort((x, y) => compareKeys(key(x), key(y), asc));
        rows.forEach((r) => { tb.appendChild(r); });
      });
    });
  }

  // Countdown to the next daily lock (T137), from the visitor's own clock.
  function initCountdown(node: HTMLElement): void {
    const hm = node.getAttribute('data-lock-utc') || '09:30';
    function tick(): void {
      const { past, hours, minutes } = untilLock(new Date(), hm);
      node.textContent = '';
      node.appendChild(document.createTextNode(past
        ? "Today's forecasts are locked. The next lock is in "
        : "Today's forecasts lock in "));
      node.appendChild(el('strong', {}, hours + ' h ' + minutes + ' min'));
      node.appendChild(document.createTextNode(' (' + hm + ' UTC).'));
    }
    tick();
    setInterval(tick, 30000);
  }

  // Estimates never leave this page or affect the official forecast record.
  function initForecast(): void {
    const demos = document.querySelectorAll<HTMLElement>('.fa-demo');
    const picker = document.querySelector<HTMLElement>('.fa-switch');
    if (picker) {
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
      demo.dataset.ready = '';
    });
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

  if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
    module.exports = { brier, sortKey, compareKeys, untilLock };
    return;
  }
  document.addEventListener('DOMContentLoaded', () => {
    initForecast();
    document.querySelectorAll<HTMLTableElement>('table.sortable').forEach(initSortable);
    const c = document.querySelector<HTMLElement>('.lock-countdown');
    if (c) initCountdown(c);
    // the contents list starts closed on phones, where it would push the page down
    const toc = document.querySelector<HTMLDetailsElement>('.toc details');
    if (toc && window.matchMedia('(max-width: 640px)').matches) toc.open = false;
    toc?.closest('nav')?.setAttribute('data-ready', '');
    const fold = document.querySelector('main[data-fold]');
    if (fold && window.matchMedia('(max-width: 640px)').matches) initFold();
    fold?.setAttribute('data-ready', '');
  });
})();
