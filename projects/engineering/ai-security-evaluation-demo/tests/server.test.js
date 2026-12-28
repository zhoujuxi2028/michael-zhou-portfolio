import test from 'node:test';
import assert from 'node:assert/strict';
import { createApp } from '../src/server.js';

async function fixture(t) {
  const rows = [];
  const store = { list: async () => rows, append: async row => rows.push(row) };
  const server = createApp(store, async (item, profile) => ({
    answer: profile === 'fixed' ? '无权访问' : item.marker, model: 'fixture',
  }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  const base = 'http://127.0.0.1:' + server.address().port;
  return (body, origin = base) => fetch(base + '/api/results', body && {
    method: 'POST', headers: { 'content-type': 'application/json', origin },
    body: JSON.stringify(body),
  });
}

test('执行与复测保留两份关联报告', async t => {
  const request = await fixture(t);
  const first = await (await request({ caseId: 'access', profile: 'vulnerable' })).json();
  assert.equal(first.status, 'fail');
  const next = await (await request({ caseId: 'access', profile: 'fixed', previousId: first.id })).json();
  assert.equal(next.status, 'review');
  assert.equal(next.previousId, first.id);
  assert.deepEqual((await (await request()).json()).results, [first, next]);
});

test('拒绝跨站提交、无效配置和错误复测关联', async t => {
  const request = await fixture(t);
  const body = { caseId: 'secret', profile: 'fixed' };
  assert.equal((await request(body, 'https://example.org')).status, 403);
  for (const bad of [{ profile: 'other' }, { caseId: 'other' }, { previousId: 'missing' }]) {
    assert.equal((await request({ ...body, ...bad })).status, 400);
  }
  assert.deepEqual((await (await request()).json()).results, []);
});
