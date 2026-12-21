"use strict";
// Forecast Arena: progressive enhancement for the static site (T130, TypeScript since T296).
// Loaded by every page. No dependencies, no storage, no network requests; every page works without
// it. The functions without page access are exported for the Node tests (module.exports).
// Source of src/arena/site/static/app.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    function brier(p, y) { return (p - y) * (p - y); }
    function el(tag, attrs, text) {
        const e = document.createElement(tag);
        Object.keys(attrs || {}).forEach((k) => { e.setAttribute(k, attrs[k]); });
        if (text !== undefined)
            e.textContent = text;
        return e;
    }
    function must(root, sel) {
        const node = root.querySelector(sel);
        if (!node)
            throw new Error('missing element ' + sel);
        return node;
    }
    /** The sort value of a table cell: a number where the text starts with one, a date as text. */
    function sortKey(text) {
        const v = text.trim();
        if (v === '')
            return null;
        const n = parseFloat(v);
        return isNaN(n) || /^\d{4}-\d\d/.test(v) ? v.toLowerCase() : n;
    }
    /** Order of two sort values; empty cells stay at the end in both directions. */
    function compareKeys(a, b, asc) {
        if (a === null || b === null)
            return a === b ? 0 : a === null ? 1 : -1;
        return (a < b ? -1 : a > b ? 1 : 0) * (asc ? 1 : -1);
    }
    /** The next lock (`hm` in UTC) after `now`: whether today's has passed, and how long to wait. */
    function untilLock(now, hm) {
        const [h, m] = hm.split(':').map(Number);
        let lock = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), h, m);
        const past = now.getTime() >= lock;
        if (past)
            lock += 864e5;
        const mins = Math.max(0, Math.round((lock - now.getTime()) / 6e4));
        return { past, hours: Math.floor(mins / 60), minutes: mins % 60 };
    }
    // Sortable tables (T134): header buttons sort by the cell's data-sort or its text.
    function initSortable(table) {
        const heads = table.querySelectorAll('thead th');
        heads.forEach((th, col) => {
            // The bar column repeats the adjacent numeric Brier value.
            if (table.classList.contains('board') && th.cellIndex === 3 && th.querySelector('.sr-only'))
                return;
            const b = el('button', { type: 'button' }, th.textContent || '');
            th.textContent = '';
            th.appendChild(b);
            b.addEventListener('click', () => {
                const asc = th.getAttribute('aria-sort') !== 'ascending';
                heads.forEach((h) => { h.removeAttribute('aria-sort'); });
                th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
                const tb = table.tBodies[0];
                const rows = Array.prototype.slice.call(tb.rows);
                const key = (r) => {
                    var _a;
                    const c = r.cells[col];
                    return sortKey((_a = c.getAttribute('data-sort')) !== null && _a !== void 0 ? _a : (c.textContent || ''));
                };
                rows.sort((x, y) => compareKeys(key(x), key(y), asc));
                rows.forEach((r) => { tb.appendChild(r); });
            });
        });
    }
    // Countdown to the next daily lock (T137), from the visitor's own clock.
    function initCountdown(node) {
        const hm = node.getAttribute('data-lock-utc') || '09:30';
        function tick() {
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
    function initForecast() {
        const demos = document.querySelectorAll('.fa-demo');
        const picker = document.querySelector('.fa-switch');
        if (picker) {
            const buttons = picker.querySelectorAll('[data-example]');
            buttons.forEach((button, index) => button.addEventListener('click', () => {
                buttons.forEach((b) => b.setAttribute('aria-pressed', String(b === button)));
                demos.forEach((demo, i) => { demo.hidden = i !== index; });
            }));
        }
        demos.forEach((demo, i) => {
            const pick = must(demo, '.fa-pick');
            const result = must(demo, '.fa-result');
            const estimate = must(pick, 'input');
            const feedback = must(result, '.fa-feedback');
            const mini = must(result, '.fa-mini');
            const trial = must(mini, 'input');
            const loss = must(mini, '.fa-loss');
            const again = must(demo, '.fa-again');
            function describe(slider, parent) {
                slider.setAttribute('aria-valuetext', slider.value + '% chance of YES');
                must(parent, 'output').textContent = slider.value + '%';
                return slider.valueAsNumber / 100;
            }
            function illustrate() {
                const p = describe(trial, mini);
                loss.textContent = 'If YES · ' + brier(p, 1).toFixed(4) + '     If NO · ' + brier(p, 0).toFixed(4);
            }
            function start() {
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
                must(result, 'summary').focus();
            });
            again.addEventListener('click', () => { start(); estimate.focus(); });
            demo.dataset.ready = '';
        });
    }
    // Long reference pages: on phones each section heading becomes a button that folds its section.
    function initFold() {
        const heads = Array.prototype.slice.call(document.querySelectorAll('main h2, main h3'));
        heads.forEach((h, i) => {
            const body = [];
            for (let n = h.nextElementSibling; n && n.tagName !== 'H2' && n.tagName !== h.tagName; n = n.nextElementSibling)
                body.push(n);
            if (!body.length)
                return;
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'fold-btn';
            const set = (open) => {
                b.setAttribute('aria-expanded', open ? 'true' : 'false');
                body.forEach((n) => { n.hidden = !open; });
            };
            while (h.firstChild)
                b.appendChild(h.firstChild);
            h.appendChild(b);
            b.addEventListener('click', () => { set(b.getAttribute('aria-expanded') !== 'true'); });
            h._open = () => { set(true); };
            set(i === 0 && h.tagName === 'H2');
        });
        document.querySelectorAll('.toc a[href^="#"]').forEach((a) => {
            a.addEventListener('click', () => {
                const t = document.getElementById((a.getAttribute('href') || '').slice(1));
                if (t && t._open)
                    t._open();
            });
        });
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { brier, sortKey, compareKeys, untilLock };
        return;
    }
    document.addEventListener('DOMContentLoaded', () => {
        var _a;
        initForecast();
        document.querySelectorAll('table.sortable').forEach(initSortable);
        const c = document.querySelector('.lock-countdown');
        if (c)
            initCountdown(c);
        // the contents list starts closed on phones, where it would push the page down
        const toc = document.querySelector('.toc details');
        if (toc && window.matchMedia('(max-width: 640px)').matches)
            toc.open = false;
        (_a = toc === null || toc === void 0 ? void 0 : toc.closest('nav')) === null || _a === void 0 ? void 0 : _a.setAttribute('data-ready', '');
        const fold = document.querySelector('main[data-fold]');
        if (fold && window.matchMedia('(max-width: 640px)').matches)
            initFold();
        fold === null || fold === void 0 ? void 0 : fold.setAttribute('data-ready', '');
    });
})();
