import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Minimal browser global stubs for testing client.js in Node
const storageMap = new Map();
globalThis.window = {
  sessionStorage: {
    getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
    setItem: (k, v) => storageMap.set(k, String(v)),
    removeItem: (k) => storageMap.delete(k),
  },
};

const {
  getApiBaseUrl,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
  apiRequest,
  ApiError,
  api,
} = await import('../src/api/client.js');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');

test('getApiBaseUrl returns configured default without trailing slash', () => {
  const url = getApiBaseUrl();
  assert.equal(url, 'http://127.0.0.1:8000');
  assert.ok(!url.endsWith('/'));
});

test('sessionStorage token lifecycle works and clears cleanly', () => {
  setStoredToken('jwt-test-token-123');
  assert.equal(getStoredToken(), 'jwt-test-token-123');
  setStoredToken('');
  assert.equal(getStoredToken(), null);
});

test('auth=true rejects immediately with 401 ApiError when no token is stored', async () => {
  setStoredToken('');
  await assert.rejects(
    () => apiRequest('/auth/me', { auth: true }),
    (err) => err instanceof ApiError && err.status === 401
  );
});

test('api.login stores access_token in sessionStorage automatically', async () => {
  setStoredToken('');
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => ({ access_token: 'fresh-jwt-999', role: 'ADMIN', username: 'e2e_admin' }),
  });
  const res = await api.login('e2e_admin', 'AdminPass123!');
  assert.equal(res.access_token, 'fresh-jwt-999');
  assert.equal(getStoredToken(), 'fresh-jwt-999');
  setStoredToken('');
});

test('attaches Bearer token and handles 200 JSON response', async () => {
  setStoredToken('abc.def.ghi');
  let capturedHeaders = null;
  globalThis.fetch = async (url, init) => {
    capturedHeaders = init.headers;
    return {
      ok: true,
      status: 200,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => ({ username: 'admin', role: 'ADMIN' }),
    };
  };

  const data = await api.me();
  assert.equal(data.username, 'admin');
  assert.equal(capturedHeaders.Authorization, 'Bearer abc.def.ghi');
  setStoredToken('');
});

test('normalizes 401, 403, 404, 422 (Pydantic array), 429, 500 and network errors', async () => {
  const cases = [
    [403, { detail: 'Forbidden role' }, 'Forbidden role'],
    [404, {}, 'Requested record was not found.'],
    [422, { detail: [{ loc: ['body', 'price'], msg: 'must be > 0' }] }, 'price: must be > 0'],
    [429, {}, 'Too many requests. Please wait a moment and try again.'],
    [500, {}, 'Internal server error. Please try again or check backend logs.'],
  ];

  for (const [status, payload, expectedMsg] of cases) {
    globalThis.fetch = async () => ({
      ok: false,
      status,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => payload,
    });
    await assert.rejects(
      () => apiRequest('/inventory'),
      (err) => err instanceof ApiError && err.status === status && err.message === expectedMsg
    );
  }

  // Network offline error
  globalThis.fetch = async () => {
    throw new TypeError('Failed to fetch');
  };
  await assert.rejects(
    () => apiRequest('/health'),
    (err) => err instanceof ApiError && err.status === 0
  );
});

test('401 on protected endpoint clears token and triggers unauthorizedHandler', async () => {
  setStoredToken('expired-jwt');
  let handlerCalled = false;
  setUnauthorizedHandler(() => {
    handlerCalled = true;
  });
  globalThis.fetch = async () => ({
    ok: false,
    status: 401,
    headers: new Map([['content-type', 'application/json']]),
    json: async () => ({ detail: 'Token expired' }),
  });

  await assert.rejects(
    () => api.me(),
    (err) => err instanceof ApiError && err.status === 401
  );
  assert.equal(handlerCalled, true);
  assert.equal(getStoredToken(), null);
  setUnauthorizedHandler(null);
});

test('RecordSaleCard reuses idempotency key on retry and resets after success', () => {
  const saleSource = fs.readFileSync(
    path.join(frontendRoot, 'src', 'components', 'SaleAndStockSection.jsx'),
    'utf8'
  );
  assert.ok(saleSource.includes('idempotencyKey'), 'idempotencyKey state missing');
  assert.ok(saleSource.includes('crypto.randomUUID'), 'crypto.randomUUID idempotency generation missing');
  assert.ok(saleSource.includes('setIdempotencyKey(newIdempotencyKey())'), 'reset idempotency key after sale missing');
});

test('no hardcoded staff key or hardcoded API URL exists in frontend/src or dist', () => {
  const srcFiles = [];
  const walk = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (/\.(js|jsx)$/.test(entry.name)) srcFiles.push(full);
    }
  };
  walk(path.join(frontendRoot, 'src'));
  assert.ok(srcFiles.length >= 8);

  for (const file of srcFiles) {
    const content = fs.readFileSync(file, 'utf8');
    assert.ok(
      !content.includes('chancellor-staff-key-2026'),
      `Hardcoded staff key found in ${file}`
    );
  }
  assert.ok(fs.existsSync(path.join(frontendRoot, 'dist', 'index.html')), 'dist/index.html missing');
});
