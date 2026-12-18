// Ask the Arena, opt-in cloud answer (T469): sends the typed question to the Ask API (an EU Amazon
// Bedrock model that rewords published facts) only after the visitor ticks the consent box and
// clicks the button. Not loaded at all unless the site was built with an Ask API address (the owner
// decides, H68 and H69). Source of src/arena/site/static/chat-cloud.js: edit this file and run
// `make site-ts`.
(function (): void {
  'use strict';
  if (typeof document === 'undefined') return;
  const box = document.getElementById('ask-cloud');
  const consent = document.getElementById('ask-cloud-consent') as HTMLInputElement | null;
  const send = document.getElementById('ask-cloud-send') as HTMLButtonElement | null;
  const status = document.getElementById('ask-cloud-status');
  const input = document.getElementById('ask-input') as HTMLInputElement | null;
  const log = document.getElementById('ask-log');
  const endpoint = box ? box.getAttribute('data-endpoint') : null;
  if (!box || !consent || !send || !status || !input || !log || !endpoint) return;

  interface Answer { answer?: string; label?: string; error?: string; tier?: string }

  function message(cls: string, text: string): HTMLElement {
    const m = document.createElement('div');
    m.className = 'ask-msg ' + cls;
    const p = document.createElement('p');
    p.textContent = text; // textContent only: the reply is never parsed as HTML
    m.appendChild(p);
    (log as HTMLElement).appendChild(m);
    return m;
  }

  consent.addEventListener('change', () => { send.disabled = !consent.checked; });
  send.addEventListener('click', () => {
    const question = input.value.trim();
    if (!consent.checked || !question) {
      status.textContent = 'Tick the box and type a question first.';
      return;
    }
    send.disabled = true;
    status.textContent = 'Asking...';
    message('user', question);
    fetch(endpoint, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ question, consent: true }),
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
    })
      .then((r) => r.json() as Promise<Answer>)
      .then((a) => {
        const m = message('bot', a.answer || a.error || 'No answer.');
        if (a.label) {
          const n = document.createElement('p');
          n.className = 'ask-meta';
          n.textContent = a.label;
          m.appendChild(n);
        }
        status.textContent = '';
      })
      .catch(() => { status.textContent = 'The cloud answer is not available right now; the in-browser chat still works.'; })
      .then(() => { send.disabled = !consent.checked; });
  });
})();
