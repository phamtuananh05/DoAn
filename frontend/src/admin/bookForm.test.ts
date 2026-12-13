import { describe, expect, it } from 'vitest'
import type { AdminBookDetail } from '../types/admin'
import {
  EMPTY_BOOK_FORM,
  bookToFormValues,
  buildCreatePayload,
  buildUpdatePayload,
  isFormDirty,
  validateBookForm,
} from './bookForm'

const BOOK: AdminBookDetail = {
  id: 5,
  slug: 'dac-nhan-tam',
  title: 'Đắc Nhân Tâm',
  authors: [
    { id: 2, name: 'Dale Carnegie' },
    { id: 8, name: 'Nguyễn Hiến Lê' },
  ],
  cover_image: null,
  price: 86000,
  stock: 3,
  avg_rating: 4.5,
  rating_count: 2,
  sold_count: 10,
  publisher: { id: 3, name: 'NXB Trẻ' },
  categories: [
    { id: 1, name: 'Kỹ năng sống', slug: 'ky-nang-song' },
    { id: 4, name: 'Tâm lý', slug: 'tam-ly' },
  ],
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  description: 'Sách về giao tiếp.',
  publish_year: 2020,
  pages: null,
}

describe('form sách', () => {
  it('chưa đổi gì thì không "đã sửa" và PATCH rỗng', () => {
    const values = bookToFormValues(BOOK)
    expect(isFormDirty(values, bookToFormValues(BOOK))).toBe(false)
    expect(buildUpdatePayload(values, BOOK)).toEqual({})
  })

  it('đổi tên không gửi stock; đổi tồn kho thì gửi stock', () => {
    const renamed = { ...bookToFormValues(BOOK), title: '  Đắc Nhân Tâm (bản mới) ' }
    expect(buildUpdatePayload(renamed, BOOK)).toEqual({ title: 'Đắc Nhân Tâm (bản mới)' })

    const restocked = { ...bookToFormValues(BOOK), stock: '10' }
    expect(buildUpdatePayload(restocked, BOOK)).toEqual({ stock: 10 })
  })

  it('đổi thứ tự tác giả là thay đổi; đổi thứ tự thể loại thì không', () => {
    const values = bookToFormValues(BOOK)
    const swapped = { ...values, authors: [...values.authors].reverse() }
    expect(isFormDirty(swapped, values)).toBe(true)
    expect(buildUpdatePayload(swapped, BOOK)).toEqual({ author_ids: [8, 2] })

    const reordered = { ...values, categoryIds: [4, 1] }
    expect(isFormDirty(reordered, values)).toBe(false)
    expect(buildUpdatePayload(reordered, BOOK)).toEqual({})
  })

  it('xóa năm xuất bản gửi null; thêm số trang gửi số', () => {
    const values = { ...bookToFormValues(BOOK), publishYear: '', pages: '320' }
    expect(buildUpdatePayload(values, BOOK)).toEqual({ publish_year: null, pages: 320 })
  })

  it('form trống báo lỗi theo tên trường của API', () => {
    expect(validateBookForm(EMPTY_BOOK_FORM)).toEqual({
      title: 'Vui lòng nhập tên sách.',
      description: 'Vui lòng nhập mô tả.',
      price: 'Vui lòng nhập giá bán.',
      stock: 'Vui lòng nhập số lượng tồn kho.',
      publisher_id: 'Vui lòng chọn nhà xuất bản.',
      author_ids: 'Vui lòng chọn ít nhất một tác giả.',
      category_ids: 'Vui lòng chọn ít nhất một thể loại.',
    })
  })

  it('số sai định dạng hoặc ngoài khoảng', () => {
    const errors = validateBookForm({
      ...bookToFormValues(BOOK),
      price: '86.000',
      stock: '-1',
      publishYear: '0',
      pages: 'abc',
    })
    expect(Object.keys(errors).sort()).toEqual(['pages', 'price', 'publish_year', 'stock'])
  })

  it('thêm sách gửi đủ trường, số trống thành null', () => {
    const values = { ...bookToFormValues(BOOK), pages: '' }
    expect(buildCreatePayload(values)).toEqual({
      title: 'Đắc Nhân Tâm',
      description: 'Sách về giao tiếp.',
      price: 86000,
      stock: 3,
      publisher_id: 3,
      author_ids: [2, 8],
      category_ids: [1, 4],
      publish_year: 2020,
      pages: null,
      is_active: true,
    })
  })
})
