"use strict";
// Local, progressively enhanced controls. Search stays local. Only the API example requests a same-origin file on click.
(() => {
    var _a, _b;
    const terms = (q) => q.trim().toLowerCase().split(/\s+/);
    const listPages = (directory) => directory.flatMap(([section, items]) => items.map(([href, title, about]) => ({ href, title, section, search: (title + ' ' + about + ' ' + section + ' ' + href).toLowerCase() })));
    /** The entries that contain every word of the query, in their given order. */
    const matching = (entries, query) => {
        const words = terms(query);
        return entries.filter(entry => words.every(t => entry.search.includes(t)));
    };
    // Without a page (the Node tests) only the functions above exist.
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { listPages, matching };
        return;
    }
    const modal = document.querySelector('#finder');
    const trigger = document.querySelector('.finder-open');
    const input = document.querySelector('#find-input');
    const root = ((_a = document.querySelector('[data-root]')) === null || _a === void 0 ? void 0 : _a.dataset.root) || '';
    if (modal && input && trigger && typeof modal.showModal === 'function') {
        const directory = JSON.parse(((_b = document.getElementById('directory')) === null || _b === void 0 ? void 0 : _b.textContent) || '[]');
        const pages = listPages(directory);
        const list = modal.querySelector('.finder-list');
        const counter = modal.querySelector('[role=status]');
        const render = () => {
            const matches = matching(pages, input.value);
            list.textContent = '';
            for (const page of matches) {
                const a = document.createElement('a');
                a.href = root + page.href;
                a.textContent = page.title;
                const group = document.createElement('small');
                group.textContent = page.section;
                a.append(group);
                list.append(a);
            }
            counter.textContent = matches.length ? matches.length + ' matching pages' : 'No matches. Try a shorter search.';
            list.scrollTop = 0;
        };
        const open = () => {
            render();
            modal.showModal();
            input.select();
        };
        trigger.addEventListener('click', open);
        document.addEventListener('keydown', e => {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
                e.preventDefault();
                if (modal.open)
                    modal.close();
                else
                    open();
            }
        });
        input.addEventListener('input', render);
        input.addEventListener('keydown', e => {
            const first = list.querySelector('a');
            if (e.key === 'Enter' && first) {
                e.preventDefault();
                first.click();
            }
            if (e.key === 'ArrowDown')
                first === null || first === void 0 ? void 0 : first.focus();
        });
    }
    const updateQuery = (key, value) => {
        const link = new URL(location.href);
        if (value)
            link.searchParams.set(key, value);
        else
            link.searchParams.delete(key);
        if (location.protocol.startsWith('http'))
            history.replaceState(null, '', link.href);
    };
    const query = new URLSearchParams(location.search);
    const search = document.querySelector('#exp-search');
    if (search) {
        const filter = document.getElementById('lab-filter');
        const groups = Array.from(document.querySelectorAll('.lab-index'));
        const verdicts = Array.from(filter.querySelectorAll('button[data-verdict]'));
        let verdict = '';
        search.value = query.get('experiment') || '';
        const apply = () => {
            let count = 0;
            groups.forEach(group => {
                const area = group.closest('details');
                const heading = area.querySelector('summary');
                let found = false;
                group.querySelectorAll('li').forEach(row => {
                    var _a;
                    const label = (heading.textContent + ' ' + row.id + ' ' + row.textContent).toLowerCase();
                    row.hidden = (verdict !== '' && ((_a = row.querySelector('.label')) === null || _a === void 0 ? void 0 : _a.textContent) !== verdict) || !matching([{ search: label }], search.value).length;
                    if (!row.hidden) {
                        found = true;
                        count++;
                    }
                });
                area.hidden = !found;
                area.open = found && (verdict !== '' || search.value.trim() !== ''); // a search opens what it finds
            });
            filter.querySelector('[role=status]').textContent = count + (count === 1 ? ' experiment' : ' experiments');
        };
        apply();
        verdicts.forEach(button => button.addEventListener('click', () => {
            verdict = button.dataset.verdict || '';
            verdicts.forEach(b => { b.classList.toggle('active', b === button); b.setAttribute('aria-pressed', String(b === button)); });
            apply();
        }));
        search.addEventListener('input', () => { apply(); updateQuery('experiment', search.value); });
    }
    const device = document.querySelector('#device');
    if (device) {
        const cases = Array.from(document.querySelectorAll('[data-scenario]'));
        const selected = query.get('scenario');
        if (selected && cases.some(c => c.dataset.scenario === selected))
            device.value = selected;
        const show = () => cases.forEach(c => { c.hidden = c.dataset.scenario !== device.value; });
        show();
        cases.forEach(c => { c.dataset.ready = ''; });
        device.addEventListener('change', () => { show(); updateQuery('scenario', device.value); });
    }
    const run = document.querySelector('#api-read');
    if (run) {
        const link = document.querySelector('#example-json');
        const sample = document.querySelector('#sample-call pre');
        const label = document.querySelector('#sample-call [role=status]');
        run.addEventListener('click', async () => {
            run.disabled = true;
            sample.hidden = true;
            label.textContent = 'Reading the public file…';
            try {
                const response = await fetch(link.href, { credentials: 'omit' });
                if (!response.ok)
                    throw new Error();
                const body = JSON.stringify(await response.json(), null, 2);
                sample.textContent = body.slice(0, 1200);
                label.textContent = response.status + ' OK · ' +
                    (body.length > 1200 ? 'Showing the first 1,200 characters.' : 'Complete response.');
                sample.hidden = false;
            }
            catch {
                label.textContent = 'Could not load the response. Open the full file or try again when online.';
            }
            finally {
                run.disabled = false;
            }
        });
    }
    // A link to something inside a closed fold opens the fold first.
    const reveal = () => {
        var _a;
        const target = location.hash ? document.getElementById(decodeURIComponent(location.hash.slice(1))) : null;
        let fold = target === null || target === void 0 ? void 0 : target.closest('details');
        if (!target || !fold)
            return;
        for (; fold; fold = (_a = fold.parentElement) === null || _a === void 0 ? void 0 : _a.closest('details'))
            fold.open = true;
        target.scrollIntoView();
    };
    reveal();
    window.addEventListener('hashchange', reveal);
    // "More" in the section row closes on Escape and on a click elsewhere.
    const more = document.querySelector('.row-more');
    if (more) {
        document.addEventListener('click', e => { if (!more.contains(e.target))
            more.open = false; });
        more.addEventListener('keydown', e => {
            var _a;
            if (e.key !== 'Escape' || !more.open)
                return;
            more.open = false;
            (_a = more.querySelector('summary')) === null || _a === void 0 ? void 0 : _a.focus();
        });
    }
    // "On this page" marks the section being read: the last heading above the upper third.
    const entries = Array.from(document.querySelectorAll('.toc a')).flatMap(link => {
        const heading = document.getElementById(decodeURIComponent(link.hash.slice(1)));
        return heading ? [{ link, heading }] : [];
    });
    if (entries.length && 'IntersectionObserver' in window) {
        const mark = () => {
            const line = window.innerHeight / 3;
            const passed = entries.filter(e => e.heading.getBoundingClientRect().top <= line);
            const current = passed[passed.length - 1];
            entries.forEach(e => { if (e === current)
                e.link.setAttribute('aria-current', 'true');
            else
                e.link.removeAttribute('aria-current'); });
        };
        const watcher = new IntersectionObserver(mark, { rootMargin: '0px 0px -66% 0px' });
        entries.forEach(e => watcher.observe(e.heading));
    }
    // Keep the entire architecture legible when scripts are disabled.
    document.querySelectorAll('.arch-flow').forEach(flow => {
        var _a;
        const stages = Array.from(flow.querySelectorAll('.arch-step'));
        const panel = (_a = flow.parentElement) === null || _a === void 0 ? void 0 : _a.querySelector('.stage-explanation');
        if (!panel)
            return;
        const explanations = [
            'Public sources supply the observations. Publication time matters because an observation can arrive after the forecast deadline.',
            'The as-of check excludes observations published too late. This keeps future information out of a historical replay.',
            'Each forecaster commits a probability. A failed call is recorded as a skip so that coverage stays visible.',
            'The append-only ledger records the forecasts and their hashes. Recomputing the chain exposes changed records.',
            'A shared set of questions makes the comparison fair. Day-level resampling keeps related outcomes together.',
            'The static report and downloadable data come from the same ledger. You can check the numbers independently.'
        ];
        stages.forEach((stage, i) => {
            const title = stage.querySelector('strong');
            if (!title || !explanations[i])
                return;
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = title.textContent;
            title.textContent = '';
            title.append(button);
            button.setAttribute('aria-pressed', 'false');
            button.addEventListener('click', () => {
                flow.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
                panel.textContent = explanations[i];
            });
            if (!i)
                button.click();
        });
    });
})();
