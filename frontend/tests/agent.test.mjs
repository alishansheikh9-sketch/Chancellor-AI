import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const storageMap = new Map();
globalThis.window = {
  sessionStorage: {
    getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
    setItem: (k, v) => storageMap.set(k, String(v)),
    removeItem: (k) => storageMap.delete(k),
  },
};

const { api, setStoredToken } = await import('../src/api/client.js');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');

test('api.runAgent sends Authorization header and instruction + idempotency_key', async () => {
  setStoredToken('agent-jwt-123');
  let captured = null;
  globalThis.fetch = async (url, init) => {
    captured = { url, method: init.method, headers: init.headers, body: JSON.parse(init.body) };
    return {
      ok: true,
      status: 200,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => ({ status: 'completed', execution_id: 'exec-1', message: 'Done', tool_calls: [] }),
    };
  };

  const res = await api.runAgent('Show low stock report', 'idem-123');
  assert.equal(res.status, 'completed');
  assert.equal(captured.method, 'POST');
  assert.ok(captured.url.endsWith('/agent/run'));
  assert.equal(captured.headers.Authorization, 'Bearer agent-jwt-123');
  assert.equal(captured.body.instruction, 'Show low stock report');
  assert.equal(captured.body.idempotency_key, 'idem-123');
  setStoredToken('');
});

test('api.approveAgentAction & rejectAgentAction hit /agent/approvals/{id}/approve|reject', async () => {
  setStoredToken('mgr-jwt');
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, method: init.method });
    return {
      ok: true,
      status: 200,
      headers: new Map([['content-type', 'application/json']]),
      json: async () => ({ approval_id: 'apr-1', status: 'approved_executed' }),
    };
  };

  await api.approveAgentAction('apr-1', 'OK');
  await api.rejectAgentAction('apr-2', 'No');
  assert.ok(calls[0].url.endsWith('/agent/approvals/apr-1/approve'));
  assert.ok(calls[1].url.endsWith('/agent/approvals/apr-2/reject'));
  setStoredToken('');
});

test('AgentAssistantSection gates Approve/Reject buttons to ADMIN and MANAGER', () => {
  const src = fs.readFileSync(
    path.join(frontendRoot, 'src', 'components', 'AgentAssistantSection.jsx'),
    'utf8'
  );
  assert.ok(src.includes("userRole === 'ADMIN' || userRole === 'MANAGER'"));
  assert.ok(src.includes('ConfirmDialog'));
});
