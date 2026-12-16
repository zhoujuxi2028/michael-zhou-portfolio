import { hashPassword } from './auth.js';
import { USER_PERMISSIONS } from './rbac.js';

export const DEMO_PASSWORD = 'Demo@1234';

export const POSITIONS = ['后端开发', '前端开发', '测试工程师', '产品经理', '运维工程师'];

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

export function createSeedData() {
  const tenants = [
    {
      id: 'tenant-a',
      name: '租户A',
      planFeatures: [...USER_PERMISSIONS],
    },
    {
      id: 'tenant-b',
      name: '租户B',
      planFeatures: USER_PERMISSIONS.filter((permission) => permission !== 'user:archive'),
    },
  ];

  const orgs = [
    { id: 'org-a-root', tenantId: 'tenant-a', name: '总公司', parentId: null },
    { id: 'org-a-rd', tenantId: 'tenant-a', name: '研发部', parentId: 'org-a-root' },
    { id: 'org-a-be', tenantId: 'tenant-a', name: '后端组', parentId: 'org-a-rd' },
    { id: 'org-a-fe', tenantId: 'tenant-a', name: '前端组', parentId: 'org-a-rd' },
    { id: 'org-a-qa', tenantId: 'tenant-a', name: '测试部', parentId: 'org-a-root' },
    { id: 'org-b-root', tenantId: 'tenant-b', name: 'B公司总部', parentId: null },
    { id: 'org-b-sales', tenantId: 'tenant-b', name: '销售部', parentId: 'org-b-root' },
  ];

  const roles = [
    {
      id: 'role-a-admin',
      tenantId: 'tenant-a',
      name: '管理员',
      permissions: [...USER_PERMISSIONS],
      dataScope: 'all',
    },
    {
      id: 'role-a-dept-manager',
      tenantId: 'tenant-a',
      name: '部门管理员',
      permissions: [
        'user:list',
        'user:create',
        'user:edit',
        'user:disable',
        'user:enable',
        'user:reset-password',
      ],
      dataScope: 'dept_and_children',
    },
    {
      id: 'role-a-viewer',
      tenantId: 'tenant-a',
      name: '普通查看者',
      permissions: ['user:list'],
      dataScope: 'dept',
    },
    {
      id: 'role-a-no-permission',
      tenantId: 'tenant-a',
      name: '无权限用户',
      permissions: [],
      dataScope: 'dept',
    },
    {
      id: 'role-b-admin',
      tenantId: 'tenant-b',
      name: '管理员',
      permissions: [...USER_PERMISSIONS],
      dataScope: 'all',
    },
    {
      id: 'role-b-viewer',
      tenantId: 'tenant-b',
      name: '普通查看者',
      permissions: ['user:list'],
      dataScope: 'dept',
    },
  ];

  const users = [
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

  return { tenants, orgs, roles, users };
}
