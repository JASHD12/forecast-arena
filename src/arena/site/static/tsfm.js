"use strict";
// Forward pass of our own small day-patch transformer (tsfm-own-r1) in plain TypeScript.
// No framework, no WebAssembly, no third-party file: the weights are two files of this site.
// Python reference: src/arena/lab/tsfm/model.py (checked to 1e-4 by tests/unit/test_tsfm_parity.py).
// Source of src/arena/site/static/tsfm.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
    const PATCH = 24;
    const LEVELS = [0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98];
    function parse(manifest, buf) {
        const w = {};
        let off = 0;
        for (const t of manifest.tensors) {
            const n = t.shape.reduce((a, b) => a * b, 1);
            w[t.name] = new Float32Array(buf, off, n);
            off += 4 * n;
        }
        return { depth: manifest.depth, width: manifest.width, w };
    }
    // erf to better than 1e-9 (series for small |x|, continued fraction for large |x|)
    function erf(x) {
        const ax = Math.abs(x);
        let r;
        if (ax < 2.5) {
            let term = ax, sum = ax;
            for (let n = 1; n < 60; n++) {
                term *= -ax * ax / n;
                sum += term / (2 * n + 1);
            }
            r = (2 / Math.sqrt(Math.PI)) * sum;
        }
        else {
            let f = 0;
            for (let k = 60; k >= 1; k--)
                f = k / 2 / (ax + f);
            r = 1 - Math.exp(-ax * ax) / (Math.sqrt(Math.PI) * (ax + f));
        }
        return x < 0 ? -r : r;
    }
    const gelu = (x) => 0.5 * x * (1 + erf(x / Math.SQRT2));
    // out[t][j] = sum_i x[t][i] * W[j][i] + b[j]   (torch Linear: W is (out, in))
    function linear(x, W, b, nIn, nOut) {
        return x.map((row) => {
            const o = new Array(nOut);
            for (let j = 0; j < nOut; j++) {
                let s = b[j];
                const base = j * nIn;
                for (let i = 0; i < nIn; i++)
                    s += row[i] * W[base + i];
                o[j] = s;
            }
            return o;
        });
    }
    function layerNorm(x, g, b) {
        return x.map((row) => {
            const n = row.length;
            let mu = 0;
            for (const v of row)
                mu += v;
            mu /= n;
            let va = 0;
            for (const v of row)
                va += (v - mu) * (v - mu);
            va /= n;
            const inv = 1 / Math.sqrt(va + 1e-5);
            return row.map((v, i) => (v - mu) * inv * g[i] + b[i]);
        });
    }
    function attention(m, p, x) {
        const c = m.width, heads = m.depth, hd = c / heads, t = x.length;
        const qkv = linear(x, m.w[p + '.qkv.weight'], m.w[p + '.qkv.bias'], c, 3 * c);
        const y = x.map(() => new Array(c).fill(0));
        for (let h = 0; h < heads; h++) {
            for (let i = 0; i < t; i++) {
                const scores = [];
                let mx = -Infinity;
                for (let j = 0; j <= i; j++) {
                    let s = 0;
                    for (let k = 0; k < hd; k++)
                        s += qkv[i][h * hd + k] * qkv[j][c + h * hd + k];
                    s /= Math.sqrt(hd);
                    scores.push(s);
                    if (s > mx)
                        mx = s;
                }
                let z = 0;
                const e = scores.map((s) => { const v = Math.exp(s - mx); z += v; return v; });
                for (let j = 0; j <= i; j++) {
                    const a = e[j] / z;
                    for (let k = 0; k < hd; k++)
                        y[i][h * hd + k] += a * qkv[j][2 * c + h * hd + k];
                }
            }
        }
        return linear(y, m.w[p + '.proj.weight'], m.w[p + '.proj.bias'], c, c);
    }
    // x: n days of 24 hourly prices; cal: [weekday, month - 1, holiday] of the day each row predicts.
    // Returns the (24 x 13) quantiles of the day after the last row, EUR/MWh, sorted per hour.
    function forecast(m, x, cal) {
        const c = m.width, t = x.length;
        const mu = [], sd = [];
        let s1 = 0, s2 = 0;
        for (let i = 0; i < t; i++) {
            for (const v of x[i]) {
                s1 += v;
                s2 += v * v;
            }
            const n = (i + 1) * PATCH;
            const mean = s1 / n;
            mu.push(mean);
            sd.push(Math.max(Math.sqrt(Math.max(s2 / n - mean * mean, 0)), 1));
        }
        const z = x.map((row, i) => row.map((v) => (v - mu[i]) / sd[i]));
        let h = linear(z, m.w['embed.weight'], m.w['embed.bias'], PATCH, c);
        h = h.map((row, i) => row.map((v, k) => v + m.w['pos.weight'][i * c + k]
            + m.w['weekday.weight'][cal[i][0] * c + k] + m.w['month.weight'][cal[i][1] * c + k]
            + m.w['holiday.weight'][cal[i][2] * c + k]));
        for (let b = 0; b < m.depth; b++) {
            const p = 'blocks.' + b;
            const a = attention(m, p + '.attn', layerNorm(h, m.w[p + '.ln1.weight'], m.w[p + '.ln1.bias']));
            h = h.map((row, i) => row.map((v, k) => v + a[i][k]));
            const u = layerNorm(h, m.w[p + '.ln2.weight'], m.w[p + '.ln2.bias']);
            const hid = linear(u, m.w[p + '.mlp.0.weight'], m.w[p + '.mlp.0.bias'], c, 4 * c).map((r) => r.map(gelu));
            const o = linear(hid, m.w[p + '.mlp.2.weight'], m.w[p + '.mlp.2.bias'], 4 * c, c);
            h = h.map((row, i) => row.map((v, k) => v + o[i][k]));
        }
        const last = layerNorm([h[t - 1]], m.w['ln.weight'], m.w['ln.bias']);
        const raw = linear(last, m.w['head.weight'], m.w['head.bias'], c, PATCH * LEVELS.length)[0];
        const out = [];
        for (let hour = 0; hour < PATCH; hour++) {
            const q = raw.slice(hour * LEVELS.length, (hour + 1) * LEVELS.length)
                .map((v) => v * sd[t - 1] + mu[t - 1]);
            q.sort((a, b) => a - b);
            out.push(q);
        }
        return out;
    }
    // mean and a normal-equivalent sigma per hour, as arena.decision.value.mean_and_sigma
    function meanAndSigma(q) {
        const edges = [0];
        for (let i = 0; i + 1 < LEVELS.length; i++)
            edges.push((LEVELS[i] + LEVELS[i + 1]) / 2);
        edges.push(1);
        const wts = LEVELS.map((_, i) => edges[i + 1] - edges[i]);
        return {
            mean: q.map((row) => row.reduce((s, v, i) => s + v * wts[i], 0)),
            sigma: q.map((row) => (row[10] - row[2]) / 2.5631),
        };
    }
    // what-if: the last `last` context days scaled and shifted (arena.lab.tsfm.evaluate.what_if)
    function perturb(x, last, shift, scale) {
        const n = x.length;
        return x.map((row, i) => (i >= n - last ? row.map((v) => v * scale + shift) : row.slice()));
    }
    const api = { parse, forecast, meanAndSigma, erf, perturb };
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = api;
        return;
    }
    window.arenaTsfm = api;
})();
