import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from '../lib/api'

const respond = (status, body) =>
  Promise.resolve(
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    })
  )

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api 응답 처리', () => {
  it('성공 응답의 JSON을 돌려준다', async () => {
    vi.stubGlobal('fetch', vi.fn(() => respond(200, { id: 1 })))
    await expect(api.getRoadmap(1)).resolves.toEqual({ id: 1 })
  })

  it('204는 null', async () => {
    vi.stubGlobal('fetch', vi.fn(() => respond(204)))
    await expect(api.deleteRoadmap(1)).resolves.toBeNull()
  })

  it('DRF detail 401은 인증 오류로 표시된다', async () => {
    vi.stubGlobal('fetch', vi.fn(() => respond(401, { detail: '로그인이 만료되었습니다.' })))
    const err = await api.getProfile().catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(401)
    expect(err.isAuthError).toBe(true)
    expect(err.message).toBe('로그인이 만료되었습니다.')
  })

  it('필드 검증 오류는 첫 메시지를 꺼낸다', async () => {
    vi.stubGlobal('fetch', vi.fn(() => respond(400, { content: ['이 필드는 필수입니다.'] })))
    const err = await api.createChecklist(1, '').catch((e) => e)
    expect(err.message).toBe('이 필드는 필수입니다.')
    expect(err.isAuthError).toBe(false)
  })

  it('네트워크 실패는 status 0의 친절한 메시지', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
    const err = await api.getRoadmaps().catch((e) => e)
    expect(err.status).toBe(0)
    expect(err.message).toContain('서버에 연결할 수 없습니다')
  })

  it('요청에 인증 헤더와 타임아웃 신호를 붙인다', async () => {
    const fetchMock = vi.fn(() => respond(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('localStorage', { getItem: () => 'tok123' })
    vi.stubGlobal('window', {})
    await api.getRoadmap(5)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toMatch(/\/api\/roadmaps\/roadmaps\/5\/$/)
    expect(options.headers.Authorization).toBe('Token tok123')
    expect(options.signal).toBeInstanceOf(AbortSignal)
  })
})
