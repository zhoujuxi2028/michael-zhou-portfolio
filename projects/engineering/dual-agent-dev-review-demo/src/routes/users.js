// @ts-check
import { decodeSegment, readJsonBody, sendJson, unauthorized } from '../http.js';
import {
  listUsers,
  createUser,
  updateUser,
  setUserStatus,
  resetUserPassword,
} from '../users.js';

/** 状态动作 → 所需权限码 */
/** @type {Record<string, string>} */
const PERMISSION_BY_ACTION = {
  disable: 'user:disable',
  enable: 'user:enable',
  archive: 'user:archive',
};

/** 状态动作 → 目标状态 */
/** @type {Record<string, string>} */
const STATUS_BY_ACTION = {
  disable: 'disabled',
  enable: 'active',
  archive: 'archived',
};

/**
 * 处理用户管理接口：/api/users、/api/users/:id、/api/users/:id/(disable|enable|archive|reset-password)。
 * @param {{
 *   req: import('node:http').IncomingMessage,
 *   res: import('node:http').ServerResponse,
 *   method: string,
 *   pathname: string,
 *   url: URL,
 *   db: any,
 *   store: { save: () => void },
 *   auth: { token: string, user: any } | null,
 *   requirePermission: (user: any, permission: string) => void,
 * }} ctx
 * @returns {Promise<boolean>} 是否命中路由
 */
export async function handleUserRoutes({
  req,
  res,
  method,
  pathname,
  url,
  db,
  store,
  auth,
  requirePermission,
}) {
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
      return true;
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
      return true;
    }
    return false;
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
      return true;
    }
    requirePermission(auth.user, PERMISSION_BY_ACTION[action]);
    const user = setUserStatus(db, auth.user, id, STATUS_BY_ACTION[action]);
    store.save();
    sendJson(res, 200, { user });
    return true;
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
    return true;
  }

  return false;
}
