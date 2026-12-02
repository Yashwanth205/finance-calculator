const API_BASE = '/api';
const TOKEN_KEY = 'ri_auth_token';

let unauthorizedHandler = null;

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}, { skipAuthRedirect = false } = {}) {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && !skipAuthRedirect && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-json error body
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }

  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res.text();
}

export const api = {
  // Auth
  login: (payload) =>
    request(
      '/auth/login',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      { skipAuthRedirect: true }
    ),
  register: (payload) =>
    request(
      '/auth/register',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      { skipAuthRedirect: true }
    ),
  logout: () => request('/auth/logout', { method: 'POST' }, { skipAuthRedirect: true }),
  me: () => request('/auth/me', {}, { skipAuthRedirect: true }),
  listUsers: () => request('/auth/users'),
  updateUserRole: (userId, role) =>
    request(`/auth/users/${userId}/role`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role }),
    }),
  updateUserStatus: (userId, isActive) =>
    request(`/auth/users/${userId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_active: isActive }),
    }),

  // Analytics & Governance
  getOverview: () => request('/overview'),
  getForensics: () => request('/forensics'),
  getCustomers: () => request('/customers'),
  getInitiatives: () => request('/initiatives'),
  runSimulation: (payload, logAudit = false) =>
    request(`/simulator/run?log_audit=${logAudit ? 'true' : 'false'}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getEvidence: () => request('/evidence'),
  createDecision: (payload) =>
    request('/evidence/decisions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateDecision: (decisionId, payload) =>
    request(`/evidence/decisions/${decisionId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  exportReport: (format = 'markdown') => request(`/evidence/report/export?format=${format}`),
  listDatasets: () => request('/datasets'),
  activateDataset: (datasetId) => request(`/datasets/${datasetId}/activate`, { method: 'POST' }),
  resetSyntheticDemo: () => request('/datasets/reset-synthetic', { method: 'POST' }),
  importDataset: (formData) =>
    request('/datasets/import', {
      method: 'POST',
      body: formData,
    }),

  // AI Assistant
  getAssistantContext: (moduleName) =>
    request(`/assistant/context?module=${encodeURIComponent(moduleName)}`),
  streamAssistantChat: async (payload, { onMeta, onDelta, onDone, onError, signal }) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/assistant/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (res.status === 401 && unauthorizedHandler) {
      unauthorizedHandler();
    }

    if (!res.ok) {
      let message = `Assistant request failed (${res.status})`;
      try {
        const errData = await res.json();
        if (errData?.detail) {
          message = typeof errData.detail === 'string' ? errData.detail : JSON.stringify(errData.detail);
        }
      } catch {
        // ignore parse error
      }
      throw new Error(message);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split('\n\n');
      buffer = frames.pop() || '';

      for (const frame of frames) {
        if (!frame.trim()) continue;
        let eventName = 'message';
        let dataLines = [];
        for (const line of frame.split('\n')) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (dataLines.length === 0) continue;
        const parsed = JSON.parse(dataLines.join('\n'));
        if (eventName === 'meta') onMeta?.(parsed);
        else if (eventName === 'delta') onDelta?.(parsed.text || '');
        else if (eventName === 'done') onDone?.(parsed);
        else if (eventName === 'error') onError?.(parsed.detail || 'Streaming error');
      }
    }
  },
};
