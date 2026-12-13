import { describe, expect, it, vi } from 'vitest'
import {
  addGuestCartItem,
  addSearchHistory,
  clearGuestCart,
  getGuestCart,
  getGuestPreferences,
  getSearchHistory,
  GUEST_CART_LIMIT,
  pruneGuestCart,
  removeGuestCartItem,
  SEARCH_HISTORY_LIMIT,
  setGuestCartQuantity,
  setGuestPreferences,
  STORAGE_KEYS,
} from './guestStorage'

function storeRaw(key: string, value: string) {
  localStorage.setItem(key, value)
}

describe('giỏ hàng khách vãng lai', () => {
  it('giỏ trống khi chưa có dữ liệu', () => {
    expect(getGuestCart()).toEqual([])
  })

  it('thêm sách mới đứng đầu, thêm lại thì cộng dồn', () => {
    addGuestCartItem(1, 2, 10)
    addGuestCartItem(2, 1, 10)
    const result = addGuestCartItem(1, 3, 10)

    expect(result).toEqual({
      ok: true,
      items: [
        { book_id: 2, quantity: 1 },
        { book_id: 1, quantity: 5 },
      ],
    })
    expect(getGuestCart()).toEqual(result.ok ? result.items : null)
  })

  it('tổng số lượng vượt tồn kho thì từ chối, không tự cắt (BR04)', () => {
    addGuestCartItem(1, 3, 5)
    expect(addGuestCartItem(1, 3, 5)).toEqual({ ok: false, reason: 'OUT_OF_STOCK', available: 5, inCart: 3 })
    expect(addGuestCartItem(2, 1, 0)).toEqual({ ok: false, reason: 'OUT_OF_STOCK', available: 0, inCart: 0 })
    expect(getGuestCart()).toEqual([{ book_id: 1, quantity: 3 }])
  })

  it('số lượng không hợp lệ bị từ chối', () => {
    expect(addGuestCartItem(1, 0, 10)).toEqual({ ok: false, reason: 'INVALID_QUANTITY' })
    expect(addGuestCartItem(1, 1.5, 10)).toEqual({ ok: false, reason: 'INVALID_QUANTITY' })
    expect(setGuestCartQuantity(1, 0, 10)).toEqual({ ok: false, reason: 'INVALID_QUANTITY' })
  })

  it('đặt lại số lượng', () => {
    addGuestCartItem(1, 1, 10)
    expect(setGuestCartQuantity(1, 4, 10)).toEqual({ ok: true, items: [{ book_id: 1, quantity: 4 }] })
    expect(setGuestCartQuantity(1, 11, 10)).toMatchObject({ ok: false, reason: 'OUT_OF_STOCK' })
    expect(setGuestCartQuantity(9, 1, 10)).toEqual({ ok: false, reason: 'NOT_IN_CART' })
    expect(getGuestCart()).toEqual([{ book_id: 1, quantity: 4 }])
  })

  it('xóa một sách và xóa cả giỏ', () => {
    addGuestCartItem(1, 1, 10)
    addGuestCartItem(2, 1, 10)
    removeGuestCartItem(1)
    expect(getGuestCart()).toEqual([{ book_id: 2, quantity: 1 }])
    clearGuestCart()
    expect(localStorage.getItem(STORAGE_KEYS.guestCart)).toBeNull()
  })

  it('bỏ sách không còn được API trả về (sách bị ẩn)', () => {
    addGuestCartItem(1, 1, 10)
    addGuestCartItem(2, 1, 10)
    addGuestCartItem(3, 1, 10)
    expect(pruneGuestCart([1, 3])).toEqual([
      { book_id: 3, quantity: 1 },
      { book_id: 1, quantity: 1 },
    ])
    expect(getGuestCart().map((item) => item.book_id)).toEqual([3, 1])
  })

  it('tối đa 100 sách khác nhau', () => {
    const full = Array.from({ length: GUEST_CART_LIMIT }, (_, i) => ({ book_id: i + 1, quantity: 1 }))
    storeRaw(STORAGE_KEYS.guestCart, JSON.stringify(full))
    expect(addGuestCartItem(999, 1, 10)).toEqual({ ok: false, reason: 'CART_FULL' })
    // Sách đã có vẫn cộng dồn được
    expect(addGuestCartItem(1, 1, 10).ok).toBe(true)
  })

  it('đọc dữ liệu thừa quá 100 dòng thì cắt bớt', () => {
    const tooMany = Array.from({ length: 150 }, (_, i) => ({ book_id: i + 1, quantity: 1 }))
    storeRaw(STORAGE_KEYS.guestCart, JSON.stringify(tooMany))
    expect(getGuestCart()).toHaveLength(GUEST_CART_LIMIT)
  })

  it('JSON hỏng thì bỏ qua và xóa khóa', () => {
    storeRaw(STORAGE_KEYS.guestCart, '{not json')
    expect(getGuestCart()).toEqual([])
    expect(localStorage.getItem(STORAGE_KEYS.guestCart)).toBeNull()
  })

  it('sai kiểu (không phải mảng) thì bỏ qua', () => {
    storeRaw(STORAGE_KEYS.guestCart, JSON.stringify({ book_id: 1, quantity: 1 }))
    expect(getGuestCart()).toEqual([])
  })

  it('phần tử sai bị bỏ, trùng book_id lấy số lượng lớn nhất', () => {
    storeRaw(
      STORAGE_KEYS.guestCart,
      JSON.stringify([
        { book_id: 1, quantity: 2 },
        { book_id: '2', quantity: 1 },
        { book_id: 3, quantity: 0 },
        { book_id: 4, quantity: 1.5 },
        null,
        'x',
        { book_id: -1, quantity: 1 },
        { book_id: 1, quantity: 5 },
        { book_id: 5, quantity: 1, extra: true },
      ]),
    )
    expect(getGuestCart()).toEqual([
      { book_id: 1, quantity: 5 },
      { book_id: 5, quantity: 1 },
    ])
  })

  it('localStorage không dùng được thì không làm hỏng ứng dụng', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError')
    })
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
      throw new Error('SecurityError')
    })

    expect(getGuestCart()).toEqual([])
    expect(addGuestCartItem(1, 1, 10)).toEqual({ ok: false, reason: 'STORAGE_ERROR' })
    expect(() => clearGuestCart()).not.toThrow()
    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: false })
    expect(setGuestPreferences({ category_ids: [1], answered: true })).toBe(false)
    expect(getSearchHistory()).toEqual([])
    expect(() => addSearchHistory('abc')).not.toThrow()
  })
})

describe('thể loại quan tâm của khách vãng lai', () => {
  it('mặc định chưa trả lời', () => {
    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: false })
  })

  it('lưu lựa chọn và lựa chọn "Bỏ qua"', () => {
    setGuestPreferences({ category_ids: [3, 1, 3], answered: true })
    expect(getGuestPreferences()).toEqual({ category_ids: [3, 1], answered: true })
    setGuestPreferences({ category_ids: [], answered: true })
    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: true })
  })

  it('dữ liệu hỏng thì bỏ qua', () => {
    storeRaw(STORAGE_KEYS.preferredCategories, '[1,2]')
    expect(getGuestPreferences()).toEqual({ category_ids: [], answered: false })
    storeRaw(STORAGE_KEYS.preferredCategories, JSON.stringify({ category_ids: [1, 'a', 0], answered: 'yes' }))
    expect(getGuestPreferences()).toEqual({ category_ids: [1], answered: false })
  })
})

describe('lịch sử tìm kiếm của khách vãng lai', () => {
  it('mới nhất đứng đầu, bỏ trùng không phân biệt hoa thường, bỏ từ khóa rỗng', () => {
    addSearchHistory('tâm lý học')
    addSearchHistory('  Đắc   nhân tâm ')
    addSearchHistory('   ')
    expect(addSearchHistory('TÂM LÝ HỌC')).toEqual(['TÂM LÝ HỌC', 'Đắc nhân tâm'])
  })

  it(`giữ tối đa ${SEARCH_HISTORY_LIMIT} từ khóa`, () => {
    for (let i = 1; i <= SEARCH_HISTORY_LIMIT + 3; i++) addSearchHistory(`k${i}`)
    const history = getSearchHistory()
    expect(history).toHaveLength(SEARCH_HISTORY_LIMIT)
    expect(history[0]).toBe(`k${SEARCH_HISTORY_LIMIT + 3}`)
  })

  it('dữ liệu hỏng thì bỏ qua', () => {
    storeRaw(STORAGE_KEYS.searchHistory, JSON.stringify(['a', 1, null, 'b']))
    expect(getSearchHistory()).toEqual(['a', 'b'])
    storeRaw(STORAGE_KEYS.searchHistory, 'oops')
    expect(getSearchHistory()).toEqual([])
  })
})
