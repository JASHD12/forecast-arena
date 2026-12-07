// Page script for "Forecast with our own transformer" on value.html: loads the weights and the
// price history from this site on a click, forecasts the chosen day in the browser and draws it.
// Nothing is sent anywhere and nothing is stored. Source of src/arena/site/static/tsfm-demo.js.

(function (): void {
  'use strict';

  interface Hist { n_in: number; days: Record<string, number[]>; calendar: Record<string, number[]>; }
  interface Api {
    parse(m: unknown, b: ArrayBuffer): unknown;
    forecast(m: unknown, x: number[][], cal: number[][]): number[][];
    meanAndSigma(q: number[][]): { mean: number[]; sigma: number[] };
    perturb(x: number[][], last: number, shift: number, scale: number): number[][];
  }
  interface Charging { cheapestHours(p: number[], need: number, power: number, a: number, b: number): number[];
    planCost(plan: number[], prices: number[]): number; }

  const iso = (d: Date): string => d.toISOString().slice(0, 10);
  const shift = (day: string, k: number): string => {
    const d = new Date(day + 'T12:00:00Z');
    d.setUTCDate(d.getUTCDate() + k);
    return iso(d);
  };

  function context(h: Hist, day: string): { x: number[][]; cal: number[][] } | null {
    const x: number[][] = [], cal: number[][] = [];
    for (let i = h.n_in; i >= 1; i--) {
      const d = shift(day, -i);
      const next = shift(day, -i + 1);
      if (!h.days[d] || !h.calendar[next]) return null;
      x.push(h.days[d]);
      cal.push(h.calendar[next]);
    }
    return h.days[day] ? { x, cal } : null;
  }

  function chart(actual: number[], q: number[][]): string {
    const w = 640, ht = 240, l = 44, r = 10, t = 12, b = 28;
    const lo = Math.min(...actual, ...q.map((v) => v[2])), hi = Math.max(...actual, ...q.map((v) => v[10]));
    const x = (i: number): number => l + ((w - l - r) * i) / 23;
    const y = (v: number): number => t + (ht - t - b) * (1 - (v - lo) / (hi - lo || 1));
    const line = (a: number[]): string => a.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join('');
    const up = q.map((v) => v[10]), dn = q.map((v) => v[2]);
    const band = up.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join('')
      + dn.map((_, i) => 'L' + x(23 - i).toFixed(1) + ' ' + y(dn[23 - i]).toFixed(1)).join('') + 'Z';
    let ticks = '';
    for (let i = 0; i < 24; i += 3) ticks += `<text class="tick" x="${x(i).toFixed(1)}" y="${ht - 4}" text-anchor="middle">${i}</text>`;
    return `<svg viewBox="0 0 ${w} ${ht}" role="img" aria-labelledby="ts-t ts-d" class="value-chart">`
      + '<title id="ts-t">Transformer forecast of the chosen day</title>'
      + '<desc id="ts-d">The 10th to 90th percentile range and the median of our own transformer, and the actual hourly prices, in EUR per MWh by hour of the day.</desc>'
      + `<path class="band" d="${band}"/><path class="l-med" d="${line(q.map((v) => v[6]))}"/>`
      + `<path class="l-act" d="${line(actual)}"/>${ticks}</svg>`;
  }

  function init(api: Api, model: unknown, h: Hist): void {
    const charging = (window as unknown as { arenaCharging?: Charging }).arenaCharging;
    const slider = document.getElementById('ts-day') as HTMLInputElement;
    const days = Object.keys(h.days).filter((d) => d >= '2025-11-01' && context(h, d) !== null).sort();
    slider.max = String(days.length - 1);
    slider.value = String(Math.floor(days.length / 2));
    const show = (): void => {
      const day = days[+slider.value];
      const c = context(h, day)!;
      const shiftIn = document.getElementById('ts-shift') as HTMLInputElement;
      const scaleIn = document.getElementById('ts-scale') as HTMLInputElement;
      const lastIn = document.getElementById('ts-last') as HTMLInputElement;
      document.getElementById('ts-shift-out')!.textContent = shiftIn.value;
      document.getElementById('ts-scale-out')!.textContent = scaleIn.value;
      document.getElementById('ts-last-out')!.textContent = lastIn.value;
      const x = api.perturb(c.x, +lastIn.value, +shiftIn.value, +scaleIn.value);
      const q = api.forecast(model, x, c.cal);
      const actual = h.days[day];
      document.getElementById('ts-day-out')!.textContent = day;
      document.getElementById('ts-chart')!.innerHTML = chart(actual, q);
      const tau = [0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98];
      let pin = 0;
      for (let i = 0; i < 24; i++) for (let j = 0; j < 13; j++) {
        const d = actual[i] - q[i][j];
        pin += Math.max(tau[j] * d, (tau[j] - 1) * d);
      }
      let note = `Pinball loss of this day: ${(pin / (24 * 13)).toFixed(2)} EUR/MWh.`;
      if (charging) {
        const ms = api.meanAndSigma(q);
        const plan = charging.cheapestHours(ms.mean, 20, 11, 0, 7);
        const best = charging.cheapestHours(actual, 20, 11, 0, 7);
        note += ` A car that must charge 20 kWh (11 kW) before 07:00 and plans on this forecast pays ${charging.planCost(plan, actual).toFixed(2)} EUR for the energy, `
          + `against ${charging.planCost(best, actual).toFixed(2)} EUR with perfect foresight.`;
      }
      document.getElementById('ts-note')!.textContent = note;
    };
    slider.addEventListener('input', show);
    for (const id of ['ts-shift', 'ts-scale', 'ts-last']) document.getElementById(id)!.addEventListener('input', show);
    document.getElementById('ts-panel')!.hidden = false;
    show();
  }

  const root = document.getElementById('tsfm-app');
  const api = (window as unknown as { arenaTsfm?: Api }).arenaTsfm;
  if (!root || !api) return;
  root.hidden = false;
  const btn = document.getElementById('ts-load') as HTMLButtonElement;
  btn.addEventListener('click', () => {
    btn.disabled = true;
    btn.textContent = 'Loading…';
    const get = (a: string): string => root.getAttribute(a) || '';
    Promise.all([fetch(get('data-manifest')).then((r) => r.json()), fetch(get('data-weights')).then((r) => r.arrayBuffer()),
      fetch(get('data-history')).then((r) => r.json())]).then(([m, buf, h]) => {
      init(api, api.parse(m, buf), h as Hist);
      btn.hidden = true;
    }).catch(() => { btn.textContent = 'The files could not be loaded'; });
  });
})();
