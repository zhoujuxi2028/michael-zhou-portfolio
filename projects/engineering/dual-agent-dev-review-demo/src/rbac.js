// @ts-check

/** 系统支持的功能权限码清单 */
export const USER_PERMISSIONS = [
  'user:list',
  'user:create',
  'user:edit',
  'user:disable',
  'user:enable',
  'user:reset-password',
  'user:archive',
];

/**
 * 取用户在当前租户内匹配到的角色对象列表。
 * @param {any} db
 * @param {any} user
 * @returns {any[]}
 */
export function getUserRoles(db, user) {
  if (!user || !Array.isArray(user.roleIds)) {
    return [];
  }
  const roleIds = new Set(user.roleIds);
  return db.roles.filter(
    (/** @type {any} */ role) => role.tenantId === user.tenantId && roleIds.has(role.id),
  );
}

/**
 * 计算有效功能权限：角色权限并集 ∩ 租户套餐范围，返回排序数组。
 * @param {any} db
 * @param {any} user
 * @returns {string[]}
 */
export function getEffectivePermissions(db, user) {
  const tenant = db.tenants.find((/** @type {any} */ item) => item.id === user.tenantId);
  if (!tenant) {
    return [];
  }
  /** @type {Set<string>} */
  const planFeatures = new Set(Array.isArray(tenant.planFeatures) ? tenant.planFeatures : []);
  /** @type {Set<string>} */
  const granted = new Set();
  for (const role of getUserRoles(db, user)) {
    for (const permission of role.permissions ?? []) {
      granted.add(permission);
    }
  }
  return [...granted].filter((permission) => planFeatures.has(permission)).sort();
}

/**
 * 判断权限集合中是否包含指定权限码。
 * @param {unknown} permissions
 * @param {string} permission
 * @returns {boolean}
 */
export function hasPermission(permissions, permission) {
  return Array.isArray(permissions) && permissions.includes(permission);
}
