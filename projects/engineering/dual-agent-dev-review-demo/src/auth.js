// @ts-check
import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';

/** 会话 Cookie 名称 */
export const SESSION_COOKIE = 'dar_session';

/**
 * 生成 scrypt 密码哈希，格式 `scrypt$salt$derived`。
 * @param {string} password 明文密码
 * @returns {string} 存储用哈希串
 */
export function hashPassword(password) {
  if (typeof password !== 'string') {
    throw new Error('password must be a string');
  }
  const salt = randomBytes(16).toString('hex');
  const derived = scryptSync(password, salt, 64).toString('hex');
  return `scrypt$${salt}$${derived}`;
}

/**
 * 校验明文密码与存储哈希是否匹配（恒定时间比较）。
 * @param {unknown} password 待校验明文
 * @param {unknown} storedHash 存储哈希串
 * @returns {boolean}
 */
export function verifyPassword(password, storedHash) {
  if (typeof password !== 'string' || typeof storedHash !== 'string') {
    return false;
  }
  const parts = storedHash.split('$');
  if (parts.length !== 3 || parts[0] !== 'scrypt' || !parts[1] || !parts[2]) {
    return false;
  }
  try {
    const expected = Buffer.from(parts[2], 'hex');
    const actual = scryptSync(password, parts[1], expected.length);
    if (actual.length !== expected.length) {
      return false;
    }
    return timingSafeEqual(actual, expected);
  } catch {
    return false;
  }
}

/**
 * 解析 Cookie 请求头为键值映射；非法编码原样保留。
 * @param {unknown} header
 * @returns {Record<string, string>}
 */
export function parseCookies(header) {
  /** @type {Record<string, string>} */
  const cookies = {};
  if (typeof header !== 'string' || header === '') {
    return cookies;
  }
  for (const part of header.split(';')) {
    const separator = part.indexOf('=');
    if (separator === -1) {
      continue;
    }
    const key = part.slice(0, separator).trim();
    if (!key) {
      continue;
    }
    const value = part.slice(separator + 1).trim();
    try {
      cookies[key] = decodeURIComponent(value);
    } catch {
      cookies[key] = value;
    }
  }
  return cookies;
}

/**
 * 构造会话 Cookie 的 Set-Cookie 值（HttpOnly + SameSite=Lax）。
 * @param {string} token
 * @returns {string}
 */
export function buildSessionCookie(token) {
  return `${SESSION_COOKIE}=${token}; HttpOnly; Path=/; SameSite=Lax`;
}

/**
 * 构造清空会话 Cookie 的 Set-Cookie 值。
 * @returns {string}
 */
export function buildClearSessionCookie() {
  return `${SESSION_COOKIE}=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0`;
}

/**
 * 创建内存会话存储：token → userId 映射，重启即失效。
 * @returns {{
 *   create: (userId: string) => string,
 *   get: (token: string | undefined) => string | null,
 *   destroy: (token: string) => boolean,
 * }}
 */
export function createSessionStore() {
  /** @type {Map<string, string>} */
  const sessions = new Map();
  return {
    /** @param {string} userId @returns {string} */
    create(userId) {
      const token = randomBytes(32).toString('hex');
      sessions.set(token, userId);
      return token;
    },
    /** @param {string | undefined} token @returns {string | null} */
    get(token) {
      if (typeof token !== 'string' || token === '') {
        return null;
      }
      return sessions.get(token) ?? null;
    },
    /** @param {string} token @returns {boolean} */
    destroy(token) {
      return sessions.delete(token);
    },
  };
}
