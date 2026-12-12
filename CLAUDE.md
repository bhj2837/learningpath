# 러닝패스(LearningPath) — 프로젝트 컨텍스트

## 개요
Claude API 기반 개인 맞춤 학습 로드맵 자동 생성 플랫폼.
목표·기간·수준을 입력하면 주차별 학습계획, 학습자료, 실습 프로젝트, 체크리스트를 자동 생성한다.

## 기술 스택
- Backend: Python 3.11 / Django 5.2 / Django REST Framework
- Frontend: Next.js 16 (App Router, JavaScript, React 19) / Tailwind CSS
- DB: SQLite(개발) / PostgreSQL(운영, `DATABASE_URL`로 전환)
- AI: Anthropic Claude API (`anthropic` 패키지)
- 배포: Railway(백엔드) / Vercel(프론트엔드)

## 디렉터리 구조
```
learningpath/
├── backend/
│   ├── config/          # settings, urls, wsgi
│   ├── roadmaps/        # Roadmap / Week / Checklist, ai.py(Claude 호출), generation.py(백그라운드 생성)
│   ├── users/           # 회원가입·로그인·프로필 (만료되는 Token 인증)
│   ├── manage.py
│   ├── pyproject.toml   # ruff 설정
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── components/  # Header 등 공용 컴포넌트
│   │   └── ...          # /, /auth, /create, /dashboard, /profile, /roadmaps/[id] (WeekCard.js)
│   └── lib/
│       ├── api.js       # API 클라이언트 (ApiError로 status 전달)
│       ├── dates.js     # 시작일 기준 주차 날짜·이번 주 계산
│       ├── constants.js # 표현용 색상·아이콘·예시 문구 (선택지 목록은 /meta API)
│       └── useAuth.js   # useRequireAuth / useIsLoggedIn
├── .github/workflows/ci.yml  # + dependabot.yml
├── scripts/ci_local.sh  # 로컬 CI
├── .editorconfig        # UTF-8 / LF 고정 (아래 주의사항 1번 재발 방지)
├── .env.example         # 환경변수 템플릿 (실제 .env는 커밋 금지)
├── railway.toml         # 백엔드 시작 명령의 유일한 출처 (Procfile 없음)
└── README.md
```

## 데이터 모델
| 모델 | 주요 필드 |
|---|---|
| `Roadmap` | user(FK), title, goal, category, duration_weeks, daily_hours, current_level, status, start_date, generation_status, generation_error |
| `Week` | roadmap(FK), week_number, title, description, estimated_hours, resources(JSON), project_suggestion |
| `Checklist` | week(FK), content, is_completed, completed_at |

`Roadmap.generation_status`(pending/ready/failed)는 AI 생성 진행 상태다. 학습 상태인 `status`와 별개.
`Week`는 `(roadmap, week_number)` 유니크 제약이 걸려 있다.

### AI 생성 흐름
`generate` API가 pending 로드맵을 만들고 즉시 202 → `roadmaps/generation.py`의 스레드 풀이
`roadmaps/ai.py`(Structured outputs, 스트리밍)로 Claude를 호출해 주차를 채우고 ready/failed로 바꾼다.
프론트 상세 화면은 pending 동안 3초마다 폴링한다. 10분 넘은 pending은 조회 시 failed로 정리된다.
별도 큐(Redis/Celery) 없이 프로세스 내 스레드를 쓰는 것은 포트폴리오 규모를 위한 의도된 선택이다.
진도는 별도 모델 없이 `Checklist.is_completed` 집계로만 계산한다.
체크리스트를 모두 끝내면 `Roadmap.sync_status_with_progress()`가 상태를 '완료'로, 하나라도 미완료가 되면
'진행중'으로 되돌린다('일시중지'는 사용자가 고른 상태라 건드리지 않는다).

### 백엔드 ↔ 프론트 동기화
카테고리·수준·상태 목록과 생성 입력 범위는 **백엔드가 단일 출처**다.
생성 화면은 `GET /api/roadmaps/roadmaps/meta/`로 받아 쓰므로 프론트에 하드코딩하지 않는다.
`constants.js`에는 표현용 맵(카테고리 색상, 상태 색상, 자료 아이콘)만 있고,
키가 없으면 기본값으로 대체되므로 새 값을 추가해도 화면이 깨지지 않는다(색만 기본값).

## API 엔드포인트
```
POST   /api/users/register/                          회원가입 (인증 불필요)
POST   /api/users/login/                             로그인 (인증 불필요)
POST   /api/users/logout/
GET    /api/users/profile/                           프로필 + 진도 통계
POST   /api/users/password/                          비밀번호 변경 (기존 토큰 폐기, 새 토큰 반환)

GET    /api/roadmaps/roadmaps/                       내 로드맵 목록 (페이지당 20, 주차 없이 진도 집계만)
GET    /api/roadmaps/roadmaps/meta/                  생성 화면 선택지·입력 범위
POST   /api/roadmaps/roadmaps/generate/              AI 로드맵 생성 시작 → 202 + pending (throttle: 10/시간, 하루 5개)
POST   /api/roadmaps/roadmaps/{id}/retry/            생성 실패한 로드맵 재시도 (같은 throttle)
GET    /api/roadmaps/roadmaps/{id}/
PATCH  /api/roadmaps/roadmaps/{id}/                  제목·학습 상태·시작일만 수정 가능
DELETE /api/roadmaps/roadmaps/{id}/

PATCH  /api/roadmaps/weeks/{id}/                     주차 내용 수정 (생성·삭제 없음)
POST   /api/roadmaps/weeks/{id}/regenerate/          이 주차만 AI로 다시 생성 (동기, instruction 선택, 생성 throttle 공유)
POST   /api/roadmaps/checklists/                     체크리스트 항목 추가
PATCH  /api/roadmaps/checklists/{id}/                항목 내용 수정 (완료 여부는 토글로만)
DELETE /api/roadmaps/checklists/{id}/
POST   /api/roadmaps/checklists/{id}/toggle_complete/  응답에 roadmap_status 포함

GET    /healthz/                                     헬스체크 (인증 불필요)
```

모든 `roadmaps` 계열 ViewSet은 **요청자 소유 데이터만** 반환하도록 `get_queryset()`에서 필터링한다.
신규 ViewSet 추가 시 이 규칙을 반드시 지킬 것.

## 환경변수
`.env.example`를 복사해 `.env`를 만들고 값을 채운다. **`.env`는 절대 커밋하지 않는다.**

| 변수 | 필수 | 설명 |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | Anthropic 콘솔에서 발급 |
| `DJANGO_SECRET_KEY` | 운영 필수 | `DJANGO_DEBUG=False`면 미설정 시 기동 실패 |
| `DJANGO_DEBUG` | | 기본값 `False`. 로컬에서만 `True` |
| `ALLOWED_HOSTS` | 운영 필수 | 쉼표 구분 |
| `CORS_ALLOWED_ORIGINS` | | 쉼표 구분 |
| `DATABASE_URL` | | 미설정 시 SQLite |
| `ANTHROPIC_MODEL` | | 기본값 `claude-haiku-5-5` |
| `ANTHROPIC_EFFORT` | | 기본값 `low` |
| `TOKEN_TTL_DAYS` | | 로그인 토큰 유효 기간(일), 기본값 `14` |
| `ROADMAP_DAILY_LIMIT` | | 사용자별 24시간 생성 한도, 기본값 `5` |
| `ROADMAP_FAKE_AI` | | `True`면 가짜 AI(데모·E2E 전용, DEBUG에서만) |

프론트엔드는 `NEXT_PUBLIC_API_URL`로 백엔드 주소를 지정한다.

## 로컬 실행
```bash
# 백엔드
cd backend
python -m venv venv && source venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

# 프론트엔드
cd frontend
npm install
npm run dev
```

## 테스트 · 린트
```bash
bash scripts/ci_local.sh                   # CI와 같은 검사 전체 (PYTHON=..., SKIP_E2E=1 지원)
cd backend && python manage.py test        # 73개
cd backend && ruff check .                 # pip install ruff
cd frontend && npm run lint && npm test    # ESLint + Vitest
cd frontend && npm run build && npm run e2e  # Playwright (백엔드를 ROADMAP_FAKE_AI로 자동 기동)
```
데모·E2E는 `ROADMAP_FAKE_AI=True`(DEBUG에서만 허용)로 API 키 없이 돈다. 목표에 `FAIL`을 넣으면 실패를 흉내 낸다.
CI(`.github/workflows/ci.yml`)가 위 검사에 더해 BOM/UTF-16 검출, 시크릿 패턴 검사,
`makemigrations --check`, `check --deploy`를 함께 돌린다.

## ⚠️ 이 저장소의 주의사항 (과거 사고 이력)

1. **`.gitignore` / `requirements.txt`는 반드시 UTF-8(BOM 없음)으로 저장할 것.**
   PowerShell의 `>` 리다이렉트와 `Set-Content` 기본 인코딩은 UTF-16LE다.
   Git은 UTF-16 `.gitignore`를 파싱하지 못해 **모든 무시 규칙이 무효화**되고,
   pip는 UTF-16 `requirements.txt`를 읽지 못해 배포가 실패한다.
   실제로 이 문제로 `venv/` 17,581개 파일과 `.env`가 커밋된 이력이 있다.
   현재는 `.editorconfig`와 CI의 BOM 검사가 재발을 막는다.

2. **시크릿을 코드·문서에 절대 적지 말 것.** 과거 이 파일과 `.env`에
   실제 API 키가 평문으로 커밋·푸시된 적이 있다(해당 키는 폐기됨).
   설정값을 로그로 출력하는 `print()`도 금지한다.

3. **커밋 전 `git status`로 추적 파일 수를 확인할 것.** 정상 상태의 추적 파일은 약 90개다.
