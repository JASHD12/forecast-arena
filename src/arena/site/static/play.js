"use strict";
// The game on play.html: the visitor gives a probability, then sees the answer and the scores.
// Loaded by that page only (T621). Source of src/arena/site/static/play.js: edit this file and run
// `make site-ts`.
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
        setDeck(state.deck);
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { brier };
        return;
    }
    document.addEventListener('DOMContentLoaded', () => {
        const g = document.getElementById('game');
        if (g)
            initGame(g);
    });
})();
