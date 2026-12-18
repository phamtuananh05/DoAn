import { describe, expect, it } from 'vitest'
import { keywordFromLocation, normalizeKeyword, searchPath } from './searchPath'

const NFD = 'tầm' // "tầm" dạng NFD: a + dấu mũ + dấu huyền
const NFC = 'tầm'

describe('từ khóa tìm kiếm', () => {
  it('chuẩn hóa NFC, bỏ khoảng trắng đầu cuối và gộp khoảng trắng', () => {
    expect(normalizeKeyword(`  dac   nhan\ttam `)).toBe('dac nhan tam')
    expect(NFD).not.toBe(NFC)
    expect(normalizeKeyword(NFD)).toBe(NFC)
  })

  it('đường dẫn tìm kiếm mã hóa từ khóa đã chuẩn hóa', () => {
    expect(searchPath(' dac  nhan tam ')).toBe('/books?q=dac%20nhan%20tam')
    expect(searchPath(NFD)).toBe(searchPath(NFC))
    expect(searchPath('a&b')).toBe('/books?q=a%26b')
  })

  it('đọc từ khóa từ URL trang kết quả', () => {
    expect(keywordFromLocation('/books', new URLSearchParams('q=abc'))).toBe('abc')
    expect(keywordFromLocation('/cart', new URLSearchParams('q=abc'))).toBe('')
  })
})
