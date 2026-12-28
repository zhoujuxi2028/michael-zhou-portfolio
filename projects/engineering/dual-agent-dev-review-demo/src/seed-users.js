// @ts-check
import { hashPassword } from './auth.js';

export const DEMO_PASSWORD = 'Demo@1234';

export const DEMO_ACCOUNTS = {
  admin: { phone: '13800000001', password: DEMO_PASSWORD },
  deptViewer: { phone: '13800000002', password: DEMO_PASSWORD },
  deptManager: { phone: '13800000003', password: DEMO_PASSWORD },
  disabled: { phone: '13800000004', password: DEMO_PASSWORD },
  archived: { phone: '13800000005', password: DEMO_PASSWORD },
  noPermission: { phone: '13800000006', password: DEMO_PASSWORD },
  frontendUser: { phone: '13800000007', password: DEMO_PASSWORD },
  qaUser: { phone: '13800000008', password: DEMO_PASSWORD },
  tenantBAdmin: { phone: '13900000001', password: DEMO_PASSWORD },
  tenantBStaff: { phone: '13900000002', password: DEMO_PASSWORD },
};

const SEED_TIME = '2026-01-01T00:00:00.000Z';

/**
 * 构造单个演示用户（统一哈希演示密码与固定时间戳）。
 * @param {{ id: string, tenantId: string, name: string, phone: string, orgId: string, roleIds: string[], position: string, status?: string }} params
 * @returns {any}
 */
function seedUser({ id, tenantId, name, phone, orgId, roleIds, position, status = 'active' }) {
  return {
    id,
    tenantId,
    name,
    phone,
    orgId,
    roleIds,
    position,
    status,
    passwordHash: hashPassword(DEMO_PASSWORD),
    createdAt: SEED_TIME,
    updatedAt: SEED_TIME,
  };
}

/**
 * 生成全部演示用户（租户 A 8 个 + 租户 B 2 个）。
 * @returns {any[]}
 */
export function createSeedUsers() {
  return [
    seedUser({
      id: 'u-a-admin',
      tenantId: 'tenant-a',
      name: '管理员A',
      phone: DEMO_ACCOUNTS.admin.phone,
      orgId: 'org-a-root',
      roleIds: ['role-a-admin'],
      position: '产品经理',
    }),
    seedUser({
      id: 'u-a-dept-viewer',
      tenantId: 'tenant-a',
      name: '后端查看者',
      phone: DEMO_ACCOUNTS.deptViewer.phone,
      orgId: 'org-a-be',
      roleIds: ['role-a-viewer'],
      position: '后端开发',
    }),
    seedUser({
      id: 'u-a-dept-manager',
      tenantId: 'tenant-a',
      name: '研发部门管理员',
      phone: DEMO_ACCOUNTS.deptManager.phone,
      orgId: 'org-a-rd',
      roleIds: ['role-a-dept-manager'],
      position: '测试工程师',
    }),
    seedUser({
      id: 'u-a-disabled',
      tenantId: 'tenant-a',
      name: '禁用演示用户',
      phone: DEMO_ACCOUNTS.disabled.phone,
      orgId: 'org-a-be',
      roleIds: ['role-a-viewer'],
      position: '前端开发',
      status: 'disabled',
    }),
    seedUser({
      id: 'u-a-archived',
      tenantId: 'tenant-a',
      name: '封存演示用户',
      phone: DEMO_ACCOUNTS.archived.phone,
      orgId: 'org-a-be',
      roleIds: ['role-a-viewer'],
      position: '运维工程师',
      status: 'archived',
    }),
    seedUser({
      id: 'u-a-no-permission',
      tenantId: 'tenant-a',
      name: '无权限演示用户',
      phone: DEMO_ACCOUNTS.noPermission.phone,
      orgId: 'org-a-be',
      roleIds: ['role-a-no-permission'],
      position: '产品经理',
    }),
    seedUser({
      id: 'u-a-frontend',
      tenantId: 'tenant-a',
      name: '前端员工',
      phone: DEMO_ACCOUNTS.frontendUser.phone,
      orgId: 'org-a-fe',
      roleIds: ['role-a-viewer'],
      position: '前端开发',
    }),
    seedUser({
      id: 'u-a-qa',
      tenantId: 'tenant-a',
      name: '测试部员工',
      phone: DEMO_ACCOUNTS.qaUser.phone,
      orgId: 'org-a-qa',
      roleIds: ['role-a-viewer'],
      position: '测试工程师',
    }),
    seedUser({
      id: 'u-b-admin',
      tenantId: 'tenant-b',
      name: '管理员B',
      phone: DEMO_ACCOUNTS.tenantBAdmin.phone,
      orgId: 'org-b-root',
      roleIds: ['role-b-admin'],
      position: '运维工程师',
    }),
    seedUser({
      id: 'u-b-staff',
      tenantId: 'tenant-b',
      name: '员工B',
      phone: DEMO_ACCOUNTS.tenantBStaff.phone,
      orgId: 'org-b-sales',
      roleIds: ['role-b-viewer'],
      position: '前端开发',
    }),
  ];
}
