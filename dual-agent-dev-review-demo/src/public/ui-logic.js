export const EMPTY_FILTERS = Object.freeze({
  name: '',
  phone: '',
  roleId: '',
  position: '',
  status: '',
});

export const PHONE_PATTERN = /^1[3-9]\d{9}$/;

export function canShowUserMenu(permissions = []) {
  return Array.isArray(permissions) && permissions.includes('user:list');
}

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

export function requiresConfirmation(action) {
  return action === 'disable' || action === 'archive';
}

export function updateFilterForm(filters = EMPTY_FILTERS, field, value) {
  return { ...filters, [field]: value };
}

export function resetFilterForm() {
  return { ...EMPTY_FILTERS };
}

export function buildUserQueryParams(filters = EMPTY_FILTERS, page = 1, pageSize = 10) {
  const params = new URLSearchParams();
  params.set('page', String(page));
  params.set('pageSize', String(pageSize));
  for (const key of ['name', 'phone', 'roleId', 'position', 'status']) {
    const raw = filters?.[key];
    const value = raw === undefined || raw === null ? '' : String(raw).trim();
    if (value !== '') {
      params.set(key, value);
    }
  }
  return params.toString();
}

export function createFilterController({ onQuery } = {}) {
  let filters = resetFilterForm();
  return {
    getFilters() {
      return { ...filters };
    },
    setField(field, value) {
      filters = updateFilterForm(filters, field, value);
    },
    reset() {
      filters = resetFilterForm();
    },
    query(page = 1, pageSize = 10) {
      const queryString = buildUserQueryParams(filters, page, pageSize);
      const meta = { page, pageSize, filters: { ...filters } };
      if (typeof onQuery === 'function') {
        onQuery(queryString, meta);
      }
      return { queryString, meta };
    },
  };
}

export function validateUserForm(form = {}) {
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

export function buildUserPayload(form = {}) {
  const name = typeof form.name === 'string' ? form.name.trim() : '';
  const phone = typeof form.phone === 'string' ? form.phone.trim() : '';
  const orgId = typeof form.orgId === 'string' ? form.orgId.trim() : '';
  const roleIds = Array.isArray(form.roleIds) ? [...form.roleIds] : [];
  const positionRaw = typeof form.position === 'string' ? form.position.trim() : form.position;
  const position = positionRaw === undefined || positionRaw === null || positionRaw === '' ? null : positionRaw;
  const statusRaw = typeof form.status === 'string' ? form.status.trim() : form.status;
  const status = statusRaw === undefined || statusRaw === null || statusRaw === '' ? null : statusRaw;
  return { name, phone, orgId, roleIds, position, status };
}

export function getRootOrgs(orgs = []) {
  return orgs.filter((org) => org.parentId === null || org.parentId === undefined);
}

export function getChildOrgs(orgs = [], parentId) {
  return orgs.filter((org) => (org.parentId ?? null) === (parentId ?? null));
}

export function getOrgPath(orgs = [], orgId) {
  const byId = new Map(orgs.map((org) => [org.id, org]));
  const path = [];
  const seen = new Set();
  let current = byId.get(orgId);
  while (current && !seen.has(current.id)) {
    path.unshift(current);
    seen.add(current.id);
    current = current.parentId ? byId.get(current.parentId) : null;
  }
  return path;
}

export function getOrgLevels(orgs = [], selectedPathIds = []) {
  const levels = [];
  let parentId = null;
  let index = 0;
  while (true) {
    const options = getChildOrgs(orgs, parentId);
    if (options.length === 0 && levels.length > 0) {
      break;
    }
    const raw = selectedPathIds[index] ?? '';
    const selected = options.some((org) => org.id === raw) ? raw : '';
    levels.push({ options, selected });
    if (!selected) {
      break;
    }
    parentId = selected;
    index += 1;
  }
  return levels;
}

export function resolveOrgIdFromPath(orgs = [], pathIds = []) {
  let selectedOrgId = '';
  let parentId = null;
  for (const id of pathIds) {
    if (!id) {
      continue;
    }
    const org = orgs.find((candidate) => candidate.id === id && (candidate.parentId ?? null) === parentId);
    if (!org) {
      break;
    }
    selectedOrgId = org.id;
    parentId = org.id;
  }
  return selectedOrgId;
}

export function formatResetPasswordFeedback(temporaryPassword) {
  return `密码已重置，临时密码：${temporaryPassword}（仅显示一次）`;
}

export function getStatusLabel(status) {
  const labels = { active: '启用', disabled: '禁用', archived: '封存' };
  return labels[status] ?? status;
}
