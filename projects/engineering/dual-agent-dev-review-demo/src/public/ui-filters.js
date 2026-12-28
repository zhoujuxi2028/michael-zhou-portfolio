// @ts-check

export const EMPTY_FILTERS = Object.freeze({
  name: '',
  phone: '',
  roleId: '',
  position: '',
  status: '',
});

/**
 * 返回更新了单个字段的新筛选对象（不修改入参）。
 * @param {Record<string, any> | undefined} filters
 * @param {string} field
 * @param {any} value
 * @returns {Record<string, any>}
 */
export function updateFilterForm(filters = EMPTY_FILTERS, field, value) {
  return { ...filters, [field]: value };
}

/**
 * 返回清空后的筛选对象副本。
 * @returns {Record<string, any>}
 */
export function resetFilterForm() {
  return { ...EMPTY_FILTERS };
}

/**
 * 将筛选条件与分页编码为 URL 查询串（空值字段不写入）。
 * @param {Record<string, any>} [filters]
 * @param {number} [page]
 * @param {number} [pageSize]
 * @returns {string}
 */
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

/**
 * 创建筛选状态控制器：维护筛选值，并将筛选条件 + 分页编码为查询串。
 * @param {{ onQuery?: (queryString: string, meta: { page: number, pageSize: number, filters: Record<string, any> }) => void }} [options]
 * @returns {{
 *   getFilters: () => Record<string, any>,
 *   setField: (field: string, value: any) => void,
 *   reset: () => void,
 *   query: (page?: number, pageSize?: number) => { queryString: string, meta: { page: number, pageSize: number, filters: Record<string, any> } },
 * }}
 */
export function createFilterController({ onQuery } = {}) {
  let filters = resetFilterForm();
  return {
    getFilters() {
      return { ...filters };
    },
    /** @param {string} field @param {any} value */
    setField(field, value) {
      filters = updateFilterForm(filters, field, value);
    },
    reset() {
      filters = resetFilterForm();
    },
    /** @param {number} [page] @param {number} [pageSize] */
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
