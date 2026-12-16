import {
  SESSION_COOKIE,
  parseCookies,
  createSessionStore,
  verifyPassword,
  buildSessionCookie,
  buildClearSessionCookie,
} from './auth.js';
import { DEFAULT_DATA_FILE, openStore } from './store.js';
import { getEffectivePermissions, getUserRoles, hasPermission } from './rbac.js';
import { resolveDataScope } from './data-scope.js';
import { POSITIONS } from './seed.js';
import {
  UserError,
  sanitizeUser,
  listUsers,
  createUser,
  updateUser,
  setUserStatus,
  resetUserPassword,
} from './users.js';

class HttpError extends Error {
  constructor(status, code, message, extra = {}) {
    super(message);
    this.name = 'HttpError';
    this.status = status;
    this.code = code;
    this.field = extra.field;
    if (extra.fields) {
      this.fields = extra.fields;
    }
  }
}

function sendJson(res, status, payload, headers = {}) {
  if (res.writableEnded) {
    return;
  }
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    ...headers,
  });
  res.end(JSON.stringify(payload));
}

function sendError(res, status, code, message, extra = {}) {
  const error = { code, message };
  if (extra.field !== undefined) {
    error.field = extra.field;
  }
  if (extra.fields !== undefined) {
    error.fields = extra.fields;
  }
  sendJson(res, status, { error });
}

function readJsonBody(req, maxBytes = 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    let settled = false;
    req.on('data', (chunk) => {
      if (settled) {
        return;
      }
      size += chunk.length;
      if (size > maxBytes) {
        settled = true;
        reject(new HttpError(400, 'BODY_TOO_LARGE', '请求体过大'));
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      if (settled) {
        return;
      }
      settled = true;
      const raw = Buffer.concat(chunks).toString('utf8').trim();
      if (raw === '') {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch {
        reject(new HttpError(400, 'INVALID_JSON', '请求体不是合法 JSON'));
      }
    });
    req.on('error', (error) => {
      if (!settled) {
        settled = true;
        reject(error);
      }
    });
  });
}

function unauthorized() {
  return new HttpError(401, 'UNAUTHORIZED', '未登录或会话已失效');
}

function decodeSegment(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

export function createApi(options = {}) {
  const dataFile = options.dataFile ?? DEFAULT_DATA_FILE;
  const store = openStore(dataFile, options.seedFactory);
  const db = store.data;
  const sessions = createSessionStore();

  function buildAuthContext(user) {
    const permissions = getEffectivePermissions(db, user);
    const dataScope = resolveDataScope(getUserRoles(db, user));
    return { user: sanitizeUser(user), permissions, dataScope };
  }

  function getAuth(req) {
    const cookies = parseCookies(req.headers.cookie);
    const token = cookies[SESSION_COOKIE];
    const userId = sessions.get(token);
    if (!userId) {
      return null;
    }
    const user = db.users.find((candidate) => candidate.id === userId);
    if (!user) {
      return null;
    }
    return { token, user };
  }

  function requirePermission(user, permission) {
    const permissions = getEffectivePermissions(db, user);
    if (!hasPermission(permissions, permission)) {
      throw new HttpError(403, 'FORBIDDEN', '无权限执行此操作');
    }
  }

  async function handle(req, res) {
    try {
      const url = new URL(req.url, 'http://localhost');
      const pathname = url.pathname;
      const method = req.method ?? 'GET';

      if (!pathname.startsWith('/api')) {
        sendError(res, 404, 'NOT_FOUND', '接口不存在');
        return;
      }

      if (method === 'POST' && pathname === '/api/auth/login') {
        const body = await readJsonBody(req);
        const phone = typeof body.phone === 'string' ? body.phone.trim() : '';
        const password = typeof body.password === 'string' ? body.password : '';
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
        const user = db.users.find((candidate) => candidate.phone === phone);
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
        return;
      }

      const auth = getAuth(req);

      if (method === 'POST' && pathname === '/api/auth/logout') {
        if (!auth) {
          throw unauthorized();
        }
        sessions.destroy(auth.token);
        sendJson(res, 200, { ok: true }, { 'Set-Cookie': buildClearSessionCookie() });
        return;
      }

      if (method === 'GET' && pathname === '/api/auth/me') {
        if (!auth) {
          throw unauthorized();
        }
        sendJson(res, 200, buildAuthContext(auth.user));
        return;
      }

      if (method === 'GET' && pathname === '/api/options/roles') {
        if (!auth) {
          throw unauthorized();
        }
        const roles = db.roles
          .filter((role) => role.tenantId === auth.user.tenantId)
          .map((role) => ({
            id: role.id,
            tenantId: role.tenantId,
            name: role.name,
            permissions: [...(role.permissions ?? [])],
            dataScope: role.dataScope,
          }));
        sendJson(res, 200, { roles });
        return;
      }

      if (method === 'GET' && pathname === '/api/options/orgs') {
        if (!auth) {
          throw unauthorized();
        }
        const orgs = db.orgs
          .filter((org) => org.tenantId === auth.user.tenantId)
          .map((org) => ({
            id: org.id,
            tenantId: org.tenantId,
            name: org.name,
            parentId: org.parentId,
          }));
        sendJson(res, 200, { orgs });
        return;
      }

      if (method === 'GET' && pathname === '/api/options/positions') {
        if (!auth) {
          throw unauthorized();
        }
        sendJson(res, 200, { positions: [...POSITIONS] });
        return;
      }

      if (pathname === '/api/users') {
        if (method === 'GET') {
          if (!auth) {
            throw unauthorized();
          }
          requirePermission(auth.user, 'user:list');
          const result = listUsers(db, auth.user, {
            page: url.searchParams.get('page') ?? undefined,
            pageSize: url.searchParams.get('pageSize') ?? undefined,
            name: url.searchParams.get('name') ?? '',
            phone: url.searchParams.get('phone') ?? '',
            roleId: url.searchParams.get('roleId') ?? '',
            position: url.searchParams.get('position') ?? '',
            status: url.searchParams.get('status') ?? '',
          });
          sendJson(res, 200, result);
          return;
        }
        if (method === 'POST') {
          if (!auth) {
            throw unauthorized();
          }
          requirePermission(auth.user, 'user:create');
          const body = await readJsonBody(req);
          const user = createUser(db, auth.user, body);
          store.save();
          sendJson(res, 201, { user });
          return;
        }
      }

      const actionMatch = pathname.match(
        /^\/api\/users\/([^/]+)\/(disable|enable|archive|reset-password)$/,
      );
      if (actionMatch && method === 'POST') {
        if (!auth) {
          throw unauthorized();
        }
        const id = decodeSegment(actionMatch[1]);
        const action = actionMatch[2];
        if (action === 'reset-password') {
          requirePermission(auth.user, 'user:reset-password');
          const result = resetUserPassword(db, auth.user, id);
          store.save();
          sendJson(res, 200, { user: result.user, temporaryPassword: result.temporaryPassword });
          return;
        }
        const permissionByAction = {
          disable: 'user:disable',
          enable: 'user:enable',
          archive: 'user:archive',
        };
        const statusByAction = {
          disable: 'disabled',
          enable: 'active',
          archive: 'archived',
        };
        requirePermission(auth.user, permissionByAction[action]);
        const user = setUserStatus(db, auth.user, id, statusByAction[action]);
        store.save();
        sendJson(res, 200, { user });
        return;
      }

      const detailMatch = pathname.match(/^\/api\/users\/([^/]+)$/);
      if (detailMatch && method === 'PUT') {
        if (!auth) {
          throw unauthorized();
        }
        requirePermission(auth.user, 'user:edit');
        const id = decodeSegment(detailMatch[1]);
        const body = await readJsonBody(req);
        const user = updateUser(db, auth.user, id, body);
        store.save();
        sendJson(res, 200, { user });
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
