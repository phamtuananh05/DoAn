import type { Paginated } from '../types/api'
import type {
  AuthorBrief,
  BookDetail,
  BookListParams,
  BookSummary,
  CategoryBrief,
  PublisherBrief,
} from '../types/catalog'
import type { Review } from '../types/review'
import { invalidateRecommendations } from '../recommendations/cache'
import { apiClient } from './client'
import { getAccessToken } from './tokenStore'

export async function getCategories(): Promise<CategoryBrief[]> {
  const response = await apiClient.get<CategoryBrief[]>('/categories')
  return response.data
}

export async function getPublishers(): Promise<PublisherBrief[]> {
  const response = await apiClient.get<PublisherBrief[]>('/publishers')
  return response.data
}

// Tìm tác giả cho ô gợi ý ở bộ lọc (không phân biệt dấu, hoa thường)
export async function getAuthors(search: string, pageSize = 8): Promise<Paginated<AuthorBrief>> {
  const response = await apiClient.get<Paginated<AuthorBrief>>('/authors', {
    params: { search, page_size: pageSize },
  })
  return response.data
}

// Danh sách sách có lọc, sắp xếp, phân trang; tham số rỗng không gửi
export async function getBooks(params: BookListParams = {}): Promise<Paginated<BookSummary>> {
  const cleaned = Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== ''),
  )
  const response = await apiClient.get<Paginated<BookSummary>>('/books', { params: cleaned })
  return response.data
}

// Lấy nhiều sách theo id (giỏ khách vãng lai, tối đa 100 id). Sách bị ẩn không được trả về.
export async function getBooksByIds(ids: number[]): Promise<BookSummary[]> {
  if (ids.length === 0) return []
  const response = await apiClient.get<Paginated<BookSummary>>('/books', {
    params: { ids: ids.join(','), page_size: 100 },
  })
  return response.data.results
}

// Chi tiết sách; khách hàng đã đăng nhập thì server ghi hành vi `view`.
// CHỈ dùng cho trang chi tiết sách phía khách (BookDetailPage): khu quản trị dùng getAdminBook,
// giỏ hàng dùng getBooksByIds, nên lần gọi nào cũng là một lượt xem thật.
// Client không biết đây có phải lượt xem đầu tiên (lượt duy nhất làm đổi gợi ý) nên luôn xóa
// bộ nhớ đệm gợi ý nhóm người dùng; khách vãng lai không có hành vi nên không cần.
export async function getBook(slug: string): Promise<BookDetail> {
  const response = await apiClient.get<BookDetail>(`/books/${encodeURIComponent(slug)}`)
  if (getAccessToken()) invalidateRecommendations('user')
  return response.data
}

export async function getBookReviews(slug: string, page = 1): Promise<Paginated<Review>> {
  const response = await apiClient.get<Paginated<Review>>(`/books/${encodeURIComponent(slug)}/reviews`, {
    params: { page },
  })
  return response.data
}
