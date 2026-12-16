import http from 'node:http';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApi } from './router.js';

const MODULE_DIR = dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = join(MODULE_DIR, 'public');

const STATIC_FILES = {
  '/': { file: 'index.html', contentType: 'text/html; charset=utf-8' },
  '/index.html': { file: 'index.html', contentType: 'text/html; charset=utf-8' },
  '/ui-logic.js': { file: 'ui-logic.js', contentType: 'text/javascript; charset=utf-8' },
};

export function createServer(options = {}) {
  const api = createApi(options);
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/api' || url.pathname.startsWith('/api/')) {
      api.handle(req, res);
      return;
    }

    if (req.method !== 'GET' && req.method !== 'HEAD') {
      res.writeHead(405, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('Method Not Allowed');
      return;
    }

    const entry = STATIC_FILES[url.pathname];
    if (!entry) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('Not Found');
      return;
    }

    try {
      const content = readFileSync(join(PUBLIC_DIR, entry.file));
      res.writeHead(200, {
        'Content-Type': entry.contentType,
        'Cache-Control': 'no-store',
      });
      res.end(req.method === 'HEAD' ? undefined : content);
    } catch {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('Not Found');
    }
  });
  server.api = api;
  return server;
}

const isMain =
  process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);

if (isMain) {
  const port = process.env.PORT ? Number(process.env.PORT) : 3035;
  if (!Number.isInteger(port) || port <= 0 || port > 65535) {
    console.error('Invalid PORT');
    process.exit(1);
  }
  const server = createServer();
  server.listen(port, () => {
    console.log(`Dual Agent Dev Review Demo listening on http://localhost:${port}`);
  });
}
