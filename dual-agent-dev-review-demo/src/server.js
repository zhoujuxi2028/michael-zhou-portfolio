// @ts-check
import http from 'node:http';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApi } from './router.js';

const MODULE_DIR = dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = join(MODULE_DIR, 'public');
const HTML_TYPE = 'text/html; charset=utf-8';
const JS_TYPE = 'text/javascript; charset=utf-8';

/** 允许访问的静态资源白名单：URL 路径 → 文件与 Content-Type */
/** @type {Record<string, { file: string, contentType: string }>} */
const STATIC_FILES = {
  '/': { file: 'index.html', contentType: HTML_TYPE },
  '/index.html': { file: 'index.html', contentType: HTML_TYPE },
  '/ui-logic.js': { file: 'ui-logic.js', contentType: JS_TYPE },
  '/ui-actions.js': { file: 'ui-actions.js', contentType: JS_TYPE },
  '/ui-filters.js': { file: 'ui-filters.js', contentType: JS_TYPE },
  '/ui-org.js': { file: 'ui-org.js', contentType: JS_TYPE },
};

/**
 * 创建 HTTP 服务器：/api/* 交给 API 处理器，其余按白名单提供静态资源。
 * @param {{ dataFile?: string, seedFactory?: () => any }} [options]
 * @returns {import('node:http').Server & { api: ReturnType<typeof createApi> }}
 */
export function createServer(options = {}) {
  const api = createApi(options);
  const server = http.createServer((req, res) => {
    const url = new URL(req.url ?? '/', 'http://localhost');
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
  return Object.assign(server, { api });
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
