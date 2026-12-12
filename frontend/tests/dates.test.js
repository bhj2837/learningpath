import { describe, expect, it } from 'vitest'
import { currentWeekNumber, weekRangeLabel } from '../lib/dates'

describe('weekRangeLabel', () => {
  it('시작일 기준으로 주차 구간을 만든다', () => {
    expect(weekRangeLabel('2026-12-14', 1)).toBe('12/14 ~ 12/20')
    expect(weekRangeLabel('2026-12-14', 3)).toBe('12/28 ~ 1/3')
  })

  it('시작일이 없으면 null', () => {
    expect(weekRangeLabel(null, 1)).toBeNull()
  })
})

describe('currentWeekNumber', () => {
  const at = (iso) => new Date(`${iso}T12:00:00`)

  it('시작 전이면 0', () => {
    expect(currentWeekNumber('2026-12-14', at('2026-12-13'))).toBe(0)
  })

  it('시작일과 그 주는 1주차, 7일 뒤는 2주차', () => {
    expect(currentWeekNumber('2026-12-14', at('2026-12-14'))).toBe(1)
    expect(currentWeekNumber('2026-12-14', at('2026-12-20'))).toBe(1)
    expect(currentWeekNumber('2026-12-14', at('2026-12-21'))).toBe(2)
  })

  it('시작일이 없으면 null', () => {
    expect(currentWeekNumber('', at('2026-12-14'))).toBeNull()
  })
})
