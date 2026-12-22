"use strict";
// "Try to cheat the record" on guide.html (T624). The page loads one sealed day of the public ledger
// byte for byte, recomputes its hashes in the browser, and lets the visitor forge the copy. The rules
// are those of src/arena/ledger/seal.py and verify.py. A ledger line is never written out again from
// its parsed form, because Python and JavaScript print numbers differently: edits replace text.
// Source of src/arena/site/static/record.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    async function sha256(text) {
        const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
        return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('');
    }
    /** Same rule as `chain_hash` in seal.py. */
    function chainHash(prev, files) {
        const lines = Object.keys(files).map((p) => p + ':' + files[p]).sort();
        return sha256(prev + '\n' + lines.join('\n') + '\n');
    }
    const records = (text) => text.split('\n').filter(Boolean).map((l) => JSON.parse(l));
    const seal = (text) => JSON.parse(text);
    /** Replaces the value of a top-level text or number field in one line and leaves every other byte. */
    function setField(line, key, value) {
        const raw = JSON.stringify(value);
        const field = new RegExp('"' + key + '":("(?:[^"\\\\]|\\\\.)*"|[-0-9.eE+]+)', 'g');
        const rest = (l) => JSON.stringify(Object.assign(JSON.parse(l), { [key]: null }));
        for (let m = field.exec(line); m; m = field.exec(line)) {
            const out = line.slice(0, m.index) + '"' + key + '":' + raw + line.slice(m.index + m[0].length);
            if (JSON.parse(out)[key] === value && rest(out) === rest(line))
                return out;
        }
        throw new Error('no field ' + key);
    }
    function setHash(text, path, hash) {
        const at = text.indexOf('"' + path + '":"');
        if (at < 0)
            throw new Error('no hash of ' + path);
        const from = at + path.length + 4;
        return text.slice(0, from) + hash + text.slice(from + 64);
    }
    /** One forgery on the forecast with this id: a new probability, a time after the lock, a deletion,
     * or an invented forecast beside it. */
    function forge(c, id, what, p = 0.99) {
        const lines = c.forecasts in c.files ? c.files[c.forecasts].split('\n') : [];
        const i = lines.findIndex((l) => l !== '' && JSON.parse(l).forecast_id === id);
        if (i < 0)
            throw new Error('no forecast ' + id);
        const f = JSON.parse(lines[i]);
        if (what === 'probability')
            lines[i] = setField(lines[i], 'probability', p);
        if (what === 'time') {
            const q = records(c.files[c.questions]).find((x) => x.question_id === f.question_id);
            lines[i] = setField(lines[i], 'created_at', q.lock_time.slice(0, 10) + 'T23:59:00Z');
        }
        if (what === 'delete')
            lines.splice(i, 1);
        if (what === 'add') {
            const taken = new Set(records(c.files[c.forecasts]).map((x) => x.forecast_id));
            let n = 1;
            while (taken.has(f.question_id + '::invented_' + n))
                n += 1;
            const fake = setField(setField(lines[i], 'forecaster_id', 'invented_' + n), 'forecast_id', f.question_id + '::invented_' + n);
            lines.splice(i + 1, 0, setField(fake, 'probability', p));
        }
        return { ...c, files: { ...c.files, [c.forecasts]: lines.join('\n') } };
    }
    /** Writes a seal's chain hash again, on top of `prev`. */
    async function reseal(text, prev) {
        const linked = setField(text, 'prev_chain_sha256', prev);
        return setField(linked, 'chain_sha256', await chainHash(prev, seal(linked).files));
    }
    /** The forger also fixes the batch seal and the seal of this day. */
    async function resealDay(c) {
        const files = { ...c.files };
        for (const p of [c.questions, c.forecasts])
            files[c.batch] = setHash(files[c.batch], p, await sha256(files[p]));
        let day = c.seals[0];
        for (const p of Object.keys(files))
            day = setHash(day, p, await sha256(files[p]));
        return { ...c, files, seals: [await reseal(day, seal(day).prev_chain_sha256)].concat(c.seals.slice(1)) };
    }
    /** The forger rewrites every later day as well. */
    async function resealLater(c) {
        const seals = [c.seals[0]];
        for (const text of c.seals.slice(1))
            seals.push(await reseal(text, seal(seals[seals.length - 1]).chain_sha256));
        return { ...c, seals };
    }
    /** The four checks. */
    async function check(c) {
        const seals = c.seals.map(seal);
        const batch = seal(c.files[c.batch]);
        let files = true;
        for (const p of Object.keys(c.files)) {
            const now = await sha256(c.files[p]);
            if (seals[0].files[p] !== now || (p !== c.batch && batch.files[p] !== now))
                files = false;
        }
        const locks = {};
        records(c.files[c.questions]).forEach((q) => { locks[q.question_id] = q.lock_time; });
        // both times are ISO text in UTC, so without the final Z they compare as text
        const late = records(c.files[c.forecasts]).filter((f) => f.kind === 'forecast' &&
            !(locks[f.question_id] && f.created_at.slice(0, -1) < locks[f.question_id].slice(0, -1))).length;
        const own = await Promise.all(seals.map(async (s) => await chainHash(s.prev_chain_sha256, s.files) === s.chain_sha256));
        const next = seals.slice(1).every((s, i) => own[i + 1] && s.prev_chain_sha256 === seals[i].chain_sha256);
        return { files, lock: late === 0, chain: own[0], next, late };
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { sha256, chainHash, setField, forge, resealDay, resealLater, check };
        return;
    }
    function start(root) {
        const get = (sel) => {
            const node = root.querySelector(sel);
            if (!node)
                throw new Error('missing element ' + sel);
            return node;
        };
        const conf = JSON.parse(root.dataset.day || '{}');
        const load = get('.rc-load');
        const note = get('.rc-note');
        const question = get('#rc-question');
        const who = get('#rc-who');
        const chance = get('#rc-p');
        const names = JSON.parse(root.dataset.names || '{}');
        let original = null;
        let copy;
        let done = [];
        const forecasts = () => records(copy.files[copy.forecasts]).filter((f) => f.kind === 'forecast');
        function choices() {
            const chosen = who.value;
            who.textContent = '';
            forecasts().filter((f) => f.question_id === question.value).forEach((f) => {
                const o = document.createElement('option');
                o.value = f.forecast_id;
                o.textContent = (names[f.forecaster_id] || f.forecaster_id) + ': ' + (f.probability * 100).toFixed(1) + '%, ' + f.created_at.slice(11, 16) + ' UTC';
                who.appendChild(o);
            });
            if (Array.from(who.options).some((o) => o.value === chosen))
                who.value = chosen;
            const none = !who.options.length;
            root.querySelectorAll('[data-forge]').forEach((b) => { b.disabled = none; });
        }
        function verdict(r) {
            if (!done.length)
                return 'This is the day as published. All four checks pass.';
            const list = 'You ' + done.join(', then ') + '. ';
            const late = r.lock ? '' : 'A forecast now carries a time after its lock. New seals cannot repair that: the rule compares the two times, not the hashes. ';
            if (!r.files)
                return list + late + 'The files no longer match the hashes that were sealed, so the change shows.';
            if (!r.next)
                return list + late + 'The day looks right on its own, but the next day was sealed on top of the old hash and no longer fits.';
            if (!r.lock)
                return list + late;
            const old = seal(original.seals[0]).chain_sha256;
            const now = seal(copy.seals[0]).chain_sha256;
            if (old === now)
                return list + 'All four checks pass.';
            return list + 'Every check passes, and the record is false. The chain alone cannot stop someone who rewrites everything after the change. ' +
                'An earlier public copy gives it away. The chain hash of this day starts with ' + old.slice(0, 12) + ' there and with ' + now.slice(0, 12) + ' here.';
        }
        async function show() {
            const r = await check(copy);
            ['files', 'lock', 'chain', 'next'].forEach((k) => {
                const cell = get('[data-check="' + k + '"]');
                cell.textContent = r[k] ? '✓ passes' : '✗ fails';
                cell.className = r[k] ? 'rc-ok' : 'rc-bad';
            });
            get('.rc-verdict').textContent = verdict(r);
            choices();
        }
        async function text(name) {
            const res = await fetch('data/record-check/' + name, { credentials: 'omit' });
            if (!res.ok)
                throw new Error('HTTP ' + res.status);
            return new TextDecoder('utf-8', { ignoreBOM: true, fatal: true }).decode(await res.arrayBuffer());
        }
        async function open() {
            if (!window.crypto || !crypto.subtle)
                throw new Error('no WebCrypto');
            const paths = Object.keys(conf.files);
            const bodies = await Promise.all(paths.map((p) => text(conf.files[p])));
            const seals = await Promise.all(Object.keys(conf.seals).sort().map((p) => text(conf.seals[p])));
            const files = {};
            paths.forEach((p, i) => { files[p] = bodies[i]; });
            const find = (start) => paths.filter((p) => p.indexOf(start) === 0)[0];
            original = copy = { questions: find('questions/'), forecasts: find('forecasts/'), batch: find('chain/'), files, seals };
            records(files[copy.questions]).forEach((q) => {
                const o = document.createElement('option');
                o.value = q.question_id;
                o.textContent = q.text;
                question.appendChild(o);
            });
            get('.rc-lab').hidden = false;
            load.hidden = true;
            note.textContent = '';
            await show();
            get('.rc-verdict').focus();
        }
        const act = (step, said) => {
            Promise.resolve().then(step).then((c) => {
                copy = c;
                if (done[done.length - 1] !== said)
                    done.push(said);
                return show();
            }).catch(() => { note.textContent = 'That step did not work. Start again with the published day.'; });
        };
        load.addEventListener('click', () => {
            load.disabled = true;
            note.textContent = 'Loading the day…';
            open().catch(() => { load.disabled = false; note.textContent = 'The day could not be loaded or checked in this browser. The five commands above check the whole record.'; });
        });
        question.addEventListener('change', choices);
        root.querySelectorAll('[data-forge]').forEach((b) => {
            const what = b.dataset.forge;
            b.addEventListener('click', () => {
                const p = Math.min(99, Math.max(1, Math.round(Number(chance.value) || 99)));
                chance.value = String(p);
                act(() => forge(copy, who.value, what, p / 100), { probability: 'changed a probability', time: 'moved a time past the lock', 'delete': 'deleted a forecast', add: 'added a forecast' }[what]);
            });
        });
        get('.rc-seal').addEventListener('click', () => { act(() => resealDay(copy), 'fixed the seals of this day'); });
        get('.rc-later').addEventListener('click', () => { act(() => resealLater(copy), 'rewrote every later day'); });
        get('.rc-reset').addEventListener('click', () => { copy = original; done = []; void show(); });
    }
    document.addEventListener('DOMContentLoaded', () => {
        const root = document.getElementById('cheat-lab');
        if (root)
            start(root);
    });
})();
