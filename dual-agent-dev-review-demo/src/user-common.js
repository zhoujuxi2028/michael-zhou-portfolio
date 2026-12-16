// @ts-check
export const INITIAL_PASSWORD = 'Demo@1234';
export const USER_STATUSES = ['active', 'disabled', 'archived'];
export const PHONE_PATTERN = /^1[3-9]\d{9}$/;

/** 用户领域业务错误，由路由层转换为统一错误响应体。 */
export class UserError extends Error {
  /**
   * @param {number} status HTTP 状态码
   * @param {string} code 业务错误码
   * @param {string} message 错误提示
   * @param {{ field?: string, fields?: Record<string, string> }} [extra]
   */
  constructor(status, code, message, extra = {}) {
    super(message);
    this.name = 'UserError';
    this.status = status;
    this.code = code;
    this.field = extra.field;
    if (extra.fields) {
      this.fields = extra.fields;
    }
  }
}

/**
 * 去掉 passwordHash 并复制 roleIds，避免响应泄露敏感字段。
 * @param {any} user
 * @returns {any}
 */
export function sanitizeUser(user) {
  if (!user) {
    return null;
  }
  const { passwordHash, ...safe } = user;
  return { ...safe, roleIds: [...(user.roleIds ?? [])] };
}

/**
 * 构造带逐字段明细的 400 校验错误。
 * @param {Record<string, string>} errors
 * @returns {UserError}
 */
export function validationError(errors) {
  return new UserError(400, 'VALIDATION_ERROR', Object.values(errors).join('；'), {
    field: Object.keys(errors)[0],
    fields: errors,
  });
}

/**
 * 归一化用户输入：必填字段 trim，空的可选字段转为 null。
 * @param {Record<string, any>} [input]
 * @returns {{ name: string, phone: string, orgId: string, roleIds: string[], position: string | null, status: string | null }}
 */
export function normalizeInput(input = {}) {
  const name = typeof input.name === 'string' ? input.name.trim() : '';
  const phone = typeof input.phone === 'string' ? input.phone.trim() : '';
  const orgId = typeof input.orgId === 'string' ? input.orgId.trim() : '';
  const roleIds = Array.isArray(input.roleIds) ? [...new Set(input.roleIds)] : [];
  const positionRaw = typeof input.position === 'string' ? input.position.trim() : input.position;
  const position =
    positionRaw === undefined || positionRaw === null || positionRaw === '' ? null : positionRaw;
  const statusRaw = typeof input.status === 'string' ? input.status.trim() : input.status;
  const status = statusRaw === undefined || statusRaw === null || statusRaw === '' ? null : statusRaw;
  return { name, phone, orgId, roleIds, position, status };
}
