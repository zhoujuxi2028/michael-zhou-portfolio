import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createSeedData, POSITIONS, DEMO_PASSWORD, DEMO_ACCOUNTS } from '../src/seed.js';
import { openStore } from '../src/store.js';
import { USER_PERMISSIONS, getUserRoles, getEffectivePermissions, hasPermission } from '../src/rbac.js';
import { resolveDataScope, getDescendantOrgIds, canViewUser } from '../src/data-scope.js';

function tempDataFile(t) {
  const dir = mkdtempSync(join(tmpdir(), 'dar-store-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return join(dir, 'data', 'db.json');
}

test('种子数据满足租户、组织、角色与演示账号约束', () => {
  const db = createSeedData();

  assert.equal(db.tenants.length, 2);
  const tenantA = db.tenants.find((tenant) => tenant.id === 'tenant-a');
  const tenantB = db.tenants.find((tenant) => tenant.id === 'tenant-b');
  assert.deepEqual([...tenantA.planFeatures].sort(), [...USER_PERMISSIONS].sort());
  assert.equal(tenantB.planFeatures.includes('user:archive'), false);
  assert.equal(tenantB.planFeatures.includes('user:list'), true);

  assert.equal(POSITIONS.length, 5);
  assert.ok(POSITIONS.includes('后端开发'));

  // 每个用户必须有合法组织，且组织属于用户所在租户
  for (const user of db.users) {
    assert.ok(user.orgId, `用户 ${user.id} 缺少组织`);
    const org = db.orgs.find((item) => item.id === user.orgId);
    assert.ok(org, `用户 ${user.id} 的组织不存在`);
    assert.equal(org.tenantId, user.tenantId);
    assert.notEqual(user.passwordHash, DEMO_PASSWORD);
    assert.equal(user.passwordHash.includes(DEMO_PASSWORD), false);
  }
  assert.equal(new Set(db.users.map((user) => user.phone)).size, db.users.length);

  // 租户 A 多层级组织树
  const rd = db.orgs.find((org) => org.id === 'org-a-rd');
  assert.equal(rd.parentId, 'org-a-root');
  assert.equal(db.orgs.find((org) => org.id === 'org-a-be').parentId, 'org-a-rd');
  assert.equal(db.orgs.find((org) => org.id === 'org-a-fe').parentId, 'org-a-rd');
  assert.equal(db.orgs.find((org) => org.id === 'org-a-qa').parentId, 'org-a-root');

  assert.ok(DEMO_ACCOUNTS.admin);
  assert.equal(DEMO_ACCOUNTS.admin.password, DEMO_PASSWORD);
});

test('功能权限 = 角色权限并集 ∩ 租户套餐功能范围', () => {
  const db = createSeedData();
  const byPhone = (phone) => db.users.find((user) => user.phone === phone);

  const adminA = byPhone(DEMO_ACCOUNTS.admin.phone);
  const viewerA = byPhone(DEMO_ACCOUNTS.deptViewer.phone);
  const managerA = byPhone(DEMO_ACCOUNTS.deptManager.phone);
  const noPermA = byPhone(DEMO_ACCOUNTS.noPermission.phone);
  const adminB = byPhone(DEMO_ACCOUNTS.tenantBAdmin.phone);

  assert.deepEqual([...getEffectivePermissions(db, adminA)].sort(), [...USER_PERMISSIONS].sort());
  assert.deepEqual(getEffectivePermissions(db, viewerA), ['user:list']);
  assert.deepEqual(getEffectivePermissions(db, noPermA), []);
  assert.ok(getEffectivePermissions(db, managerA).includes('user:list'));
  assert.ok(getEffectivePermissions(db, managerA).includes('user:reset-password'));
  assert.equal(getEffectivePermissions(db, managerA).includes('user:archive'), false);

  // 租户 B 套餐缺 user:archive：角色并集有，但交集后无
  assert.equal(getEffectivePermissions(db, adminB).includes('user:archive'), false);
  assert.equal(getEffectivePermissions(db, adminB).length, USER_PERMISSIONS.length - 1);

  // 多角色并集后取交集
  const multiRoleUser = {
    ...viewerA,
    roleIds: ['role-a-viewer', 'role-a-dept-manager'],
  };
  assert.ok(getEffectivePermissions(db, multiRoleUser).includes('user:edit'));
  assert.equal(getUserRoles(db, multiRoleUser).length, 2);
  assert.equal(hasPermission(getEffectivePermissions(db, multiRoleUser), 'user:edit'), true);
  assert.equal(hasPermission(getEffectivePermissions(db, viewerA), 'user:edit'), false);
});

test('数据范围解析与组织子树过滤', () => {
  assert.equal(resolveDataScope([{ dataScope: 'dept' }, { dataScope: 'all' }]), 'all');
  assert.equal(
    resolveDataScope([{ dataScope: 'dept' }, { dataScope: 'dept_and_children' }]),
    'dept_and_children',
  );
  assert.equal(resolveDataScope([{ dataScope: 'dept' }]), 'dept');
  assert.equal(resolveDataScope([]), 'dept');

  const db = createSeedData();
  const descendants = getDescendantOrgIds(db.orgs, 'tenant-a', 'org-a-rd');
  assert.deepEqual([...descendants].sort(), ['org-a-be', 'org-a-fe', 'org-a-rd']);

  const rootDescendants = getDescendantOrgIds(db.orgs, 'tenant-a', 'org-a-root');
  assert.equal(rootDescendants.has('org-a-qa'), true);
  assert.equal(rootDescendants.has('org-a-be'), true);

  const beViewer = db.users.find((user) => user.phone === DEMO_ACCOUNTS.deptViewer.phone);
  const rdManager = db.users.find((user) => user.phone === DEMO_ACCOUNTS.deptManager.phone);
  const adminA = db.users.find((user) => user.phone === DEMO_ACCOUNTS.admin.phone);
  const qaUser = db.users.find((user) => user.phone === DEMO_ACCOUNTS.qaUser.phone);
  const userB = db.users.find((user) => user.phone === DEMO_ACCOUNTS.tenantBStaff.phone);

  assert.equal(canViewUser(beViewer, beViewer, { orgs: db.orgs, dataScope: 'dept' }), true);
  assert.equal(canViewUser(beViewer, qaUser, { orgs: db.orgs, dataScope: 'dept' }), false);
  assert.equal(canViewUser(rdManager, qaUser, { orgs: db.orgs, dataScope: 'dept_and_children' }), false);
  assert.equal(
    canViewUser(rdManager, db.users.find((user) => user.id === 'u-a-frontend'), {
      orgs: db.orgs,
      dataScope: 'dept_and_children',
    }),
    true,
  );
  assert.equal(canViewUser(adminA, qaUser, { orgs: db.orgs, dataScope: 'all' }), true);
  assert.equal(canViewUser(adminA, userB, { orgs: db.orgs, dataScope: 'all' }), false);
});

test('openStore 初始化种子、持久化复用与非法 JSON 报错', (t) => {
  const dataFile = tempDataFile(t);
  const store = openStore(dataFile);

  assert.equal(existsSync(dataFile), true);
  assert.equal(store.data.tenants.length, 2);

  store.data.tenants[0].name = '已修改租户';
  store.save();

  const reloaded = openStore(dataFile);
  assert.equal(reloaded.data.tenants[0].name, '已修改租户');
  const raw = JSON.parse(readFileSync(dataFile, 'utf8'));
  assert.equal(raw.tenants[0].name, '已修改租户');

  const brokenFile = join(dataFile, '..', 'broken-db.json');
  writeFileSync(brokenFile, '{broken');
  assert.throws(() => openStore(brokenFile), /JSON/i);
});
