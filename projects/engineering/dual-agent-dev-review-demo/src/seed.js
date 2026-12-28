// @ts-check
import { USER_PERMISSIONS } from './rbac.js';
import { createSeedUsers } from './seed-users.js';

export { DEMO_ACCOUNTS, DEMO_PASSWORD } from './seed-users.js';

export const POSITIONS = ['后端开发', '前端开发', '测试工程师', '产品经理', '运维工程师'];

/**
 * 生成初始种子数据：2 个租户（含套餐差异）、组织树、角色与演示用户。
 * @returns {{ tenants: any[], orgs: any[], roles: any[], users: any[] }}
 */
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

  return { tenants, orgs, roles, users: createSeedUsers() };
}
