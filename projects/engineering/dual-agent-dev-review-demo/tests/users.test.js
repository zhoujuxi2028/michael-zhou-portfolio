import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createSeedData, DEMO_ACCOUNTS, DEMO_PASSWORD } from '../src/seed.js';
import { verifyPassword } from '../src/auth.js';
import {
  UserError,
  INITIAL_PASSWORD,
  sanitizeUser,
  validateUserInput,
  listUsers,
  findVisibleUser,
  createUser,
  updateUser,
  setUserStatus,
  resetUserPassword,
} from '../src/users.js';

function setup() {
  const db = createSeedData();
  const byPhone = (phone) => db.users.find((user) => user.phone === phone);
  return {
    db,
    byPhone,
    admin: byPhone(DEMO_ACCOUNTS.admin.phone),
    deptViewer: byPhone(DEMO_ACCOUNTS.deptViewer.phone),
    deptManager: byPhone(DEMO_ACCOUNTS.deptManager.phone),
    adminB: byPhone(DEMO_ACCOUNTS.tenantBAdmin.phone),
  };
}

test('validateUserInput 校验必填、手机号格式、唯一性与关联数据', () => {
  const { db, admin, deptViewer } = setup();

  const emptyErrors = validateUserInput(db, admin, {});
  assert.deepEqual(Object.keys(emptyErrors).sort(), ['name', 'orgId', 'phone']);
  assert.equal(emptyErrors.name, '请输入姓名');
  assert.equal(emptyErrors.phone, '请输入手机号');
  assert.equal(emptyErrors.orgId, '请选择所属组织');
  assert.equal(validateUserInput(db, admin, { name: '   ', phone: '', orgId: ' ' }).name, '请输入姓名');

  assert.deepEqual(
    validateUserInput(db, admin, { name: '测试', phone: '12345', orgId: 'org-a-be' }),
    { phone: '手机号格式不正确' },
  );
  assert.equal(
    validateUserInput(db, admin, { name: '测试', phone: '23800000001', orgId: 'org-a-be' }).phone,
    '手机号格式不正确',
  );
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: '测试',
      phone: DEMO_ACCOUNTS.deptViewer.phone,
      orgId: 'org-a-be',
    }),
    { phone: '手机号已存在' },
  );
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: deptViewer.name,
      phone: deptViewer.phone,
      orgId: deptViewer.orgId,
    }, { excludeUserId: deptViewer.id }),
    {},
  );
  assert.deepEqual(
    validateUserInput(db, admin, { name: '测试', phone: '13800000099', orgId: 'org-b-root' }),
    { orgId: '所属组织不存在' },
  );
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: '测试',
      phone: '13800000099',
      orgId: 'org-a-be',
      roleIds: ['not-a-role'],
    }),
    { roleIds: '角色不存在' },
  );
  assert.equal(
    validateUserInput(db, admin, {
      name: '测试',
      phone: '13800000099',
      orgId: 'org-a-be',
      roleIds: 'role-a-viewer',
    }).roleIds,
    '角色不合法',
  );
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: '测试',
      phone: '13800000099',
      orgId: 'org-a-be',
      position: '不存在岗位',
    }),
    { position: '岗位不合法' },
  );
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: '测试',
      phone: '13800000099',
      orgId: 'org-a-be',
      status: 'unknown',
    }),
    { status: '状态不合法' },
  );

  // 角色、岗位、状态可空
  assert.deepEqual(
    validateUserInput(db, admin, {
      name: '测试',
      phone: '13800000099',
      orgId: 'org-a-be',
      roleIds: [],
      position: '',
      status: '',
    }),
    {},
  );
});

test('sanitizeUser 与 createUser：默认状态、默认密码哈希、不泄露敏感字段', () => {
  const { db, admin } = setup();
  const beforeCount = db.users.length;

  const created = createUser(db, admin, {
    name: ' 新同事 ',
    phone: ' 13800000099 ',
    orgId: 'org-a-be',
  });

  assert.equal(db.users.length, beforeCount + 1);
  assert.equal(created.name, '新同事');
  assert.equal(created.phone, '13800000099');
  assert.equal(created.tenantId, 'tenant-a');
  assert.equal(created.orgId, 'org-a-be');
  assert.equal(created.status, 'active');
  assert.deepEqual(created.roleIds, []);
  assert.equal(created.position, null);
  assert.equal(typeof created.id, 'string');
  assert.ok(created.id.length > 0);
  assert.equal('passwordHash' in created, false);
  assert.equal(typeof created.createdAt, 'string');
  assert.equal(created.createdAt, created.updatedAt);
  assert.equal(sanitizeUser(db.users.find((user) => user.id === created.id)).passwordHash, undefined);

  const stored = db.users.find((user) => user.id === created.id);
  assert.equal(verifyPassword(INITIAL_PASSWORD, stored.passwordHash), true);

  const full = createUser(db, admin, {
    name: '完整同事',
    phone: '13800000098',
    orgId: 'org-a-fe',
    roleIds: ['role-a-viewer'],
    position: '前端开发',
    status: 'disabled',
  });
  assert.deepEqual(full.roleIds, ['role-a-viewer']);
  assert.equal(full.position, '前端开发');
  assert.equal(full.status, 'disabled');

  assert.throws(
    () => createUser(db, admin, { name: '重复', phone: DEMO_ACCOUNTS.tenantBAdmin.phone, orgId: 'org-a-be' }),
    (err) => err instanceof UserError && err.status === 400 && err.fields?.phone === '手机号已存在',
  );
  assert.throws(
    () => createUser(db, admin, { name: '无组织', phone: '13800000097', orgId: '' }),
    (err) => err instanceof UserError && err.status === 400 && err.fields?.orgId === '请选择所属组织',
  );
});

test('updateUser：复用校验、不可清空组织、保留密码哈希、隔离不可见用户', () => {
  const { db, admin, deptViewer, adminB } = setup();
  const before = { ...db.users.find((user) => user.id === deptViewer.id) };

  const updated = updateUser(db, admin, deptViewer.id, {
    name: '改名查看者',
    phone: DEMO_ACCOUNTS.deptViewer.phone,
    orgId: 'org-a-fe',
    roleIds: ['role-a-viewer'],
    position: '前端开发',
    status: 'disabled',
  });
  assert.equal(updated.name, '改名查看者');
  assert.equal(updated.phone, DEMO_ACCOUNTS.deptViewer.phone);
  assert.equal(updated.orgId, 'org-a-fe');
  assert.equal(updated.position, '前端开发');
  assert.equal(updated.status, 'disabled');
  assert.equal('passwordHash' in updated, false);
  const stored = db.users.find((user) => user.id === deptViewer.id);
  assert.equal(stored.passwordHash, before.passwordHash);
  assert.equal(stored.createdAt, before.createdAt);
  assert.notEqual(stored.updatedAt, before.updatedAt);

  assert.throws(
    () => updateUser(db, admin, deptViewer.id, {
      name: '改名查看者',
      phone: DEMO_ACCOUNTS.deptViewer.phone,
      orgId: '',
    }),
    (err) => err instanceof UserError && err.status === 400 && err.fields?.orgId === '请选择所属组织',
  );

  // 编辑自己保留原手机号不判重复
  const adminUpdated = updateUser(db, admin, admin.id, {
    name: '管理员A-改',
    phone: admin.phone,
    orgId: admin.orgId,
    roleIds: admin.roleIds,
    position: admin.position,
    status: admin.status,
  });
  assert.equal(adminUpdated.name, '管理员A-改');

  assert.throws(
    () => updateUser(db, admin, 'not-exist', { name: 'x', phone: '13800000096', orgId: 'org-a-be' }),
    (err) => err instanceof UserError && err.status === 404 && err.code === 'NOT_FOUND',
  );
  assert.throws(
    () => updateUser(db, admin, db.users.find((user) => user.tenantId === 'tenant-b').id, {
      name: '越租户',
      phone: '13800000095',
      orgId: 'org-a-be',
    }),
    (err) => err instanceof UserError && err.status === 404,
  );
  assert.throws(
    () => updateUser(db, adminB, admin.id, {
      name: '越租户',
      phone: '13800000094',
      orgId: 'org-b-root',
    }),
    (err) => err instanceof UserError && err.status === 404,
  );
});

test('listUsers：分页、AND 组合筛选、数据范围与租户隔离', () => {
  const { db, admin, deptViewer, deptManager, adminB } = setup();

  const allA = listUsers(db, admin, { page: 1, pageSize: 10 });
  assert.equal(allA.total, 8);
  assert.equal(allA.page, 1);
  assert.equal(allA.pageSize, 10);
  assert.equal(allA.totalPages, 1);
  assert.equal(allA.items.length, 8);
  assert.ok(allA.items.every((item) => item.tenantId === 'tenant-a'));
  assert.ok(allA.items.every((item) => !('passwordHash' in item)));

  const page1 = listUsers(db, admin, { page: 1, pageSize: 3 });
  const page3 = listUsers(db, admin, { page: 3, pageSize: 3 });
  assert.equal(page1.total, 8);
  assert.equal(page1.totalPages, 3);
  assert.equal(page1.items.length, 3);
  assert.equal(page3.items.length, 2);

  const byName = listUsers(db, admin, { name: '管理员', status: 'active' });
  assert.deepEqual(byName.items.map((item) => item.id).sort(), ['u-a-admin', 'u-a-dept-manager']);

  const byPhone = listUsers(db, admin, { phone: '13800000002' });
  assert.equal(byPhone.total, 1);
  assert.equal(byPhone.items[0].id, 'u-a-dept-viewer');
  assert.equal(listUsers(db, admin, { phone: '1380000' }).total, 0);

  const byRoleAndStatus = listUsers(db, admin, { roleId: 'role-a-viewer', status: 'active' });
  assert.deepEqual(byRoleAndStatus.items.map((item) => item.id).sort(), [
    'u-a-dept-viewer',
    'u-a-frontend',
    'u-a-qa',
  ]);

  const byPosition = listUsers(db, admin, { position: '后端开发', status: 'active' });
  assert.equal(byPosition.total, 1);
  assert.equal(byPosition.items[0].id, 'u-a-dept-viewer');

  const combined = listUsers(db, admin, {
    name: '查看者',
    roleId: 'role-a-viewer',
    status: 'active',
    position: '后端开发',
  });
  assert.deepEqual(combined.items.map((item) => item.id), ['u-a-dept-viewer']);

  const deptScoped = listUsers(db, deptViewer, { page: 1, pageSize: 20 });
  assert.equal(deptScoped.total, 4);
  assert.ok(deptScoped.items.every((item) => item.orgId === 'org-a-be'));

  const managerScoped = listUsers(db, deptManager, { page: 1, pageSize: 20 });
  assert.equal(managerScoped.total, 6);
  assert.deepEqual([...new Set(managerScoped.items.map((item) => item.orgId))].sort(), [
    'org-a-be',
    'org-a-fe',
    'org-a-rd',
  ]);

  const tenantB = listUsers(db, adminB, { page: 1, pageSize: 20 });
  assert.equal(tenantB.total, 2);
  assert.ok(tenantB.items.every((item) => item.tenantId === 'tenant-b'));

  assert.throws(
    () => listUsers(db, admin, { page: 0, pageSize: 10 }),
    (err) => err instanceof UserError && err.status === 400 && err.field === 'page',
  );
  assert.throws(
    () => listUsers(db, admin, { page: 1, pageSize: 200 }),
    (err) => err instanceof UserError && err.status === 400 && err.field === 'pageSize',
  );
});

test('findVisibleUser、setUserStatus 与 resetUserPassword 的边界和租户隔离', () => {
  const { db, admin, deptViewer, adminB } = setup();

  assert.equal(findVisibleUser(db, admin, 'u-a-qa').id, 'u-a-qa');
  assert.equal(findVisibleUser(db, deptViewer, 'u-a-admin'), null);
  assert.equal(findVisibleUser(db, admin, 'u-b-admin'), null);
  assert.equal(findVisibleUser(db, adminB, 'u-a-admin'), null);

  assert.equal(setUserStatus(db, admin, deptViewer.id, 'disabled').status, 'disabled');
  assert.equal(db.users.find((user) => user.id === deptViewer.id).status, 'disabled');
  assert.equal(setUserStatus(db, admin, deptViewer.id, 'active').status, 'active');
  assert.equal(setUserStatus(db, admin, deptViewer.id, 'archived').status, 'archived');
  assert.throws(
    () => setUserStatus(db, admin, deptViewer.id, 'invalid'),
    (err) => err instanceof UserError && err.status === 400 && err.field === 'status',
  );
  assert.throws(
    () => setUserStatus(db, admin, 'u-b-staff', 'disabled'),
    (err) => err instanceof UserError && err.status === 404,
  );

  const oldHash = db.users.find((user) => user.id === deptViewer.id).passwordHash;
  const result = resetUserPassword(db, admin, deptViewer.id);
  assert.equal(typeof result.temporaryPassword, 'string');
  assert.ok(result.temporaryPassword.length >= 8);
  assert.equal('passwordHash' in result.user, false);
  assert.equal('temporaryPassword' in result.user, false);

  const newHash = db.users.find((user) => user.id === deptViewer.id).passwordHash;
  assert.notEqual(newHash, oldHash);
  assert.equal(verifyPassword(DEMO_PASSWORD, oldHash), true);
  assert.equal(verifyPassword(DEMO_PASSWORD, newHash), false);
  assert.equal(verifyPassword(result.temporaryPassword, newHash), true);

  assert.throws(
    () => resetUserPassword(db, admin, 'u-b-staff'),
    (err) => err instanceof UserError && err.status === 404,
  );
});
