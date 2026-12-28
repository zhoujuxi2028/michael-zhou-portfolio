// @ts-check
import { existsSync, mkdirSync, readFileSync, writeFileSync, renameSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createSeedData } from './seed.js';

const MODULE_DIR = dirname(fileURLToPath(import.meta.url));
/** 默认数据文件：projects/engineering/dual-agent-dev-review-demo/data/db.json */
export const DEFAULT_DATA_FILE = resolve(MODULE_DIR, '..', 'data', 'db.json');

/**
 * 校验 JSON 数据包含 tenants / orgs / roles / users 四个数组。
 * @param {any} data
 * @param {string} filePath
 * @returns {void}
 */
function assertValidData(data, filePath) {
  const valid =
    data &&
    typeof data === 'object' &&
    Array.isArray(data.tenants) &&
    Array.isArray(data.orgs) &&
    Array.isArray(data.roles) &&
    Array.isArray(data.users);
  if (!valid) {
    throw new Error(`Invalid data format in JSON file: ${filePath}`);
  }
}

/**
 * 打开（或首次创建）JSON 数据存储；返回内存数据与原子写盘 save。
 * @param {string} [filePath]
 * @param {() => any} [seedFactory]
 * @returns {{ filePath: string, data: any, save: () => void }}
 */
export function openStore(filePath = DEFAULT_DATA_FILE, seedFactory = createSeedData) {
  if (typeof filePath !== 'string' || filePath.trim() === '') {
    throw new Error('filePath must be a non-empty string');
  }

  mkdirSync(dirname(filePath), { recursive: true });

  /** @type {any} */
  let data;
  if (existsSync(filePath)) {
    const raw = readFileSync(filePath, 'utf8');
    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error(`Invalid JSON in data file: ${filePath}`);
    }
    assertValidData(data, filePath);
  } else {
    data = seedFactory();
    writeFileSync(filePath, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
  }

  /** 通过临时文件 + rename 原子写回数据文件。 */
  function save() {
    mkdirSync(dirname(filePath), { recursive: true });
    const tempFile = `${filePath}.tmp`;
    writeFileSync(tempFile, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
    renameSync(tempFile, filePath);
  }

  return { filePath, data, save };
}
