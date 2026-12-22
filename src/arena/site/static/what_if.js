"use strict";
// The sliders of the what-if tools (T626): another threshold on a question page, more load on the
// case study. Source of src/arena/site/static/what_if.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    const maths = () => (typeof require === 'function' && typeof document === 'undefined'
        ? require('./dist.js') : window.arenaDist);
    /** The threshold `k` steps from the published one, without floating-point dust. */
    function thresholdAt(t, k) { return Number((t.threshold + k * t.step).toFixed(6)); }
    function chance(t, x) { return t.below ? maths().probBelow(t.dist, x) : maths().probAbove(t.dist, x); }
    /** Slider position 0 to 300 as a factor from 1 to 1,000: equal steps multiply by the same amount. */
    function factorAt(position) {
        const x = Math.pow(10, position / 100);
        return x < 10 ? Math.round(x * 10) / 10 : Math.round(x);
    }
    /** How much of a limit is used at `load` times today's questions. */
    function used(load, breaksAt) {
        const share = load / breaksAt;
        return (share > 1 ? '✗ ' : '') + (share < 0.01 ? '<1' : Math.round(share * 100).toLocaleString('en-US')) + '%';
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = { thresholdAt, chance, factorAt, used };
        return;
    }
    function threshold(root) {
        const t = JSON.parse(root.dataset.tool || '{}');
        const x = root.querySelector('#wi-x');
        const at = root.querySelector('#wi-t');
        const p = root.querySelector('#wi-p');
        if (!x || !at || !p)
            return;
        x.min = String(t.from);
        x.max = String(t.to);
        x.value = '0';
        const show = () => {
            const value = thresholdAt(t, x.valueAsNumber);
            at.textContent = String(value);
            p.textContent = (chance(t, value) * 100).toFixed(1) + '%';
            x.setAttribute('aria-valuetext', String(value));
        };
        x.addEventListener('input', show);
        show();
    }
    function load(root) {
        const x = root.querySelector('#load-x');
        const at = root.querySelector('#load-n');
        const said = root.querySelector('#load-said');
        if (!x || !at || !said)
            return;
        const rows = Array.from(root.querySelectorAll('tr[data-breaks]'));
        const show = () => {
            const n = factorAt(x.valueAsNumber);
            at.textContent = n.toLocaleString('en-US') + '×';
            x.setAttribute('aria-valuetext', n + ' times');
            let broken = 0;
            rows.forEach((r) => {
                const limit = Number(r.dataset.breaks);
                if (n > limit)
                    broken += 1;
                r.querySelector('.load-yours').textContent = used(n, limit);
            });
            said.textContent = broken ? broken + ' of ' + rows.length + ' limits broken' : 'every limit holds';
        };
        x.addEventListener('input', show);
        show();
    }
    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('.threshold-tool').forEach(threshold);
        document.querySelectorAll('#load-tool').forEach(load);
    });
})();
