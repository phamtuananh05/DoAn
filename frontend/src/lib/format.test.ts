import { describe, expect, it } from 'vitest'
import { formatChangePercent, formatCompactPrice, formatDate, formatDateTime, formatPeriod, formatPrice } from './format'

describe('formatPrice', () => {
  it('hiển thị dạng 86.000đ', () => {
    expect(formatPrice(86000)).toBe('86.000đ')
    expect(formatPrice(1234567)).toBe('1.234.567đ')
    expect(formatPrice(500)).toBe('500đ')
    expect(formatPrice(0)).toBe('0đ')
  })
})

describe('formatDateTime', () => {
  it('đổi sang giờ Việt Nam, dạng dd/MM/yyyy HH:mm', () => {
    expect(formatDateTime('2027-01-15T07:30:00Z')).toBe('15/01/2027 14:30')
    // 17:05 UTC là 00:05 ngày hôm sau ở Việt Nam
    expect(formatDateTime('2026-12-31T17:05:00Z')).toBe('01/01/2027 00:05')
    expect(formatDate('2026-12-31T17:05:00Z')).toBe('01/01/2027')
  })

  it('chuỗi ngày sai thì trả chuỗi rỗng', () => {
    expect(formatDateTime('không phải ngày')).toBe('')
  })
})

describe('formatChangePercent', () => {
  it('dương có dấu +, âm có dấu −, một chữ số thập phân với dấu phẩy', () => {
    expect(formatChangePercent(50)).toBe('+50,0%')
    expect(formatChangePercent(-25)).toBe('−25,0%')
    expect(formatChangePercent(12.34)).toBe('+12,3%')
    expect(formatChangePercent(0)).toBe('0,0%')
  })

  it('kỳ trước bằng 0 (null) → "—"', () => {
    expect(formatChangePercent(null)).toBe('—')
  })
})

describe('formatCompactPrice', () => {
  it('rút gọn cho trục biểu đồ', () => {
    expect(formatCompactPrice(1_500_000)).toBe('1,5tr')
    expect(formatCompactPrice(2_000_000)).toBe('2tr')
    expect(formatCompactPrice(150_000)).toBe('150k')
    expect(formatCompactPrice(1_200_000_000)).toBe('1,2 tỷ')
    expect(formatCompactPrice(500)).toBe('500đ')
    expect(formatCompactPrice(0)).toBe('0đ')
  })
})

describe('formatPeriod', () => {
  it('ngày và tháng của thống kê', () => {
    expect(formatPeriod('2026-12-01')).toBe('01/12/2026')
    expect(formatPeriod('2026-12-01', true)).toBe('01/12')
    expect(formatPeriod('2026-12')).toBe('12/2026')
  })
})
