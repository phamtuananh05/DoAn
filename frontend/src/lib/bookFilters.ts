import type { BookListParams, BookOrdering } from '../types/catalog'

// Bộ lọc trang /books nằm trên URL, cùng tên với tham số của GET /api/books (03-api.md mục 3)
export const BOOK_FILTER_KEYS = [
  'q',
  'category',
  'author',
  'publisher',
  'min_price',
  'max_price',
  'in_stock',
  'ordering',
] as const

export type BookFilterKey = (typeof BOOK_FILTER_KEYS)[number]
export type BookFilters = Partial<Record<BookFilterKey, string>>

export const DEFAULT_ORDERING: BookOrdering = '-created_at'

export const ORDERING_OPTIONS: { value: BookOrdering; label: string }[] = [
  { value: '-created_at', label: 'Mới nhất' },
  { value: '-sold_count', label: 'Bán chạy' },
  { value: '-avg_rating', label: 'Đánh giá cao' },
  { value: 'price', label: 'Giá tăng dần' },
  { value: '-price', label: 'Giá giảm dần' },
]

// Các mốc giá có sẵn; ô tự nhập dùng cho khoảng khác
export const PRICE_RANGES: { label: string; min?: number; max?: number }[] = [
  { label: 'Dưới 100.000đ', max: 100000 },
  { label: '100.000đ – 200.000đ', min: 100000, max: 200000 },
  { label: '200.000đ – 500.000đ', min: 200000, max: 500000 },
  { label: 'Trên 500.000đ', min: 500000 },
]

export function readFilters(searchParams: URLSearchParams): BookFilters {
  const filters: BookFilters = {}
  for (const key of BOOK_FILTER_KEYS) {
    const value = searchParams.get(key)?.trim()
    if (value) filters[key] = value
  }
  return filters
}

// Trang hiện tại; giá trị sai thì về 1
export function readPage(searchParams: URLSearchParams): number {
  const page = Number(searchParams.get('page'))
  return Number.isSafeInteger(page) && page >= 1 ? page : 1
}

export function toListParams(filters: BookFilters, page: number): BookListParams {
  return page > 1 ? { ...filters, page } : { ...filters }
}

// Có bộ lọc nào khác từ khóa tìm kiếm và cách sắp xếp không (để hiện nút "Xóa bộ lọc")
export function hasActiveFilters(filters: BookFilters): boolean {
  return BOOK_FILTER_KEYS.some((key) => key !== 'q' && key !== 'ordering' && Boolean(filters[key]))
}
