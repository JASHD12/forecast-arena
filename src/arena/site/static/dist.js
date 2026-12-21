"use strict";
// Probabilities from a published forecast distribution, for any threshold (T432): the same formulas
// as arena.lab.estimates. Shared by Ask the Arena (chat.ts) and the what-if section of the question
// pages (T626), so both always agree. No page access, no network. Source of
// src/arena/site/static/dist.js: edit this file and run `make site-ts`.
(function () {
    'use strict';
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
    const api = { studentSf, normalSf, probAbove, probBelow };
    if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
        module.exports = api;
        return;
    }
    window.arenaDist = api;
})();
