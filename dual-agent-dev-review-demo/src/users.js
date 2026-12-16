import { randomBytes, randomUUID } from 'node:crypto';
import { hashPassword } from './auth.js';
import { POSITIONS } from './seed.js';
import { getUserRoles } from './rbac.js';
import { resolveDataScope, canViewUser } from './data-scope.js';

export const INITIAL_PASSWORD = 'Demo@1234';
export const USER_STATUSES = ['active', 'disabled', 'archived'];
export const PHONE_PATTERN = /^1[3-9]\d{9}$/;

export class UserError extends Error {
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

export function sanitizeUser(user) {
  if (!user) {
    return null;
  }
  const { passwordHash, ...safe } = user;
  return { ...safe, roleIds: [...(user.roleIds ?? [])] };
}

function validationError(errors) {
  return new UserError(400, 'VALIDATION_ERROR', Object.values(errors).join('；'), {
    field: Object.keys(errors)[0],
    fields: errors,
  });
}

function normalizeInput(input = {}) {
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

export function validateUserInput(db, viewer, input = {}, options = {}) {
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
      (user) => user.phone === phone && user.id !== excludeUserId,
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
      (candidate) => candidate.id === orgId && candidate.tenantId === viewer.tenantId,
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
        db.roles.filter((role) => role.tenantId === viewer.tenantId).map((role) => role.id),
      );
      if (!payload.roleIds.every((id) => typeof id === 'string' && tenantRoleIds.has(id))) {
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

function parsePositiveInteger(value, fallback, field) {
  if (value === undefined || value === null || value === '') {
    return fallback;
  }
  const numeric = typeof value === 'number' ? value : Number(value);
  if (!Number.isInteger(numeric) || numeric < 1) {
    throw new UserError(400, 'VALIDATION_ERROR', `${field} 必须为正整数`, { field });
  }
  return numeric;
}

export function findVisibleUser(db, viewer, id) {
  const target = db.users.find((user) => user.id === id);
  if (!target) {
    return null;
  }
  const dataScope = resolveDataScope(getUserRoles(db, viewer));
  return canViewUser(viewer, target, { orgs: db.orgs, dataScope }) ? target : null;
}

export function listUsers(db, viewer, query = {}) {
  const page = parsePositiveInteger(query.page, 1, 'page');
  const pageSize = parsePositiveInteger(query.pageSize, 10, 'pageSize');
  if (pageSize > 100) {
    throw new UserError(400, 'VALIDATION_ERROR', 'pageSize 必须为 1-100 的整数', {
      field: 'pageSize',
    });
  }

  const dataScope = resolveDataScope(getUserRoles(db, viewer));
  const visible = db.users.filter((user) =>
    canViewUser(viewer, user, { orgs: db.orgs, dataScope }),
  );

  const name = typeof query.name === 'string' ? query.name.trim().toLowerCase() : '';
  const phone = typeof query.phone === 'string' ? query.phone.trim() : '';
  const roleId = typeof query.roleId === 'string' ? query.roleId.trim() : '';
  const position = typeof query.position === 'string' ? query.position.trim() : '';
  const status = typeof query.status === 'string' ? query.status.trim() : '';

  const filtered = visible.filter((user) => {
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

export function generateTemporaryPassword() {
  return randomBytes(9).toString('base64url');
}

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
