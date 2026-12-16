export const USER_PERMISSIONS = [
  'user:list',
  'user:create',
  'user:edit',
  'user:disable',
  'user:enable',
  'user:reset-password',
  'user:archive',
];

export function getUserRoles(db, user) {
  if (!user || !Array.isArray(user.roleIds)) {
    return [];
  }
  const roleIds = new Set(user.roleIds);
  return db.roles.filter((role) => role.tenantId === user.tenantId && roleIds.has(role.id));
}

export function getEffectivePermissions(db, user) {
  const tenant = db.tenants.find((item) => item.id === user.tenantId);
  if (!tenant) {
    return [];
  }
  const planFeatures = new Set(Array.isArray(tenant.planFeatures) ? tenant.planFeatures : []);
  const granted = new Set();
  for (const role of getUserRoles(db, user)) {
    for (const permission of role.permissions ?? []) {
      granted.add(permission);
    }
  }
  return [...granted].filter((permission) => planFeatures.has(permission)).sort();
}

export function hasPermission(permissions, permission) {
  return Array.isArray(permissions) && permissions.includes(permission);
}
