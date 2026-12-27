/**
 * Centralized API Client for Chancellor AI Frontend (Phase 13)
 * - Reads base URL from VITE_API_BASE_URL (defaults to http://127.0.0.1:8000).
 * - Uses sessionStorage for JWT (clears on tab close; avoids persistent localStorage exposure).
 *   Note: Full HttpOnly cookie auth would require backend cookie endpoints (Phase 12 uses Bearer JWT).
 * - Normalizes 401, 403, 404, 422, 429, 500 and network errors consistently.
 */

const TOKEN_KEY = 'chancellor_access_token';
let unauthorizedHandler = null;

export function getApiBaseUrl() {
  const envUrl = typeof import.meta !== 'undefined' && import.meta.env
    ? import.meta.env.VITE_API_BASE_URL
    : '';
  return (envUrl || 'http://127.0.0.1:8000').replace(/\/+$/, '');
}

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

export function getStoredToken() {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_KEY, token);
    } else {
      window.sessionStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode errors
  }
}

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

function formatHttpError(status, data) {
  if (data && typeof data.detail === 'string') {
    return data.detail;
  }
  if (data && Array.isArray(data.detail)) {
    return data.detail
      .map((err) => {
        const loc = Array.isArray(err.loc) ? err.loc.slice(1).join('.') : '';
        return loc ? `${loc}: ${err.msg}` : err.msg;
      })
      .join(' | ');
  }
  switch (status) {
    case 401: return 'Session expired or invalid credentials. Please log in again.';
    case 403: return 'Access denied: your role does not permit this action.';
    case 404: return 'Requested record was not found.';
    case 422: return 'Validation error: please check the submitted values.';
    case 429: return 'Too many requests. Please wait a moment and try again.';
    case 500: return 'Internal server error. Please try again or check backend logs.';
    default:  return `Request failed (HTTP ${status}).`;
  }
}

export async function apiRequest(path, { method = 'GET', body = null, auth = false } = {}) {
  const headers = {};
  if (body !== null) {
    headers['Content-Type'] = 'application/json';
  }
  if (auth) {
    const token = getStoredToken();
    if (!token) {
      throw new ApiError('Authentication required. Please log in.', 401);
    }
    headers['Authorization'] = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      'Unable to reach the Chancellor AI backend server. Please verify it is running.',
      0
    );
  }

  let data = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const message = formatHttpError(response.status, data);
    if (response.status === 401 && auth) {
      setStoredToken(null);
      if (typeof unauthorizedHandler === 'function') {
        unauthorizedHandler(message);
      }
    }
    throw new ApiError(message, response.status, data?.detail ?? null);
  }

  return data;
}

// ── Endpoint Helpers ──────────────────────────────────────────────────────────
export const api = {
  // System & Chat
  health: () => apiRequest('/health'),
  legacyHealth: () => apiRequest('/'),
  modelStatus: () => apiRequest('/model/status'),
  chat: (question) => apiRequest('/chat', { method: 'POST', body: { question } }),

  // Auth
  login: async (username, password) => {
    const data = await apiRequest('/auth/login', {
      method: 'POST',
      body: { username, password },
    });
    if (data?.access_token) {
      setStoredToken(data.access_token);
    }
    return data;
  },
  me: () => apiRequest('/auth/me', { auth: true }),
  changePassword: (current_password, new_password) =>
    apiRequest('/auth/change-password', {
      method: 'POST',
      body: { current_password, new_password },
      auth: true,
    }),
  registerStaff: (payload) =>
    apiRequest('/auth/register', { method: 'POST', body: payload, auth: true }),
  listUsers: () => apiRequest('/auth/users', { auth: true }),

  // Inventory & Product CRUD
  listInventory: ({ brand = '', category = '', inStock = false, includeArchived = false } = {}) => {
    const params = new URLSearchParams();
    if (brand) params.set('brand', brand);
    if (category) params.set('category', category);
    if (inStock) params.set('in_stock', 'true');
    if (includeArchived) params.set('include_archived', 'true');
    const qs = params.toString();
    return apiRequest(`/inventory${qs ? `?${qs}` : ''}`);
  },
  getProduct: (id) => apiRequest(`/inventory/${id}`),
  createProduct: (payload) =>
    apiRequest('/inventory', { method: 'POST', body: payload, auth: true }),
  updateProduct: (id, payload) =>
    apiRequest(`/inventory/${id}`, { method: 'PUT', body: payload, auth: true }),
  deleteProduct: (id) =>
    apiRequest(`/inventory/${id}`, { method: 'DELETE', auth: true }),

  // Stock & Sales
  updateStock: (payload) =>
    apiRequest('/inventory/stock', { method: 'PUT', body: payload, auth: true }),
  recordSale: (payload) =>
    apiRequest('/inventory/sale', { method: 'POST', body: payload, auth: true }),
  listSales: () => apiRequest('/sales', { auth: true }),
  salesHistory: () => apiRequest('/sales/history', { auth: true }),
  getSale: (id) => apiRequest(`/sales/${id}`, { auth: true }),

  // IMEI
  registerImei: (payload) =>
    apiRequest('/imei/register', { method: 'POST', body: payload, auth: true }),
  checkImei: (imeiNumber) =>
    apiRequest(`/imei/check?imei_number=${encodeURIComponent(imeiNumber)}`, { auth: true }),
  imeiHistory: (status = '') =>
    apiRequest(`/imei/history${status ? `?status=${encodeURIComponent(status)}` : ''}`, { auth: true }),
  getImeiById: (id) => apiRequest(`/imei/${id}`, { auth: true }),

  // Exchanges
  createExchange: (payload) =>
    apiRequest('/exchanges', { method: 'POST', body: payload, auth: true }),
  listExchanges: () => apiRequest('/exchanges', { auth: true }),

  // Admin / Dealers (Read-only)
  listDealers: () => apiRequest('/admin/dealers', { auth: true }),

  // Phase 15: LangGraph Agentic AI & Approvals
  agentStatus: () => apiRequest('/agent/status', { auth: true }),
  runAgent: (instruction, idempotency_key = null) =>
    apiRequest('/agent/run', {
      method: 'POST',
      body: idempotency_key ? { instruction, idempotency_key } : { instruction },
      auth: true,
    }),
  listAgentExecutions: () => apiRequest('/agent/executions', { auth: true }),
  listAgentApprovals: (status = '') =>
    apiRequest(`/agent/approvals${status ? `?status=${encodeURIComponent(status)}` : ''}`, {
      auth: true,
    }),
  approveAgentAction: (approvalId, decision_note = '') =>
    apiRequest(`/agent/approvals/${encodeURIComponent(approvalId)}/approve`, {
      method: 'POST',
      body: { decision_note: decision_note || null },
      auth: true,
    }),
  rejectAgentAction: (approvalId, decision_note = '') =>
    apiRequest(`/agent/approvals/${encodeURIComponent(approvalId)}/reject`, {
      method: 'POST',
      body: { decision_note: decision_note || null },
      auth: true,
    }),
};
