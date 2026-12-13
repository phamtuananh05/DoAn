import type { AdminBookDetail, AdminBookPayload, EntityOption } from '../types/admin'

// Ngưỡng "sắp hết hàng": trùng settings.LOW_STOCK_THRESHOLD của backend (03-api.md mục 10.1, "= 5").
// API không trả ngưỡng nên khai báo ở đây; bộ lọc ?low_stock=true vẫn do server quyết định.
export const LOW_STOCK_THRESHOLD = 5

// Độ dài, giới hạn theo 03-api.md mục 10.1
const TITLE_MAX_LENGTH = 255
const INT_MAX = 2 ** 31 - 1
const YEAR_MAX = 9999

// Giá trị các ô của form sách; số giữ dạng chuỗi như người dùng gõ
export interface BookFormValues {
  title: string
  description: string
  price: string
  stock: string
  publishYear: string
  pages: string
  publisher: EntityOption | null
  // Thứ tự trong mảng là thứ tự hiển thị tác giả
  authors: EntityOption[]
  categoryIds: number[]
  isActive: boolean
}

// Lỗi theo tên trường của API (title, price, publisher_id, author_ids...) để dùng chung với lỗi server
export type BookFormErrors = Partial<Record<keyof AdminBookPayload, string>>

export const EMPTY_BOOK_FORM: BookFormValues = {
  title: '',
  description: '',
  price: '',
  stock: '',
  publishYear: '',
  pages: '',
  publisher: null,
  authors: [],
  categoryIds: [],
  isActive: true,
}

export function bookToFormValues(book: AdminBookDetail): BookFormValues {
  return {
    title: book.title,
    description: book.description,
    price: String(book.price),
    stock: String(book.stock),
    publishYear: book.publish_year === null ? '' : String(book.publish_year),
    pages: book.pages === null ? '' : String(book.pages),
    publisher: { id: book.publisher.id, name: book.publisher.name },
    authors: book.authors.map((author) => ({ id: author.id, name: author.name })),
    categoryIds: book.categories.map((category) => category.id),
    isActive: book.is_active,
  }
}

function sameIds(a: number[], b: number[]): boolean {
  return a.length === b.length && a.every((id, index) => id === b[index])
}

function sortedIds(ids: number[]): number[] {
  return [...ids].sort((x, y) => x - y)
}

/** Form khác dữ liệu gốc (dữ liệu vừa tải, hoặc form trống khi thêm). Thể loại không tính thứ tự. */
export function isFormDirty(values: BookFormValues, initial: BookFormValues): boolean {
  return (
    values.title !== initial.title ||
    values.description !== initial.description ||
    values.price !== initial.price ||
    values.stock !== initial.stock ||
    values.publishYear !== initial.publishYear ||
    values.pages !== initial.pages ||
    values.publisher?.id !== initial.publisher?.id ||
    !sameIds(
      values.authors.map((a) => a.id),
      initial.authors.map((a) => a.id),
    ) ||
    !sameIds(sortedIds(values.categoryIds), sortedIds(initial.categoryIds)) ||
    values.isActive !== initial.isActive
  )
}

const WHOLE_NUMBER = /^\d+$/

// Số nguyên trong [min, max]; sai thì trả null
function parseWholeNumber(raw: string, min: number, max: number): number | null {
  const text = raw.trim()
  if (!WHOLE_NUMBER.test(text)) return null
  const value = Number(text)
  return value >= min && value <= max ? value : null
}

/** Kiểm tra sơ bộ phía trình duyệt để báo sớm; server vẫn là nơi quyết định. */
export function validateBookForm(values: BookFormValues): BookFormErrors {
  const errors: BookFormErrors = {}
  const title = values.title.trim()
  if (!title) errors.title = 'Vui lòng nhập tên sách.'
  else if (title.length > TITLE_MAX_LENGTH) errors.title = `Tên sách tối đa ${TITLE_MAX_LENGTH} ký tự.`
  if (!values.description.trim()) errors.description = 'Vui lòng nhập mô tả.'
  if (!values.price.trim()) errors.price = 'Vui lòng nhập giá bán.'
  else if (parseWholeNumber(values.price, 0, Number.MAX_SAFE_INTEGER) === null)
    errors.price = 'Giá bán phải là số nguyên không âm (VNĐ).'
  if (!values.stock.trim()) errors.stock = 'Vui lòng nhập số lượng tồn kho.'
  else if (parseWholeNumber(values.stock, 0, INT_MAX) === null) errors.stock = 'Tồn kho phải là số nguyên không âm.'
  if (values.publishYear.trim() && parseWholeNumber(values.publishYear, 1, YEAR_MAX) === null)
    errors.publish_year = `Năm xuất bản phải từ 1 đến ${YEAR_MAX}.`
  if (values.pages.trim() && parseWholeNumber(values.pages, 1, INT_MAX) === null)
    errors.pages = 'Số trang phải là số nguyên dương.'
  if (!values.publisher) errors.publisher_id = 'Vui lòng chọn nhà xuất bản.'
  if (values.authors.length === 0) errors.author_ids = 'Vui lòng chọn ít nhất một tác giả.'
  if (values.categoryIds.length === 0) errors.category_ids = 'Vui lòng chọn ít nhất một thể loại.'
  return errors
}

function optionalNumber(raw: string): number | null {
  const text = raw.trim()
  return text ? Number(text) : null
}

// Dữ liệu gửi lên từ form đã hợp lệ (gọi sau validateBookForm)
function toPayload(values: BookFormValues): Required<AdminBookPayload> {
  return {
    title: values.title.trim(),
    description: values.description.trim(),
    price: Number(values.price.trim()),
    stock: Number(values.stock.trim()),
    publisher_id: values.publisher?.id ?? 0,
    author_ids: values.authors.map((author) => author.id),
    category_ids: values.categoryIds,
    publish_year: optionalNumber(values.publishYear),
    pages: optionalNumber(values.pages),
    is_active: values.isActive,
  }
}

export function buildCreatePayload(values: BookFormValues): AdminBookPayload {
  return toPayload(values)
}

/**
 * PATCH chỉ gồm các trường khác dữ liệu vừa tải (`book`). Ô tồn kho không đổi thì không gửi `stock`,
 * để không ghi đè tồn kho đã thay đổi do khách đặt hàng trong lúc đang sửa.
 */
export function buildUpdatePayload(values: BookFormValues, book: AdminBookDetail): AdminBookPayload {
  const next = toPayload(values)
  const payload: AdminBookPayload = {}
  if (next.title !== book.title) payload.title = next.title
  if (next.description !== book.description) payload.description = next.description
  if (next.price !== book.price) payload.price = next.price
  if (next.stock !== book.stock) payload.stock = next.stock
  if (next.publisher_id !== book.publisher.id) payload.publisher_id = next.publisher_id
  if (
    !sameIds(
      next.author_ids,
      book.authors.map((a) => a.id),
    )
  )
    payload.author_ids = next.author_ids
  if (
    !sameIds(
      sortedIds(next.category_ids),
      sortedIds(book.categories.map((c) => c.id)),
    )
  )
    payload.category_ids = next.category_ids
  if (next.publish_year !== book.publish_year) payload.publish_year = next.publish_year
  if (next.pages !== book.pages) payload.pages = next.pages
  if (next.is_active !== book.is_active) payload.is_active = next.is_active
  return payload
}
