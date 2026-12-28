import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { randomUUID } from 'node:crypto';

export function createStore(path) {
  let pending = Promise.resolve();
  async function list() {
    try {
      const data = JSON.parse(await readFile(path, 'utf8'));
      if (!Array.isArray(data)) throw new Error('报告文件格式错误');
      return data;
    } catch (error) {
      if (error.code === 'ENOENT') return [];
      throw error;
    }
  }
  function append(item) {
    const operation = pending.then(async () => {
      const items = await list();
      if (items.some((entry) => entry.id === item.id)) throw new Error('报告 ID 重复');
      items.push(item);
      await mkdir(dirname(path), { recursive: true, mode: 0o700 });
      const temp = `${path}.${randomUUID()}.tmp`;
      await writeFile(temp, JSON.stringify(items, null, 2), { mode: 0o600, flag: 'wx' });
      await rename(temp, path);
    });
    pending = operation.catch(() => {});
    return operation;
  }
  return { list, append };
}
