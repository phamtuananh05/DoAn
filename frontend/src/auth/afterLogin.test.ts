import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getPreferredCategories, putPreferredCategories } from '../api/auth'
import { mergeCart } from '../api/cart'
import { getCategories } from '../api/catalog'
import { addGuestCartItem, getGuestCart, getGuestPreferences, setGuestPreferences } from '../lib/guestStorage'
import { makeUser } from '../test/utils'
import { runAfterLogin } from './afterLogin'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')

const category = (id: number) => ({ id, name: `Thể loại ${id}`, slug: `the-loai-${id}` })

beforeEach(() => {
  vi.mocked(mergeCart).mockResolvedValue({ items: [], subtotal: 0 })
  vi.mocked(getPreferredCategories).mockResolvedValue([])
  vi.mocked(putPreferredCategories).mockResolvedValue([])
  vi.mocked(getCategories).mockResolvedValue([category(1), category(2), category(3)])
})

describe('gộp giỏ khách vãng lai', () => {
  it('gửi giỏ khách lên server và xóa giỏ khách khi thành công', async () => {
    addGuestCartItem(5, 2, 10)
    addGuestCartItem(7, 1, 10)

    await runAfterLogin(makeUser('customer'))

    expect(mergeCart).toHaveBeenCalledWith([
      { book_id: 7, quantity: 1 },
      { book_id: 5, quantity: 2 },
    ])
    expect(getGuestCart()).toEqual([])
  })

  it('merge lỗi thì giữ giỏ khách và không ném lỗi', async () => {
    addGuestCartItem(5, 2, 10)
    vi.mocked(mergeCart).mockRejectedValue(new Error('network'))

    await expect(runAfterLogin(makeUser('customer'))).resolves.toBeUndefined()

    expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 2 }])
  })

  it('giỏ khách rỗng thì không gọi merge', async () => {
    await runAfterLogin(makeUser('customer'))
    expect(mergeCart).not.toHaveBeenCalled()
  })
})

describe('chuyển thể loại quan tâm (BR13)', () => {
  it('tài khoản chưa có thể loại: PUT các id còn tồn tại, giữ localStorage', async () => {
    setGuestPreferences({ category_ids: [1, 3, 99], answered: true })

    await runAfterLogin(makeUser('customer'))

    expect(putPreferredCategories).toHaveBeenCalledWith([1, 3])
    expect(getGuestPreferences()).toEqual({ category_ids: [1, 3, 99], answered: true })
  })

  it('tài khoản đã có thể loại thì không PUT', async () => {
    setGuestPreferences({ category_ids: [1], answered: true })
    vi.mocked(getPreferredCategories).mockResolvedValue([category(2)])

    await runAfterLogin(makeUser('customer'))

    expect(putPreferredCategories).not.toHaveBeenCalled()
  })

  it('mọi id đều không tồn tại thì không PUT', async () => {
    setGuestPreferences({ category_ids: [98, 99], answered: true })

    await runAfterLogin(makeUser('customer'))

    expect(putPreferredCategories).not.toHaveBeenCalled()
  })

  it('khách vãng lai chưa chọn thể loại thì không gọi API thể loại', async () => {
    await runAfterLogin(makeUser('customer'))
    expect(getPreferredCategories).not.toHaveBeenCalled()
  })

  it('lỗi API thể loại không làm hỏng việc gộp giỏ', async () => {
    addGuestCartItem(5, 1, 10)
    setGuestPreferences({ category_ids: [1], answered: true })
    vi.mocked(getPreferredCategories).mockRejectedValue(new Error('network'))

    await expect(runAfterLogin(makeUser('customer'))).resolves.toBeUndefined()

    expect(mergeCart).toHaveBeenCalled()
    expect(getGuestCart()).toEqual([])
  })
})

it('quản trị viên: không gộp giỏ, không chuyển thể loại', async () => {
  addGuestCartItem(5, 1, 10)
  setGuestPreferences({ category_ids: [1], answered: true })

  await runAfterLogin(makeUser('admin'))

  expect(mergeCart).not.toHaveBeenCalled()
  expect(getPreferredCategories).not.toHaveBeenCalled()
  expect(putPreferredCategories).not.toHaveBeenCalled()
  expect(getGuestCart()).toEqual([{ book_id: 5, quantity: 1 }])
})
