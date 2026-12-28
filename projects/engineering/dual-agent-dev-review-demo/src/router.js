// @ts-check
import { SESSION_COOKIE, parseCookies, createSessionStore } from './auth.js';
import { DEFAULT_DATA_FILE, openStore } from './store.js';
import { getEffectivePermissions, getUserRoles, hasPermission } from './rbac.js';
import { resolveDataScope } from './data-scope.js';
import { UserError, sanitizeUser } from './users.js';
import { HttpError, sendError } from './http.js';
import { handleLogin, handleSessionRoutes } from './routes/auth.js';
import { handleOptionRoutes } from './routes/options.js';
import { handleUserRoutes } from './routes/users.js';

/**
 * 创建用户管理 API 处理器（JSON 持久化存储 + 内存会话 + 路由分发）。
 * @param {{ dataFile?: string, seedFactory?: () => any }} [options]
 * @returns {{ handle: (req: import('node:http').IncomingMessage, res: import('node:http').ServerResponse) => Promise<void>, store: any, sessions: any, dataFile: string }}
 */
export function createApi(options = {}) {
  const dataFile = options.dataFile ?? DEFAULT_DATA_FILE;
  const store = openStore(dataFile, options.seedFactory);
  const db = store.data;
  const sessions = createSessionStore();

  /**
   * 组装登录 / 会话响应体的鉴权上下文。
   * @param {any} user
   * @returns {{ user: any, permissions: string[], dataScope: string }}
   */
  function buildAuthContext(user) {
    const permissions = getEffectivePermissions(db, user);
    const dataScope = resolveDataScope(getUserRoles(db, user));
    return { user: sanitizeUser(user), permissions, dataScope };
  }

  /**
   * 从 Cookie 解析会话 token 并找到对应登录用户。
   * @param {import('node:http').IncomingMessage} req
   * @returns {{ token: string, user: any } | null}
   */
  function getAuth(req) {
    const cookies = parseCookies(req.headers.cookie);
    const token = cookies[SESSION_COOKIE];
    const userId = sessions.get(token);
    if (!userId) {
      return null;
    }
    const user = db.users.find((/** @type {any} */ candidate) => candidate.id === userId);
    if (!user) {
      return null;
    }
    return { token, user };
  }

  /**
   * 校验当前用户功能权限，不足时抛出 403。
   * @param {any} user
   * @param {string} permission
   */
  function requirePermission(user, permission) {
    const permissions = getEffectivePermissions(db, user);
    if (!hasPermission(permissions, permission)) {
      throw new HttpError(403, 'FORBIDDEN', '无权限执行此操作');
    }
  }

  /**
   * 处理单个 HTTP 请求：鉴权 → 路由分发 → 统一错误响应。
   * @param {import('node:http').IncomingMessage} req
   * @param {import('node:http').ServerResponse} res
   */
  async function handle(req, res) {
    try {
      const url = new URL(req.url ?? '/', 'http://localhost');
      const pathname = url.pathname;
      const method = req.method ?? 'GET';

      if (!pathname.startsWith('/api')) {
        sendError(res, 404, 'NOT_FOUND', '接口不存在');
        return;
      }

      if (method === 'POST' && pathname === '/api/auth/login') {
        await handleLogin({ req, res, db, sessions, buildAuthContext });
        return;
      }

      const auth = getAuth(req);
      if (await handleSessionRoutes({ res, method, pathname, sessions, auth, buildAuthContext })) {
        return;
      }
      if (handleOptionRoutes({ res, method, pathname, db, auth })) {
        return;
      }
      const handled = await handleUserRoutes({
        req,
        res,
        method,
        pathname,
        url,
        db,
        store,
        auth,
        requirePermission,
      });
      if (handled) {
        return;
      }

      throw new HttpError(404, 'NOT_FOUND', '接口不存在');
    } catch (error) {
      if (res.writableEnded) {
        return;
      }
      if (error instanceof HttpError) {
        sendError(res, error.status, error.code, error.message, {
          field: error.field,
          fields: error.fields,
        });
        return;
      }
      if (error instanceof UserError) {
        sendError(res, error.status, error.code, error.message, {
          field: error.field,
          fields: error.fields,
        });
        return;
      }
      sendError(res, 500, 'INTERNAL_ERROR', '服务器内部错误');
    }
  }

  return { handle, store, sessions, dataFile };
}
