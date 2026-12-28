// @ts-check
import { POSITIONS } from '../seed.js';
import { sendJson, unauthorized } from '../http.js';

/**
 * 处理下拉选项接口：GET /api/options/{roles,orgs,positions}（按当前用户租户过滤）。
 * @param {{
 *   res: import('node:http').ServerResponse,
 *   method: string,
 *   pathname: string,
 *   db: any,
 *   auth: { token: string, user: any } | null,
 * }} ctx
 * @returns {boolean} 是否命中路由
 */
export function handleOptionRoutes({ res, method, pathname, db, auth }) {
  const isOptionsPath =
    pathname === '/api/options/roles' ||
    pathname === '/api/options/orgs' ||
    pathname === '/api/options/positions';
  if (method !== 'GET' || !isOptionsPath) {
    return false;
  }
  if (!auth) {
    throw unauthorized();
  }

  if (pathname === '/api/options/roles') {
    const roles = db.roles
      .filter((/** @type {any} */ role) => role.tenantId === auth.user.tenantId)
      .map((/** @type {any} */ role) => ({
        id: role.id,
        tenantId: role.tenantId,
        name: role.name,
        permissions: [...(role.permissions ?? [])],
        dataScope: role.dataScope,
      }));
    sendJson(res, 200, { roles });
    return true;
  }

  if (pathname === '/api/options/orgs') {
    const orgs = db.orgs
      .filter((/** @type {any} */ org) => org.tenantId === auth.user.tenantId)
      .map((/** @type {any} */ org) => ({
        id: org.id,
        tenantId: org.tenantId,
        name: org.name,
        parentId: org.parentId,
      }));
    sendJson(res, 200, { orgs });
    return true;
  }

  sendJson(res, 200, { positions: [...POSITIONS] });
  return true;
}
