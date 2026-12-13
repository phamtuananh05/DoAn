import type { Paginated } from '../types/api'
import type { BookSummary, CategoryBrief } from '../types/catalog'
import { apiClient } from './client'

export async function getCategories(): Promise<CategoryBrief[]> {
  const response = await apiClient.get<CategoryBrief[]>('/categories')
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
