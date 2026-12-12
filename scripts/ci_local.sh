#!/usr/bin/env bash
# 로컬에서 CI(.github/workflows/ci.yml)와 같은 검사를 돌린다. 저장소 루트에서 실행:
#   bash scripts/ci_local.sh            # 전체
#   SKIP_E2E=1 bash scripts/ci_local.sh # E2E 제외
# PYTHON 환경변수로 파이썬 실행 파일을 지정할 수 있다 (기본: python).
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python}"
export PYTHON

echo "== 저장소 위생"
fail=0
while IFS= read -r f; do
  case "$f" in *.png|*.jpg|*.jpeg|*.gif|*.ico|*.pdf|*.woff|*.woff2) continue ;; esac
  bom=$(head -c 3 "$f" | od -An -tx1 | tr -d ' \n')
  case "$bom" in fffe*|feff*|efbbbf) echo "UTF-16/BOM: $f"; fail=1 ;; esac
done < <(git ls-files)
[ "$fail" = 0 ]
if git ls-files | grep -E '(^|/)(venv|node_modules)/|(^|/)\.env$|\.pyc$|\.sqlite3$'; then
  echo "추적되면 안 되는 파일이 있습니다."; exit 1
fi
if git grep -nIE 'sk-ant-[A-Za-z0-9_-]{20,}' -- .; then
  echo "API 키 패턴이 발견되었습니다."; exit 1
fi
echo "추적 파일 수: $(git ls-files | wc -l)"

echo "== 백엔드"
(
  cd backend
  ruff check .
  DJANGO_DEBUG=True "$PYTHON" manage.py makemigrations --check --dry-run
  DJANGO_DEBUG=True "$PYTHON" manage.py test
  key="local-ci-only-not-a-real-secret-key-0123456789abcdefghijklmnop"
  DJANGO_DEBUG=False DJANGO_SECRET_KEY=$key ALLOWED_HOSTS=example.com \
    "$PYTHON" manage.py check --deploy --fail-level WARNING
  DJANGO_DEBUG=False DJANGO_SECRET_KEY=$key ALLOWED_HOSTS=example.com \
    "$PYTHON" manage.py collectstatic --noinput >/dev/null
  rm -rf staticfiles
)

echo "== 프론트엔드"
(
  cd frontend
  npm run lint
  npm test
  npm run build
  npm audit --omit=dev
  if [ -z "${SKIP_E2E:-}" ]; then npm run e2e; fi
)

echo "LOCAL CI PASSED"
