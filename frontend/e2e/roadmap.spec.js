import { expect, test } from '@playwright/test'
import { createRoadmap, registerNewUser } from './helpers'

test.beforeEach(async ({ page }) => {
  await registerNewUser(page)
})

test('로그인하지 않으면 보호된 화면에서 로그인으로 보낸다', async ({ browser }) => {
  const page = await browser.newPage()
  await page.goto('/dashboard')
  await page.waitForURL('**/auth')
})

test('로드맵 생성: 생성 중 화면 → 완료 후 주차 표시', async ({ page }) => {
  await createRoadmap(page, 'TypeScript 배우기')
  await expect(page.getByText('로드맵 생성 중')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'TypeScript 배우기 로드맵' })).toBeVisible({
    timeout: 20_000,
  })
  await expect(page.getByText('이번 주')).toBeVisible()
})

test('생성 실패 → 재시도 화면', async ({ page }) => {
  await createRoadmap(page, 'FAIL 시나리오')
  await expect(page.getByText('로드맵을 만들지 못했어요')).toBeVisible({ timeout: 20_000 })
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByText('로드맵 생성 중')).toBeVisible()
})

test('체크리스트를 모두 끝내면 로드맵이 자동 완료된다', async ({ page }) => {
  await page.goto('/create')
  await page.fill('#goal', '짧은 로드맵')
  await page.locator('#duration_weeks').fill('1')
  await page.click('button[type=submit]')
  await expect(page.getByRole('heading', { name: '짧은 로드맵 로드맵' })).toBeVisible({
    timeout: 20_000,
  })

  const boxes = page.getByRole('checkbox')
  const count = await boxes.count()
  for (let i = 0; i < count; i += 1) {
    await boxes.nth(i).click()
    await expect(boxes.nth(i)).toHaveAttribute('aria-checked', 'true')
  }
  await expect(page.getByText('모든 학습을 완료했어요!')).toBeVisible()
  await expect(page.getByLabel('로드맵 상태')).toHaveValue('completed')
})

test('주차 편집·항목 추가·AI 재생성', async ({ page }) => {
  await createRoadmap(page, '편집 테스트')
  await expect(page.getByRole('heading', { name: '편집 테스트 로드맵' })).toBeVisible({
    timeout: 20_000,
  })

  await page.getByLabel('1주차 체크리스트 항목 추가').fill('직접 추가한 항목')
  await page.getByRole('button', { name: '추가', exact: true }).first().click()
  await expect(page.getByText('직접 추가한 항목')).toBeVisible()

  await page.getByRole('button', { name: '✎ 내용 수정' }).first().click()
  await page.fill('input[name=title]', '고친 1주차')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('1주차. 고친 1주차')).toBeVisible()

  await page.getByRole('button', { name: '🤖 AI로 다시 만들기' }).first().click()
  await page.getByLabel('다시 만들 때 요청 사항').fill('실습 위주')
  await page.getByRole('button', { name: '다시 만들기', exact: true }).click()
  await expect(page.getByText('새로 구성한 주제 (실습 위주)')).toBeVisible({ timeout: 10_000 })
})

test('대시보드 카드는 키보드로 열 수 있다', async ({ page }) => {
  await createRoadmap(page, '키보드 접근')
  await page.goto('/dashboard')
  const link = page.getByRole('link', { name: /키보드 접근/ })
  await link.focus()
  await page.keyboard.press('Enter')
  await page.waitForURL(/\/roadmaps\/\d+$/)
})
