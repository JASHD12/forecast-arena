"use strict";
// SQL explorer on data.html: loads SQLite (WebAssembly) and the public tables from this site on a click,
// runs read-only SELECTs in the browser. Nothing typed is sent anywhere and nothing is stored.
// Source of src/arena/site/static/explore.js.
(function () {
    'use strict';
    const MAX_CHARS = 2000;
    const MAX_ROWS = 1000;
    // anything that could write, attach a file or change the engine is refused before it reaches SQLite
    const DENIED = /\b(insert|update|delete|drop|create|alter|replace|attach|detach|pragma|vacuum|reindex|load_extension|begin|commit|rollback|savepoint|analyze)\b/i;
    // The same rule as arena.lab.sql_analyst, in short: exactly one SELECT (or WITH ... SELECT).
    function guard(sql) {
        const s = sql.trim().replace(/;+\s*$/, '');
        if (!s)
            return 'Type a query first.';
        if (s.length > MAX_CHARS)
            return `At most ${MAX_CHARS} characters.`;
        if (s.indexOf(';') >= 0)
            return 'One statement only.';
        if (!/^(select|with)\b/i.test(s))
            return 'Only SELECT queries are allowed.';
        if (DENIED.test(s))
            return 'That statement is not read-only.';
        return null;
    }
    const api = { guard, MAX_ROWS };
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = api;
        return;
    }
    const root = document.getElementById('sql-app');
    if (!root)
        return;
    root.hidden = false;
    const attr = (a) => root.getAttribute(a) || '';
    const btn = document.getElementById('sql-load');
    const out = document.getElementById('sql-out');
    const msg = document.getElementById('sql-msg');
    const box = document.getElementById('sql-input');
    const cell = (v) => String(v === null ? '' : v).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    function table(cols, rows) {
        return '<div class="table-scroll" tabindex="0" role="region" aria-label="Query result"><table><thead><tr>'
            + cols.map((c) => `<th scope="col">${cell(c)}</th>`).join('') + '</tr></thead><tbody>'
            + rows.map((r) => '<tr>' + r.map((v) => `<td>${cell(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>';
    }
    function ready(db) {
        document.getElementById('sql-panel').hidden = false;
        const run = () => {
            const err = guard(box.value);
            if (err) {
                msg.textContent = err;
                out.innerHTML = '';
                return;
            }
            try {
                const res = db.exec(box.value.trim().replace(/;+\s*$/, ''));
                if (!res.length) {
                    msg.textContent = 'No rows.';
                    out.innerHTML = '';
                    return;
                }
                const rows = res[0].values.slice(0, MAX_ROWS);
                msg.textContent = `${rows.length} row${rows.length === 1 ? '' : 's'}${res[0].values.length > MAX_ROWS ? ` (first ${MAX_ROWS})` : ''}.`;
                out.innerHTML = table(res[0].columns, rows);
            }
            catch (e) {
                msg.textContent = 'The query failed: ' + String(e instanceof Error ? e.message : e);
                out.innerHTML = '';
            }
        };
        document.getElementById('sql-run').addEventListener('click', run);
        document.querySelectorAll('[data-sql]').forEach((b) => b.addEventListener('click', () => {
            box.value = b.getAttribute('data-sql') || '';
            run();
        }));
        run();
    }
    btn.addEventListener('click', () => {
        btn.disabled = true;
        btn.textContent = 'Loading…';
        const s = document.createElement('script');
        s.src = attr('data-lib');
        s.onload = () => {
            const init = window.initSqlJs;
            if (!init) {
                btn.textContent = 'The SQL engine could not be loaded';
                return;
            }
            Promise.all([init({ locateFile: () => attr('data-wasm') }), fetch(attr('data-db')).then((r) => r.arrayBuffer())])
                .then(([sql, buf]) => { ready(new sql.Database(new Uint8Array(buf))); btn.hidden = true; })
                .catch(() => { btn.textContent = 'The files could not be loaded'; });
        };
        s.onerror = () => { btn.textContent = 'The SQL engine could not be loaded'; };
        document.head.appendChild(s);
    });
})();
