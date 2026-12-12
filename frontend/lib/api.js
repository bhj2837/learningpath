const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// 모든 요청에 타임아웃을 건다. 로드맵 생성은 서버가 즉시 202를 주므로 길 필요가 없다.
const REQUEST_TIMEOUT_MS = 20000;

const request = (path, { timeoutMs = REQUEST_TIMEOUT_MS, ...options } = {}) =>
  fetch(`${API_BASE}${path}`, {
    ...options,
    signal: AbortSignal.timeout(timeoutMs),
  })
    .catch((err) => {
      const timedOut = err?.name === 'TimeoutError' || err?.name === 'AbortError';
      throw new ApiError(
        timedOut
          ? '서버 응답이 늦어지고 있습니다. 잠시 후 다시 시도해주세요.'
          : '서버에 연결할 수 없습니다. 네트워크를 확인해주세요.',
        0
      );
    })
    .then(handleResponse);

export const getAuthHeaders = () => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('authToken') : null;
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Token ${token}` } : {}),
  };
};

/**
 * 상태 코드를 잃지 않도록 status를 실어 보낸다.
 * (호출부에서 err.message 문자열로 401을 판별하면 DRF의 {"detail": ...} 응답과
 *  맞지 않아 세션 만료를 놓치게 된다.)
 */
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isAuthError = status === 401 || status === 403;
  }
}

const handleResponse = async (res) => {
  if (res.status === 204) return null;

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const raw = data
      ? data.error || data.detail || Object.values(data)[0]
      : `요청에 실패했습니다. (HTTP ${res.status})`;
    const message = Array.isArray(raw) ? raw[0] : raw;
    throw new ApiError(message || `요청에 실패했습니다. (HTTP ${res.status})`, res.status);
  }

  return data;
};

/** 인증 만료 시 토큰을 정리한다. 호출부는 err.isAuthError로 분기하면 된다. */
export const clearSession = () => {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('authToken');
  localStorage.removeItem('username');
};

export const api = {
  // ── 인증 ──────────────────────────────────────────
  register: (username, email, password) =>
    request('/api/users/register/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, email, password }),
    }),

  login: (username, password) =>
    request(`/api/users/login/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    }),

  logout: () =>
    request(`/api/users/logout/`, {
      method: 'POST',
      headers: getAuthHeaders(),
    }),

  changePassword: (currentPassword, newPassword) =>
    request('/api/users/password/', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),

  getProfile: () =>
    request(`/api/users/profile/`, {
      headers: getAuthHeaders(),
    }),

  // ── 로드맵 ─────────────────────────────────────────
  getMeta: () =>
    request('/api/roadmaps/roadmaps/meta/', {
      headers: getAuthHeaders(),
    }),

  /** 페이지네이션 응답 {count, next, results}를 그대로 돌려준다. */
  getRoadmaps: (page = 1) =>
    request(`/api/roadmaps/roadmaps/?page=${page}`, {
      headers: getAuthHeaders(),
    }),

  getRoadmap: (id) =>
    request(`/api/roadmaps/roadmaps/${id}/`, {
      headers: getAuthHeaders(),
    }),

  generateRoadmap: (data) =>
    request(`/api/roadmaps/roadmaps/generate/`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    }),

  deleteRoadmap: (id) =>
    request(`/api/roadmaps/roadmaps/${id}/`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    }),

  /** 제목·학습 상태·시작일만 바꿀 수 있다 */
  updateRoadmap: (id, data) =>
    request(`/api/roadmaps/roadmaps/${id}/`, {
      method: 'PATCH',
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    }),

  // ── 주차 ───────────────────────────────────────────
  updateWeek: (id, data) =>
    request(`/api/roadmaps/weeks/${id}/`, {
      method: 'PATCH',
      headers: getAuthHeaders(),
      body: JSON.stringify(data),
    }),

  regenerateWeek: (id, instruction) =>
    request(`/api/roadmaps/weeks/${id}/regenerate/`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ instruction }),
      timeoutMs: 90000, // 한 주차를 AI가 다시 쓰는 동안 기다린다
    }),

  retryGeneration: (id) =>
    request(`/api/roadmaps/roadmaps/${id}/retry/`, {
      method: 'POST',
      headers: getAuthHeaders(),
    }),

  // ── 체크리스트 ─────────────────────────────────────
  createChecklist: (weekId, content) =>
    request('/api/roadmaps/checklists/', {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ week: weekId, content }),
    }),

  updateChecklist: (id, content) =>
    request(`/api/roadmaps/checklists/${id}/`, {
      method: 'PATCH',
      headers: getAuthHeaders(),
      body: JSON.stringify({ content }),
    }),

  deleteChecklist: (id) =>
    request(`/api/roadmaps/checklists/${id}/`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    }),

  toggleChecklist: (id) =>
    request(`/api/roadmaps/checklists/${id}/toggle_complete/`, {
      method: 'POST',
      headers: getAuthHeaders(),
    }),
};
