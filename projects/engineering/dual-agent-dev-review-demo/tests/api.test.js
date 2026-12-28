import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createServer } from '../src/server.js';
import { DEMO_ACCOUNTS, DEMO_PASSWORD, POSITIONS } from '../src/seed.js';
import { USER_PERMISSIONS } from '../src/rbac.js';

async function startTestServer(t) {
  const dir = mkdtempSync(join(tmpdir(), 'dar-api-'));
  const dataFile = join(dir, 'db.json');
  const server = createServer({ dataFile });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  t.after(async () => {
    await new Promise((resolve) => server.close(resolve));
    rmSync(dir, { recursive: true, force: true });
  });
  const { port } = server.address();
  return { baseUrl: `http://127.0.0.1:${port}`, dataFile, server };
}

async function request(baseUrl, method, path, { body, cookie } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (cookie) headers.Cookie = cookie;
  const res = await fetch(baseUrl + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  let json = null;
  if (text) {
    try {
      json = JSON.parse(text);
    } catch {
      json = null;
    }
  }
  const setCookie = res.headers.get('set-cookie');
  return {
    status: res.status,
    json,
    text,
    setCookie,
    contentType: res.headers.get('content-type') || '',
  };
}

async function login(baseUrl, account, password) {
  const phone = typeof account === 'string' ? account : account.phone;
  const pwd = password ?? (typeof account === 'string' ? DEMO_PASSWORD : account.password);
  const res = await request(baseUrl, 'POST', '/api/auth/login', {
    body: { phone, password: pwd },
  });
  const cookie = res.setCookie ? res.setCookie.split(';')[0] : null;
  return { ...res, cookie };
}

test('静态资源与登录/会话/登出/状态提示', async (t) => {
  const { baseUrl } = await startTestServer(t);

  const home = await request(baseUrl, 'GET', '/');
  assert.equal(home.status, 200);
  assert.match(home.contentType, /text\/html/);
  assert.match(home.text, /用户管理/);
  const logic = await request(baseUrl, 'GET', '/ui-logic.js');
  assert.equal(logic.status, 200);
  assert.match(logic.contentType, /javascript/);
  const missing = await request(baseUrl, 'GET', '/not-exists');
  assert.equal(missing.status, 404);

  const adminLogin = await login(baseUrl, DEMO_ACCOUNTS.admin);
  assert.equal(adminLogin.status, 200);
  assert.match(adminLogin.setCookie, /HttpOnly/);
  assert.ok(adminLogin.cookie.startsWith('dar_session='));
  assert.equal(adminLogin.json.user.phone, DEMO_ACCOUNTS.admin.phone);
  assert.equal('passwordHash' in adminLogin.json.user, false);
  assert.deepEqual([...adminLogin.json.permissions].sort(), [...USER_PERMISSIONS].sort());
  assert.equal(adminLogin.json.dataScope, 'all');

  const me = await request(baseUrl, 'GET', '/api/auth/me', { cookie: adminLogin.cookie });
  assert.equal(me.status, 200);
  assert.equal(me.json.user.id, adminLogin.json.user.id);
  assert.deepEqual([...me.json.permissions].sort(), [...USER_PERMISSIONS].sort());

  const unauth = await request(baseUrl, 'GET', '/api/auth/me');
  assert.equal(unauth.status, 401);
  assert.equal(unauth.json.error.code, 'UNAUTHORIZED');

  const logout = await request(baseUrl, 'POST', '/api/auth/logout', { cookie: adminLogin.cookie });
  assert.equal(logout.status, 200);
  assert.deepEqual(logout.json, { ok: true });
  assert.match(logout.setCookie, /Max-Age=0/);
  const meAfterLogout = await request(baseUrl, 'GET', '/api/auth/me', { cookie: adminLogin.cookie });
  assert.equal(meAfterLogout.status, 401);

  const wrongPassword = await request(baseUrl, 'POST', '/api/auth/login', {
    body: { phone: DEMO_ACCOUNTS.admin.phone, password: 'WrongPassword' },
  });
  assert.equal(wrongPassword.status, 401);
  assert.equal(wrongPassword.json.error.code, 'INVALID_CREDENTIALS');

  const missingFields = await request(baseUrl, 'POST', '/api/auth/login', { body: {} });
  assert.equal(missingFields.status, 400);
  assert.equal(missingFields.json.error.code, 'VALIDATION_ERROR');

  const disabled = await login(baseUrl, DEMO_ACCOUNTS.disabled);
  assert.equal(disabled.status, 403);
  assert.equal(disabled.json.error.code, 'ACCOUNT_DISABLED');
  assert.match(disabled.json.error.message, /禁用/);

  const archived = await login(baseUrl, DEMO_ACCOUNTS.archived);
  assert.equal(archived.status, 403);
  assert.equal(archived.json.error.code, 'ACCOUNT_ARCHIVED');
  assert.match(archived.json.error.message, /封存/);
});

test('R9 权限控制：菜单权限、接口 403 与租户套餐交集', async (t) => {
  const { baseUrl } = await startTestServer(t);

  const noPerm = await login(baseUrl, DEMO_ACCOUNTS.noPermission);
  assert.equal(noPerm.status, 200);
  assert.deepEqual(noPerm.json.permissions, []);
  const forbiddenList = await request(baseUrl, 'GET', '/api/users', { cookie: noPerm.cookie });
  assert.equal(forbiddenList.status, 403);
  assert.equal(forbiddenList.json.error.code, 'FORBIDDEN');
  const options = await request(baseUrl, 'GET', '/api/options/positions', { cookie: noPerm.cookie });
  assert.equal(options.status, 200);
  assert.deepEqual(options.json.positions, POSITIONS);

  const viewer = await login(baseUrl, DEMO_ACCOUNTS.deptViewer);
  assert.deepEqual(viewer.json.permissions, ['user:list']);
  const viewerList = await request(baseUrl, 'GET', '/api/users', { cookie: viewer.cookie });
  assert.equal(viewerList.status, 200);
  const forbiddenCreate = await request(baseUrl, 'POST', '/api/users', {
    cookie: viewer.cookie,
    body: { name: 'x', phone: '13800000077', orgId: 'org-a-be' },
  });
  assert.equal(forbiddenCreate.status, 403);

  const adminB = await login(baseUrl, DEMO_ACCOUNTS.tenantBAdmin);
  assert.equal(adminB.json.permissions.includes('user:archive'), false);
  assert.equal(adminB.json.permissions.length, USER_PERMISSIONS.length - 1);
  const tenantBList = await request(baseUrl, 'GET', '/api/users', { cookie: adminB.cookie });
  assert.equal(tenantBList.status, 200);
  const archiveByPlan = await request(baseUrl, 'POST', '/api/users/u-b-staff/archive', {
    cookie: adminB.cookie,
  });
  assert.equal(archiveByPlan.status, 403);
  assert.equal(archiveByPlan.json.error.code, 'FORBIDDEN');

  const adminA = await login(baseUrl, DEMO_ACCOUNTS.admin);
  const archiveByAdminA = await request(baseUrl, 'POST', '/api/users/u-a-qa/archive', {
    cookie: adminA.cookie,
  });
  assert.equal(archiveByAdminA.status, 200);
  assert.equal(archiveByAdminA.json.user.status, 'archived');

  const noAuth = await request(baseUrl, 'GET', '/api/users');
  assert.equal(noAuth.status, 401);
});

test('R1/R2：分页列表与多条件 AND 查询', async (t) => {
  const { baseUrl } = await startTestServer(t);
  const admin = await login(baseUrl, DEMO_ACCOUNTS.admin);

  const page1 = await request(baseUrl, 'GET', '/api/users?page=1&pageSize=3', { cookie: admin.cookie });
  assert.equal(page1.status, 200);
  assert.equal(page1.json.total, 8);
  assert.equal(page1.json.totalPages, 3);
  assert.equal(page1.json.items.length, 3);
  const page3 = await request(baseUrl, 'GET', '/api/users?page=3&pageSize=3', { cookie: admin.cookie });
  assert.equal(page3.status, 200);
  assert.equal(page3.json.items.length, 2);

  const invalidPage = await request(baseUrl, 'GET', '/api/users?page=0&pageSize=10', {
    cookie: admin.cookie,
  });
  assert.equal(invalidPage.status, 400);
  assert.equal(invalidPage.json.error.field, 'page');

  const byNameAndStatus = await request(
    baseUrl,
    'GET',
    `/api/users?name=${encodeURIComponent('管理员')}&status=active`,
    { cookie: admin.cookie },
  );
  assert.equal(byNameAndStatus.status, 200);
  assert.deepEqual(
    byNameAndStatus.json.items.map((item) => item.id).sort(),
    ['u-a-admin', 'u-a-dept-manager'],
  );

  const byPhone = await request(baseUrl, 'GET', '/api/users?phone=13800000002', {
    cookie: admin.cookie,
  });
  assert.equal(byPhone.json.total, 1);
  assert.equal(byPhone.json.items[0].id, 'u-a-dept-viewer');

  const andNoMatch = await request(
    baseUrl,
    'GET',
    `/api/users?roleId=role-a-viewer&status=disabled&name=${encodeURIComponent('前端')}`,
    { cookie: admin.cookie },
  );
  assert.equal(andNoMatch.json.total, 0);

  const byRoleStatus = await request(baseUrl, 'GET', '/api/users?roleId=role-a-viewer&status=active', {
    cookie: admin.cookie,
  });
  assert.equal(byRoleStatus.json.total, 3);

  const byPosition = await request(
    baseUrl,
    'GET',
    `/api/users?position=${encodeURIComponent('后端开发')}&status=active`,
    { cookie: admin.cookie },
  );
  assert.equal(byPosition.json.total, 1);
  assert.equal(byPosition.json.items[0].id, 'u-a-dept-viewer');
});

test('R3/R4/R5：新建校验、默认值、写入持久化、编辑与组织约束', async (t) => {
  const { baseUrl, dataFile } = await startTestServer(t);
  const admin = await login(baseUrl, DEMO_ACCOUNTS.admin);

  const empty = await request(baseUrl, 'POST', '/api/users', { cookie: admin.cookie, body: {} });
  assert.equal(empty.status, 400);
  assert.equal(empty.json.error.code, 'VALIDATION_ERROR');
  assert.deepEqual(Object.keys(empty.json.error.fields).sort(), ['name', 'orgId', 'phone']);
  assert.equal(empty.json.error.fields.name, '请输入姓名');
  assert.equal(empty.json.error.fields.phone, '请输入手机号');
  assert.equal(empty.json.error.fields.orgId, '请选择所属组织');

  const badPhone = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '测试', phone: '12345', orgId: 'org-a-be' },
  });
  assert.equal(badPhone.status, 400);
  assert.equal(badPhone.json.error.fields.phone, '手机号格式不正确');

  const missingOrg = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '测试', phone: '13800000099', orgId: '' },
  });
  assert.equal(missingOrg.status, 400);
  assert.equal(missingOrg.json.error.fields.orgId, '请选择所属组织');

  const crossTenantOrg = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '测试', phone: '13800000099', orgId: 'org-b-root' },
  });
  assert.equal(crossTenantOrg.status, 400);
  assert.equal(crossTenantOrg.json.error.fields.orgId, '所属组织不存在');

  const created = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '接口新用户', phone: '13800000099', orgId: 'org-a-be' },
  });
  assert.equal(created.status, 201);
  assert.equal(created.json.user.name, '接口新用户');
  assert.equal(created.json.user.status, 'active');
  assert.deepEqual(created.json.user.roleIds, []);
  assert.equal(created.json.user.position, null);
  assert.equal('passwordHash' in created.json.user, false);
  const newId = created.json.user.id;
  assert.ok(newId);

  const duplicate = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '重复', phone: '13800000099', orgId: 'org-a-be' },
  });
  assert.equal(duplicate.status, 400);
  assert.equal(duplicate.json.error.fields.phone, '手机号已存在');

  const duplicateCrossTenant = await request(baseUrl, 'POST', '/api/users', {
    cookie: admin.cookie,
    body: { name: '重复租户', phone: DEMO_ACCOUNTS.tenantBAdmin.phone, orgId: 'org-a-be' },
  });
  assert.equal(duplicateCrossTenant.status, 400);
  assert.equal(duplicateCrossTenant.json.error.fields.phone, '手机号已存在');

  const raw = JSON.parse(readFileSync(dataFile, 'utf8'));
  assert.ok(raw.users.some((user) => user.id === newId && user.phone === '13800000099'));

  const updated = await request(baseUrl, 'PUT', `/api/users/${newId}`, {
    cookie: admin.cookie,
    body: {
      name: '接口新用户改',
      phone: '13800000099',
      orgId: 'org-a-fe',
      roleIds: ['role-a-viewer'],
      position: '前端开发',
      status: 'active',
    },
  });
  assert.equal(updated.status, 200);
  assert.equal(updated.json.user.name, '接口新用户改');
  assert.equal(updated.json.user.orgId, 'org-a-fe');
  assert.deepEqual(updated.json.user.roleIds, ['role-a-viewer']);
  assert.equal(updated.json.user.position, '前端开发');

  const listed = await request(baseUrl, 'GET', '/api/users?phone=13800000099', { cookie: admin.cookie });
  assert.equal(listed.json.total, 1);
  assert.equal(listed.json.items[0].name, '接口新用户改');
  assert.equal(listed.json.items[0].orgId, 'org-a-fe');

  const clearOrg = await request(baseUrl, 'PUT', `/api/users/${newId}`, {
    cookie: admin.cookie,
    body: { name: '接口新用户改', phone: '13800000099', orgId: '' },
  });
  assert.equal(clearOrg.status, 400);
  assert.equal(clearOrg.json.error.fields.orgId, '请选择所属组织');

  const adminB = await login(baseUrl, DEMO_ACCOUNTS.tenantBAdmin);
  const crossTenantDelete = await request(baseUrl, 'PUT', `/api/users/${newId}`, {
    cookie: adminB.cookie,
    body: { name: '越租户', phone: '13800000099', orgId: 'org-b-root' },
  });
  assert.equal(crossTenantDelete.status, 404);
  assert.equal(crossTenantDelete.json.error.code, 'NOT_FOUND');
});

test('R6：禁用/封存拒绝登录，重新启用后可登录', async (t) => {
  const { baseUrl } = await startTestServer(t);
  const admin = await login(baseUrl, DEMO_ACCOUNTS.admin);

  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.disabled)).status, 403);
  const enabled = await request(baseUrl, 'POST', '/api/users/u-a-disabled/enable', {
    cookie: admin.cookie,
  });
  assert.equal(enabled.status, 200);
  assert.equal(enabled.json.user.status, 'active');
  const loginAfterEnable = await login(baseUrl, DEMO_ACCOUNTS.disabled);
  assert.equal(loginAfterEnable.status, 200);

  const disabled = await request(baseUrl, 'POST', '/api/users/u-a-disabled/disable', {
    cookie: admin.cookie,
  });
  assert.equal(disabled.status, 200);
  assert.equal(disabled.json.user.status, 'disabled');
  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.disabled)).status, 403);

  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.archived)).status, 403);
  const reenabledArchived = await request(baseUrl, 'POST', '/api/users/u-a-archived/enable', {
    cookie: admin.cookie,
  });
  assert.equal(reenabledArchived.status, 200);
  assert.equal(reenabledArchived.json.user.status, 'active');
  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.archived)).status, 200);

  const archived = await request(baseUrl, 'POST', '/api/users/u-a-qa/archive', {
    cookie: admin.cookie,
  });
  assert.equal(archived.status, 200);
  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.qaUser)).status, 403);
});

test('R7：重置密码返回一次性临时密码，旧密码失效、新密码可登录', async (t) => {
  const { baseUrl, dataFile } = await startTestServer(t);
  const admin = await login(baseUrl, DEMO_ACCOUNTS.admin);

  const reset = await request(baseUrl, 'POST', '/api/users/u-a-dept-viewer/reset-password', {
    cookie: admin.cookie,
  });
  assert.equal(reset.status, 200);
  assert.equal(typeof reset.json.temporaryPassword, 'string');
  assert.ok(reset.json.temporaryPassword.length >= 8);
  assert.equal('passwordHash' in reset.json.user, false);
  const temp = reset.json.temporaryPassword;
  assert.notEqual(temp, DEMO_PASSWORD);

  const raw = readFileSync(dataFile, 'utf8');
  assert.equal(raw.includes(temp), false);

  assert.equal((await login(baseUrl, DEMO_ACCOUNTS.deptViewer)).status, 401);
  const newLogin = await login(baseUrl, DEMO_ACCOUNTS.deptViewer.phone, temp);
  assert.equal(newLogin.status, 200);
  assert.equal(newLogin.json.user.phone, DEMO_ACCOUNTS.deptViewer.phone);

  const crossTenant = await request(baseUrl, 'POST', '/api/users/u-b-admin/reset-password', {
    cookie: admin.cookie,
  });
  assert.equal(crossTenant.status, 404);

  const viewer = await login(baseUrl, DEMO_ACCOUNTS.deptViewer.phone, temp);
  const forbidden = await request(baseUrl, 'POST', '/api/users/u-a-qa/reset-password', {
    cookie: viewer.cookie,
  });
  assert.equal(forbidden.status, 403);
});

test('R8：数据范围过滤、跨租户隔离与选项接口', async (t) => {
  const { baseUrl } = await startTestServer(t);

  const viewer = await login(baseUrl, DEMO_ACCOUNTS.deptViewer);
  const viewerList = await request(baseUrl, 'GET', '/api/users?pageSize=20', { cookie: viewer.cookie });
  assert.equal(viewerList.status, 200);
  assert.equal(viewerList.json.total, 4);
  assert.ok(viewerList.json.items.every((item) => item.orgId === 'org-a-be'));

  const manager = await login(baseUrl, DEMO_ACCOUNTS.deptManager);
  const managerList = await request(baseUrl, 'GET', '/api/users?pageSize=20', {
    cookie: manager.cookie,
  });
  assert.equal(managerList.json.total, 6);
  assert.deepEqual([...new Set(managerList.json.items.map((item) => item.orgId))].sort(), [
    'org-a-be',
    'org-a-fe',
    'org-a-rd',
  ]);

  const adminB = await login(baseUrl, DEMO_ACCOUNTS.tenantBAdmin);
  const bList = await request(baseUrl, 'GET', '/api/users?pageSize=20', { cookie: adminB.cookie });
  assert.equal(bList.json.total, 2);
  assert.ok(bList.json.items.every((item) => item.tenantId === 'tenant-b'));

  const adminA = await login(baseUrl, DEMO_ACCOUNTS.admin);
  const aList = await request(baseUrl, 'GET', '/api/users?pageSize=20', { cookie: adminA.cookie });
  assert.equal(aList.json.total, 8);
  assert.ok(aList.json.items.every((item) => item.tenantId === 'tenant-a'));

  const crossTenantEdit = await request(baseUrl, 'PUT', '/api/users/u-b-admin', {
    cookie: adminA.cookie,
    body: { name: '越租户修改', phone: '13900000001', orgId: 'org-a-root' },
  });
  assert.equal(crossTenantEdit.status, 404);
  const crossTenantStatus = await request(baseUrl, 'POST', '/api/users/u-b-admin/disable', {
    cookie: adminA.cookie,
  });
  assert.equal(crossTenantStatus.status, 404);

  const roles = await request(baseUrl, 'GET', '/api/options/roles', { cookie: adminA.cookie });
  assert.equal(roles.status, 200);
  assert.ok(roles.json.roles.length >= 3);
  assert.ok(roles.json.roles.every((role) => role.tenantId === 'tenant-a'));

  const orgs = await request(baseUrl, 'GET', '/api/options/orgs', { cookie: adminA.cookie });
  assert.equal(orgs.status, 200);
  assert.equal(orgs.json.orgs.length, 5);
  assert.ok(orgs.json.orgs.every((org) => org.tenantId === 'tenant-a'));

  const orgsB = await request(baseUrl, 'GET', '/api/options/orgs', { cookie: adminB.cookie });
  assert.equal(orgsB.status, 200);
  assert.ok(orgsB.json.orgs.every((org) => org.tenantId === 'tenant-b'));

  const positions = await request(baseUrl, 'GET', '/api/options/positions', { cookie: adminA.cookie });
  assert.deepEqual(positions.json.positions, POSITIONS);
  const unauthOptions = await request(baseUrl, 'GET', '/api/options/roles');
  assert.equal(unauthOptions.status, 401);
});
