const API_BASE = '/api';
const TOKEN_STORAGE_KEY = 'speakbloom_access_token';

export function setAuthToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function getAuthToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || '';
}

async function request(path, options = {}, retries = 2) {
  let lastError;
  const token = getAuthToken();
  const mergedHeaders = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const res = await fetch(`${API_BASE}${path}`, {
        ...options,
        headers: mergedHeaders,
      });
      const isJson = res.headers.get('content-type')?.includes('application/json');
      const data = isJson ? await res.json() : null;
      if (!res.ok) {
        const message = data?.detail || `Request failed (${res.status})`;
        const err = new Error(message);
        err.status = res.status;
        throw err;
      }
      return data;
    } catch (err) {
      lastError = err;
      const shouldRetry = !err.status || err.status >= 500 || err.status === 429;
      if (!shouldRetry || attempt === retries) {
        throw lastError;
      }
      // Exponential backoff: 500ms, 1000ms
      await new Promise((r) => setTimeout(r, 500 * 2 ** attempt));
    }
  }
  throw lastError;
}

export const api = {
  health: () => request('/health'),
  prompts: (learnerId, excludePrompts = []) => {
    const params = new URLSearchParams();
    if (learnerId) params.set('learner_id', learnerId);
    if (excludePrompts.length > 0) params.set('exclude', excludePrompts.join('|'));
    const qs = params.toString();
    return request(qs ? `/prompts?${qs}` : '/prompts');
  },
  settingsOptions: () => request('/settings/options'),
  getLearner: (learnerId) => request(`/learners/${encodeURIComponent(learnerId)}`),
  createLearner: (payload) =>
    request('/learners', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updateLearnerSettings: (learnerId, payload) =>
    request(`/learners/${learnerId}/settings`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  analyzeText: (payload) =>
    request('/sessions/analyze-text', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payload.learner_id ? { 'X-Learner-Id': payload.learner_id } : {}),
      },
      body: JSON.stringify(payload),
    }),
  analyzeAudio: ({
    learnerId,
    promptTopic,
    audioBlob,
    durationSeconds = 0,
    realtimeSignals = {},
    filename = 'recording.webm',
  }) => {
    const form = new FormData();
    form.append('learner_id', learnerId);
    form.append('prompt_topic', promptTopic);
    form.append('duration_seconds', String(durationSeconds));
    form.append('realtime_signals', JSON.stringify(realtimeSignals));
    form.append('audio', audioBlob, filename);
    return request('/sessions/analyze-audio', {
      method: 'POST',
      headers: { 'X-Learner-Id': learnerId },
      body: form,
    });
  },
  submitPracticeText: (payload) =>
    request('/practice/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  submitPracticeAudio: ({ sessionId, learnerId, targetSentence, expressionLevel, audioBlob }) => {
    const form = new FormData();
    form.append('session_id', sessionId);
    form.append('learner_id', learnerId);
    form.append('target_sentence', targetSentence);
    form.append('expression_level', expressionLevel);
    form.append('audio', audioBlob, 'practice.webm');
    return request('/practice/submit-audio', {
      method: 'POST',
      body: form,
    });
  },
  getProgress: (learnerId) => request(`/progress/${learnerId}`),
  deleteMemory: (learnerId, memoryId) =>
    request(`/memories/${learnerId}/${memoryId}`, { method: 'DELETE' }),
  syncOffline: (learnerId, items) =>
    request(`/sync/${learnerId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Learner-Id': learnerId },
      body: JSON.stringify({ items }),
    }),
  exportData: (learnerId) => request(`/privacy/export/${learnerId}`),
  deleteAllData: (learnerId) =>
    request(`/privacy/delete/${learnerId}`, { method: 'DELETE' }),
};
