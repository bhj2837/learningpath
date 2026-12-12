/**
 * 화면 표현용 상수(색상·아이콘·예시 문구).
 *
 * 카테고리·수준 목록과 입력 범위는 여기 두지 않는다. 생성 화면이 백엔드
 * GET /api/roadmaps/roadmaps/meta/ 에서 받아 쓴다 (단일 출처).
 * 아래 색상/아이콘 맵은 키가 없으면 기본값으로 대체되므로 어긋나도 화면이 깨지지 않는다.
 */

export const CATEGORY_COLORS = {
  개발: 'bg-blue-100 text-blue-700',
  디자인: 'bg-pink-100 text-pink-700',
  언어: 'bg-green-100 text-green-700',
  비즈니스: 'bg-amber-100 text-amber-700',
  기타: 'bg-gray-100 text-gray-600',
}

export const DEFAULT_CATEGORY_COLOR = 'bg-gray-100 text-gray-600'

/** 로드맵 상태. value는 백엔드 Roadmap.STATUS_CHOICES와 동일하다. */
export const STATUS_OPTIONS = [
  { value: 'in_progress', label: '진행중', color: 'bg-yellow-100 text-yellow-700' },
  { value: 'completed', label: '완료', color: 'bg-green-100 text-green-700' },
  { value: 'paused', label: '일시중지', color: 'bg-gray-100 text-gray-600' },
]

export const statusInfo = (value) =>
  STATUS_OPTIONS.find((s) => s.value === value) || STATUS_OPTIONS[0]

/** 백엔드 _normalize_resources()가 보장하는 type 값만 키로 둔다. */
export const RESOURCE_ICONS = {
  video: '📹',
  article: '📰',
  course: '🎓',
  book: '📚',
  docs: '📄',
}

export const DEFAULT_RESOURCE_ICON = '🔗'

export const GOAL_EXAMPLES = [
  'React로 웹 개발 시작하기',
  'Python으로 데이터 분석 배우기',
  '영어 비즈니스 회화 마스터',
  'UI/UX 디자인 기초 익히기',
  'Django로 백엔드 API 개발',
]
