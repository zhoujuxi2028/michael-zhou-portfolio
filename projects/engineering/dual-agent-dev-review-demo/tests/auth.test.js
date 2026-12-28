import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  hashPassword,
  verifyPassword,
  parseCookies,
  createSessionStore,
  SESSION_COOKIE,
  buildSessionCookie,
  buildClearSessionCookie,
} from '../src/auth.js';

test('密码哈希使用随机盐且不保存明文', () => {
  const first = hashPassword('Secret@123');
  const second = hashPassword('Secret@123');

  assert.notEqual(first, second);
  assert.match(first, /^scrypt\$[0-9a-f]+\$[0-9a-f]+$/);
  assert.equal(first.includes('Secret@123'), false);

  assert.equal(verifyPassword('Secret@123', first), true);
  assert.equal(verifyPassword('Secret@123', second), true);
  assert.equal(verifyPassword('Wrong@123', first), false);
  assert.equal(verifyPassword('Secret@123', 'not-a-hash'), false);
  assert.equal(verifyPassword('Secret@123', ''), false);
});

test('会话存储创建、查询、销毁', () => {
  const sessions = createSessionStore();
  const token = sessions.create('u-1');

  assert.equal(typeof token, 'string');
  assert.ok(token.length >= 32);
  assert.equal(sessions.get(token), 'u-1');
  assert.equal(sessions.get('unknown-token'), null);

  assert.equal(sessions.destroy(token), true);
  assert.equal(sessions.get(token), null);
  assert.equal(sessions.destroy(token), false);
});

test('Cookie 解析与序列化', () => {
  assert.deepEqual(parseCookies('a=1; dar_session=abc123; other=x'), {
    a: '1',
    dar_session: 'abc123',
    other: 'x',
  });
  assert.deepEqual(parseCookies(''), {});
  assert.deepEqual(parseCookies(undefined), {});

  const sessionCookie = buildSessionCookie('token-1');
  assert.match(sessionCookie, new RegExp(`^${SESSION_COOKIE}=token-1;`));
  assert.match(sessionCookie, /HttpOnly/);
  assert.match(sessionCookie, /Path=\//);
  assert.match(sessionCookie, /SameSite=Lax/);

  const cleared = buildClearSessionCookie();
  assert.match(cleared, new RegExp(`^${SESSION_COOKIE}=;`));
  assert.match(cleared, /Max-Age=0/);
  assert.match(cleared, /HttpOnly/);
});
