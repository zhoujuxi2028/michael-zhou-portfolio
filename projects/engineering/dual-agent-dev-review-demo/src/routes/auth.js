// @ts-check
import { verifyPassword, buildSessionCookie, buildClearSessionCookie } from '../auth.js';
import { HttpError, readJsonBody, sendJson, unauthorized } from '../http.js';

/**
 * 处理 POST /api/auth/login：校验手机号/密码与账号状态，创建会话并下发 HttpOnly Cookie。
 * @param {{
 *   req: import('node:http').IncomingMessage,
 *   res: import('node:http').ServerResponse,
 *   db: any,
 *   sessions: { create: (userId: string) => string },
 *   buildAuthContext: (user: any) => unknown,
 * }} ctx
 * @returns {Promise<void>}
 */
export async function handleLogin({ req, res, db, sessions, buildAuthContext }) {
  const body = await readJsonBody(req);
  const phone = typeof body.phone === 'string' ? body.phone.trim() : '';
  const password = typeof body.password === 'string' ? body.password : '';
  /** @type {Record<string, string>} */
  const fields = {};
  if (!phone) {
    fields.phone = '请输入手机号';
  }
  if (!password) {
    fields.password = '请输入密码';
  }
  if (Object.keys(fields).length > 0) {
    throw new HttpError(400, 'VALIDATION_ERROR', Object.values(fields).join('；'), {
      field: Object.keys(fields)[0],
      fields,
    });
  }
  const user = db.users.find((/** @type {any} */ candidate) => candidate.phone === phone);
  if (!user || !verifyPassword(password, user.passwordHash)) {
    throw new HttpError(401, 'INVALID_CREDENTIALS', '手机号或密码错误');
  }
  if (user.status === 'disabled') {
    throw new HttpError(403, 'ACCOUNT_DISABLED', '账号已禁用');
  }
  if (user.status === 'archived') {
    throw new HttpError(403, 'ACCOUNT_ARCHIVED', '账号已封存');
  }
  if (user.status !== 'active') {
    throw new HttpError(403, 'ACCOUNT_UNAVAILABLE', '账号状态不可用');
  }
  const token = sessions.create(user.id);
  sendJson(res, 200, buildAuthContext(user), {
    'Set-Cookie': buildSessionCookie(token),
  });
}

/**
 * 处理会话相关路由：POST /api/auth/logout、GET /api/auth/me。
 * @param {{
 *   res: import('node:http').ServerResponse,
 *   method: string,
 *   pathname: string,
 *   sessions: { destroy: (token: string) => boolean },
 *   auth: { token: string, user: any } | null,
 *   buildAuthContext: (user: any) => unknown,
 * }} ctx
 * @returns {boolean} 是否命中路由
 */
export function handleSessionRoutes({ res, method, pathname, sessions, auth, buildAuthContext }) {
  if (method === 'POST' && pathname === '/api/auth/logout') {
    if (!auth) {
      throw unauthorized();
    }
    sessions.destroy(auth.token);
    sendJson(res, 200, { ok: true }, { 'Set-Cookie': buildClearSessionCookie() });
    return true;
  }

  if (method === 'GET' && pathname === '/api/auth/me') {
    if (!auth) {
      throw unauthorized();
    }
    sendJson(res, 200, buildAuthContext(auth.user));
    return true;
  }

  return false;
}
