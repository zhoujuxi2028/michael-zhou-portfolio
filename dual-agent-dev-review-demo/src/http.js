// @ts-check

/** HTTP 层业务错误，由 router 统一转换为错误响应体。 */
export class HttpError extends Error {
  /**
   * @param {number} status HTTP 状态码
   * @param {string} code 业务错误码
   * @param {string} message 错误提示
   * @param {{ field?: string, fields?: Record<string, string> }} [extra]
   */
  constructor(status, code, message, extra = {}) {
    super(message);
    this.name = 'HttpError';
    this.status = status;
    this.code = code;
    this.field = extra.field;
    if (extra.fields) {
      this.fields = extra.fields;
    }
  }
}

/**
 * 发送 JSON 响应；响应已结束时静默跳过。
 * @param {import('node:http').ServerResponse} res
 * @param {number} status
 * @param {unknown} payload
 * @param {Record<string, string>} [headers]
 */
export function sendJson(res, status, payload, headers = {}) {
  if (res.writableEnded) {
    return;
  }
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    ...headers,
  });
  res.end(JSON.stringify(payload));
}

/**
 * 发送统一错误响应体 `{ error: { code, message, field?, fields? } }`。
 * @param {import('node:http').ServerResponse} res
 * @param {number} status
 * @param {string} code
 * @param {string} message
 * @param {{ field?: string, fields?: Record<string, string> }} [extra]
 */
export function sendError(res, status, code, message, extra = {}) {
  /** @type {{ code: string, message: string, field?: string, fields?: Record<string, string> }} */
  const error = { code, message };
  if (extra.field !== undefined) {
    error.field = extra.field;
  }
  if (extra.fields !== undefined) {
    error.fields = extra.fields;
  }
  sendJson(res, status, { error });
}

/**
 * 读取并解析 JSON 请求体；空请求体返回 `{}`，超出上限抛出 400。
 * @param {import('node:http').IncomingMessage} req
 * @param {number} [maxBytes]
 * @returns {Promise<Record<string, any>>}
 */
export function readJsonBody(req, maxBytes = 1024 * 1024) {
  return new Promise((resolve, reject) => {
    /** @type {Buffer[]} */
    const chunks = [];
    let size = 0;
    let settled = false;
    req.on('data', (chunk) => {
      if (settled) {
        return;
      }
      size += chunk.length;
      if (size > maxBytes) {
        settled = true;
        reject(new HttpError(400, 'BODY_TOO_LARGE', '请求体过大'));
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      if (settled) {
        return;
      }
      settled = true;
      const raw = Buffer.concat(chunks).toString('utf8').trim();
      if (raw === '') {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch {
        reject(new HttpError(400, 'INVALID_JSON', '请求体不是合法 JSON'));
      }
    });
    req.on('error', (error) => {
      if (!settled) {
        settled = true;
        reject(error);
      }
    });
  });
}

/**
 * 构造未登录错误（401 UNAUTHORIZED）。
 * @returns {HttpError}
 */
export function unauthorized() {
  return new HttpError(401, 'UNAUTHORIZED', '未登录或会话已失效');
}

/**
 * 解码 URL 路径片段；非法编码时原样返回。
 * @param {string} value
 * @returns {string}
 */
export function decodeSegment(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}
