// @ts-check
import { POSITIONS } from './seed.js';
import { PHONE_PATTERN, USER_STATUSES, UserError } from './user-common.js';

/**
 * 校验新建 / 编辑用户输入，返回字段到错误文案的映射（无错误时为空对象）。
 * @param {any} db
 * @param {any} viewer
 * @param {Record<string, any>} [input]
 * @param {{ excludeUserId?: string | null }} [options]
 * @returns {Record<string, string>}
 */
export function validateUserInput(db, viewer, input = {}, options = {}) {
  /** @type {Record<string, string>} */
  const errors = {};
  const payload = input && typeof input === 'object' ? input : {};

  const name = typeof payload.name === 'string' ? payload.name.trim() : '';
  if (!name) {
    errors.name = '请输入姓名';
  }

  const phone = typeof payload.phone === 'string' ? payload.phone.trim() : '';
  if (!phone) {
    errors.phone = '请输入手机号';
  } else if (!PHONE_PATTERN.test(phone)) {
    errors.phone = '手机号格式不正确';
  } else {
    const excludeUserId = options.excludeUserId ?? null;
    const duplicated = db.users.some(
      (/** @type {any} */ user) => user.phone === phone && user.id !== excludeUserId,
    );
    if (duplicated) {
      errors.phone = '手机号已存在';
    }
  }

  const orgId = typeof payload.orgId === 'string' ? payload.orgId.trim() : '';
  if (!orgId) {
    errors.orgId = '请选择所属组织';
  } else {
    const org = db.orgs.find(
      (/** @type {any} */ candidate) =>
        candidate.id === orgId && candidate.tenantId === viewer.tenantId,
    );
    if (!org) {
      errors.orgId = '所属组织不存在';
    }
  }

  if (payload.roleIds !== undefined && payload.roleIds !== null) {
    if (!Array.isArray(payload.roleIds)) {
      errors.roleIds = '角色不合法';
    } else {
      const tenantRoleIds = new Set(
        db.roles
          .filter((/** @type {any} */ role) => role.tenantId === viewer.tenantId)
          .map((/** @type {any} */ role) => role.id),
      );
      if (
        !payload.roleIds.every(
          (/** @type {any} */ id) => typeof id === 'string' && tenantRoleIds.has(id),
        )
      ) {
        errors.roleIds = '角色不存在';
      }
    }
  }

  const position =
    typeof payload.position === 'string' ? payload.position.trim() : payload.position;
  if (position !== undefined && position !== null && position !== '') {
    if (typeof position !== 'string' || !POSITIONS.includes(position)) {
      errors.position = '岗位不合法';
    }
  }

  const status = typeof payload.status === 'string' ? payload.status.trim() : payload.status;
  if (status !== undefined && status !== null && status !== '') {
    if (!USER_STATUSES.includes(status)) {
      errors.status = '状态不合法';
    }
  }

  return errors;
}

/**
 * 解析分页等正整数参数：缺省返回 fallback，非法值抛出 400。
 * @param {unknown} value
 * @param {number} fallback
 * @param {string} field
 * @returns {number}
 */
export function parsePositiveInteger(value, fallback, field) {
  if (value === undefined || value === null || value === '') {
    return fallback;
  }
  const numeric = typeof value === 'number' ? value : Number(value);
  if (!Number.isInteger(numeric) || numeric < 1) {
    throw new UserError(400, 'VALIDATION_ERROR', `${field} 必须为正整数`, { field });
  }
  return numeric;
}
