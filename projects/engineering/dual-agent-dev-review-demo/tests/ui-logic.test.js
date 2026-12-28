import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  EMPTY_FILTERS,
  canShowUserMenu,
  getRowActions,
  requiresConfirmation,
  updateFilterForm,
  resetFilterForm,
  buildUserQueryParams,
  createFilterController,
  validateUserForm,
  buildUserPayload,
  getRootOrgs,
  getChildOrgs,
  getOrgPath,
  getOrgLevels,
  resolveOrgIdFromPath,
  formatResetPasswordFeedback,
  getStatusLabel,
} from '../src/public/ui-logic.js';

const ALL_PERMISSIONS = [
  'user:list',
  'user:create',
  'user:edit',
  'user:disable',
  'user:enable',
  'user:reset-password',
  'user:archive',
];

const ORGS = [
  { id: 'root', name: '总公司', parentId: null },
  { id: 'rd', name: '研发部', parentId: 'root' },
  { id: 'qa', name: '测试部', parentId: 'root' },
  { id: 'be', name: '后端组', parentId: 'rd' },
];

test('菜单渲染仅取决于 user:list 权限', () => {
  assert.equal(canShowUserMenu(ALL_PERMISSIONS), true);
  assert.equal(canShowUserMenu(['user:list']), true);
  assert.equal(canShowUserMenu([]), false);
  assert.equal(canShowUserMenu(['user:edit']), false);
  assert.equal(canShowUserMenu(undefined), false);
});

test('行内按钮按权限码与当前状态渲染', () => {
  const activeUser = { status: 'active' };
  const disabledUser = { status: 'disabled' };
  const archivedUser = { status: 'archived' };

  assert.deepEqual(
    getRowActions(activeUser, ALL_PERMISSIONS).map((item) => [item.action, item.label]),
    [
      ['edit', '编辑'],
      ['disable', '禁用'],
      ['reset-password', '重置密码'],
      ['archive', '封存'],
    ],
  );
  assert.deepEqual(
    getRowActions(disabledUser, ALL_PERMISSIONS).map((item) => [item.action, item.label]),
    [
      ['edit', '编辑'],
      ['enable', '启用'],
      ['reset-password', '重置密码'],
      ['archive', '封存'],
    ],
  );
  assert.deepEqual(
    getRowActions(archivedUser, ALL_PERMISSIONS).map((item) => item.action),
    ['edit', 'enable', 'reset-password', 'archive'],
  );

  assert.deepEqual(getRowActions(activeUser, []), []);
  assert.deepEqual(getRowActions(activeUser, ['user:list']), []);
  assert.deepEqual(getRowActions(activeUser, ['user:edit']), [{ action: 'edit', label: '编辑' }]);
  assert.deepEqual(getRowActions(activeUser, ['user:disable']), [{ action: 'disable', label: '禁用' }]);
  assert.deepEqual(getRowActions(activeUser, ['user:enable']), []);
  assert.deepEqual(getRowActions(disabledUser, ['user:enable']), [{ action: 'enable', label: '启用' }]);
  assert.deepEqual(getRowActions(disabledUser, ['user:disable']), []);
  assert.deepEqual(getRowActions(activeUser, ['user:reset-password']), [
    { action: 'reset-password', label: '重置密码' },
  ]);
  assert.deepEqual(getRowActions(activeUser, ['user:archive']), [{ action: 'archive', label: '封存' }]);
});

test('敏感操作二次确认规则', () => {
  assert.equal(requiresConfirmation('disable'), true);
  assert.equal(requiresConfirmation('archive'), true);
  assert.equal(requiresConfirmation('enable'), false);
  assert.equal(requiresConfirmation('edit'), false);
  assert.equal(requiresConfirmation('reset-password'), false);
  assert.equal(requiresConfirmation('unknown'), false);
});

test('筛选条件变化不自动查询、重置清空条件、仅查询时发请求', () => {
  const calls = [];
  const controller = createFilterController({
    onQuery: (queryString, meta) => calls.push({ queryString, meta }),
  });

  assert.deepEqual(controller.getFilters(), EMPTY_FILTERS);
  controller.setField('name', '张');
  controller.setField('phone', '138');
  controller.setField('status', 'active');
  assert.equal(calls.length, 0);

  const before = controller.getFilters();
  controller.setField('roleId', 'role-a-viewer');
  assert.equal(before.roleId, '');
  assert.equal(controller.getFilters().roleId, 'role-a-viewer');
  assert.equal(controller.getFilters().name, '张');
  assert.equal(calls.length, 0);

  controller.reset();
  assert.deepEqual(controller.getFilters(), EMPTY_FILTERS);
  assert.equal(calls.length, 0);

  controller.setField('name', '李');
  controller.setField('position', '前端开发');
  controller.query(2, 5);
  assert.equal(calls.length, 1);
  const params = new URLSearchParams(calls[0].queryString);
  assert.equal(params.get('page'), '2');
  assert.equal(params.get('pageSize'), '5');
  assert.equal(params.get('name'), '李');
  assert.equal(params.get('position'), '前端开发');
  assert.equal(params.get('phone'), null);
  assert.equal(params.get('roleId'), null);
  assert.equal(params.get('status'), null);
  assert.equal(calls[0].meta.page, 2);
  assert.equal(calls[0].meta.pageSize, 5);
});

test('筛选条件纯函数：不可变、空值忽略、AND 参数编码', () => {
  const original = resetFilterForm();
  const updated = updateFilterForm(original, 'name', ' 张 ');
  assert.notEqual(updated, original);
  assert.equal(original.name, '');
  assert.equal(updated.name, ' 张 ');

  const query = buildUserQueryParams(
    { name: ' 张 ', phone: '', roleId: 'role-a-viewer', position: '', status: 'active' },
    3,
    20,
  );
  const params = new URLSearchParams(query);
  assert.equal(params.get('page'), '3');
  assert.equal(params.get('pageSize'), '20');
  assert.equal(params.get('name'), '张');
  assert.equal(params.get('roleId'), 'role-a-viewer');
  assert.equal(params.get('status'), 'active');
  assert.equal(params.get('phone'), null);
  assert.equal(params.get('position'), null);

  const empty = resetFilterForm();
  assert.notEqual(empty, EMPTY_FILTERS);
  assert.deepEqual(empty, EMPTY_FILTERS);
});

test('表单校验：逐项必填、手机号格式、非必填可空', () => {
  const empty = validateUserForm({});
  assert.equal(empty.valid, false);
  assert.deepEqual(empty.errors, {
    name: '请输入姓名',
    phone: '请输入手机号',
    orgId: '请选择所属组织',
  });

  const whitespace = validateUserForm({ name: '   ', phone: '   ', orgId: '  ' });
  assert.deepEqual(whitespace.errors, {
    name: '请输入姓名',
    phone: '请输入手机号',
    orgId: '请选择所属组织',
  });

  for (const phone of ['12345', '1380000000', '23800000001', '138000000001', '1380000000a']) {
    const result = validateUserForm({ name: '张三', phone, orgId: 'root' });
    assert.equal(result.valid, false);
    assert.equal(result.errors.phone, '手机号格式不正确');
  }

  const missingOrg = validateUserForm({ name: '张三', phone: '13800000001', orgId: '' });
  assert.deepEqual(Object.keys(missingOrg.errors), ['orgId']);

  const validMinimal = validateUserForm({ name: '张三', phone: '13800000001', orgId: 'root' });
  assert.equal(validMinimal.valid, true);
  assert.deepEqual(validMinimal.errors, {});

  const validWithOptional = validateUserForm({
    name: '张三',
    phone: '13800000001',
    orgId: 'root',
    roleIds: [],
    position: '',
    status: '',
  });
  assert.equal(validWithOptional.valid, true);
});

test('buildUserPayload 归一化表单字段', () => {
  const payload = buildUserPayload({
    name: ' 张三 ',
    phone: ' 13800000001 ',
    orgId: 'root',
    roleIds: undefined,
    position: '',
    status: '',
  });
  assert.deepEqual(payload, {
    name: '张三',
    phone: '13800000001',
    orgId: 'root',
    roleIds: [],
    position: null,
    status: null,
  });

  const full = buildUserPayload({
    name: '李四',
    phone: '13800000002',
    orgId: 'be',
    roleIds: ['role-a-viewer'],
    position: '后端开发',
    status: 'active',
  });
  assert.deepEqual(full, {
    name: '李四',
    phone: '13800000002',
    orgId: 'be',
    roleIds: ['role-a-viewer'],
    position: '后端开发',
    status: 'active',
  });
});

test('组织级联选择：路径回显、层级选项与取值', () => {
  assert.deepEqual(getRootOrgs(ORGS).map((org) => org.id), ['root']);
  assert.deepEqual(getChildOrgs(ORGS, 'root').map((org) => org.id), ['rd', 'qa']);
  assert.deepEqual(getChildOrgs(ORGS, 'be'), []);
  assert.deepEqual(getOrgPath(ORGS, 'be').map((org) => org.id), ['root', 'rd', 'be']);
  assert.deepEqual(getOrgPath(ORGS, 'root').map((org) => org.id), ['root']);
  assert.deepEqual(getOrgPath(ORGS, 'missing'), []);

  const initialLevels = getOrgLevels(ORGS, []);
  assert.equal(initialLevels.length, 1);
  assert.deepEqual(initialLevels[0].options.map((org) => org.id), ['root']);
  assert.equal(initialLevels[0].selected, '');

  const rootSelected = getOrgLevels(ORGS, ['root']);
  assert.equal(rootSelected.length, 2);
  assert.equal(rootSelected[0].selected, 'root');
  assert.deepEqual(rootSelected[1].options.map((org) => org.id), ['rd', 'qa']);
  assert.equal(rootSelected[1].selected, '');

  const leafSelected = getOrgLevels(ORGS, ['root', 'rd', 'be']);
  assert.equal(leafSelected.length, 3);
  assert.equal(leafSelected[2].selected, 'be');
  assert.deepEqual(leafSelected[2].options.map((org) => org.id), ['be']);

  const invalidSelection = getOrgLevels(ORGS, ['root', 'missing']);
  assert.equal(invalidSelection.length, 2);
  assert.equal(invalidSelection[1].selected, '');

  assert.equal(resolveOrgIdFromPath(ORGS, []), '');
  assert.equal(resolveOrgIdFromPath(ORGS, ['root']), 'root');
  assert.equal(resolveOrgIdFromPath(ORGS, ['root', 'rd']), 'rd');
  assert.equal(resolveOrgIdFromPath(ORGS, ['root', 'rd', 'be']), 'be');
  assert.equal(resolveOrgIdFromPath(ORGS, ['root', 'missing', 'be']), 'root');
});

test('重置密码反馈与状态文案', () => {
  const feedback = formatResetPasswordFeedback('TmpAbc123xyz');
  assert.match(feedback, /TmpAbc123xyz/);
  assert.match(feedback, /密码已重置/);

  assert.equal(getStatusLabel('active'), '启用');
  assert.equal(getStatusLabel('disabled'), '禁用');
  assert.equal(getStatusLabel('archived'), '封存');
  assert.equal(getStatusLabel('other'), 'other');
});
