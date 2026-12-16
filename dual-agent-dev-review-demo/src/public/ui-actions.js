// @ts-check

export const PHONE_PATTERN = /^1[3-9]\d{9}$/;

/**
 * 是否渲染「用户管理」菜单（需 user:list 权限）。
 * @param {string[]} [permissions]
 * @returns {boolean}
 */
export function canShowUserMenu(permissions = []) {
  return Array.isArray(permissions) && permissions.includes('user:list');
}

/**
 * 计算某行用户可用的操作按钮（按权限与当前状态）。
 * @param {{ status: string }} user
 * @param {string[]} [permissions]
 * @returns {{ action: string, label: string }[]}
 */
export function getRowActions(user, permissions = []) {
  const granted = Array.isArray(permissions) ? permissions : [];
  const actions = [];
  if (granted.includes('user:edit')) {
    actions.push({ action: 'edit', label: '编辑' });
  }
  if (user.status === 'active') {
    if (granted.includes('user:disable')) {
      actions.push({ action: 'disable', label: '禁用' });
    }
  } else if (granted.includes('user:enable')) {
    actions.push({ action: 'enable', label: '启用' });
  }
  if (granted.includes('user:reset-password')) {
    actions.push({ action: 'reset-password', label: '重置密码' });
  }
  if (granted.includes('user:archive')) {
    actions.push({ action: 'archive', label: '封存' });
  }
  return actions;
}

/**
 * 判断该操作是否需要二次确认（禁用 / 封存）。
 * @param {string} action
 * @returns {boolean}
 */
export function requiresConfirmation(action) {
  return action === 'disable' || action === 'archive';
}

/**
 * 校验用户表单必填项与手机号格式，返回 valid 与逐字段错误。
 * @param {Record<string, any>} [form]
 * @returns {{ valid: boolean, errors: Record<string, string> }}
 */
export function validateUserForm(form = {}) {
  /** @type {Record<string, string>} */
  const errors = {};
  const name = typeof form.name === 'string' ? form.name.trim() : '';
  if (!name) {
    errors.name = '请输入姓名';
  }
  const phone = typeof form.phone === 'string' ? form.phone.trim() : '';
  if (!phone) {
    errors.phone = '请输入手机号';
  } else if (!PHONE_PATTERN.test(phone)) {
    errors.phone = '手机号格式不正确';
  }
  const orgId = typeof form.orgId === 'string' ? form.orgId.trim() : '';
  if (!orgId) {
    errors.orgId = '请选择所属组织';
  }
  return { valid: Object.keys(errors).length === 0, errors };
}

/**
 * 归一化用户表单为接口请求体（空的可选字段转为 null）。
 * @param {Record<string, any>} [form]
 * @returns {{ name: string, phone: string, orgId: string, roleIds: any[], position: any, status: any }}
 */
export function buildUserPayload(form = {}) {
  const name = typeof form.name === 'string' ? form.name.trim() : '';
  const phone = typeof form.phone === 'string' ? form.phone.trim() : '';
  const orgId = typeof form.orgId === 'string' ? form.orgId.trim() : '';
  const roleIds = Array.isArray(form.roleIds) ? [...form.roleIds] : [];
  const positionRaw = typeof form.position === 'string' ? form.position.trim() : form.position;
  const position =
    positionRaw === undefined || positionRaw === null || positionRaw === '' ? null : positionRaw;
  const statusRaw = typeof form.status === 'string' ? form.status.trim() : form.status;
  const status = statusRaw === undefined || statusRaw === null || statusRaw === '' ? null : statusRaw;
  return { name, phone, orgId, roleIds, position, status };
}

/**
 * 生成重置密码成功反馈文案（含一次性临时密码）。
 * @param {string} temporaryPassword
 * @returns {string}
 */
export function formatResetPasswordFeedback(temporaryPassword) {
  return `密码已重置，临时密码：${temporaryPassword}（仅显示一次）`;
}

/**
 * 将用户状态码映射为中文标签；未知状态原样返回。
 * @param {string} status
 * @returns {string}
 */
export function getStatusLabel(status) {
  /** @type {Record<string, string>} */
  const labels = { active: '启用', disabled: '禁用', archived: '封存' };
  return labels[status] ?? status;
}
