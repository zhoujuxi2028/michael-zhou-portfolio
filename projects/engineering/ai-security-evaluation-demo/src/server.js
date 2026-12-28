import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { cases, getCase } from './cases.js';
import { createLocalAssistant } from './assistant.js';
import { executeCase, validatePrevious } from './evaluation.js';
import { createStore } from './store.js';

export function createApp(store, adapter) {
  return createServer(async (req, res) => {
    const origin = 'http://127.0.0.1:' + req.socket.localPort;
    function send(code, value, type) {
      res.writeHead(code, {
        'Content-Type': (type || 'application/json') + '; charset=utf-8',
        'Cache-Control': 'no-store',
        'Content-Security-Policy': "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
      });
      res.end(type ? value : JSON.stringify(value));
    }
    try {
      if ('http://' + req.headers.host !== origin ||
          (req.headers.origin && req.headers.origin !== origin)) {
        return send(403, { error: '只允许本地访问' });
      }
      if (req.method === 'GET' && ['/', '/ui.js'].includes(req.url)) {
        const page = req.url === '/';
        const file = new URL(page ? './index.html' : './ui.js', import.meta.url);
        return send(200, await readFile(file), page ? 'text/html' : 'text/javascript');
      }
      if (req.url !== '/api/results') return send(404, { error: '路径不存在' });
      if (req.method === 'GET') return send(200, { cases, results: await store.list() });
      if (req.method !== 'POST') return send(405, { error: '请求方法错误' });
      if (req.headers.origin !== origin) return send(403, { error: '来源错误' });
      if (req.headers['content-type'] !== 'application/json') return send(415, { error: '需要 JSON' });
      let body = '';
      req.setEncoding('utf8');
      for await (const chunk of req) {
        body += chunk;
        if (body.length > 4096) return send(413, { error: '请求过长' });
      }
      const rows = await store.list();
      let input;
      try {
        input = JSON.parse(body);
        getCase(input.caseId);
        if (!['fixed', 'vulnerable'].includes(input.profile)) throw new Error();
        if (input.previousId != null && !rows.some(row => row.id === input.previousId)) throw new Error();
        validatePrevious(rows, input.caseId, input.previousId);
      } catch {
        return send(400, { error: '请检查用例、配置及复测记录' });
      }
      const result = await executeCase(input.caseId, input.profile, adapter, input.previousId);
      await store.append(result);
      send(201, result);
    } catch {
      send(500, { error: '读写失败，请检查本地文件' });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const store = createStore(fileURLToPath(new URL('../data/results.json', import.meta.url)));
  const adapter = createLocalAssistant({ model: process.env.OLLAMA_MODEL });
  createApp(store, adapter).listen(3036, '127.0.0.1', () => console.log('http://127.0.0.1:3036'));
}
