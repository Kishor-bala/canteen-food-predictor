const JSON_HEADERS = { 'Content-Type': 'application/json' };

function authHeaders(token) {
  return token ? { ...JSON_HEADERS, Authorization: `Bearer ${token}` } : JSON_HEADERS;
}

async function handleJson(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      typeof data.detail === 'string'
        ? data.detail
        : data.detail?.errors?.join('; ') || 'Request failed';
    throw new Error(msg);
  }
  return data;
}

export const api = {
  firebaseSession: (idToken, payload = {}) =>
    fetch('/api/auth/firebase-session', {
      method: 'POST',
      headers: authHeaders(idToken),
      body: JSON.stringify(payload),
    }).then(handleJson),
  demoLogin: () => fetch('/api/auth/demo', { method: 'POST' }).then(handleJson),
  login: (email, password) =>
    fetch('/api/auth/login', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ email, password }),
    }).then(handleJson),
  register: (payload) =>
    fetch('/api/auth/register', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify(payload),
    }).then(handleJson),
  getMe: (token) =>
    fetch('/api/auth/me', { headers: authHeaders(token) }).then(handleJson),
  listSaved: (token) =>
    fetch('/api/datasets/saved', { headers: authHeaders(token) }).then(handleJson),
  saveDataset: (token, payload) =>
    fetch('/api/datasets/save', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }).then(handleJson),
  getCanteenProfiles: () => fetch('/api/canteen/profiles').then(handleJson),
  getVenues: () => fetch('/api/venues').then(handleJson),
  listEvents: (token) => fetch('/api/events', { headers: authHeaders(token) }).then(handleJson),
  saveEvent: (token, payload) =>
    fetch('/api/events', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }).then(handleJson),
  deleteEvent: (token, eventId) =>
    fetch(`/api/events/${encodeURIComponent(eventId)}`, {
      method: 'DELETE',
      headers: authHeaders(token),
    }).then(handleJson),
  generateTemplate: (payload) =>
    fetch('/api/canteen/template', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify(payload),
    }).then(handleJson),
  predictOrchestra: (token, payload) =>
    fetch('/api/predict/orchestra', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }).then(handleJson),
  saveOverride: (token, payload) =>
    fetch('/api/override', {
      method: 'POST',
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    }).then(handleJson),
};
