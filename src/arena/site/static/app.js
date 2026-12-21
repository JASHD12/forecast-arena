"use strict";
// Forecast Arena: progressive enhancement for the static site (T130, TypeScript since T296).
// One self-hosted file, no dependencies, no storage, no network requests: the data the
// game needs is embedded in the page as a JSON data block. Every page works without it.
// Source of src/arena/site/static/app.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    function brier(p, y) { return (p - y) * (p - y); }
    function pct(p) { return Math.round(p * 100) + '%'; }
    function el(tag, attrs, text) {
        const e = document.createElement(tag);
        Object.keys(attrs || {}).forEach((k) => { e.setAttribute(k, attrs[k]); });
        if (text !== undefined)
            e.textContent = text;
        return e;
    }
    function shuffle(a) {
        for (let i = a.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            const t = a[i];
            a[i] = a[j];
            a[j] = t;
        }
        return a;
    }
    function must(root, sel) {
        const node = root.querySelector(sel);
        if (!node)
            throw new Error('missing element ' + sel);
        return node;
    }
    function initGame(root) {
        const dataEl = document.getElementById('game-data');
        if (!dataEl)
            return;
        const data = JSON.parse(dataEl.textContent || '{}');
        const names = data.names || {};
        const q = (sel) => must(root, sel);
        const slider = q('#game-p');
        const out = q('#game-out');
        const lockBtn = q('.game-lock');
        const nextBtn = q('.game-next');
        const state = { deck: data.live.length ? 'live' : 'practice', order: [], i: 0, played: [] };
        function deckItems() { return data[state.deck] || []; }
        function current() { return deckItems()[state.order[state.i]]; }
        function setDeck(name) {
            state.deck = name;
            state.i = 0;
            state.played = [];
            state.order = shuffle(deckItems().map((_, k) => k));
            root.querySelectorAll('.deck').forEach((b) => {
                b.setAttribute('aria-pressed', String(b.getAttribute('data-deck') === name));
            });
            root.querySelectorAll('.game-deck-note').forEach((n) => {
                n.hidden = n.getAttribute('data-for') !== name;
            });
            renderScore();
            show();
        }
        function show() {
            const g = current();
            const card = q('.game-card');
            q('.game-reveal').textContent = '';
            nextBtn.hidden = true;
            lockBtn.hidden = false;
            slider.disabled = false;
            if (!g) {
                q('.game-title').textContent = deckItems().length
                    ? 'You have played every question in this deck.' : 'No questions in this deck yet.';
                q('.game-topic').textContent = '';
                q('.game-rule').textContent = '';
                q('.game-series').textContent = '';
                lockBtn.hidden = true;
                slider.disabled = true;
                return;
            }
            card.hidden = false;
            q('.game-topic').textContent = g.topic + (state.deck === 'practice' ? ' · practice' : '');
            q('.game-title').textContent = g.title;
            q('.game-rule').textContent = g.rule;
            const s = q('.game-series');
            s.textContent = '';
            if (g.series && g.series.length) {
                const t = el('table', { 'class': 'game-mini' });
                const cap = el('caption', {}, 'Known before the forecast (' + g.unit + ')' +
                    (g.threshold !== null && g.threshold !== undefined ? ', threshold ' + g.threshold : ''));
                t.appendChild(cap);
                const tb = el('tbody');
                g.series.forEach((r) => {
                    const tr = el('tr');
                    tr.appendChild(el('th', { scope: 'row' }, r.day));
                    tr.appendChild(el('td', { 'class': 'num' }, r.value === null ? '–' : String(r.value)));
                    tb.appendChild(tr);
                });
                t.appendChild(tb);
                s.appendChild(t);
            }
            else if (g.url) {
                const a = el('a', { href: (root.getAttribute('data-root') || '') + g.url }, 'See the data on the question page');
                a.setAttribute('target', '_blank');
                a.setAttribute('rel', 'noopener');
                s.appendChild(a);
            }
            slider.value = '50';
            out.textContent = '50%';
            slider.focus();
        }
        function reveal() {
            const g = current();
            if (!g)
                return;
            const p = Number(slider.value) / 100, y = g.outcome;
            state.played.push({ p, y, f: g.forecasts });
            const box = q('.game-reveal');
            box.textContent = '';
            box.appendChild(el('p', { 'class': 'game-answer ' + (y ? 'yes' : 'no') }, 'The answer was ' + (y ? 'YES' : 'NO') + '. Your score on this question: ' +
                brier(p, y).toFixed(3) + ' (lower is better).'));
            const ul = el('ul', { 'class': 'plain' });
            Object.keys(g.forecasts).sort().forEach((fid) => {
                const fp = g.forecasts[fid];
                ul.appendChild(el('li', {}, (names[fid] || fid) + ' said ' + pct(fp) + ': score ' +
                    brier(fp, y).toFixed(3) + (brier(p, y) < brier(fp, y) ? ' (you were closer)' : '')));
            });
            box.appendChild(ul);
            lockBtn.hidden = true;
            nextBtn.hidden = false;
            slider.disabled = true;
            nextBtn.focus();
            renderScore();
        }
        function renderScore() {
            const box = q('.game-score');
            box.textContent = '';
            if (!state.played.length) {
                box.appendChild(el('p', { 'class': 'empty' }, 'Play a question to see your score.'));
                return;
            }
            const rows = { you: { s: 0, n: 0 } };
            state.played.forEach((r) => {
                rows.you.s += brier(r.p, r.y);
                rows.you.n += 1;
                Object.keys(r.f).forEach((fid) => {
                    rows[fid] = rows[fid] || { s: 0, n: 0 };
                    rows[fid].s += brier(r.f[fid], r.y);
                    rows[fid].n += 1;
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
            t.appendChild(tb);
            box.appendChild(t);
        }
        slider.addEventListener('input', () => { out.textContent = slider.value + '%'; });
        lockBtn.addEventListener('click', reveal);
        nextBtn.addEventListener('click', () => { state.i += 1; show(); });
        root.querySelectorAll('.deck').forEach((b) => {
            b.addEventListener('click', () => { setDeck(b.getAttribute('data-deck') || 'live'); });
        });
        root.hidden = false;
        const stat = document.querySelector('.game-static');
        if (stat)
            stat.hidden = true;
        setDeck(state.deck);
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
                    const c = r.cells[col];
                    let v = c.getAttribute('data-sort');
                    if (v === null)
                        v = (c.textContent || '').trim();
                    const n = parseFloat(v);
                    return v === '' ? null : (isNaN(n) ? v.toLowerCase() : n);
                };
                rows.sort((x, y) => {
                    const a = key(x), b2 = key(y);
                    if (a === null)
                        return 1;
                    if (b2 === null)
                        return -1;
                    return (a < b2 ? -1 : a > b2 ? 1 : 0) * (asc ? 1 : -1);
                });
                rows.forEach((r) => { tb.appendChild(r); });
            });
        });
    }
    // Theme toggle (T137): auto -> light -> dark, in memory only (no storage).
    function initTheme(btns) {
        const modes = ['auto', 'light', 'dark'];
        btns.forEach((btn) => {
            btn.hidden = false;
            btn.addEventListener('click', () => {
                const cur = document.documentElement.getAttribute('data-theme') || 'auto';
                const next = modes[(modes.indexOf(cur) + 1) % modes.length];
                if (next === 'auto')
                    document.documentElement.removeAttribute('data-theme');
                else
                    document.documentElement.setAttribute('data-theme', next);
                btns.forEach((x) => { x.textContent = 'Theme: ' + next; });
            });
        });
    }
    // Countdown to the next daily lock (T137), from the visitor's own clock.
    function initCountdown(node) {
        const hm = (node.getAttribute('data-lock-utc') || '09:30').split(':');
        function tick() {
            const now = new Date();
            let lock = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), Number(hm[0]), Number(hm[1])));
            const past = now >= lock;
            if (past)
                lock = new Date(lock.getTime() + 864e5);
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
    function initForecast() {
        const demos = document.querySelectorAll('.fa-demo');
        const picker = document.querySelector('.fa-switch');
        if (picker) {
            picker.hidden = false;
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
        });
    }
    // The static topic pages contain every link, including when JavaScript is disabled.
    function initSearch(input) {
        var _a;
        const tools = must(document, '.fa-search');
        const count = must(tools, '.qsearch-count');
        const filters = tools.querySelectorAll('button[data-state]');
        const share = must(tools, '.fa-share');
        const copy = must(tools, '.fa-copy');
        const topics = document.querySelectorAll('.fa-topics a');
        const nav = must(document, '.fa-pages');
        const prev = must(nav, '.fa-prev');
        const next = must(nav, '.fa-next');
        const select = must(nav, 'select');
        const days = document.querySelectorAll('details.day');
        const items = Array.from(document.querySelectorAll('.qlist li'), (li) => {
            const day = li.closest('details.day');
            const href = must(li, 'a').getAttribute('href') || '';
            const index = [li.textContent, href, decodeURIComponent(href), day === null || day === void 0 ? void 0 : day.dataset.batch].join(' ').toLowerCase();
            return { li, index };
        });
        const params = new URLSearchParams(location.search);
        const size = 25;
        input.value = (params.get('q') || '').slice(0, input.maxLength);
        let state = ((_a = Array.from(filters).find((b) => b.dataset.state === params.get('state'))) === null || _a === void 0 ? void 0 : _a.dataset.state) || 'all';
        let page = 1;
        let url = location.href;
        function run(requested, jump = false) {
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
                for (let i = 1; i <= pages; i++)
                    select.add(new Option(i + ' of ' + pages, String(i)));
            }
            select.value = String(page);
            prev.disabled = page === 1;
            next.disabled = page >= pages;
            const query = new URLSearchParams();
            if (input.value.trim())
                query.set('q', input.value.trim());
            if (state !== 'all')
                query.set('state', state);
            topics.forEach((link) => { link.search = query.toString(); });
            if (page > 1)
                query.set('page', String(page));
            const target = new URL(location.href);
            target.search = query.toString();
            url = target.href;
            // Some browsers restrict changing query parameters on local file URLs.
            try {
                if (url !== location.href)
                    history.replaceState(null, '', url);
            }
            catch { /* copy still works */ }
            copy.hidden = true;
            share.textContent = 'Copy link';
            if (jump) {
                count.focus();
                count.scrollIntoView({ block: 'center' });
            }
        }
        tools.hidden = false;
        input.addEventListener('input', () => run(1));
        filters.forEach((b) => b.addEventListener('click', () => { state = b.dataset.state || 'all'; run(1); }));
        must(tools, '.fa-reset').addEventListener('click', () => {
            input.value = '';
            state = 'all';
            run(1);
            input.focus();
        });
        share.addEventListener('click', async () => {
            try {
                await navigator.clipboard.writeText(url);
                share.textContent = 'Link copied';
            }
            catch {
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
    document.addEventListener('DOMContentLoaded', () => {
        const g = document.getElementById('game');
        if (g)
            initGame(g);
        initForecast();
        document.querySelectorAll('table.sortable').forEach(initSortable);
        const t = document.querySelectorAll('.theme-toggle');
        if (t.length)
            initTheme(Array.prototype.slice.call(t));
        const c = document.querySelector('.lock-countdown');
        if (c)
            initCountdown(c);
        // the contents list starts closed on phones, where it would push the page down
        const toc = document.querySelector('.toc details');
        if (toc && window.matchMedia('(max-width: 640px)').matches)
            toc.open = false;
        if (document.querySelector('main[data-fold]') && window.matchMedia('(max-width: 640px)').matches)
            initFold();
        const s = document.getElementById('qsearch');
        if (s)
            initSearch(s);
    });
})();
