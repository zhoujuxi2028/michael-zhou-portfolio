// @ts-check
// 前端纯逻辑公共入口：按 交互动作 / 筛选分页 / 组织树 拆分，此处保持原有导出不变。
export {
  PHONE_PATTERN,
  canShowUserMenu,
  getRowActions,
  requiresConfirmation,
  validateUserForm,
  buildUserPayload,
  formatResetPasswordFeedback,
  getStatusLabel,
} from './ui-actions.js';
export {
  EMPTY_FILTERS,
  updateFilterForm,
  resetFilterForm,
  buildUserQueryParams,
  createFilterController,
} from './ui-filters.js';
export {
  getRootOrgs,
  getChildOrgs,
  getOrgPath,
  getOrgLevels,
  resolveOrgIdFromPath,
} from './ui-org.js';
