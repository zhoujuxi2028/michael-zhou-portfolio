// @ts-check
import { getUserRoles } from './rbac.js';
import { resolveDataScope, canViewUser } from './data-scope.js';
import { UserError, sanitizeUser } from './user-common.js';
import { parsePositiveInteger } from './user-validation.js';

/**
 * 在租户与数据范围内查找用户；不存在或不可见返回 null。
 * @param {any} db
 * @param {any} viewer
 * @param {string} id
 * @returns {any}
 */
export function findVisibleUser(db, viewer, id) {
  const target = db.users.find((/** @type {any} */ user) => user.id === id);
  if (!target) {
    return null;
  }
  const dataScope = resolveDataScope(getUserRoles(db, viewer));
  return canViewUser(viewer, target, { orgs: db.orgs, dataScope }) ? target : null;
}

/**
 * 按可见范围过滤 + AND 条件筛选 + 分页返回用户列表（已去除敏感字段）。
 * @param {any} db
 * @param {any} viewer
 * @param {Record<string, any>} [query]
 * @returns {{ items: any[], total: number, page: number, pageSize: number, totalPages: number }}
 */
export function listUsers(db, viewer, query = {}) {
  const page = parsePositiveInteger(query.page, 1, 'page');
  const pageSize = parsePositiveInteger(query.pageSize, 10, 'pageSize');
  if (pageSize > 100) {
    throw new UserError(400, 'VALIDATION_ERROR', 'pageSize 必须为 1-100 的整数', {
      field: 'pageSize',
    });
  }

  const dataScope = resolveDataScope(getUserRoles(db, viewer));
  const visible = db.users.filter((/** @type {any} */ user) =>
    canViewUser(viewer, user, { orgs: db.orgs, dataScope }),
  );

  const name = typeof query.name === 'string' ? query.name.trim().toLowerCase() : '';
  const phone = typeof query.phone === 'string' ? query.phone.trim() : '';
  const roleId = typeof query.roleId === 'string' ? query.roleId.trim() : '';
  const position = typeof query.position === 'string' ? query.position.trim() : '';
  const status = typeof query.status === 'string' ? query.status.trim() : '';

  const filtered = visible.filter((/** @type {any} */ user) => {
    if (name && !String(user.name).toLowerCase().includes(name)) {
      return false;
    }
    if (phone && user.phone !== phone) {
      return false;
    }
    if (roleId && !(user.roleIds ?? []).includes(roleId)) {
      return false;
    }
    if (position && user.position !== position) {
      return false;
    }
    if (status && user.status !== status) {
      return false;
    }
    return true;
  });

  const total = filtered.length;
  const totalPages = Math.ceil(total / pageSize);
  const start = (page - 1) * pageSize;
  const items = filtered.slice(start, start + pageSize).map(sanitizeUser);
  return { items, total, page, pageSize, totalPages };
}
