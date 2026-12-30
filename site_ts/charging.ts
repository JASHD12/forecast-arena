// Euro-value demo (decision-value-r1): schedule an EV charge or a heat-pump block on forecast
// prices and see what each plan costs at the actual prices. One self-hosted file, no
// dependencies, no storage, no network beyond the site's own data file. Source of
// src/arena/site/static/charging.js: edit this file and run `make site-ts`.
// The pure scheduling functions mirror arena.decision.schedule_reference and are exported for
// the Node parity test (module.exports).

(function (): void {
  'use strict';

  interface Day {
    day: string; actual: number[]; yesterday: number[]; q10: number[]; q50: number[];
    q90: number[]; mean: number[]; sigma: number[];
  }
  interface Data { label: string; kappas: Record<string, number>; days: Day[]; }
  interface Scenario {
    kind: 'ev' | 'heatpump'; powerKw: number; energyKwh: number; start: number; end: number;
    blockHours: number;
  }
  type Policy = 'arrival' | 'yesterday' | 'forecast' | 'perfect';

  function cheapestHours(prices: number[], need: number, power: number, start: number, end: number): number[] {
    if (need > power * (end - start) + 1e-9) throw new Error('the window cannot deliver the requested energy');
    const plan = prices.map(() => 0);
    let left = need;
    const order: number[] = [];
    for (let h = start; h < end; h++) order.push(h);
    order.sort((a, b) => (prices[a] - prices[b]) || (a - b));
    for (const h of order) {
      if (left <= 1e-12) break;
      const take = Math.min(power, left);
      plan[h] = take;
      left -= take;
    }
    return plan;
  }

  function earliestHours(n: number, need: number, power: number, start: number, end: number): number[] {
    if (need > power * (end - start) + 1e-9) throw new Error('the window cannot deliver the requested energy');
    const plan: number[] = [];
    for (let i = 0; i < n; i++) plan.push(0);
    let left = need;
    for (let h = start; h < end; h++) {
      if (left <= 1e-12) break;
      plan[h] = Math.min(power, left);
      left -= plan[h];
    }
    return plan;
  }

  function cheapestBlock(prices: number[], length: number, power: number, start: number, end: number): number[] {
    if (length <= 0 || end - start < length) throw new Error('invalid block');
    let best = start;
    let bestSum = Infinity;
    for (let s = start; s <= end - length; s++) {
      let sum = 0;
      for (let h = s; h < s + length; h++) sum += prices[h];
      if (sum < bestSum) { bestSum = sum; best = s; }
    }
    const plan = prices.map(() => 0);
    for (let h = best; h < best + length; h++) plan[h] = power;
    return plan;
  }

  function planCost(plan: number[], prices: number[]): number {
    let s = 0;
    for (let i = 0; i < plan.length; i++) s += plan[i] * prices[i];
    return s / 1000;
  }

  function planFor(sc: Scenario, policy: Policy, d: Day, kappa: number): number[] {
    const n = d.actual.length;
    if (policy === 'arrival') {
      return sc.kind === 'ev'
        ? earliestHours(n, sc.energyKwh, sc.powerKw, sc.start, sc.end)
        : cheapestBlock(d.actual.map((_, i) => i), sc.blockHours, sc.powerKw, sc.start, sc.start + sc.blockHours);
    }
    const believed = policy === 'yesterday' ? d.yesterday
      : policy === 'perfect' ? d.actual
        : d.mean.map((m, i) => m + kappa * d.sigma[i]);
    return sc.kind === 'ev'
      ? cheapestHours(believed, sc.energyKwh, sc.powerKw, sc.start, sc.end)
      : cheapestBlock(believed, sc.blockHours, sc.powerKw, sc.start, sc.end);
  }

  function dayCosts(sc: Scenario, d: Day, kappa: number): Record<Policy, number> {
    const out = {} as Record<Policy, number>;
    for (const p of ['arrival', 'yesterday', 'forecast', 'perfect'] as Policy[]) {
      out[p] = planCost(planFor(sc, p, d, kappa), d.actual);
    }
    return out;
  }

  function yearly(sc: Scenario, days: Day[], kappa: number): Record<Policy, number> {
    const tot: Record<Policy, number> = { arrival: 0, yesterday: 0, forecast: 0, perfect: 0 };
    for (const d of days) {
      const c = dayCosts(sc, d, kappa);
      for (const p of Object.keys(tot) as Policy[]) tot[p] += c[p];
    }
    const out = {} as Record<Policy, number>;
    for (const p of Object.keys(tot) as Policy[]) out[p] = (tot[p] / days.length) * 365;
    return out;
  }

  if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
    module.exports = { cheapestHours, earliestHours, cheapestBlock, planCost, dayCosts, yearly };
    return;
  }

  (window as unknown as { arenaCharging: unknown }).arenaCharging = { cheapestHours, planCost };

  const NAMES: Record<Policy, string> = {
    arrival: 'No price information', yesterday: "Yesterday's prices", forecast: 'Forecast (this project)',
    perfect: 'Perfect foresight (not achievable)',
  };
  const eur = (x: number): string => x.toFixed(2).replace('-', '−') + ' EUR';

  function init(data: Data): void {
    const $ = (id: string): HTMLInputElement => document.getElementById(id) as HTMLInputElement;
    const root = document.getElementById('value-app');
    if (!root) return;
    const idx = $('v-day');
    idx.max = String(data.days.length - 1);
    idx.value = String(Math.floor(data.days.length / 2));
    const kind = (): 'ev' | 'heatpump' => ($('v-kind') as unknown as HTMLSelectElement).value as 'ev' | 'heatpump';
    const scenario = (): Scenario => kind() === 'ev'
      ? { kind: 'ev', powerKw: +$('v-kw').value, energyKwh: +$('v-kwh').value, start: 0, end: +$('v-end').value, blockHours: 0 }
      : { kind: 'heatpump', powerKw: +$('v-kw').value, energyKwh: 0, start: 8, end: 17, blockHours: 3 };

    function chart(d: Day, sc: Scenario, kappa: number): string {
      const w = 640, h = 276, l = 44, r = 10, t = 12, b = 58;
      const all = d.q10.concat(d.q90, d.actual, d.yesterday);
      const lo = Math.min(...all), hi = Math.max(...all);
      const x = (i: number): number => l + ((w - l - r) * i) / 23;
      const y = (v: number): number => t + (h - t - b) * (1 - (v - lo) / (hi - lo || 1));
      const line = (a: number[]): string => a.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join('');
      const band = d.q90.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join('')
        + d.q10.map((_, i) => 'L' + x(23 - i).toFixed(1) + ' ' + y(d.q10[23 - i]).toFixed(1)).join('') + 'Z';
      const marks = (p: Policy, dy: number, cls: string): string => planFor(sc, p, d, kappa)
        .map((k, i) => (k > 0 ? `<rect class="${cls}" x="${(x(i) - 5).toFixed(1)}" y="${h - b + dy}" width="10" height="6"/>` : '')).join('');
      let ticks = '';
      for (let i = 0; i < 24; i += 3) ticks += `<text class="tick" x="${x(i).toFixed(1)}" y="${h - b + 18}" text-anchor="middle">${i}</text>`;
      ticks += `<text class="tick" x="${l - 4}" y="${y(hi).toFixed(1)}" text-anchor="end">${Math.round(hi)}</text>`
        + `<text class="tick" x="${l - 4}" y="${y(lo).toFixed(1)}" text-anchor="end">${Math.round(lo)}</text>`;
      return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-labelledby="v-t v-d" class="value-chart">`
        + '<title id="v-t">Hourly day-ahead prices of the chosen day</title>'
        + '<desc id="v-d">The forecast range from the 10th to the 90th percentile, the median forecast, yesterday\'s prices and the actual prices, in EUR per MWh by hour of the day. The hours each plan charges are marked below the axis; the costs are in the table.</desc>'
        + `<path class="band" d="${band}"/><path class="l-yest" d="${line(d.yesterday)}"/>`
        + `<path class="l-med" d="${line(d.q50)}"/><path class="l-act" d="${line(d.actual)}"/>`
        + `${marks('yesterday', 28, 'm-yest')}${marks('forecast', 37, 'm-fc')}${marks('perfect', 46, 'm-orc')}${ticks}</svg>`;
    }

    function update(): void {
      const sc = scenario();
      const kappa = +$('v-kappa').value;
      const d = data.days[+idx.value];
      $('v-kappa-out').textContent = kappa.toFixed(2);
      $('v-day-out').textContent = d.day;
      document.getElementById('v-chart')!.innerHTML = chart(d, sc, kappa);
      const c = dayCosts(sc, d, kappa);
      const y = yearly(sc, data.days, kappa);
      const rows = (['arrival', 'yesterday', 'forecast', 'perfect'] as Policy[]).map((p) =>
        `<tr><th scope="row">${NAMES[p]}</th><td>${eur(c[p])}</td><td>${eur(y.arrival - y[p])}</td></tr>`).join('');
      document.getElementById('v-table')!.innerHTML = rows;
      document.getElementById('v-n')!.textContent = String(data.days.length);
    }
    $('v-kind').addEventListener('input', () => {
      const ev = kind() === 'ev';
      $('v-kw').value = ev ? '11' : '2';  // device defaults of the registered scenarios
      for (const id of ['v-kwh', 'v-end']) $(id).disabled = !ev;
    });
    for (const id of ['v-day', 'v-kind', 'v-kw', 'v-kwh', 'v-end', 'v-kappa']) $(id).addEventListener('input', update);
    update();
  }

  const start = (): void => {
    const app = document.getElementById('value-app');
    const src = app?.getAttribute('data-src');
    if (!app || !src) return;
    // the file has every day of the replay (about 390 KB), so it loads when its section is near (T619)
    const near = new IntersectionObserver((seen) => {
      if (!seen.some((e) => e.isIntersecting)) return;
      near.disconnect();
      fetch(src).then((r) => r.json()).then((p: Data) => { init(p); }).catch(() => {
        const m = document.getElementById('value-error');
        if (m) m.hidden = false;
        app.hidden = true;
      });
    }, { rootMargin: '600px' });
    near.observe(app.previousElementSibling || (app.parentElement as HTMLElement));
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
