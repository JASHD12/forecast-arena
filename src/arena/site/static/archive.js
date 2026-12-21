"use strict";
// Forecast Arena: search over every question of the archive (T620).
// The pages list the newest days or one week; this script searches all of them. It loads the
// index file on first use, or at once when the address carries a search. What a visitor types
// stays in the part of the address after "#", which a browser never sends to a server.
// Source of src/arena/site/static/archive.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    const SIZE = 25;
    const MAX = 160;
    const LABEL = { yes: '✓ YES', no: '✗ NO', open: 'waiting', void: 'void' };
    const STATES = ['all', 'answered', 'open', 'void'];
    /** The search an address carries: `#q=…&state=…&page=…`, or the older form after `?`. */
    function parse(search, hash) {
        const p = new URLSearchParams(hash.includes('=') ? hash.replace(/^#/, '') : search);
        const page = Number(p.get('page'));
        const state = p.get('state') || 'all';
        return {
            q: (p.get('q') || '').slice(0, MAX),
            state: STATES.includes(state) ? state : 'all',
            page: Number.isSafeInteger(page) && page > 0 ? page : 1,
        };
    }
    /** The part of the address for a view; empty for the plain page. */
    function format(view) {
        const p = new URLSearchParams();
        if (view.q.trim())
            p.set('q', view.q.trim());
        if (view.state !== 'all')
            p.set('state', view.state);
        if (view.page > 1)
            p.set('page', String(view.page));
        const text = p.toString();
        return text ? '#' + text : '';
    }
    /** One row per question, newest first; `topic` keeps only one topic. */
    function rows(index, topic) {
        const out = [];
        index.days.forEach(([day, list]) => list.forEach(([id, t, title, state]) => {
            if (topic && t !== topic)
                return;
            const name = index.topics[t] || t;
            out.push({ id, topic: t, name, title, state, day,
                text: [name, title, LABEL[state], id, day].join(' ').toLowerCase() });
        }));
        return out;
    }
    /** The rows of a view: every word must occur, in any order. */
    function find(all, view) {
        const words = view.q.toLowerCase().split(/\s+/).filter(Boolean);
        const group = (s) => (s === 'yes' || s === 'no' ? 'answered' : s);
        return all.filter((r) => (view.state === 'all' || group(r.state) === view.state) &&
            words.every((w) => r.text.includes(w)));
    }
    /** The address of a question page; ids may contain "%", which is quoted once more. */
    function href(id) { return encodeURIComponent(id) + '.html'; }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { parse, format, rows, find, href, SIZE };
        return;
    }
    function must(root, sel) {
        const node = root.querySelector(sel);
        if (!node)
            throw new Error('missing element ' + sel);
        return node;
    }
    function el(tag, cls, text) {
        const e = document.createElement(tag);
        if (cls)
            e.className = cls;
        if (text !== undefined)
            e.textContent = text;
        return e;
    }
    function dayName(day) {
        const d = new Date(day + 'T00:00:00Z');
        const part = (o) => d.toLocaleDateString('en-GB', { ...o, timeZone: 'UTC' });
        return [part({ weekday: 'long' }), part({ day: '2-digit' }), part({ month: 'long' }), d.getUTCFullYear()].join(' ');
    }
    /** The visible rows in the same form as the static list: one block per day. */
    function blocks(visible) {
        const out = [];
        let list = null;
        visible.forEach((r, i) => {
            if (!list || visible[i - 1].day !== r.day) {
                const day = el('details', 'day');
                day.open = true;
                const head = el('summary', 'day-head', dayName(r.day) + ' ');
                head.append(el('span', 'muted', '· ' + visible.filter((v) => v.day === r.day).length + ' on this page'));
                list = el('ul', 'qlist');
                day.append(head, list);
                out.push(day);
            }
            const li = el('li', '');
            li.dataset.state = r.state === 'yes' || r.state === 'no' ? 'answered' : r.state;
            const link = el('a', '', r.title);
            link.href = href(r.id);
            const badge = r.state === 'yes' ? 'outcome yes-badge' : r.state === 'no' ? 'outcome no-badge' : 'label';
            li.append(el('span', 'chip chip-' + r.topic, r.name), ' ', link, ' ', el('span', badge, LABEL[r.state]));
            list.append(li);
        });
        return out;
    }
    function init(input) {
        const tools = must(document, '.fa-search');
        const count = must(tools, '.qsearch-count');
        const filters = tools.querySelectorAll('button[data-state]');
        const share = must(tools, '.fa-share');
        const copy = must(tools, '.fa-copy');
        const topics = document.querySelectorAll('.fa-topics a');
        const results = must(document, '.fa-results');
        const plain = must(document, '.fa-days');
        const nav = must(document, '.fa-pages');
        const prev = must(nav, '.fa-prev');
        const next = must(nav, '.fa-next');
        const select = must(nav, 'select');
        const idle = count.textContent || '';
        let view = { q: '', state: 'all', page: 1 };
        let all = null;
        let turn = 0;
        function load() {
            if (!all) {
                all = fetch(tools.dataset.index || '').then((r) => {
                    if (!r.ok)
                        throw new Error('HTTP ' + r.status);
                    return r.json();
                }).then((index) => rows(index, tools.dataset.topic));
                all.catch(() => { all = null; }); // the next try loads it again
            }
            return all;
        }
        function address() {
            const target = new URL(location.href);
            target.search = '';
            target.hash = format(view);
            return target.href;
        }
        /** Everything around the list; the list itself follows when the index is there. */
        function controls() {
            filters.forEach((b) => {
                const on = b.dataset.state === view.state;
                b.classList.toggle('active', on);
                b.setAttribute('aria-pressed', String(on));
            });
            topics.forEach((a) => { a.hash = format({ ...view, page: 1 }); });
            copy.hidden = true;
            share.textContent = 'Copy link';
            if (address() !== location.href)
                history.replaceState(null, '', address());
        }
        function show(searching) {
            plain.hidden = searching;
            results.hidden = !searching;
            if (!searching) {
                nav.hidden = true;
                results.replaceChildren();
                count.textContent = idle;
            }
        }
        /** `paged`: the visitor turned a page, so even page 1 without a search stays a result list. */
        async function run(paged = false) {
            const mine = ++turn;
            controls();
            if (!paged && !format(view)) {
                show(false);
                return;
            }
            let hits;
            try {
                const slow = window.setTimeout(() => { if (mine === turn)
                    count.textContent = 'Searching…'; }, 150);
                try {
                    hits = find(await load(), view);
                }
                finally {
                    window.clearTimeout(slow);
                }
            }
            catch {
                if (mine !== turn)
                    return;
                show(false);
                count.textContent = 'The search could not load. The questions below are still complete.';
                return;
            }
            if (mine !== turn)
                return; // the visitor typed on
            const pages = Math.max(1, Math.ceil(hits.length / SIZE));
            view.page = Math.min(view.page, pages);
            controls();
            const from = (view.page - 1) * SIZE;
            const visible = hits.slice(from, from + SIZE);
            results.replaceChildren(...blocks(visible));
            show(true);
            count.textContent = hits.length
                ? (from + 1) + '–' + (from + visible.length) + ' of ' + hits.length + (hits.length === 1 ? ' question' : ' questions')
                : 'No matches. Try a different topic or clear the search.';
            nav.hidden = pages < 2;
            if (select.length !== pages) {
                select.length = 0;
                for (let i = 1; i <= pages; i++)
                    select.add(new Option(i + ' of ' + pages, String(i)));
            }
            select.value = String(view.page);
            prev.disabled = view.page === 1;
            next.disabled = view.page >= pages;
            if (paged) {
                count.focus();
                count.scrollIntoView({ block: 'center' });
            }
        }
        function turnTo(page) { view.page = page; void run(true); }
        function fromAddress() {
            view = parse(location.search, location.hash);
            input.value = view.q;
            void run();
        }
        input.addEventListener('focus', () => { load().catch(() => undefined); });
        input.addEventListener('input', () => { view = { ...view, q: input.value, page: 1 }; void run(); });
        filters.forEach((b) => b.addEventListener('click', () => {
            view = { ...view, state: b.dataset.state || 'all', page: 1 };
            void run();
        }));
        must(tools, '.fa-reset').addEventListener('click', () => {
            input.value = '';
            view = { q: '', state: 'all', page: 1 };
            void run();
            input.focus();
        });
        share.addEventListener('click', async () => {
            try {
                await navigator.clipboard.writeText(address());
                share.textContent = 'Link copied';
            }
            catch {
                copy.value = address();
                copy.hidden = false;
                copy.select();
            }
        });
        prev.addEventListener('click', () => turnTo(view.page - 1));
        next.addEventListener('click', () => turnTo(view.page + 1));
        select.addEventListener('change', () => turnTo(Number(select.value)));
        window.addEventListener('hashchange', () => { if (location.hash.includes('=') || !location.hash)
            fromAddress(); });
        if (format(parse(location.search, location.hash)))
            fromAddress();
    }
    const start = () => {
        const input = document.getElementById('qsearch');
        if (input)
            init(input);
    };
    if (document.readyState === 'loading')
        document.addEventListener('DOMContentLoaded', start);
    else
        start();
})();
