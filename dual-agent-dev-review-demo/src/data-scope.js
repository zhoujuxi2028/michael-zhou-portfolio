// @ts-check

/** 数据范围宽窄排序，多角色取最宽范围 */
const SCOPE_RANK = {
  dept: 1,
  dept_and_children: 2,
  all: 3,
};

/**
 * 解析多角色的数据范围：取最宽者，缺省为 dept。
 * @param {any[]} [roles]
 * @returns {string}
 */
export function resolveDataScope(roles = []) {
  let widest = 'dept';
  let widestRank = SCOPE_RANK.dept;
  for (const role of roles) {
    const scope = role?.dataScope;
    const rank = SCOPE_RANK[/** @type {keyof typeof SCOPE_RANK} */ (scope)] ?? 0;
    if (rank > widestRank) {
      widest = scope;
      widestRank = rank;
    }
  }
  return widest;
}

/**
 * 计算某组织及其全部后代组织的 id 集合（限定租户内，遍历去重防环）。
 * @param {any[]} orgs
 * @param {string} tenantId
 * @param {string} rootOrgId
 * @returns {Set<string>}
 */
export function getDescendantOrgIds(orgs, tenantId, rootOrgId) {
  /** @type {Map<string | null, string[]>} */
  const childrenByParent = new Map();
  for (const org of orgs) {
    if (org.tenantId !== tenantId) {
      continue;
    }
    const key = org.parentId ?? null;
    if (!childrenByParent.has(key)) {
      childrenByParent.set(key, []);
    }
    childrenByParent.get(key)?.push(org.id);
  }

  /** @type {Set<string>} */
  const result = new Set();
  /** @type {string[]} */
  const queue = [rootOrgId];
  while (queue.length > 0) {
    const currentId = queue.shift();
    if (currentId === undefined || result.has(currentId)) {
      continue;
    }
    result.add(currentId);
    for (const childId of childrenByParent.get(currentId) ?? []) {
      queue.push(childId);
    }
  }
  return result;
}

/**
 * 判断 viewer 在给定数据范围下是否可见 target（含租户隔离）。
 * @param {any} viewer
 * @param {any} target
 * @param {{ orgs: any[], dataScope: string }} options
 * @returns {boolean}
 */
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
