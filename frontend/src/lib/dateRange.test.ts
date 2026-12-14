import { describe, expect, it } from 'vitest'
import { addDays, addMonths, daysInclusive, isIsoDate, todayInVietnam } from './dateRange'

describe('dateRange', () => {
  it('hôm nay theo giờ Việt Nam', () => {
    // 17:30 UTC là 00:30 ngày hôm sau ở Việt Nam
    expect(todayInVietnam(new Date('2026-12-31T17:30:00Z'))).toBe('2027-01-01')
    expect(todayInVietnam(new Date('2026-12-31T16:30:00Z'))).toBe('2026-12-31')
  })

  it('kiểm tra ngày YYYY-MM-DD có thật', () => {
    expect(isIsoDate('2026-02-28')).toBe(true)
    expect(isIsoDate('2026-02-30')).toBe(false)
    expect(isIsoDate('2026-2-1')).toBe(false)
    expect(isIsoDate('')).toBe(false)
  })

  it('cộng ngày, tháng và đếm số ngày tính cả hai đầu', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28')
    expect(addMonths('2026-03-31', -1)).toBe('2026-02-28')
    expect(addMonths('2026-12-14', -12)).toBe('2025-12-14')
    expect(daysInclusive('2026-12-01', '2026-12-10')).toBe(10)
    expect(daysInclusive('2025-01-01', '2026-02-04')).toBe(400)
  })
})
