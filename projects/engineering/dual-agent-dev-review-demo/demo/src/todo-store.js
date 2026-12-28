// @ts-check
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

/** @typedef {{ id: number, title: string, completed: boolean }} TodoItem */

/**
 * 创建 Todo JSON 文件存储（首次调用写入空数据）。
 * @param {string} filePath
 * @returns {{
 *   add: (title: string) => TodoItem,
 *   list: () => TodoItem[],
 *   complete: (id: number) => TodoItem,
 *   remove: (id: number) => TodoItem,
 *   stats: () => { total: number, completed: number, pending: number },
 * }}
 */
export function createStore(filePath) {
  if (typeof filePath !== 'string' || filePath.trim() === '') {
    throw new Error('filePath must be a non-empty string');
  }

  mkdirSync(dirname(filePath), { recursive: true });

  /** @type {any} */
  let state;
  if (existsSync(filePath)) {
    const raw = readFileSync(filePath, 'utf8');
    try {
      state = JSON.parse(raw);
    } catch {
      throw new Error(`Invalid JSON in store file: ${filePath}`);
    }
    if (
      !state ||
      typeof state !== 'object' ||
      !Array.isArray(state.items) ||
      !Number.isInteger(state.nextId) ||
      state.nextId < 1
    ) {
      throw new Error(`Invalid store data format in file: ${filePath}`);
    }
    state = {
      nextId: state.nextId,
      items: state.items.map((/** @type {any} */ item) => ({
        id: item.id,
        title: item.title,
        completed: Boolean(item.completed),
      })),
    };
  } else {
    state = { nextId: 1, items: [] };
    persist();
  }

  /** 将当前状态写回 JSON 文件。 */
  function persist() {
    writeFileSync(filePath, `${JSON.stringify(state, null, 2)}\n`, 'utf8');
  }

  /**
   * 新增待办并返回副本。
   * @param {string} title
   * @returns {TodoItem}
   */
  function add(title) {
    if (typeof title !== 'string' || title.trim() === '') {
      throw new Error('title must be a non-empty string');
    }
    const item = { id: state.nextId, title, completed: false };
    state.nextId += 1;
    state.items.push(item);
    persist();
    return { ...item };
  }

  /**
   * 按 id 升序返回全部待办副本。
   * @returns {TodoItem[]}
   */
  function list() {
    return state.items
      .map((/** @type {TodoItem} */ item) => ({ ...item }))
      .sort(
        (/** @type {TodoItem} */ left, /** @type {TodoItem} */ right) => left.id - right.id,
      );
  }

  /**
   * 标记待办为完成（重复完成幂等）并返回副本。
   * @param {number} id
   * @returns {TodoItem}
   */
  function complete(id) {
    const item = state.items.find((/** @type {TodoItem} */ candidate) => candidate.id === id);
    if (!item) {
      throw new Error(`Todo not found: ${id}`);
    }
    // 重复 complete 幂等：已完成的项保持 completed: true，不抛错（设计决策 D3）
    item.completed = true;
    persist();
    return { ...item };
  }

  /**
   * 删除待办并返回被删除项的副本。
   * @param {number} id
   * @returns {TodoItem}
   */
  function remove(id) {
    const index = state.items.findIndex((/** @type {TodoItem} */ candidate) => candidate.id === id);
    if (index === -1) {
      throw new Error(`Todo not found: ${id}`);
    }
    const [removed] = state.items.splice(index, 1);
    persist();
    return { ...removed };
  }

  /**
   * 返回统计信息（不触发写盘）。
   * @returns {{ total: number, completed: number, pending: number }}
   */
  function stats() {
    const total = state.items.length;
    const completed = state.items.filter((/** @type {TodoItem} */ item) => item.completed).length;
    return { total, completed, pending: total - completed };
  }

  return { add, list, complete, remove, stats };
}
