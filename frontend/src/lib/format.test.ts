import { describe, expect, it } from 'vitest'
import { formatDate, formatDateTime, formatPrice } from './format'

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
