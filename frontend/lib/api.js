const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// 모든 요청에 타임아웃을 건다. AI 생성도 서버가 즉시 202를 주므로 길 필요가 없다.
const REQUEST_TIMEOUT_MS = 20000;

const request = (path, options = {}) =>
  fetch(`${API_BASE}${path}`, {
    ...options,
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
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

  updateRoadmapStatus: (id, status) =>
    request(`/api/roadmaps/roadmaps/${id}/`, {
      method: 'PATCH',
      headers: getAuthHeaders(),
      body: JSON.stringify({ status }),
    }),

  retryGeneration: (id) =>
    request(`/api/roadmaps/roadmaps/${id}/retry/`, {
      method: 'POST',
      headers: getAuthHeaders(),
    }),

  // ── 체크리스트 ─────────────────────────────────────
  toggleChecklist: (id) =>
    request(`/api/roadmaps/checklists/${id}/toggle_complete/`, {
      method: 'POST',
      headers: getAuthHeaders(),
    }),
};
