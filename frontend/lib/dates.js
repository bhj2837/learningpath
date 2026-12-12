/**
 * 로드맵 시작일(YYYY-MM-DD) 기준 주차 날짜 계산.
 * 시간대 문제를 피하려고 날짜만 로컬 자정 기준으로 다룬다.
 */

const parseDate = (value) => {
  if (!value) return null
  const [y, m, d] = value.split('-').map(Number)
  return new Date(y, m - 1, d)
}

const addDays = (date, days) => new Date(date.getFullYear(), date.getMonth(), date.getDate() + days)

const format = (date) => `${date.getMonth() + 1}/${date.getDate()}`

/** "12/14 ~ 12/20" 형태. 시작일이 없으면 null */
export function weekRangeLabel(startDate, weekNumber) {
  const start = parseDate(startDate)
  if (!start) return null
  const from = addDays(start, (weekNumber - 1) * 7)
  return `${format(from)} ~ ${format(addDays(from, 6))}`
}

/** 오늘이 몇 주차인지. 시작 전이면 0, 시작일이 없으면 null */
export function currentWeekNumber(startDate, today = new Date()) {
  const start = parseDate(startDate)
  if (!start) return null
  const todayMidnight = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  const days = Math.round((todayMidnight - start) / 86400000)
  return days < 0 ? 0 : Math.floor(days / 7) + 1
}
