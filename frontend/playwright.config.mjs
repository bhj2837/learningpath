import { defineConfig } from '@playwright/test'

/**
 * E2E 테스트: 실제 백엔드(가짜 AI 모드)와 프로덕션 빌드 프론트를 띄워 핵심 흐름을 확인한다.
 * 사전 조건: `npm run build`, 백엔드 의존성 설치. PYTHON 환경변수로 파이썬 실행 파일을 바꿀 수 있다.
 */
const python = process.env.PYTHON || 'python'

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'off',
    launchOptions: process.env.PW_CHROMIUM_PATH
      ? { executablePath: process.env.PW_CHROMIUM_PATH }
      : {},
  },
  webServer: [
    {
      command: `${python} manage.py migrate --noinput && ${python} manage.py flush --noinput && ${python} manage.py runserver 8000 --noreload`,
      cwd: '../backend',
      url: 'http://localhost:8000/healthz/',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        DJANGO_DEBUG: 'True',
        ROADMAP_FAKE_AI: 'True',
        DATABASE_URL: 'sqlite:///e2e.sqlite3',
        THROTTLE_GENERATE: '1000/hour',
        THROTTLE_AUTH: '1000/hour',
        ROADMAP_DAILY_LIMIT: '1000',
      },
    },
    {
      command: 'npm run start -- -p 3000',
      url: 'http://localhost:3000',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
})
