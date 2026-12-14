import type {
  SearchEmptySuggestions,
  SearchParams,
  SearchResponse,
  SearchTypingSuggestions,
} from '../types/search'
import { apiClient } from './client'

// Tìm kiếm (03-api.md mục 4). `signal` để hủy request cũ khi người dùng gõ tiếp.

// Trạng thái 1: ô tìm kiếm rỗng. Khách vãng lai gửi thể loại quan tâm lưu trên trình duyệt.
export async function getEmptySearchSuggestions(
  categoryIds?: number[],
  signal?: AbortSignal,
): Promise<SearchEmptySuggestions> {
  const response = await apiClient.get<SearchEmptySuggestions>('/search/suggestions', {
    params: { q: '', category_ids: categoryIds && categoryIds.length > 0 ? categoryIds.join(',') : undefined },
    signal,
  })
  return response.data
}

// Trạng thái 2: đang nhập (từ 2 ký tự)
export async function getTypingSearchSuggestions(q: string, signal?: AbortSignal): Promise<SearchTypingSuggestions> {
  const response = await apiClient.get<SearchTypingSuggestions>('/search/suggestions', {
    params: { q },
    signal,
  })
  return response.data
}

// Trạng thái 3, 4: kết quả tìm kiếm. Trang 1 được server ghi vào search_logs.
export async function searchBooks(params: SearchParams, signal?: AbortSignal): Promise<SearchResponse> {
  const response = await apiClient.get<SearchResponse>('/search', {
    params: {
      q: params.q,
      category: params.category || undefined,
      page: params.page && params.page > 1 ? params.page : undefined,
    },
    signal,
  })
  return response.data
}
