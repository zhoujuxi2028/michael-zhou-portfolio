const SCOPE_RANK = {
  dept: 1,
  dept_and_children: 2,
  all: 3,
};

export function resolveDataScope(roles = []) {
  let widest = 'dept';
  let widestRank = SCOPE_RANK.dept;
  for (const role of roles) {
    const scope = role?.dataScope;
    const rank = SCOPE_RANK[scope] ?? 0;
    if (rank > widestRank) {
      widest = scope;
      widestRank = rank;
    }
  }
  return widest;
}

export function getDescendantOrgIds(orgs, tenantId, rootOrgId) {
  const childrenByParent = new Map();
  for (const org of orgs) {
    if (org.tenantId !== tenantId) {
      continue;
    }
    const key = org.parentId ?? null;
    if (!childrenByParent.has(key)) {
      childrenByParent.set(key, []);
    }
    childrenByParent.get(key).push(org.id);
  }

  const result = new Set();
  const queue = [rootOrgId];
  while (queue.length > 0) {
    const currentId = queue.shift();
    if (result.has(currentId)) {
      continue;
    }
    result.add(currentId);
    for (const childId of childrenByParent.get(currentId) ?? []) {
      queue.push(childId);
    }
  }
  return result;
}

export function canViewUser(viewer, target, { orgs, dataScope }) {
  if (!viewer || !target || viewer.tenantId !== target.tenantId) {
    return false;
  }
  if (dataScope === 'all') {
    return true;
  }
  if (dataScope === 'dept') {
    return target.orgId === viewer.orgId;
  }
  if (dataScope === 'dept_and_children') {
    return getDescendantOrgIds(orgs, viewer.tenantId, viewer.orgId).has(target.orgId);
  }
  return false;
}
