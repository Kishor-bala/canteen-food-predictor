const JSON_HEADERS = { 'Content-Type': 'application/json' };

function authHeaders(token) {
  return token ? { ...JSON_HEADERS, Authorization: `Bearer ${token}` } : JSON_HEADERS;
}

async function requestJson(url, options = {}, timeoutMs = 20000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(url, { ...options, signal: controller.signal });
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Request timed out. Please try again.');
    }
    throw new Error('Unable to reach server. Please check your connection and try again.');
  } finally {
    clearTimeout(timer);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      typeof data.detail === 'string'
        ? data.detail
        : data.detail?.errors?.join('; ') || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  firebaseSession: (idToken, payload = {}) =>
    requestJson('/api/auth/firebase-session', {
      method: 'POST',
      headers: authHeaders(idToken),
      body: JSON.stringify(payload),
    }),
  demoLogin: () => requestJson('/api/auth/demo', { method: 'POST' }),
  login: (email, password) =>
    requestJson('/api/auth/login', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ email, password }),
    }),
  register: (payload) =>
    requestJson('/api/auth/register', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify(payload),
    }),
  getMe: (token) => requestJson('/api/auth/me', { headers: authHeaders(token) }),
  listSaved: (token) => requestJson('/api/datasets/saved', { headers: authHeaders(token) }),
  saveDataset: (token, payload) =>
    requestJson('/api/datasets/save', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }),
  getCanteenProfiles: () => requestJson('/api/canteen/profiles'),
  getVenues: () => requestJson('/api/venues'),
  listEvents: (token) => requestJson('/api/events', { headers: authHeaders(token) }),
  saveEvent: (token, payload) =>
    requestJson('/api/events', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }),
  deleteEvent: (token, eventId) =>
    requestJson(`/api/events/${encodeURIComponent(eventId)}`, {
      method: 'DELETE',
      headers: authHeaders(token),
    }),
  generateTemplate: (payload) =>
    requestJson('/api/canteen/template', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify(payload),
    }),
  predictOrchestra: (token, payload) =>
    requestJson(
      '/api/predict/orchestra',
      {
        method: 'POST',
        headers: authHeaders(token),
        body: JSON.stringify(payload),
      },
      55000
    ),
  saveOverride: (token, payload) =>
    requestJson('/api/override', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }),
};
