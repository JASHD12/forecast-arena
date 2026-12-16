"use strict";
// Ask the Arena: a small chat over the site's own published data (T312).
// One self-hosted file, no dependencies, no storage, no network beyond the site's own
// chat/pack.json. It never makes a new prediction: it looks up locked forecasts, searches the
// project documents (BM25) and refuses what is out of scope. Source of
// src/arena/site/static/chat.js: edit this file and run `make site-ts`.
// The pure functions are exported for the Node tests (module.exports) and used by the page.
(function () {
    'use strict';
    const MIN_COVERAGE = 0.5;
    const DECISIVE = 0.15;
    const MIN_N = 20;
    const STOP = new Set(('a an and are as at be by do does for from how in is it of on or that the this to was what ' +
        'when where which who why with project will would could can you me my tell give show about please next any some').split(' '));
    function tokens(text) {
        return text.toLowerCase().match(/[a-z0-9]+/g) || [];
    }
    function terms(text) {
        return tokens(text).filter((t) => !STOP.has(t) && t.length > 1);
    }
    // Okapi BM25 with the same constants and formula as arena.agent.retrieval.BM25Index.
    class BM25 {
        constructor(docs, k1 = 1.5, b = 0.75) {
            this.k1 = k1;
            this.b = b;
            this.tf = [];
            this.len = [];
            this.avg = 0;
            this.idf = new Map();
            const df = new Map();
            for (const d of docs) {
                const m = new Map();
                for (const t of tokens(d))
                    m.set(t, (m.get(t) || 0) + 1);
                this.tf.push(m);
                let n = 0;
                m.forEach((c) => { n += c; });
                this.len.push(n);
                m.forEach((_c, t) => { df.set(t, (df.get(t) || 0) + 1); });
            }
            this.avg = docs.length ? this.len.reduce((a, c) => a + c, 0) / docs.length : 0;
            df.forEach((d, t) => {
                this.idf.set(t, Math.log(1 + (docs.length - d + 0.5) / (d + 0.5)));
            });
        }
        scores(query) {
            const out = this.tf.map(() => 0);
            const seen = {};
            for (const t of tokens(query)) {
                if (seen[t])
                    continue;
                seen[t] = true;
                const idf = this.idf.get(t);
                if (idf === undefined)
                    continue;
                for (let i = 0; i < this.tf.length; i++) {
                    const f = this.tf[i].get(t) || 0;
                    const norm = this.k1 * (1 - this.b + this.b * this.len[i] / Math.max(this.avg, 1e-9));
                    out[i] += idf * f * (this.k1 + 1) / (f + norm);
                }
            }
            return out;
        }
    }
    function order(scores, k) {
        return scores.map((s, i) => [s, i])
            .filter((p) => p[0] > 0).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, k)
            .map((p) => p[1]);
    }
    // ---- Guard -------------------------------------------------------------------------------
    const STOCK = /\b(stocks?|shares?|share price|equity|equities|aktie[n]?|etf[s]?|nasdaq|nyse|dax|dow jones|s&p|ftse|index fund|mutual fund|hedge fund|ticker)\b/i;
    const COMPANY = /\b(google|alphabet|apple|microsoft|amazon|tesla|nvidia|meta platforms|netflix)\b/i;
    const PRICEY = /\b(price|worth|value|stock|share|forecast|predict|rise|fall|go up|go down|double|crash)\b/i;
    const ADVICE = /\b(should i (?:buy|sell|invest|trade|hold)|shall i (?:buy|sell)|buy|sell|invest|investing|investment|trade|trading|portfolio|financial advice|stock tip|worth buying|go long|go short|kaufen|verkaufen|anlegen)\b/i;
    const PERSONAL = /\b(my (email|phone|address|password|iban|salary)|home address|social security)\b/i;
    const PERSON_NAME = /\b[Ww]ho is [A-Z][a-z]+ [A-Z][a-z]+\b/;
    function norm(t) {
        return tokens(t).join(' ');
    }
    function isPublished(q, pack) {
        if (!pack)
            return false;
        const n = norm(q);
        return pack.questions.some((x) => n.indexOf(norm(x.text)) >= 0);
    }
    function guard(q, pack = null) {
        if (isPublished(q, pack))
            return { blocked: false, kind: '', text: '' };
        if (STOCK.test(q) || ADVICE.test(q) || (COMPANY.test(q) && PRICEY.test(q))) {
            return {
                blocked: true, kind: 'finance',
                text: 'I cannot help with stocks, funds, trading or what to buy or sell. This is a research ' +
                    'project, not advice of any kind, and it forecasts only the topics it publishes: ' +
                    'electricity, weather, Wikipedia attention, exchange rates and crypto thresholds.',
            };
        }
        if (PERSONAL.test(q) || PERSON_NAME.test(q)) {
            return {
                blocked: true, kind: 'personal',
                text: 'I do not answer questions about private persons or personal data, and I store nothing you type.',
            };
        }
        return { blocked: false, kind: '', text: '' };
    }
    // ---- Slots -------------------------------------------------------------------------------
    const DOMAIN_WORDS = {
        power: ['electricity', 'power', 'strom', 'mwh', 'energy', 'evening', 'day-ahead'],
        weather: ['weather', 'temperature', 'rain', 'wind', 'sunshine', 'wetter', 'degrees', 'snow'],
        attention: ['wikipedia', 'article', 'views', 'attention', 'pageviews'],
        markets: ['exchange', 'currency', 'currencies', 'eur', 'usd', 'dollar', 'euro', 'gbp', 'yen', 'chf', 'rate'],
        crypto: ['bitcoin', 'btc', 'ethereum', 'eth', 'crypto', 'coin', 'solana'],
    };
    const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
    const WEEKDAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
    function iso(d) {
        return d.toISOString().slice(0, 10);
    }
    function addDays(day, n) {
        const d = new Date(day + 'T00:00:00Z');
        d.setUTCDate(d.getUTCDate() + n);
        return iso(d);
    }
    function parseDate(q, today) {
        const s = q.toLowerCase();
        const m = s.match(/\b(20\d\d)-(\d\d)-(\d\d)\b/);
        if (m)
            return m[0];
        if (/\btomorrow\b|\bmorgen\b/.test(s))
            return addDays(today, 1);
        if (/\byesterday\b|\bgestern\b/.test(s))
            return addDays(today, -1);
        if (/\btoday\b|\bheute\b/.test(s))
            return today;
        const year = today.slice(0, 4);
        const dm = s.match(/\b(\d{1,2})(?:st|nd|rd|th)?[ .\-]*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/);
        const md = s.match(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[ .\-]*(\d{1,2})(?:st|nd|rd|th)?\b/);
        const hit = dm ? [dm[2], dm[1]] : md ? [md[1], md[2]] : null;
        if (hit) {
            const mm = String(MONTHS.indexOf(hit[0]) + 1).padStart(2, '0');
            return year + '-' + mm + '-' + hit[1].padStart(2, '0');
        }
        for (let i = 0; i < 7; i++) {
            if (s.indexOf(WEEKDAYS[i]) >= 0) {
                const t = new Date(today + 'T00:00:00Z').getUTCDay();
                return addDays(today, ((i - t + 7) % 7) || 7);
            }
        }
        return null;
    }
    function parseDomain(q) {
        const toks = tokens(q);
        let best = null;
        let bestN = 0;
        for (const d of Object.keys(DOMAIN_WORDS)) {
            let n = 0;
            for (const w of DOMAIN_WORDS[d])
                if (toks.indexOf(w) >= 0)
                    n++;
            if (n > bestN) {
                best = d;
                bestN = n;
            }
        }
        return best;
    }
    function parseForecaster(q, names) {
        const s = q.toLowerCase();
        const alias = [
            ['base rate', 'base_rate'], ['persistence', 'persistence'], ['same as last time', 'persistence'],
            ['langgraph', 'agent_graph'], ['agent', 'agent'], ['fine-tuned', 'llm_local_ft'],
            ['fine tuned', 'llm_local_ft'], ['open model', 'llm_local'], ['ml model', 'ml'],
            ['gradient', 'ml'], ['ensemble', 'ensemble'],
        ];
        for (const [w, id] of alias)
            if (s.indexOf(w) >= 0 && names[id] !== undefined)
                return id;
        return null;
    }
    function numbersIn(q) {
        const flat = q.replace(/\b\d{4}-\d\d-\d\d\b/g, ' ').replace(/\d{1,2}:\d\d/g, ' ')
            .replace(/(\d),(\d{3})/g, '$1$2');
        return (flat.match(/\d+(?:\.\d+)?/g) || []).map(Number);
    }
    // ---- Choice of the leading forecaster (a hypothesis from the routing study) ----------------
    function pct(p) {
        return Math.round(p * 100) + '%';
    }
    function choose(q, pack) {
        const ids = Object.keys(q.f);
        if (!ids.length)
            return { lead: null, why: 'No forecaster published a locked forecast for this question.' };
        const sel = pack.selector;
        if (sel) {
            // v2: the pre-registered selector decides (lab/prereg/selector-r1.md); ML leads unless it beat always-ML
            const cell = sel.cells[q.domain + '/' + q.template];
            if (sel.lead === 'selector' && cell) {
                const hit = cell.ranking.filter((r) => q.f[r.forecaster] !== undefined)[0];
                if (hit) {
                    return {
                        lead: hit.forecaster,
                        why: 'The trained selector picks ' + (pack.forecasters[hit.forecaster] || hit.forecaster) + ' for this kind of question (shrunk Brier ' +
                            hit.shrunk_brier.toFixed(4) + ' over ' + hit.n + ' forecasts' +
                            (cell.base_rate_brier !== null ? '; base rate ' + cell.base_rate_brier.toFixed(4) : '') + ').',
                    };
                }
            }
            else if (q.f['ml'] !== undefined) {
                return {
                    lead: 'ml',
                    why: 'The ML model leads: the trained selector did not beat always using it in the pre-registered test (H-SEL1: ' +
                        (sel.verdicts['H-SEL1'] || 'not run') + ').',
                };
            }
        }
        const ml = q.f['ml'];
        if (ml && Math.abs(ml[0] - 0.5) >= DECISIVE) {
            return { lead: 'ml', why: 'Easy case: the ML forecast is decisive (' + pct(ml[0]) + ', at least 15 points from 50%), so it leads.' };
        }
        const board = pack.boards.find((b) => b.kind === 'all' && b.domain === q.domain);
        if (board) {
            const rows = board.rows.filter((r) => r.n >= MIN_N && q.f[r.f] !== undefined)
                .sort((a, b) => a.brier - b.brier);
            if (rows.length) {
                const r = rows[0];
                return {
                    lead: r.f,
                    why: 'Hard case: no decisive ML forecast, so the forecaster with the best record on ' +
                        (pack.domains[q.domain] || q.domain) + ' leads (' + (pack.forecasters[r.f] || r.f) +
                        ', Brier ' + r.brier.toFixed(4) + ' over ' + r.n + ' questions).',
                };
            }
        }
        const base = q.f['base_rate'] !== undefined ? 'base_rate' : ids[0];
        return { lead: base, why: 'Hard case with too little track record on this topic: the base rate leads.' };
    }
    // ---- Estimates for any threshold (Part A, D1): the same formulas as arena.lab.estimates ----
    function lnGamma(x) {
        const c = [57.1562356658629235, -59.5979603554754912, 14.1360979747417471, -0.491913816097620199,
            0.339946499848118887e-4, 0.465236289270485756e-4, -0.983744753048795646e-4,
            0.158088703224912494e-3, -0.210264441724104883e-3, 0.217439618115212643e-3,
            -0.164318106536763890e-3, 0.844182239838527433e-4, -0.261908384015814087e-4,
            0.368991826595316234e-5];
        let y = x;
        let tmp = x + 5.24218750000000000;
        tmp = (x + 0.5) * Math.log(tmp) - tmp;
        let ser = 0.999999999999997092;
        for (let j = 0; j < 14; j++)
            ser += c[j] / ++y;
        return tmp + Math.log(2.5066282746310005 * ser / x);
    }
    // Regularised incomplete beta by Lentz's continued fraction (Numerical Recipes, betacf)
    function betacf(a, b, x) {
        const tiny = 1e-300;
        const qab = a + b;
        const qap = a + 1;
        const qam = a - 1;
        let c = 1;
        let d = 1 - qab * x / qap;
        if (Math.abs(d) < tiny)
            d = tiny;
        d = 1 / d;
        let h = d;
        for (let m = 1; m <= 400; m++) {
            const m2 = 2 * m;
            let aa = m * (b - m) * x / ((qam + m2) * (a + m2));
            d = 1 + aa * d;
            if (Math.abs(d) < tiny)
                d = tiny;
            c = 1 + aa / c;
            if (Math.abs(c) < tiny)
                c = tiny;
            d = 1 / d;
            h *= d * c;
            aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
            d = 1 + aa * d;
            if (Math.abs(d) < tiny)
                d = tiny;
            c = 1 + aa / c;
            if (Math.abs(c) < tiny)
                c = tiny;
            d = 1 / d;
            const del = d * c;
            h *= del;
            if (Math.abs(del - 1) < 1e-15)
                break;
        }
        return h;
    }
    function incBeta(x, a, b) {
        if (x <= 0)
            return 0;
        if (x >= 1)
            return 1;
        const bt = Math.exp(lnGamma(a + b) - lnGamma(a) - lnGamma(b) + a * Math.log(x) + b * Math.log(1 - x));
        return x < (a + 1) / (a + b + 2) ? bt * betacf(a, b, x) / a : 1 - bt * betacf(b, a, 1 - x) / b;
    }
    /** P(T > t) for a Student t with `dof` degrees of freedom. */
    function studentSf(t, dof) {
        const tail = 0.5 * incBeta(dof / (dof + t * t), dof / 2, 0.5);
        return t >= 0 ? tail : 1 - tail;
    }
    // Regularised upper incomplete gamma Q(a, x), used for erfc
    function gammaQ(a, x) {
        if (x <= 0)
            return 1;
        if (x < a + 1) {
            let ap = a;
            let sum = 1 / a;
            let del = sum;
            for (let n = 0; n < 500; n++) {
                ap += 1;
                del *= x / ap;
                sum += del;
                if (Math.abs(del) < Math.abs(sum) * 1e-16)
                    break;
            }
            return 1 - sum * Math.exp(-x + a * Math.log(x) - lnGamma(a));
        }
        const tiny = 1e-300;
        let b = x + 1 - a;
        let c = 1 / tiny;
        let d = 1 / b;
        let h = d;
        for (let i = 1; i < 500; i++) {
            const an = -i * (i - a);
            b += 2;
            d = an * d + b;
            if (Math.abs(d) < tiny)
                d = tiny;
            c = b + an / c;
            if (Math.abs(c) < tiny)
                c = tiny;
            d = 1 / d;
            const del = d * c;
            h *= del;
            if (Math.abs(del - 1) < 1e-16)
                break;
        }
        return Math.exp(-x + a * Math.log(x) - lnGamma(a)) * h;
    }
    /** P(Z > z) for a standard normal Z. */
    function normalSf(z) {
        const half = 0.5 * gammaQ(0.5, z * z / 2);
        return z >= 0 ? half : 1 - half;
    }
    function logit(p) {
        const c = Math.min(Math.max(p, 1e-4), 1 - 1e-4);
        return Math.log(c / (1 - c));
    }
    function cdfAt(levels, values, t) {
        const v = values.slice().sort((a, b) => a - b);
        if (t < v[0])
            return levels[0] / 2;
        if (t >= v[v.length - 1])
            return 1 - (1 - levels[levels.length - 1]) / 2;
        let i = 0;
        while (i < v.length - 2 && t >= v[i + 1])
            i++;
        const span = v[i + 1] - v[i];
        return span > 0 ? levels[i] + (levels[i + 1] - levels[i]) * (t - v[i]) / span : levels[i + 1];
    }
    function platt(raw, pl) {
        if (!pl)
            return raw;
        return 1 / (1 + Math.exp(-(pl.coef * logit(raw) + pl.intercept)));
    }
    /** P(quantity > x) for a published distribution. */
    function probAbove(d, x) {
        if (d.kind === 'normal')
            return normalSf((x - d.mean) / d.sd);
        if (d.kind === 'student_t_return') {
            return studentSf(Math.log(x / d.spot) / d.scale, d.dof);
        }
        if (d.kind === 'quantiles')
            return platt(1 - cdfAt(d.levels, d.values, x), d.platt);
        throw new Error('unknown distribution ' + d.kind);
    }
    /** P(quantity < x). */
    function probBelow(d, x) {
        if (d.kind === 'quantiles')
            return platt(cdfAt(d.levels, d.values, x), d.platt);
        return 1 - probAbove(d, x);
    }
    const GT = /\b(above|over|more than|greater than|higher than|exceed(?:s|ing)?|at least|warmer than|hotter than|at or above|beyond)\b/;
    const LT = /\b(below|under|less than|lower than|colder than|cooler than|fewer than|at most|beneath)\b/;
    const COIN_ALIAS = { btc: 'bitcoin', eth: 'ethereum', sol: 'solana', xrp: 'ripple' };
    function stripDates(q) {
        return q.replace(/\b\d{4}-\d\d-\d\d\b/g, ' ')
            .replace(/\b\d{1,2}(?:st|nd|rd|th)?[ .\-]*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/gi, ' ')
            .replace(/\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[ .\-]*\d{1,2}(?:st|nd|rd|th)?\b/gi, ' ');
    }
    /** The threshold a visitor typed: "95,000", "$95k", "1.2m", "6 degrees"; null if none. */
    function parseThreshold(q) {
        const flat = stripDates(q).replace(/(\d),(\d{3})/g, '$1$2').replace(/[$€£]/g, ' ');
        const after = flat.match(new RegExp('(?:' + GT.source.slice(2, -2) + '|' + LT.source.slice(2, -2) + ')\\s*(-?\\d+(?:\\.\\d+)?)\\s*([km])?\\b', 'i'));
        const any = after || flat.match(/(-?\d+(?:\.\d+)?)\s*([km])?\b/i);
        if (!any)
            return null;
        const raw = after ? after[after.length - 2] : any[1];
        const suffix = (after ? after[after.length - 1] : any[2]) || '';
        let v = Number(raw);
        if (/^k$/i.test(suffix))
            v *= 1e3;
        if (/^m$/i.test(suffix))
            v *= 1e6;
        return Number.isFinite(v) ? v : null;
    }
    function pickVariable(q, domain) {
        const s = q.toLowerCase();
        if (domain === 'power') {
            if (/\b(evening|abend)\b/.test(s))
                return 'evening';
            if (/\b(spread)\b/.test(s))
                return 'spread';
            if (/\b(max(?:imum)?|peak|highest)\b/.test(s))
                return 'max';
            if (/\b(min(?:imum)?|lowest|cheapest)\b/.test(s))
                return 'min';
            return 'mean';
        }
        if (domain === 'weather') {
            if (/\b(gusts?|wind|windy)\b/.test(s))
                return 'gust_max';
            if (/\b(frost|minimum|lowest|overnight|night)\b/.test(s))
                return 'tmin';
            return 'tmax';
        }
        if (domain === 'crypto')
            return 'price';
        if (domain === 'markets')
            return 'rate';
        return null;
    }
    function pickEntity(q, domain, pack) {
        const s = ' ' + q.toLowerCase().replace(/[^a-z0-9/ ]+/g, ' ').replace(/\s+/g, ' ') + ' ';
        let text = s;
        Object.keys(COIN_ALIAS).forEach((k) => { text = text.replace(new RegExp('\\b' + k + '\\b', 'g'), COIN_ALIAS[k]); });
        let best = null;
        let bestLen = 0;
        (pack.entities || []).forEach((e) => {
            if (e.domain !== domain || e.entity.indexOf('_vs_') >= 0)
                return;
            e.aliases.forEach((a) => {
                if (a.length > bestLen && text.indexOf(' ' + a + ' ') >= 0) {
                    best = e;
                    bestLen = a.length;
                }
            });
        });
        if (!best && domain === 'power')
            return (pack.entities || []).filter((e) => e.domain === 'power')[0] || null;
        return best;
    }
    function percent(p) {
        if (p > 0.99)
            return '>99%';
        if (p < 0.01)
            return '<1%';
        return Math.round(p * 100) + '%';
    }
    function fmtNum(x) {
        return Math.abs(x) >= 1000 ? x.toLocaleString('en-US', { maximumFractionDigits: 2 }) : String(Math.round(x * 10000) / 10000);
    }
    /** Steps from `from` to a later `to` (ISO days): calendar days, or weekdays for currencies; null otherwise. */
    function stepsAfter(from, to, weekdays) {
        const a = Date.parse(from + 'T00:00:00Z');
        const b = Date.parse(to + 'T00:00:00Z');
        if (!(b > a))
            return null;
        const wd = new Date(b).getUTCDay();
        if (weekdays && (wd === 0 || wd === 6))
            return null;
        let n = 0;
        for (let t = a; t < b;) {
            t += 86400000;
            const w = new Date(t).getUTCDay();
            if (!weekdays || (w !== 0 && w !== 6))
                n++;
        }
        return n;
    }
    function declineEstimate(text, why, sources = []) {
        return { tier: -1, kind: 'decline', text, why, sources, intent: 'estimate' };
    }
    /** An estimate for a typed threshold, or a specific refusal; null when this is not that kind of question. */
    function estimateReply(text, pack) {
        if (!pack.estimates || !pack.entities)
            return null;
        const s = text.toLowerCase();
        const cmp = GT.test(s) ? 'gt' : LT.test(s) ? 'lt' : null;
        const threshold = parseThreshold(text);
        const domain = parseDomain(text);
        if (!cmp || threshold === null || !domain)
            return null;
        const card = 'docs/lab/estimates-r1.md';
        if (domain === 'attention') {
            return declineEstimate('Wikipedia attention thresholds are answered only for the questions published each day: ask for one of those. No distribution is published for other thresholds.', 'Refused: no estimate model for attention thresholds.', [card]);
        }
        const ent = pickEntity(text, domain, pack);
        const variable = pickVariable(text, domain);
        if (!ent || !variable) {
            return declineEstimate('I can estimate thresholds only for the published ' + (pack.domains[domain] || domain) +
                ' entities. Name one that this site publishes questions about.', 'Refused: entity not in the published list.', [card]);
        }
        const day = parseDate(text, pack.built);
        const est = pack.estimates.filter((e) => e.domain === domain && e.entity === ent.entity && e.variable === variable)[0];
        if (!est) {
            return declineEstimate('This morning\'s model did not publish a distribution for ' + ent.entity + ' (' + variable +
                ') yet, so there is nothing to compute an estimate from. Estimates start after the first morning run that stores the distribution.', 'Refused: no published distribution for this quantity.', [card]);
        }
        const gate = (pack.estimate_gate || {})[domain];
        let d = est.dist;
        let lead = 0; // 0: the published day; otherwise steps from the spot (T435, horizon-r1)
        if (day !== null && day !== est.target) {
            const later = d.kind === 'student_t_return' ? stepsAfter(est.target, day, domain === 'markets') : null;
            if (later === null) {
                return declineEstimate('I only estimate for ' + est.target + ', the day of this morning\'s questions. Further ahead, no model of this project has a measured record.', 'Refused: only the next published day is estimated.', [card]);
            }
            const h0 = d.horizon_days || 1;
            lead = h0 + later;
            const verdict = ((pack.horizon_gate || {})[domain] || {})[String(lead)];
            if (gate === 'not met' || verdict !== 'met') {
                return declineEstimate('I only estimate for ' + est.target + ', the day of this morning\'s questions. ' + (day) + ' is ' + lead +
                    ' steps ahead, and the pre-registered check for that lead (horizon-r1) is ' + (verdict || 'not available') +
                    (gate === 'not met' ? ', and the next-day check for this topic was not met' : '') + '.', 'Refused: no measured record for this lead.', [card, 'docs/lab/horizon-r1.md']);
            }
            d = Object.assign({}, d, { scale: d.scale * Math.sqrt(lead / h0), horizon_days: lead });
        }
        if (gate === 'not met') {
            return declineEstimate('The estimates for ' + (pack.domains[domain] || domain) + ' are not calibrated well enough yet (pre-registered rule H-EST1), so I do not give one. The locked forecasts for this topic are on the site.', 'Refused: the calibration check of the estimate failed for this topic.', [card]);
        }
        const p = cmp === 'gt' ? probAbove(d, threshold) : probBelow(d, threshold);
        const when = lead > 0 && day !== null ? day : est.target;
        const word = cmp === 'gt' ? 'above' : 'below';
        const unit = est.unit ? ' ' + est.unit : '';
        const sel = pack.selector;
        const why = 'Estimate (not a locked forecast): computed in your browser from the distribution the ML model published for ' + est.target +
            '. ' + (lead > 0 ? 'The spread is scaled by the square root of the lead (' + lead + ' steps; backtest check horizon-r1 met). ' : '') + (sel ? 'Model route: the ML model; the selector test for thresholds (H-SEL3) was ' + (sel.verdicts['H-SEL3'] || 'not run') + '. ' : '') +
            (gate === 'met' ? 'Calibration check passed for this topic.' : 'Calibration for this topic is not yet measured.');
        return {
            tier: 0, kind: 'estimate', intent: 'estimate',
            text: 'About ' + percent(p) + ' that ' + ent.entity.replace(/_/g, ' ') + ' (' + variable + ') is ' + word + ' ' + fmtNum(threshold) + unit +
                ' on ' + when + '. ' + (pack.estimate_label || ''),
            why,
            head: ['Item', 'Value'],
            rows: [
                ['Estimate of YES', percent(p)], ['Quantity', ent.entity.replace(/_/g, ' ') + ', ' + variable],
                ['Threshold', word + ' ' + fmtNum(threshold) + unit], ['Day', when + (lead > 0 ? ' (' + lead + ' steps ahead)' : '')],
                ['Model', 'ML model, distribution of ' + est.batch + ' (' + d.kind + ')'],
                ['Locks', 'not a forecast of record; the day\'s questions lock ' + est.lock],
            ],
            sources: lead > 0 ? [card, 'docs/lab/horizon-r1.md', 'forecast meta.dist of ' + est.batch] : [card, 'forecast meta.dist of ' + est.batch],
        };
    }
    function matchQuestions(text, pack, today) {
        const qs = pack.questions;
        const bm = new BM25(qs.map((q) => q.title + ' ' + q.text + ' ' + q.entity + ' ' + q.domain));
        const sc = bm.scores(terms(text).join(' '));
        const day = parseDate(text, today);
        const dom = parseDomain(text);
        const isoAll = text.match(/\b20\d\d-\d\d-\d\d\b/g) || [];
        const nums = numbersIn(text).filter((n) => !(n >= 1900 && n <= 2100) && !(n >= 1 && n <= 31 && day !== null));
        const qnums = numbersIn(text).filter((n) => !(n >= 1 && n <= 31 && day !== null));
        const out = [];
        qs.forEach((q, i) => {
            let s = sc[i];
            let slots = 0;
            if (day && (q.target === day || isoAll.indexOf(q.target) >= 0)) {
                s += 2;
                slots++;
            }
            if (dom && q.domain === dom) {
                s += 1;
                slots++;
            }
            if (q.threshold !== null && nums.some((n) => Math.abs(n - q.threshold) < 1e-9)) {
                s += 2;
                slots++;
            }
            const want = terms(text);
            const have = new Set(terms(q.title + ' ' + q.text + ' ' + q.entity));
            const cov = want.length ? want.filter((t) => have.has(t)).length / want.length : 0;
            const own = numbersIn(q.title + ' ' + q.text);
            if (q.threshold !== null)
                own.push(q.threshold);
            const numberClash = qnums.some((n) => !own.some((o) => Math.abs(o - n) < 1e-9));
            const exact = !numberClash && cov >= 0.34 && (day !== null ? (q.target === day || isoAll.indexOf(q.target) >= 0) : true) && (dom !== null ? q.domain === dom : true) &&
                (slots >= 2 || cov >= 0.6) && s > 0;
            if (s > 0)
                out.push({ q, score: s, exact });
        });
        return out.sort((a, b) => b.score - a.score || (a.q.id < b.q.id ? -1 : 1));
    }
    function forecastRows(q, lead, pack) {
        const ids = Object.keys(q.f).sort((a, b) => (a === lead ? -1 : b === lead ? 1 : (pack.forecasters[a] || a).localeCompare(pack.forecasters[b] || b)));
        return ids.map((id) => {
            const [p, br] = q.f[id];
            return [(pack.forecasters[id] || id) + (id === lead ? ' (leads)' : ''), pct(p), br === null ? 'open' : br.toFixed(4)];
        });
    }
    function lookupReply(m, pack, wantResult) {
        const q = m[0].q;
        const ch = choose(q, pack);
        const state = q.state === 'resolved'
            ? 'It resolved ' + (q.outcome === 1 ? 'YES' : 'NO') + '.'
            : q.state === 'void' ? 'It was voided and does not count.' : 'It is still open (locks ' + q.lock + ').';
        const head = wantResult && q.state !== 'resolved'
            ? 'There is no result yet. ' + state : state;
        return {
            tier: 0, kind: 'lookup',
            text: q.text + ' ' + head + (ch.lead ? ' ' + ch.why : ''),
            why: 'Tier 0, lookup: a published question matched your words and date.',
            head: ['Forecaster', 'Locked forecast of YES', 'Brier'],
            rows: forecastRows(q, ch.lead, pack),
            sources: ['question ' + q.id],
        };
    }
    function nearestReply(m, pack) {
        const near = m.slice(0, 2).map((x) => x.q);
        const base = 'There is no locked forecast for that, and I do not make new ones.';
        if (!near.length) {
            return { tier: -1, kind: 'decline', text: base + ' No published question is close to it.', why: 'Declined: nothing matched.', sources: [] };
        }
        const rows = [];
        for (const q of near) {
            const ch = choose(q, pack);
            const lead = ch.lead && q.f[ch.lead] ? pack.forecasters[ch.lead] + ' ' + pct(q.f[ch.lead][0]) : 'no forecasts';
            rows.push([q.text, q.target, lead]);
        }
        return {
            tier: -1, kind: 'decline',
            text: base + ' The nearest published questions are below.',
            why: 'Declined: no exact match; showing the nearest published questions.',
            head: ['Question', 'Target day', 'Leading forecast'], rows,
            sources: near.map((q) => 'question ' + q.id),
        };
    }
    // ---- Boards ------------------------------------------------------------------------------
    function boardReply(text, pack) {
        const dom = parseDomain(text) || 'overall';
        const b = pack.boards.find((x) => x.kind === 'common' && x.domain === dom && x.rows.length) ||
            pack.boards.find((x) => x.kind === 'all' && x.domain === dom && x.rows.length);
        if (!b)
            return null;
        const rows = b.rows.slice().sort((x, y) => x.brier - y.brier)
            .map((r) => [pack.forecasters[r.f] || r.f, r.brier.toFixed(4), String(r.n), r.verdict]);
        return {
            tier: 0, kind: 'board',
            text: 'Brier score per forecaster' + (dom === 'overall' ? '' : ' on ' + (pack.domains[dom] || dom)) +
                ' (lower is better; ' + b.questions + ' questions over ' + b.days + ' days). ' + (b.label ? b.label + '. ' : '') +
                pack.status,
            why: 'Tier 0, lookup: the leaderboard of this site.',
            head: ['Forecaster', 'Brier', 'Questions', 'Against the base rate'], rows,
            sources: ['leaderboard.html'],
        };
    }
    // ---- Tier 1: documents -------------------------------------------------------------------
    function sentences(text) {
        const flat = text.replace(/[#>*`|]/g, ' ').replace(/\s+/g, ' ');
        return flat.split(/(?<=[.!?])\s+/).map((s) => s.trim()).filter((s) => s.length > 20);
    }
    function docsReply(text, pack) {
        const none = {
            tier: -1, kind: 'decline', text: 'That is not in the published documents, and I do not guess.',
            why: 'Declined: no document matched your question well enough.', sources: [],
        };
        if (!pack.docs.length)
            return none;
        const bm = new BM25(pack.docs.map((d) => d.heading + ' ' + d.text));
        const want = terms(text);
        const idx = order(bm.scores(want.join(' ')), 3);
        if (!idx.length || !want.length)
            return none;
        const cover = (d) => {
            const have = new Set(terms(d.heading + ' ' + d.text));
            return want.filter((t) => have.has(t)).length / want.length;
        };
        if (Math.max(...idx.map((i) => cover(pack.docs[i]))) < MIN_COVERAGE)
            return none;
        const scored = [];
        for (const i of idx) {
            const d = pack.docs[i];
            for (const s of sentences(d.text)) {
                const ov = terms(s).filter((t) => want.indexOf(t) >= 0).length;
                if (ov)
                    scored.push([ov, d.id, s]);
            }
        }
        scored.sort((a, b) => b[0] - a[0]);
        const top = scored.slice(0, 3);
        if (!top.length)
            return none;
        const ids = [];
        top.forEach((t) => { if (ids.indexOf(t[1]) < 0)
            ids.push(t[1]); });
        return {
            tier: 1, kind: 'docs',
            text: top.map((t) => t[2] + ' [' + t[1] + ']').join(' '),
            why: 'Tier 1, documents: no published question matched, so these are the best-matching sentences of the project documents (BM25).',
            sources: ids,
        };
    }
    // ---- Orchestrator ------------------------------------------------------------------------
    function answerRules(text, pack) {
        const q = text.trim();
        const g = guard(q, pack);
        if (g.blocked) {
            return { tier: -1, kind: 'refusal', text: g.text, why: 'Refused by the guard (' + g.kind + ').', sources: [] };
        }
        if (!q)
            return { tier: -1, kind: 'decline', text: 'Ask a question about the published forecasts or the methods.', why: 'Empty question.', sources: [] };
        const s = q.toLowerCase();
        const today = pack.built;
        if (/\b(official|rehearsal|status|record start)\b/.test(s) && !/\bforecast\b/.test(s)) {
            return { tier: 0, kind: 'status', text: pack.status, why: 'Tier 0, lookup: the status line of this site.', sources: ['status.html'] };
        }
        const boardAsk = /\b(leaderboard|winner|best forecaster|top forecaster|most accurate|ranking|ranked)\b/.test(s) ||
            /\bwho(?: is|'s)? (?:winning|best|ahead|leading)\b/.test(s) ||
            /\bwhich forecaster is (?:best|most accurate|leading)\b/.test(s) ||
            /\bshow\b.*\b(?:brier|scores?)\b/.test(s);
        if (boardAsk) {
            const b = boardReply(q, pack);
            if (b)
                return b;
        }
        const wantResult = /\b(result|resolved|outcome|turned out|happened|actual|was it|did it)\b/.test(s);
        const m = matchQuestions(q, pack, today);
        const fc = parseForecaster(q, pack.forecasters);
        const methodish = /\b(how|why|explain|method|what is|what are|leak|ledger|lock|calibrat|score|scoring)\b/.test(s);
        const strictMethod = /\b(how|why|explain|method|leak|ledger|calibrat|scoring|computed|defined)\b/.test(s);
        if (m.length && m[0].exact && !(methodish && fc && !parseDate(q, today))) {
            return lookupReply(m, pack, wantResult);
        }
        if (!(m.length && m[0].exact)) {
            const er = estimateReply(q, pack);
            if (er)
                return er;
        }
        const forecastish = /\b(forecast|predict|prediction|probability|chance|likely|will|expect|price)\b/.test(s);
        if ((forecastish || wantResult) && !strictMethod && (parseDate(q, today) || parseDomain(q)))
            return nearestReply(m, pack);
        if (methodish || fc) {
            const d = docsReply(q, pack);
            if (d.tier === 1)
                return d;
        }
        if (m.length && m[0].exact)
            return lookupReply(m, pack, wantResult);
        const d = docsReply(q, pack);
        if (d.tier === 1)
            return d;
        return nearestReply(m, pack);
    }
    // ---- Router: which path answers a typed question, and why (Part A, router-r1) -------------
    function classify(text, m) {
        const toks = tokens(text);
        const grams = toks.concat(toks.slice(1).map((t, i) => toks[i] + ' ' + t));
        const feat = {};
        grams.forEach((g) => {
            const i = m.vocab[g];
            if (i !== undefined)
                feat[i] = (feat[i] || 0) + 1;
        });
        let norm = 0;
        Object.keys(feat).forEach((k) => { const v = feat[Number(k)] * m.idf[Number(k)]; feat[Number(k)] = v; norm += v * v; });
        norm = Math.sqrt(norm) || 1;
        const logits = m.coef.map((row, c) => {
            let z = m.intercept[c];
            Object.keys(feat).forEach((k) => { z += row[Number(k)] * feat[Number(k)] / norm; });
            return z;
        });
        const top = Math.max.apply(null, logits);
        const ex = logits.map((z) => Math.exp(z - top));
        const sum = ex.reduce((a, b) => a + b, 0);
        let best = 0;
        ex.forEach((v, i) => { if (v > ex[best])
            best = i; });
        return { intent: m.labels[best], p: ex[best] / sum };
    }
    function intentOf(r) {
        if (r.intent)
            return r.intent;
        if (r.kind === 'refusal')
            return 'refuse';
        if (r.kind === 'status' || r.kind === 'board')
            return 'board';
        if (r.kind === 'lookup')
            return 'lookup';
        if (r.kind === 'docs')
            return 'docs';
        return r.rows && r.rows.length ? 'lookup' : 'decline';
    }
    /** Arm (a): the intent the rule pipeline reaches. */
    function routeRules(text, pack) {
        return intentOf(answerRules(text, pack));
    }
    /** Arm (b): the classifier, with the guard as a hard override. */
    function routeHybrid(text, pack) {
        const g = guard(text.trim(), pack);
        if (g.blocked)
            return { intent: 'refuse', by: 'guard override' };
        const m = pack.router && pack.router.model;
        if (!m)
            return { intent: routeRules(text, pack), by: 'rules' };
        const c = classify(text, m);
        return { intent: c.intent, by: 'classifier ' + Math.round(c.p * 100) + '%' };
    }
    function executeIntent(intent, text, pack) {
        const q = text.trim();
        const g = guard(q, pack);
        if (g.blocked)
            return { tier: -1, kind: 'refusal', text: g.text, why: 'Refused by the guard (' + g.kind + ').', sources: [] };
        if (intent === 'refuse') {
            return { tier: -1, kind: 'refusal', text: 'I do not answer that kind of question. This is a research project, not advice of any kind.', why: 'Refused by the router.', sources: [] };
        }
        if (intent === 'estimate') {
            const e = estimateReply(q, pack);
            if (e)
                return e;
            return { tier: -1, kind: 'decline', intent: 'estimate', text: 'I could not read a threshold, an entity and a day from that. Try: "Will Bitcoin be above 95,000 tomorrow?"', why: 'Declined: the estimate slots were incomplete.', sources: [] };
        }
        const today = pack.built;
        const m = matchQuestions(q, pack, today);
        if (intent === 'lookup')
            return m.length && m[0].exact ? lookupReply(m, pack, /\b(result|resolved|outcome)\b/i.test(q)) : nearestReply(m, pack);
        if (intent === 'board') {
            if (/\b(official|rehearsal|status|record start)\b/i.test(q))
                return { tier: 0, kind: 'status', text: pack.status, why: 'Tier 0, lookup: the status line of this site.', sources: ['status.html'] };
            return boardReply(q, pack) || docsReply(q, pack);
        }
        if (intent === 'docs')
            return docsReply(q, pack);
        return nearestReply(m, pack);
    }
    function modelRoute(pack) {
        const sel = pack.selector;
        if (!sel)
            return 'model route: fixed rule';
        return 'model route: ' + (sel.lead === 'selector' ? 'trained selector' : 'ML model (selector H-SEL1 ' + (sel.verdicts['H-SEL1'] || 'not run') + ')');
    }
    /** The answer with its route: intent, who decided, the slots read and the model route. */
    function answer(text, pack) {
        const useClassifier = !!(pack.router && pack.router.use === 'classifier' && pack.router.model);
        let reply;
        let by = 'rules';
        if (useClassifier) {
            const r = routeHybrid(text, pack);
            reply = executeIntent(r.intent, text, pack);
            by = r.by;
        }
        else {
            reply = answerRules(text, pack);
        }
        const slots = [];
        const dom = parseDomain(text);
        const day = parseDate(text, pack.built);
        const thr = parseThreshold(text);
        if (dom)
            slots.push('topic ' + dom);
        if (day)
            slots.push('day ' + day);
        if (thr !== null)
            slots.push('threshold ' + fmtNum(thr));
        reply.route = 'intent ' + intentOf(reply) + ' (' + by + ')' + (slots.length ? '; ' + slots.join(', ') : '') + '; ' + modelRoute(pack);
        return reply;
    }
    let rephraser = null;
    function factsOf(r) {
        return r.text + ' ' + (r.rows || []).map((x) => x.join(' ')).join(' ');
    }
    function numbersOf(t) {
        return (t.match(/\d+(?:\.\d+)?/g) || []).map(Number);
    }
    // The model's wording is used only if every number occurs in the facts and the guard passes it.
    function grounded(output, facts) {
        const have = numbersOf(facts);
        const bad = numbersOf(output).filter((n) => !have.some((h) => Math.abs(h - n) < 1e-9));
        const clean = output.trim().length > 0 && !guard(output).blocked;
        return { ok: bad.length === 0 && clean, bad };
    }
    const api = {
        tokens, terms, BM25, guard, parseDate, parseDomain, choose, answer, matchQuestions,
        grounded, factsOf, studentSf, normalSf, probAbove, probBelow, parseThreshold, estimateReply, stepsAfter,
        classify, routeRules, routeHybrid, answerRules, intentOf,
    };
    // ---- Page --------------------------------------------------------------------------------
    function el(tag, cls, text) {
        const e = document.createElement(tag);
        if (cls)
            e.className = cls;
        if (text !== undefined)
            e.textContent = text;
        return e;
    }
    function render(log, reply) {
        const box = el('div', 'ask-msg bot');
        box.appendChild(el('p', undefined, reply.text));
        if (reply.head && reply.rows) {
            const wrap = el('div', 'table-scroll');
            wrap.tabIndex = 0;
            wrap.setAttribute('role', 'region');
            wrap.setAttribute('aria-label', 'Answer table');
            const t = el('table');
            const tr = el('tr');
            reply.head.forEach((h) => { const th = el('th', undefined, h); th.scope = 'col'; tr.appendChild(th); });
            t.appendChild(el('thead')).appendChild(tr);
            const tb = el('tbody');
            reply.rows.forEach((r) => {
                const row = el('tr');
                r.forEach((c, i) => { row.appendChild(i === 0 ? Object.assign(el('th', undefined, c), { scope: 'row' }) : el('td', undefined, c)); });
                tb.appendChild(row);
            });
            t.appendChild(tb);
            wrap.appendChild(t);
            box.appendChild(wrap);
        }
        const tier = reply.kind === 'estimate' ? 'Estimate (not part of the record)' : reply.tier === 0 ? 'Tier 0 (lookup)' : reply.tier === 1 ? 'Tier 1 (documents)' : 'No answer';
        const meta = el('p', 'ask-meta', tier + '. ' + reply.why + (reply.sources.length ? ' Sources: ' + reply.sources.join(', ') + '.' : ''));
        box.appendChild(meta);
        if (reply.route)
            box.appendChild(el('p', 'ask-meta', 'Route: ' + reply.route + '.'));
        log.appendChild(box);
        log.scrollTop = log.scrollHeight;
        return box;
    }
    function addTier2(log, box, reply) {
        const facts = factsOf(reply);
        if (!rephraser)
            return;
        const note = el('p', 'ask-meta', 'Tier 2: the in-browser model is rewording this answer...');
        box.insertBefore(note, box.lastChild);
        rephraser(facts).then((out) => {
            const g = out === null ? null : grounded(out, facts);
            if (out !== null && g && g.ok) {
                note.className = '';
                note.textContent = 'In plain words (Tier 2, reworded by a model on your device; every number was checked against the facts above): ' + out;
            }
            else {
                note.textContent = 'Tier 2 wording rejected (' + (out === null ? 'no output' : 'a number or word not in the facts') + '); the answer above stands.';
            }
            log.scrollTop = log.scrollHeight;
        }).catch(() => { note.textContent = 'Tier 2 failed; the answer above stands.'; });
    }
    // The pack (several hundred KB) loads on first use, not with the page (T582): focus on the
    // box, an example or a question starts it, and the greeting comes just before the first answer.
    function init(load) {
        const log = document.getElementById('ask-log');
        const form = document.getElementById('ask-form');
        const input = document.getElementById('ask-input');
        const ex = document.getElementById('ask-examples');
        if (!log || !form || !input)
            return;
        let greeted = false;
        const ask = (text) => {
            ready().then((pack) => {
                if (!greeted) {
                    greeted = true;
                    render(log, { tier: -1, kind: 'decline', text: pack.disclaimer, why: 'Ready.', sources: [] });
                }
                const u = el('div', 'ask-msg user', text);
                log.appendChild(u);
                const reply = answer(text, pack);
                const box = render(log, reply);
                if (rephraser && reply.tier >= 0)
                    addTier2(log, box, reply);
            }).catch(() => {
                log.textContent = 'The chat data could not be loaded. The other pages of this site have the same information.';
            });
        };
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            const v = input.value.trim();
            if (v) {
                ask(v);
                input.value = '';
            }
        });
        form.addEventListener('focusin', () => { ready().catch(() => undefined); });
        const add = (t, front) => {
            if (!ex)
                return;
            const b = el('button', undefined, t);
            b.type = 'button';
            b.addEventListener('click', () => ask(t));
            if (front)
                ex.insertBefore(b, ex.firstChild);
            else
                ex.appendChild(b);
        };
        ['Who is winning the leaderboard?', 'What is the official status?', 'How is the Brier score computed?']
            .forEach((t) => { add(t, false); });
        let first = false;
        const more = (pack) => {
            const q = pack.questions.filter((x) => x.state === 'open')[0];
            if (q && !first) {
                first = true;
                add('What was forecast for: ' + q.title + '?', true);
            }
        };
        function ready() { return load().then((p) => { more(p); return p; }); }
    }
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = api;
        return;
    }
    if (typeof document === 'undefined')
        return;
    window.ArenaChat = {
        setRephraser: (r) => { rephraser = r; },
    };
    let pack = null;
    const load = () => {
        if (!pack)
            pack = fetch('chat/pack.json').then((r) => r.json());
        return pack;
    };
    const start = () => { init(load); };
    if (document.readyState === 'loading')
        document.addEventListener('DOMContentLoaded', start);
    else
        start();
})();
