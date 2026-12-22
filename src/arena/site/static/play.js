"use strict";
// The fair game on play.html (T623): five questions of one day, the chart as known at forecast time
// first, then the visitor's probability, then the forecasters and the answer. The visitor's numbers
// live in this page and in the part of the address after "#", which browsers never send anywhere.
// The rounds are chosen by arena.site.rounds. Source of src/arena/site/static/play.js: edit this
// file and run `make site-ts`.
(function () {
    'use strict';
    /** Brier score with the project's clipping to 1 and 99 percent. */
    function brier(p, y) {
        const c = Math.min(0.99, Math.max(0.01, p));
        return (c - y) * (c - y);
    }
    /** `#day=2026-12-20&p=60-35-80-50-20`: an unknown day opens the newest round, and numbers that are
     * not whole percentages from 1 to 99 are ignored. */
    function parsePlace(hash, days) {
        const q = new URLSearchParams(hash.replace(/^#/, ''));
        const asked = q.get('day') || '';
        const known = days.indexOf(asked) >= 0;
        const parts = (q.get('p') || '').split('-');
        const ok = known && parts.every((x) => /^[1-9]\d?$/.test(x));
        return { day: known ? asked : days[0] || '', picks: ok ? parts.map(Number) : null };
    }
    function formatPlace(day, picks) {
        return '#day=' + day + (picks && picks.length ? '&p=' + picks.join('-') : '');
    }
    /** Mean Brier score over the answered questions; null while none is answered. */
    function mine(round, picks) {
        const s = round.questions.map((q, i) => (q.outcome === null ? null : brier(picks[i] / 100, q.outcome)))
            .filter((x) => x !== null);
        return { n: s.length, mean: s.length ? s.reduce((a, b) => a + b, 0) / s.length : null };
    }
    /** Each forecaster against the visitor, on the answered questions that this forecaster answered. */
    function compare(round, picks, ids) {
        return ids.map((id) => {
            const row = { id, n: 0, theirs: 0, yours: 0 };
            round.questions.forEach((q, i) => {
                if (q.outcome === null || q.forecasts[id] === undefined)
                    return;
                row.n += 1;
                row.theirs += brier(q.forecasts[id], q.outcome);
                row.yours += brier(picks[i] / 100, q.outcome);
            });
            if (row.n) {
                row.theirs /= row.n;
                row.yours /= row.n;
            }
            return row;
        });
    }
    /** The result as text to paste anywhere; the link starts the same round without the numbers. */
    function resultText(round, picks, names, link) {
        const me = mine(round, picks);
        const open = round.questions.filter((q) => q.state === 'open').length;
        const lines = ['Forecast Arena, round of ' + round.day + ' (practice, not part of the record)'];
        lines.push(me.mean === null ? 'No answer yet.'
            : 'My mean Brier score: ' + me.mean.toFixed(3) + ' over ' + me.n + ' answered. Lower is better.');
        compare(round, picks, Object.keys(names)).filter((r) => r.n).forEach((r) => {
            lines.push(names[r.id] + ': ' + r.theirs.toFixed(3) + ' against my ' + r.yours.toFixed(3) + ' on ' + r.n +
                ' shared question' + (r.n === 1 ? '' : 's'));
        });
        if (open)
            lines.push(open + ' still open.');
        lines.push('Same round: ' + link);
        return lines.join('\n');
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { brier, parsePlace, formatPlace, mine, compare, resultText };
        return;
    }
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
    function table(caption, head, rows) {
        const wrap = el('div', { 'class': 'table-scroll', tabindex: '0', role: 'region', 'aria-label': caption });
        const t = el('table');
        t.appendChild(el('caption', {}, caption));
        const tr = el('tr');
        head.forEach((h, i) => { tr.appendChild(el('th', i ? { scope: 'col', 'class': 'num' } : { scope: 'col' }, h)); });
        const th = el('thead');
        th.appendChild(tr);
        t.appendChild(th);
        const tb = el('tbody');
        rows.forEach((r) => {
            const line = el('tr');
            r.forEach((c, i) => { line.appendChild(i ? el('td', { 'class': 'num' }, c) : el('th', { scope: 'row' }, c)); });
            tb.appendChild(line);
        });
        t.appendChild(tb);
        wrap.appendChild(t);
        return wrap;
    }
    const pct = (p) => (p >= 0.995 ? '>99%' : p <= 0.005 ? '<1%' : Math.round(p * 100) + '%');
    function start(game) {
        const names = JSON.parse(game.dataset.names || '{}');
        const select = must(game, '#game-day');
        const days = Array.from(select.options).map((o) => o.value);
        const fallback = document.querySelector('.game-static');
        const card = must(game, '.game-card');
        const done = must(game, '.game-done');
        const slider = must(game, '#game-p');
        const out = must(game, '#game-out');
        const lock = must(game, '.game-lock');
        const next = must(game, '.game-next');
        const reveal = must(game, '.game-reveal');
        const note = must(game, '.game-note');
        let round = null;
        let picks = [];
        function answer(q) {
            if (q.state === 'void')
                return 'Void: the source gave no valid answer, so nobody is scored.';
            if (q.outcome === null)
                return 'Still open. The answer is due after ' + q.due + '.';
            return 'The answer was ' + (q.outcome ? 'YES' : 'NO') +
                (q.observed === null ? '' : ' (observed: ' + q.observed + (q.unit ? ' ' + q.unit : '') + ')') + '.';
        }
        function show(focus) {
            const q = round.questions[picks.length];
            card.hidden = false;
            done.hidden = true;
            must(game, '.game-topic').textContent = 'Question ' + (picks.length + 1) + ' of ' + round.questions.length + ' · ' + q.topic;
            const title = must(game, '.game-title');
            title.textContent = q.title;
            must(game, '.game-rule').textContent = q.text + ' ' + q.rule;
            // the drawing comes from this site's own build, which escapes every label in it
            must(game, '.game-chart').innerHTML = q.chart;
            must(game, '.game-key').innerHTML = q.chart_key;
            must(game, '.game-chart-note').textContent = q.chart_note;
            const data = must(game, '.game-points');
            data.textContent = '';
            const cols = Object.keys(q.points);
            data.appendChild(table('Chart data', ['Day'].concat(cols), (q.points[cols[0]] || []).map((p, i) => [p[0]].concat(cols.map((c) => String(q.points[c][i] ? q.points[c][i][1] : '–'))))));
            must(game, '.game-data').open = false;
            slider.value = '50';
            slider.disabled = false;
            out.textContent = '50%';
            reveal.textContent = '';
            lock.hidden = false;
            next.hidden = true;
            if (focus)
                title.focus();
        }
        function guess() {
            const r = round;
            const q = r.questions[picks.length];
            picks.push(slider.valueAsNumber);
            const p = slider.valueAsNumber / 100;
            reveal.appendChild(el('p', { 'class': 'game-answer' }, answer(q)));
            const scored = q.outcome !== null;
            const rows = [['You', pct(p)].concat(scored ? [brier(p, q.outcome).toFixed(3)] : [])];
            Object.keys(names).forEach((id) => {
                const f = q.forecasts[id];
                rows.push([names[id], f === undefined ? 'no forecast' : pct(f)]
                    .concat(scored ? [f === undefined ? '–' : brier(f, q.outcome).toFixed(3)] : []));
            });
            reveal.appendChild(table('You and the forecasters', ['Forecaster', 'Chance of YES'].concat(scored ? ['Brier score'] : []), rows));
            slider.disabled = true;
            lock.hidden = true;
            next.hidden = false;
            next.textContent = picks.length < r.questions.length ? 'Next question' : 'See my result';
            next.focus();
        }
        function finish(focus) {
            const r = round;
            const me = mine(r, picks);
            const open = r.questions.filter((q) => q.state === 'open');
            card.hidden = true;
            done.hidden = false;
            const place = formatPlace(r.day, picks);
            if (location.hash !== place)
                history.replaceState(null, '', place);
            const head = must(done, 'h2');
            head.textContent = me.mean === null ? 'No answer yet' : 'Your mean Brier score: ' + me.mean.toFixed(3);
            const box = must(done, '.game-summary');
            box.textContent = '';
            const total = r.questions.length;
            box.appendChild(el('p', {}, me.n + ' of ' + total + ' questions answered so far. Lower is better; always saying 50% scores 0.250.' +
                (open.length ? ' The last answer is due after ' + open.map((q) => q.due).sort()[open.length - 1] + '. Open your link again then.' : '')));
            if (me.n) {
                box.appendChild(table('Mean score on shared questions', ['Forecaster', 'Its score', 'Yours', 'Shared'], compare(r, picks, Object.keys(names)).map((x) => [names[x.id], x.n ? x.theirs.toFixed(3) : '–', x.n ? x.yours.toFixed(3) : '–', String(x.n)])));
            }
            box.appendChild(table('Your forecasts', ['Question', 'You', 'Answer'], r.questions.map((q, i) => [q.title, picks[i] + '%', q.state === 'void' ? 'void' : q.outcome === null ? 'open' : q.outcome ? 'YES' : 'NO'])));
            const list = el('p', { 'class': 'note' }, 'Every question with its data and evidence: ');
            r.questions.forEach((q, i) => {
                if (i)
                    list.appendChild(document.createTextNode(' · '));
                list.appendChild(el('a', { href: q.url }, String(i + 1)));
            });
            box.appendChild(list);
            const here = location.href.split('#')[0];
            must(done, '#game-link').value = here + place;
            must(done, '#game-text').value = resultText(r, picks, names, here + formatPlace(r.day, null));
            if (focus)
                head.focus();
        }
        function say(text) { note.textContent = text; }
        async function open(focus) {
            const place = parsePlace(location.hash, days);
            select.value = place.day;
            if (!round || round.day !== place.day) {
                const res = await fetch('data/play/' + place.day + '.json', { credentials: 'omit' });
                if (!res.ok)
                    throw new Error('HTTP ' + res.status);
                const got = await res.json();
                if (select.value !== place.day)
                    return; // another day was chosen meanwhile
                round = got;
            }
            const whole = place.picks !== null && place.picks.length === round.questions.length;
            picks = whole ? place.picks : [];
            if (fallback)
                fallback.hidden = true;
            say(whole ? 'This is a personal link with five numbers in it. The page cannot check who typed them, or when.' : '');
            if (whole)
                finish(focus);
            else
                show(focus);
        }
        const go = (focus) => {
            open(focus).catch(() => {
                card.hidden = done.hidden = true;
                if (fallback)
                    fallback.hidden = false;
                say('This round could not be loaded. The latest answered round is listed below.');
            });
        };
        const to = (day) => {
            const place = formatPlace(day, null);
            if (location.hash === place)
                go(true);
            else
                location.hash = place;
        };
        slider.addEventListener('input', () => { out.textContent = slider.value + '%'; });
        lock.addEventListener('click', guess);
        next.addEventListener('click', () => { if (picks.length < round.questions.length)
            show(true);
        else
            finish(true); });
        select.addEventListener('change', () => { to(select.value); });
        must(game, '.game-today').addEventListener('click', () => { to(days[0]); });
        must(done, '.game-again').addEventListener('click', () => { to(round.day); });
        window.addEventListener('hashchange', () => { go(true); });
        [['.game-copy-link', '#game-link'], ['.game-copy-text', '#game-text']].forEach(([button, field]) => {
            must(done, button).addEventListener('click', () => {
                const source = must(done, field);
                source.select();
                const copied = navigator.clipboard ? navigator.clipboard.writeText(source.value) : Promise.reject(new Error('no clipboard'));
                copied.then(() => { say('Copied.'); }, () => { say('Selected. Press Ctrl+C, or Cmd+C on a Mac, to copy.'); });
            });
        });
        go(false);
    }
    document.addEventListener('DOMContentLoaded', () => {
        const game = document.getElementById('game');
        if (game)
            start(game);
    });
})();
