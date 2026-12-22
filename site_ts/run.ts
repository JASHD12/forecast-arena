// Steps through a recorded agent run (T625): play, pause, next. The page shows every step without
// this script. Source of src/arena/site/static/run.js: edit this file and run `make site-ts`.
(function (): void {
  'use strict';

  /** The step shown after a press on "Next": from the full view (-1) or the last step it starts over. */
  function following(at: number, n: number): number { return at + 1 >= n ? 0 : at + 1; }

  if (typeof module !== 'undefined' && module && typeof document === 'undefined') {
    module.exports = { following };
    return;
  }

  const SPEED_MS = 1400;  // a fixed pace, not the recorded one: a step can take a minute

  function start(run: HTMLElement): void {
    const steps = Array.from(run.querySelectorAll<HTMLElement>('.run-step'));
    const play = run.querySelector<HTMLButtonElement>('.run-play');
    const next = run.querySelector<HTMLButtonElement>('.run-next');
    const status = run.querySelector<HTMLElement>('.run-status');
    if (!play || !next || !status || !steps.length) return;
    let at = -1; let timer = 0;

    const show = (i: number): void => {
      at = i;
      // later steps stay in place and only fade, so nothing moves
      steps.forEach((s, k) => { s.classList.toggle('run-later', k > i); s.classList.toggle('run-now', k === i); });
      status.textContent = 'Step ' + (i + 1) + ' of ' + steps.length;
    };
    const stop = (): void => { window.clearInterval(timer); timer = 0; play.textContent = 'Play'; };
    play.hidden = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    play.addEventListener('click', () => {
      if (timer) { stop(); return; }
      show(following(at, steps.length));
      play.textContent = 'Pause';
      timer = window.setInterval(() => { if (at + 1 >= steps.length) stop(); else show(at + 1); }, SPEED_MS);
    });
    next.addEventListener('click', () => { stop(); show(following(at, steps.length)); });
  }

  document.addEventListener('DOMContentLoaded', () => { document.querySelectorAll<HTMLElement>('[data-run]').forEach(start); });
})();
