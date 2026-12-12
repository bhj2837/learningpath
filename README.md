<div align="center">

<img src="https://img.shields.io/badge/Claude_AI-Powered-6366f1?style=for-the-badge&logo=anthropic&logoColor=white" />
<img src="https://img.shields.io/badge/Next.js-16-black?style=for-the-badge&logo=next.js&logoColor=white" />
<img src="https://img.shields.io/badge/Django-5.2-092E20?style=for-the-badge&logo=django&logoColor=white" />
<img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" />
<img src="https://img.shields.io/badge/TailwindCSS-3.0-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white" />

<br/><br/>

# 🎯 LearningPath

### AI가 만드는 나만의 학습 로드맵

목표와 기간만 입력하면 **30초 만에** 주차별 학습 계획, 추천 자료, 실습 프로젝트를 자동 생성

> 데모 배포는 현재 내려가 있습니다. 아래 스크린샷과 로컬 실행 방법을 참고해 주세요.

</div>

---

## 📸 스크린샷

### 🏠 랜딩 페이지 — 히어로 섹션
![랜딩 페이지](screenshots/landing.png)

### ✨ 기능 소개 — AI 맞춤 생성 · 주차별 커리큘럼 · 진도 추적
![기능 소개](screenshots/features.png)

### 📋 로드맵 생성 — 목표 입력부터 AI 생성까지
![로드맵 생성](screenshots/create.png)

---

## ✨ 주요 기능

**AI 맞춤 로드맵 생성** — 목표, 카테고리, 기간, 현재 수준을 입력하면 Claude AI가 주차별 커리큘럼을 자동으로 설계합니다.

**주차별 구조화된 커리큘럼** — 매 주차마다 학습 내용, 예상 소요 시간, 추천 자료(영상/문서/강의), 실습 프로젝트, 체크리스트를 제공합니다.

**실시간 진도 추적** — 체크리스트를 클릭해 완료 여부를 기록하고, 전체 진행률을 퍼센트로 확인할 수 있습니다.

**다양한 학습 분야 지원** — 개발, 디자인, 언어, 비즈니스 등 여러 카테고리와 입문~고급 수준을 지원합니다.

**내 계획으로 다듬기** — 로드맵 제목, 주차 내용, 체크리스트 항목을 직접 고치고, 마음에 들지 않는 주차는 "실습 위주로"처럼 요청을 붙여 AI로 다시 만들 수 있습니다.

**주차별 일정** — 시작일을 정하면 주차마다 날짜가 표시되고 이번 주가 강조됩니다. 모든 항목을 끝내면 로드맵이 자동으로 완료 처리됩니다.

---

## 🛠 기술 스택

| 영역 | 기술 |
|------|------|
| **Frontend** | Next.js 16 (App Router), React 19, Tailwind CSS |
| **Backend** | Django 5.2, Django REST Framework |
| **AI** | Anthropic Claude API (`ANTHROPIC_MODEL`, 기본 `claude-haiku-5-5`), Structured outputs |
| **Database** | SQLite (개발) / PostgreSQL (운영) |
| **인증** | DRF Token Authentication (14일 만료) |
| **테스트** | Django TestCase, Vitest, Playwright |
| **배포** | Vercel (Frontend) + Railway (Backend) |

---

## 🏗 아키텍처

```mermaid
flowchart LR
    U[브라우저<br/>Next.js 16] -- "REST + Token" --> A[Django REST API]
    A -- "202 + pending" --> U
    U -. "3초마다 폴링" .-> A
    A --> DB[(PostgreSQL / SQLite)]
    A -- "작업 예약" --> W[생성 스레드 풀]
    W -- "Structured outputs<br/>스트리밍" --> C[Claude API]
    W -- "주차·체크리스트 저장<br/>ready / failed" --> DB
```

- **생성은 백그라운드에서** — 생성 API는 즉시 `202`와 `pending` 상태의 로드맵을 돌려주고, 프로세스 안의 스레드 풀이 Claude를 호출합니다. 화면은 상태가 바뀔 때까지 폴링하므로 요청이 길게 묶이지 않습니다. 포트폴리오 규모에 맞춰 Redis·Celery 같은 별도 큐는 두지 않았고, 서버 재시작으로 유실된 작업은 10분 뒤 `failed`로 정리되어 재시도할 수 있습니다.
- **응답 형식을 강제** — Pydantic 스키마(`RoadmapPlan`)를 Structured outputs로 넘겨 JSON 형식을 보장하고, `stop_reason`으로 잘린 응답과 거절을 구분해 사용자에게 알맞은 메시지를 보여줍니다.
- **비용 방어** — 시간당 생성 throttle(DB 캐시로 worker 간 공유)과 사용자별 24시간 생성 한도를 함께 둡니다.
- **선택지는 백엔드가 단일 출처** — 카테고리·수준·입력 범위는 `/meta` API로 내려주어 프론트와 어긋날 일이 없습니다.

---

## 🚀 로컬 실행 방법

### 사전 요구사항
- Python 3.11+
- Node.js 20.9+
- Anthropic API Key (없으면 아래 **데모 모드**로 실행)

### 1. 저장소 클론
```bash
git clone https://github.com/bhj2837/learningpath.git
cd learningpath
```

### 2. 백엔드 실행
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
cp ../.env.example ../.env   # 값 채우기
python manage.py migrate     # 스로틀용 캐시 테이블도 함께 만들어집니다
python manage.py runserver   # http://localhost:8000
```

> ⚠️ `.env`는 `.gitignore`에 등록되어 있습니다. **절대 커밋하지 마세요.**
> 또한 `.gitignore`와 `requirements.txt`는 반드시 **UTF-8(BOM 없음)** 으로 저장해야 합니다.
> PowerShell의 `>` 리다이렉트는 UTF-16으로 저장되어 Git과 pip가 파일을 읽지 못합니다.

#### 데모 모드 (API 키 없이)
`.env`에 `DJANGO_DEBUG=True`, `ROADMAP_FAKE_AI=True`를 넣으면 Claude 대신 고정된 가짜 로드맵이 2초 뒤 만들어집니다.
목표에 `FAIL`을 넣으면 생성 실패·재시도 화면도 확인할 수 있습니다. 운영(`DJANGO_DEBUG=False`)에서는 켤 수 없습니다.

### 3. 프론트엔드 실행
```bash
cd frontend
npm install
npm run dev                  # http://localhost:3000
```

---

## 🧪 테스트

| 종류 | 명령 | 내용 |
|---|---|---|
| 백엔드 | `cd backend && python manage.py test` | 73개: 소유권(IDOR), 입력 검증, 생성 흐름·재시도·한도, Claude 응답 처리, 토큰 만료 등 (커버리지 90%+) |
| 프론트 단위 | `cd frontend && npm test` | Vitest: API 오류 처리, 주차 날짜 계산 |
| E2E | `cd frontend && npm run build && npm run e2e` | Playwright: 백엔드를 데모 모드로 띄워 가입 → 생성 → 편집 → 완료 흐름 확인 |
| 전체 | `bash scripts/ci_local.sh` | CI와 같은 검사(저장소 위생, 린트, 마이그레이션, 배포 설정, 빌드, 감사, E2E) |

CI(GitHub Actions)는 같은 검사를 PR마다 실행하고, Dependabot이 의존성 보안 업데이트를 주 1회 제안합니다.

---

## 📡 API 엔드포인트

| 메서드 | 엔드포인트 | 설명 |
|--------|-----------|------|
| `GET` | `/healthz/` | 헬스체크 (인증 불필요, DB 연결 확인) |
| `POST` | `/api/users/register/` | 회원가입 (비밀번호 검증기 적용, 20회/시간) |
| `POST` | `/api/users/login/` | 로그인 (14일 유효 토큰, 20회/시간) |
| `POST` | `/api/users/logout/` | 로그아웃 |
| `GET` | `/api/users/profile/` | 프로필 + 진도 통계 |
| `POST` | `/api/users/password/` | 비밀번호 변경 (기존 토큰 폐기) |
| `GET` | `/api/roadmaps/roadmaps/` | 내 로드맵 목록 (20건씩, 진도 집계 포함) |
| `GET` | `/api/roadmaps/roadmaps/meta/` | 생성 화면 선택지·입력 범위 |
| `POST` | `/api/roadmaps/roadmaps/generate/` | ⭐ AI 로드맵 생성 시작 → `202` (10회/시간, 하루 5개) |
| `POST` | `/api/roadmaps/roadmaps/{id}/retry/` | 실패한 생성 재시도 |
| `GET` | `/api/roadmaps/roadmaps/{id}/` | 로드맵 상세 (주차·체크리스트 포함) |
| `PATCH` | `/api/roadmaps/roadmaps/{id}/` | 제목·학습 상태·시작일 수정 |
| `DELETE` | `/api/roadmaps/roadmaps/{id}/` | 로드맵 삭제 (주차·체크리스트 함께 삭제) |
| `PATCH` | `/api/roadmaps/weeks/{id}/` | 주차 내용 수정 |
| `POST` | `/api/roadmaps/weeks/{id}/regenerate/` | 이 주차만 AI로 다시 생성 |
| `POST` | `/api/roadmaps/checklists/` | 체크리스트 항목 추가 |
| `PATCH` / `DELETE` | `/api/roadmaps/checklists/{id}/` | 항목 수정·삭제 |
| `POST` | `/api/roadmaps/checklists/{id}/toggle_complete/` | 완료 토글 (모두 끝나면 로드맵 자동 완료) |

> 🔒 모든 `/api/` 엔드포인트는 **요청한 사용자가 소유한 데이터만** 반환합니다.
> 남의 리소스 ID로 접근하면 `404`, 남의 주차를 FK로 지정해 쓰기를 시도하면 `400`이 반환됩니다.

### AI 로드맵 생성 예시

```json
POST /api/roadmaps/roadmaps/generate/
Authorization: Token your_token_here

{
  "goal": "React를 배워서 웹 개발 시작하기",
  "category": "개발",
  "duration_weeks": 4,
  "daily_hours": 2,
  "current_level": "초급"
}
```

응답은 `202 Accepted`와 `generation_status: "pending"`인 로드맵입니다. 상세 API를 다시 조회해 `ready` 또는 `failed`가 되는지 확인합니다.

---

## 📁 프로젝트 구조

```
learningpath/
├── .github/
│   ├── workflows/ci.yml      # 위생·린트·테스트·커버리지·빌드·E2E
│   └── dependabot.yml
├── .env.example              # 환경변수 템플릿 (.env는 커밋 금지)
├── railway.toml              # 백엔드 배포·시작 명령
├── scripts/ci_local.sh       # 로컬에서 CI와 같은 검사 실행
├── backend/
│   ├── config/               # settings, urls(+ /healthz/)
│   ├── roadmaps/
│   │   ├── models.py         # Roadmap, Week, Checklist
│   │   ├── ai.py             # Claude 호출 (Structured outputs, 스트리밍)
│   │   ├── generation.py     # 백그라운드 생성·주차 재생성·저장
│   │   ├── fake_ai.py        # 데모·E2E용 가짜 응답
│   │   ├── views.py          # 소유자 필터 ViewSet, 생성·재시도·메타 API
│   │   └── serializers.py    # 목록/상세 분리, 수정 가능 필드 제한
│   └── users/                # 인증(만료 토큰)·프로필·비밀번호 변경
└── frontend/
    ├── app/                  # /, /auth, /dashboard, /create, /profile, /roadmaps/[id]
    ├── lib/                  # api.js, useAuth.js, dates.js, constants.js
    ├── tests/                # Vitest
    └── e2e/                  # Playwright
```

---

## ☁️ 배포

**Railway**(백엔드) + **Vercel**(프론트엔드) 조합을 기준으로 합니다.

### Railway (백엔드)
1. 저장소를 연결하고 PostgreSQL 플러그인을 추가합니다(`DATABASE_URL` 자동 주입).
2. 환경변수를 설정합니다.
```
ANTHROPIC_API_KEY=...
DJANGO_SECRET_KEY=...           # 생성: python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
DJANGO_DEBUG=False
ALLOWED_HOSTS=.up.railway.app,your-domain.com
CORS_ALLOWED_ORIGINS=https://your-vercel-app.vercel.app
CSRF_TRUSTED_ORIGINS=https://your-vercel-app.vercel.app
```
3. 시작 명령·헬스체크는 `railway.toml`에 정의되어 있습니다(`migrate` → `collectstatic` → gunicorn, 헬스체크 `/healthz/`).

> `DJANGO_SECRET_KEY`가 없으면 `DJANGO_DEBUG=False` 환경에서 기동이 거부됩니다(의도된 안전장치).
> 생성 작업이 프로세스 안 스레드에서 돌기 때문에 서비스 인스턴스는 1개로 운영하는 것을 권장합니다.

### Vercel (프론트엔드)
Root Directory를 `frontend`로 지정하고 환경변수를 설정합니다.
```
NEXT_PUBLIC_API_URL=https://your-railway-app.up.railway.app
```

---

## 📄 라이선스

MIT License

---

<div align="center">

Made with ❤️ and Claude AI

</div>
