# Reviewer 报告 — 任务 1：Todo JSON 存储（task-spec.md）

> conclusion: PASS_WITH_NOTES

- 轮次：round 1
- 需求文档：`docs/project-management/task-spec.md`（冻结，R1–R8）
- 审查范围：`demo/src/todo-store.js`、`demo/test/todo-store.test.js`
- 本轮变更（脱敏 diff）：`git diff 5787a97..9d7ecc7 -- demo/src demo/test`（2 个新增文件，+256 行）

## 总体结论

PASS_WITH_NOTES：R1–R8 全部满足验收标准，独立复跑测试 9/9 通过，无 blocker / major 问题。存在 4 条 minor 建议（加载健壮性与测试覆盖），由人决定是否修复。

安全审查：本模块为本地 JSON 文件存储，无网络输入、无命令执行、无动态代码求值；写入使用 `JSON.stringify`，加载后按固定字段重建对象（不展开未知键，无原型污染风险）；错误消息仅包含 `filePath` 与 `id`，不泄露敏感信息；`filePath` 为调用方约定路径，不存在路径穿越注入面。未发现安全问题。

测试断言质量：测试包含 `deepEqual`/`equal` 等强断言（含返回副本篡改验证、mtime 与文件内容不变验证、重新加载后的数据一致验证），覆盖空列表、操作不存在 id、持久化恢复三类边界，满足 R7；另有 3 处测试覆盖缺口/弱断言列为 minor。

## 需求核对表

| 需求 | 状态 | 核对说明 |
|---|---|---|
| R1 `createStore(filePath)` | PASS | 空/空白/非字符串抛 `Error`；返回含 `add/list/complete/remove/stats` 的对象；自动创建父目录（`mkdirSync recursive`）。 |
| R2 `add(title)` | PASS | id 从 1 严格递增，返回 `{ id, title, completed: false }` 副本；title 校验在所有状态变更与写盘之前，非法输入无副作用。 |
| R3 `list()` | PASS | 返回按 id 升序的新数组，且逐项为副本；测试篡改返回值后内部数据不受影响。 |
| R4 `complete(id)` | PASS | 标记 `completed: true` 并持久化；未知 id 抛 `Error`；重复 complete 幂等，`todo-store.js:67` 注释已说明。 |
| R5 `remove(id)` | PASS | 删除并调用 `persist`；未知 id 抛 `Error`；删除后 `list()` 不含该 id。 |
| R6 持久化 | PASS | add/complete/remove 每次变更写盘；文件不存在时自动创建（含父目录）；非法 JSON 抛明确 `Error`；新实例加载数据不丢失。 |
| R7 单元测试 | PASS | 独立复跑 `node --test demo/test/` 9/9 通过；覆盖空列表、不存在 id、持久化恢复三类边界，断言为强断言。 |
| R8 `stats()` | PASS | 空 store 返回 `{ total: 0, completed: 0, pending: 0 }`；add/complete 后实时正确；返回新对象副本，且 mtime 与文件内容验证 `stats()` 不触发写盘。 |

## 问题清单

| # | 文件:行号 | 级别 | 需求号 | 说明 | 建议 |
|---|---|---|---|---|---|
| 1 | `demo/src/todo-store.js:30` | minor | R6 | 加载已有文件时仅校验顶层结构（`items` 为数组、`nextId` 为正整数），未校验 `items` 元素结构（id 类型/唯一性、title 类型）及 `nextId` 与 items 最大 id 的一致性；合法 JSON 但状态不一致的文件被加载后可能导致 `add` 生成重复 id | 加载时逐项校验 item 结构并校验 `nextId` 大于所有已有 id，不合法时抛出明确 `Error` |
| 2 | `demo/test/todo-store.test.js:123` | minor | R6 | 未覆盖「合法 JSON 但数据结构非法」分支（`todo-store.js:26-27`），覆盖率 97.78% 行 / 97.06% 分支，该错误路径无测试断言 | 补充 `{}`、`[]`、`{"nextId":0,"items":[]}`、`{"nextId":1,"items":"oops"}` 等结构损坏用例，断言抛出明确 `Error` |
| 3 | `demo/test/todo-store.test.js:99` | minor | R5 | R5 测试仅验证删除后的内存 `list()` 状态与未知 id 抛错，未通过重新 `createStore` 验证删除已持久化，也未断言 `remove` 返回值 | remove 后重新 `createStore(filePath)` 断言 list 不含 id 1，并断言返回值 |
| 4 | `demo/test/todo-store.test.js:90` | minor | R4 | 对「代码注释中说明重复 complete 行为」的断言仅匹配关键词 `/幂等/`，无法确认注释说明了具体行为（不抛错、保持 `completed: true`） | 加强为匹配注释上下文与行为描述，或改为注释与代码行为一致性检查 |

## 测试运行结果

- 项目目录：`/Users/michaelzhou/Documents/github/michael-zhou-portfolio/dual-agent-dev-review-demo`
- 命令：`node --test demo/test/`
- 结果：**9 passed / 0 failed**（duration ~377ms）
  - R1: createStore 返回完整接口且校验 filePath
  - R2: add 自增 id 从 1 开始并校验 title 无副作用
  - R3: list 按 id 升序并返回副本
  - R4: complete 标记完成、未知 id 报错、重复 complete 幂等
  - R4: 代码注释说明重复 complete 的幂等行为
  - R5: remove 删除并持久化，未知 id 报错
  - R6: 持久化恢复、自动创建目录、非法 JSON 抛出明确错误
  - R7: 边界——空列表、不存在 id、持久化恢复均有强断言
  - R8: stats 实时正确、返回副本且不触发持久化写入
- 覆盖率命令：`node --test --experimental-test-coverage demo/test/`
  - `demo/src/todo-store.js`：line 97.78% / branch 97.06% / funcs 100%，未覆盖行 26-27
- 附加验证：`createStore` 传入纯文件名（`dirname='.'`）与多级不存在父目录均可正常创建文件（不影响验收结论）。

## 一致性声明

- `review-report.md` 结论行 `> conclusion: PASS_WITH_NOTES` 与 `review-report.json` 的 `conclusion` 一致。
- `issues` 中无 blocker，`requirements` 中无 FAIL，`conclusion` 非 PASS（与一致性硬规则相符）。
