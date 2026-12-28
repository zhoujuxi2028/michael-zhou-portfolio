// @ts-check
// 用户领域公共入口：内部按 公共 / 校验 / 查询 / 变更 拆分，此处保持原有导出不变。
export {
  INITIAL_PASSWORD,
  USER_STATUSES,
  PHONE_PATTERN,
  UserError,
  sanitizeUser,
} from './user-common.js';
export { validateUserInput } from './user-validation.js';
export { findVisibleUser, listUsers } from './user-query.js';
export {
  createUser,
  updateUser,
  setUserStatus,
  generateTemporaryPassword,
  resetUserPassword,
} from './user-mutations.js';
