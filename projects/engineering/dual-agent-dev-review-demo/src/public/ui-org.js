// @ts-check

/** @typedef {{ id: string, tenantId?: string, name?: string, parentId?: string | null }} Org */

/**
 * 取根组织（parentId 为空）。
 * @param {Org[]} [orgs]
 * @returns {Org[]}
 */
export function getRootOrgs(orgs = []) {
  return orgs.filter((org) => org.parentId === null || org.parentId === undefined);
}

/**
 * 取某父节点的直接子组织。
 * @param {Org[]} [orgs]
 * @param {string | null} [parentId]
 * @returns {Org[]}
 */
export function getChildOrgs(orgs = [], parentId) {
  return orgs.filter((org) => (org.parentId ?? null) === (parentId ?? null));
}

/**
 * 由组织 id 向上回溯到根，返回从根到该节点的路径（防环）。
 * @param {Org[]} [orgs]
 * @param {string} [orgId]
 * @returns {Org[]}
 */
export function getOrgPath(orgs = [], orgId) {
  /** @type {Map<string, Org>} */
  const byId = new Map(orgs.map((org) => [org.id, org]));
  /** @type {Org[]} */
  const path = [];
  /** @type {Set<string>} */
  const seen = new Set();
  let current = byId.get(orgId);
  while (current && !seen.has(current.id)) {
    path.unshift(current);
    seen.add(current.id);
    current = current.parentId ? byId.get(current.parentId) : undefined;
  }
  return path;
}

/**
 * 生成级联选择的每一层选项与选中值（选中路径断开时提前结束）。
 * @param {Org[]} [orgs]
 * @param {string[]} [selectedPathIds]
 * @returns {{ options: Org[], selected: string }[]}
 */
export function getOrgLevels(orgs = [], selectedPathIds = []) {
  /** @type {{ options: Org[], selected: string }[]} */
  const levels = [];
  /** @type {string | null} */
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

/**
 * 从级联路径还原最终选中的组织 id（路径不连续时取已匹配的最深节点）。
 * @param {Org[]} [orgs]
 * @param {string[]} [pathIds]
 * @returns {string}
 */
export function resolveOrgIdFromPath(orgs = [], pathIds = []) {
  let selectedOrgId = '';
  /** @type {string | null} */
  let parentId = null;
  for (const id of pathIds) {
    if (!id) {
      continue;
    }
    const org = orgs.find(
      (candidate) => candidate.id === id && (candidate.parentId ?? null) === parentId,
    );
    if (!org) {
      break;
    }
    selectedOrgId = org.id;
    parentId = org.id;
  }
  return selectedOrgId;
}
