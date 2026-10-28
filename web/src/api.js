// Thin client for the RepairMind FastAPI backend (contract: docs/API.md).
// Every call except status / register / login carries the bearer token; any 401 on an
// authenticated call clears the token and notifies the app so it can show sign-in.

const TOKEN_KEY = 'rm-token';

function readStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

// In-memory copy so the app keeps working even when storage throws (private mode etc.).
let token = readStoredToken();
let unauthorizedHandler = null;

export function getToken() {
  return token;
}

export function setToken(next) {
  token = next || null;
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable - token lives in memory for this tab only */
  }
}

export function onUnauthorized(handler) {
  unauthorizedHandler = handler;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function errorMessage(data, status) {
  const detail = data && data.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
  if (detail) return JSON.stringify(detail);
  return `Request failed (${status})`;
}

async function request(path, { auth = true, headers = {}, ...options } = {}) {
  const finalHeaders = { ...headers };
  if (auth && token) finalHeaders.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(path, { ...options, headers: finalHeaders });
  } catch {
    throw new ApiError('Cannot reach the RepairMind server. Check that "python app.py" is running.', 0);
  }

  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    if (res.status === 401 && auth) {
      setToken(null);
      if (unauthorizedHandler) unauthorizedHandler();
      throw new ApiError('Your session has ended. Please sign in again.', 401);
    }
    throw new ApiError(errorMessage(data, res.status), res.status);
  }
  return data;
}

const postJSON = (path, body, opts = {}) =>
  request(path, {
    ...opts,
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  });

const postFile = (path, file, filename) => {
  const form = new FormData();
  if (filename) form.append('file', file, filename);
  else form.append('file', file);
  return request(path, { method: 'POST', body: form });
};

const sid = (id) => encodeURIComponent(id);

export const api = {
  // public
  status: () => request('/api/status', { auth: false }),
  register: (body) => postJSON('/api/auth/register', body, { auth: false }),
  login: (body) => postJSON('/api/auth/login', body, { auth: false }),

  // account
  me: () => request('/api/auth/me'),
  logout: () => postJSON('/api/auth/logout', {}),
  changePassword: (body) => postJSON('/api/auth/password', body),

  // diagnosis
  identifyImage: (file) => postFile('/api/identify-image', file),
  transcribe: (blob) => postFile('/api/transcribe', blob, 'complaint.webm'),
  createSession: (body) => postJSON('/api/sessions', body),
  getSession: (id) => request(`/api/sessions/${sid(id)}`),
  manualDecision: (id, use) => postJSON(`/api/sessions/${sid(id)}/manual-decision`, { use }),
  cancelSession: (id) => postJSON(`/api/sessions/${sid(id)}/cancel`, {}),
  guideConfirm: (id, issue) => postJSON(`/api/sessions/${sid(id)}/guide/confirm`, { issue }),
  guideAnswer: (id, answer) => postJSON(`/api/sessions/${sid(id)}/guide/answer`, { answer }),
  manualUpload: (id, file) => postFile(`/api/sessions/${sid(id)}/manual-upload`, file),
  answer: (id, answer) => postJSON(`/api/sessions/${sid(id)}/answer`, { answer }),
  chat: (id, question) => postJSON(`/api/sessions/${sid(id)}/chat`, { question }),

  // history (per user) & evaluation (public)
  history: () => request('/api/history'),
  historyItem: (id) => request(`/api/history/${sid(id)}`),
  evaluation: () => request('/api/evaluation', { auth: false }),
};

// Signed-in binary download (the PDF report): fetch with the token, then save the file.
export async function downloadFile(path, filename) {
  let res;
  try {
    res = await fetch(path, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  } catch {
    throw new ApiError('Cannot reach the RepairMind server. Check that "python app.py" is running.', 0);
  }
  if (!res.ok) {
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    if (res.status === 401) {
      setToken(null);
      if (unauthorizedHandler) unauthorizedHandler();
      throw new ApiError('Your session has ended. Please sign in again.', 401);
    }
    throw new ApiError(errorMessage(data, res.status), res.status);
  }
  saveBlob(await res.blob(), filename);
}

export const downloadReportPdf = (id) =>
  downloadFile(`/api/history/${sid(id)}/pdf`, `RepairMind_report_${id}.pdf`);

export function downloadJSON(data, filename) {
  saveBlob(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), filename);
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
