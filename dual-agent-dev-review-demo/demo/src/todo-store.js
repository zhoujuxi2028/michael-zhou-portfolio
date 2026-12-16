import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

export function createStore(filePath) {
  if (typeof filePath !== 'string' || filePath.trim() === '') {
    throw new Error('filePath must be a non-empty string');
  }

  mkdirSync(dirname(filePath), { recursive: true });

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
      items: state.items.map((item) => ({
        id: item.id,
        title: item.title,
        completed: Boolean(item.completed),
      })),
    };
  } else {
    state = { nextId: 1, items: [] };
    persist();
  }

  function persist() {
    writeFileSync(filePath, `${JSON.stringify(state, null, 2)}\n`, 'utf8');
  }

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

  function list() {
    return state.items
      .map((item) => ({ ...item }))
      .sort((left, right) => left.id - right.id);
  }

  function complete(id) {
    const item = state.items.find((candidate) => candidate.id === id);
    if (!item) {
      throw new Error(`Todo not found: ${id}`);
    }
    // 重复 complete 幂等：已完成的项保持 completed: true，不抛错（设计决策 D3）
    item.completed = true;
    persist();
    return { ...item };
  }

  function remove(id) {
    const index = state.items.findIndex((candidate) => candidate.id === id);
    if (index === -1) {
      throw new Error(`Todo not found: ${id}`);
    }
    const [removed] = state.items.splice(index, 1);
    persist();
    return { ...removed };
  }

  function stats() {
    const total = state.items.length;
    const completed = state.items.filter((item) => item.completed).length;
    return { total, completed, pending: total - completed };
  }

  return { add, list, complete, remove, stats };
}
