// A small local web server for the browser checks: pages opened from file:// cannot fetch data.
const fs = require('fs');
const http = require('http');
const path = require('path');

const TYPES = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.xml': 'application/xml', '.txt': 'text/plain', '.wasm': 'application/wasm' };

/** Serves `root`; `delay(ext)` milliseconds pass before a file of that kind is sent. */
function serve(root, delay = () => 0) {
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '');
    const file = path.join(root, rel || 'index.html');
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      res.writeHead(404); res.end(); return;
    }
    const body = fs.readFileSync(file);
    const ext = path.extname(file);
    setTimeout(() => {
      res.writeHead(200, { 'content-type': TYPES[ext] || 'application/octet-stream',
        'content-length': body.length });
      res.end(body);
    }, delay(ext));
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok(server)));
}

module.exports = { serve };
