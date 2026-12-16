import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync, readFileSync, statSync, utimesSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createStore } from '../src/todo-store.js';

function makeTempFile(t) {
  const dir = mkdtempSync(join(tmpdir(), 'todo-store-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return join(dir, 'nested', 'todos.json');
}

test('R1: createStore 返回完整接口且校验 filePath', (t) => {
  const filePath = makeTempFile(t);
  const store = createStore(filePath);
  for (const method of ['add', 'list', 'complete', 'remove', 'stats']) {
    assert.equal(typeof store[method], 'function', `缺少方法 ${method}`);
  }
  assert.equal(typeof store.add, 'function');
  assert.deepEqual(store.list(), []);

  assert.throws(() => createStore(''), Error);
  assert.throws(() => createStore('   '), Error);
  assert.throws(() => createStore(null), Error);
  assert.throws(() => createStore(undefined), Error);
  assert.throws(() => createStore(123), Error);
});

test('R2: add 自增 id 从 1 开始并校验 title 无副作用', (t) => {
  const store = createStore(makeTempFile(t));

  assert.deepEqual(store.add('写文档'), { id: 1, title: '写文档', completed: false });
  assert.deepEqual(store.add('跑测试'), { id: 2, title: '跑测试', completed: false });

  assert.throws(() => store.add(''), Error);
  assert.throws(() => store.add('   '), Error);
  assert.throws(() => store.add(null), Error);
  assert.throws(() => store.add(42), Error);
  assert.throws(() => store.add(), Error);

  // 校验失败不分配 id、不写数据
  assert.deepEqual(store.list().map((item) => item.id), [1, 2]);
  assert.deepEqual(store.add('继续'), { id: 3, title: '继续', completed: false });
});

test('R3: list 按 id 升序并返回副本', (t) => {
  const store = createStore(makeTempFile(t));
  store.add('first');
  store.add('second');
  store.add('third');

  const listed = store.list();
  assert.deepEqual(listed, [
    { id: 1, title: 'first', completed: false },
    { id: 2, title: 'second', completed: false },
    { id: 3, title: 'third', completed: false },
  ]);

  listed[0].title = '被外部修改';
  listed.pop();
  listed.push({ id: 99, title: '伪造', completed: true });

  assert.deepEqual(store.list(), [
    { id: 1, title: 'first', completed: false },
    { id: 2, title: 'second', completed: false },
    { id: 3, title: 'third', completed: false },
  ]);
});

test('R4: complete 标记完成、未知 id 报错、重复 complete 幂等', (t) => {
  const store = createStore(makeTempFile(t));
  store.add('task');

  assert.throws(() => store.complete(999), Error);
  const completed = store.complete(1);
  assert.equal(completed.completed, true);
  assert.deepEqual(store.list(), [{ id: 1, title: 'task', completed: true }]);

  // 重复 complete 幂等：不抛错且保持 completed: true
  const again = store.complete(1);
  assert.equal(again.completed, true);
  assert.deepEqual(store.list(), [{ id: 1, title: 'task', completed: true }]);
});

test('R4: 代码注释说明重复 complete 的幂等行为', () => {
  const sourcePath = join(dirname(fileURLToPath(import.meta.url)), '..', 'src', 'todo-store.js');
  const source = readFileSync(sourcePath, 'utf8');
  assert.match(source, /幂等/);
});

test('R5: remove 删除并持久化，未知 id 报错', (t) => {
  const store = createStore(makeTempFile(t));
  store.add('a');
  store.add('b');

  assert.throws(() => store.remove(999), Error);
  store.remove(1);
  assert.deepEqual(store.list(), [{ id: 2, title: 'b', completed: false }]);
  assert.throws(() => store.remove(1), Error);
});

test('R6: 持久化恢复、自动创建目录、非法 JSON 抛出明确错误', (t) => {
  const filePath = makeTempFile(t);
  const store = createStore(filePath);
  store.add('persisted');
  store.complete(1);

  const reloaded = createStore(filePath);
  assert.deepEqual(reloaded.list(), [{ id: 1, title: 'persisted', completed: true }]);
  assert.deepEqual(reloaded.add('next'), { id: 2, title: 'next', completed: false });

  const stored = JSON.parse(readFileSync(filePath, 'utf8'));
  assert.equal(stored.nextId, 3);
  assert.deepEqual(stored.items, [
    { id: 1, title: 'persisted', completed: true },
    { id: 2, title: 'next', completed: false },
  ]);

  const brokenFile = join(dirname(filePath), 'broken.json');
  writeFileSync(brokenFile, '{not valid json');
  assert.throws(() => createStore(brokenFile), /JSON/i);
});

test('R7: 边界——空列表、不存在 id、持久化恢复均有强断言', (t) => {
  const filePath = makeTempFile(t);
  const empty = createStore(filePath);
  assert.deepEqual(empty.list(), []);
  assert.deepEqual(empty.stats(), { total: 0, completed: 0, pending: 0 });
  assert.throws(() => empty.complete(1), Error);
  assert.throws(() => empty.remove(1), Error);

  empty.add('one');
  const restored = createStore(filePath);
  assert.equal(restored.list().length, 1);
  assert.deepEqual(restored.list()[0], { id: 1, title: 'one', completed: false });
});

test('R8: stats 实时正确、返回副本且不触发持久化写入', (t) => {
  const filePath = makeTempFile(t);
  const store = createStore(filePath);

  assert.deepEqual(store.stats(), { total: 0, completed: 0, pending: 0 });
  store.add('a');
  store.add('b');
  store.add('c');
  assert.deepEqual(store.stats(), { total: 3, completed: 0, pending: 3 });

  store.complete(2);
  const stats = store.stats();
  assert.deepEqual(stats, { total: 3, completed: 1, pending: 2 });

  stats.total = 999;
  assert.deepEqual(store.stats(), { total: 3, completed: 1, pending: 2 });

  // stats() 不得写盘：人为把 mtime 设为过去时间，调用后保持不变
  const past = new Date('2020-01-01T00:00:00.000Z');
  utimesSync(filePath, past, past);
  const beforeStat = statSync(filePath);
  const beforeContent = readFileSync(filePath, 'utf8');
  assert.deepEqual(store.stats(), { total: 3, completed: 1, pending: 2 });
  const afterStat = statSync(filePath);
  assert.equal(afterStat.mtimeMs, beforeStat.mtimeMs);
  assert.equal(readFileSync(filePath, 'utf8'), beforeContent);
});
