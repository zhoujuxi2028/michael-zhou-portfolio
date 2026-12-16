// @ts-check
import { randomBytes, randomUUID } from 'node:crypto';
import { hashPassword } from './auth.js';
import {
  INITIAL_PASSWORD,
  USER_STATUSES,
  UserError,
  sanitizeUser,
  validationError,
  normalizeInput,
} from './user-common.js';
import { validateUserInput } from './user-validation.js';
import { findVisibleUser } from './user-query.js';

/**
 * 新建用户：校验 → 归一化 → 写入默认状态与初始密码哈希 → 返回脱敏用户。
 * @param {any} db
 * @param {any} viewer
 * @param {Record<string, any>} input
 * @returns {any}
 */
export function createUser(db, viewer, input) {
  const errors = validateUserInput(db, viewer, input);
  if (Object.keys(errors).length > 0) {
    throw validationError(errors);
  }
  const normalized = normalizeInput(input);
  const now = new Date().toISOString();
  const user = {
    id: `u-${randomUUID()}`,
    tenantId: viewer.tenantId,
    name: normalized.name,
    phone: normalized.phone,
    orgId: normalized.orgId,
    roleIds: normalized.roleIds,
    position: normalized.position,
    status: normalized.status ?? 'active',
    passwordHash: hashPassword(INITIAL_PASSWORD),
    createdAt: now,
    updatedAt: now,
  };
  db.users.push(user);
  return sanitizeUser(user);
}

/**
 * 编辑用户：复用输入校验、排除自身手机号判重，保留密码哈希。
 * @param {any} db
 * @param {any} viewer
 * @param {string} id
 * @param {Record<string, any>} input
 * @returns {any}
 */
export function updateUser(db, viewer, id, input) {
  const target = findVisibleUser(db, viewer, id);
  if (!target) {
    throw new UserError(404, 'NOT_FOUND', '用户不存在');
  }
  const errors = validateUserInput(db, viewer, input, { excludeUserId: target.id });
  if (Object.keys(errors).length > 0) {
    throw validationError(errors);
  }
  const normalized = normalizeInput(input);
  target.name = normalized.name;
  target.phone = normalized.phone;
  target.orgId = normalized.orgId;
  target.roleIds = normalized.roleIds;
  target.position = normalized.position;
  if (normalized.status) {
    target.status = normalized.status;
  }
  target.updatedAt = new Date().toISOString();
  return sanitizeUser(target);
}

/**
 * 切换用户状态（禁用 / 启用 / 封存），校验目标状态是否合法。
 * @param {any} db
 * @param {any} viewer
 * @param {string} id
 * @param {string} status
 * @returns {any}
 */
export function setUserStatus(db, viewer, id, status) {
  const target = findVisibleUser(db, viewer, id);
  if (!target) {
    throw new UserError(404, 'NOT_FOUND', '用户不存在');
  }
  if (!USER_STATUSES.includes(status)) {
    throw new UserError(400, 'VALIDATION_ERROR', '状态不合法', { field: 'status' });
  }
  target.status = status;
  target.updatedAt = new Date().toISOString();
  return sanitizeUser(target);
}

/**
 * 生成一次性临时密码（9 字节随机数的 base64url）。
 * @returns {string}
 */
export function generateTemporaryPassword() {
  return randomBytes(9).toString('base64url');
}

/**
 * 重置用户密码：写入新密码哈希并返回临时密码（仅本次响应可见，不落盘）。
 * @param {any} db
 * @param {any} viewer
 * @param {string} id
 * @returns {{ user: any, temporaryPassword: string }}
 */
export function resetUserPassword(db, viewer, id) {
  const target = findVisibleUser(db, viewer, id);
  if (!target) {
    throw new UserError(404, 'NOT_FOUND', '用户不存在');
  }
  const temporaryPassword = generateTemporaryPassword();
  target.passwordHash = hashPassword(temporaryPassword);
  target.updatedAt = new Date().toISOString();
  return { user: sanitizeUser(target), temporaryPassword };
}
