"use strict";
// Local, progressively enhanced controls. Search stays local. Only the API example requests a same-origin file on click.
(() => {
    var _a, _b;
    const modal = document.querySelector('#finder');
    const trigger = document.querySelector('.finder-open');
    const input = document.querySelector('#find-input');
    const terms = (q) => q.trim().toLowerCase().split(/\s+/);
    const root = ((_a = document.querySelector('[data-root]')) === null || _a === void 0 ? void 0 : _a.dataset.root) || '';
    if (modal && input && trigger && typeof modal.showModal === 'function') {
        const directory = JSON.parse(((_b = document.getElementById('directory')) === null || _b === void 0 ? void 0 : _b.textContent) || '[]');
        const pages = directory.flatMap(([section, items]) => items.map(([href, title, about]) => ({ href, title, section, search: (title + ' ' + about + ' ' + section + ' ' + href).toLowerCase() })));
        const list = modal.querySelector('.finder-list');
        const counter = modal.querySelector('[role=status]');
        const render = () => {
            const query = terms(input.value);
            const matches = pages.filter(item => query.every(t => item.search.includes(t)));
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
        trigger.hidden = false;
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
        filter.hidden = false;
        search.value = query.get('experiment') || '';
        const apply = () => {
            let count = 0;
            const keywords = terms(search.value);
            groups.forEach(group => {
                const heading = group.previousElementSibling;
                let found = false;
                group.querySelectorAll('li').forEach(row => {
                    const label = (heading.textContent + ' ' + row.id + ' ' + row.textContent).toLowerCase();
                    row.hidden = !keywords.every(t => label.includes(t));
                    if (!row.hidden) {
                        found = true;
                        count++;
                    }
                });
                heading.hidden = group.hidden = !found;
            });
            filter.querySelector('[role=status]').textContent = count + (count === 1 ? ' experiment' : ' experiments');
        };
        apply();
        search.addEventListener('input', () => { apply(); updateQuery('experiment', search.value); });
    }
    const device = document.querySelector('#device');
    if (device) {
        const cases = Array.from(document.querySelectorAll('[data-scenario]'));
        const selected = query.get('scenario');
        device.parentElement.hidden = false;
        if (selected && cases.some(c => c.dataset.scenario === selected))
            device.value = selected;
        const show = () => cases.forEach(c => { c.hidden = c.dataset.scenario !== device.value; });
        show();
        device.addEventListener('change', () => { show(); updateQuery('scenario', device.value); });
    }
    const run = document.querySelector('#api-read');
    if (run) {
        const link = document.querySelector('#example-json');
        const sample = document.querySelector('#sample-call pre');
        const label = document.querySelector('#sample-call [role=status]');
        run.hidden = false;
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
    // Keep the entire architecture legible when scripts are disabled.
    document.querySelectorAll('.arch-flow').forEach(flow => {
        const stages = Array.from(flow.querySelectorAll('.arch-step'));
        const panel = document.createElement('p');
        panel.className = 'stage-explanation';
        panel.setAttribute('aria-live', 'polite');
        flow.after(panel);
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
