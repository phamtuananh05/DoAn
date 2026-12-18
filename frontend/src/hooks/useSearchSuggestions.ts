import axios from 'axios'
import { useCallback, useEffect, useState } from 'react'
import { getEmptySearchSuggestions, getTypingSearchSuggestions } from '../api/search'
import { normalizeKeyword } from '../lib/searchPath'
import { forgetCachedRecommendations } from '../recommendations/cache'
import type { SearchEmptySuggestions, SearchTypingSuggestions } from '../types/search'
import type { AsyncState } from './useAsync'
import { useAuth } from './useAuth'
import { useGuestPreferences } from './useGuestPreferences'
import { useRecommendations } from './useRecommendations'

// Chờ sau lần gõ cuối rồi mới gọi API gợi ý (04-goi-y.md mục 8, trạng thái 2)
export const SUGGEST_DEBOUNCE_MS = 300
// Từ khóa ngắn hơn thì không gọi API (server trả ba mảng rỗng)
export const SUGGEST_MIN_LENGTH = 2

const EMPTY_KEY = 'search-empty'

// Độ dài theo ký tự (không theo đơn vị UTF-16), từ khóa đã chuẩn hóa NFC
export function keywordLength(keyword: string): number {
  return Array.from(normalizeKeyword(keyword)).length
}

/**
 * Trạng thái 1 (ô tìm kiếm rỗng): từ khóa gần đây (khách hàng), từ khóa phổ biến, 4 sách gợi ý.
 * Lưu trong bộ nhớ đệm phía client, nhóm `user` (phụ thuộc hành vi). Chỉ khách vãng lai gửi thể loại quan tâm.
 */
export function useEmptySearchSuggestions(enabled: boolean): AsyncState<SearchEmptySuggestions> {
  const { status } = useAuth()
  const { categoryIds } = useGuestPreferences()
  const idsKey = status === 'guest' ? [...categoryIds].sort((a, b) => a - b).join(',') : ''
  // Không truyền signal: request có thể được nhiều nơi dùng chung qua bộ nhớ đệm
  const load = useCallback(
    () => getEmptySearchSuggestions(idsKey ? idsKey.split(',').map(Number) : undefined),
    [idsKey],
  )
  return useRecommendations(`${EMPTY_KEY}:${idsKey}`, 'user', load, { enabled })
}

// Khách hàng vừa tìm kiếm: bỏ gợi ý ô rỗng đã lưu để lần mở sau có `recent_keywords` mới.
// Không tăng phiên bản nhóm nên các khối gợi ý khác không tải lại.
export function forgetEmptySearchSuggestions(): void {
  forgetCachedRecommendations((key) => key.includes(`:${EMPTY_KEY}:`))
}

export type TypingSuggestionsState =
  | { status: 'idle' }
  // `data`: kết quả của lần gõ trước (nếu có), giữ lại để danh sách không nhấp nháy
  | { status: 'loading'; q: string; data: SearchTypingSuggestions | null }
  | { status: 'success'; q: string; data: SearchTypingSuggestions }
  | { status: 'error'; q: string }

interface Settled {
  q: string
  data: SearchTypingSuggestions | null
}

/**
 * Trạng thái 2 (đang nhập, từ 2 ký tự): chờ 300 ms sau lần gõ cuối rồi gọi API.
 * Gõ tiếp, đóng hộp gợi ý hoặc rời trang thì hủy hẹn giờ và hủy request cũ (AbortController);
 * kết quả về muộn bị bỏ. Không lưu bộ nhớ đệm.
 */
export function useTypingSearchSuggestions(query: string, enabled: boolean): TypingSuggestionsState {
  const q = normalizeKeyword(query)
  const active = enabled && keywordLength(q) >= SUGGEST_MIN_LENGTH
  const [settled, setSettled] = useState<Settled | null>(null)
  const [lastData, setLastData] = useState<SearchTypingSuggestions | null>(null)

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      getTypingSearchSuggestions(q, controller.signal).then(
        (data) => {
          if (controller.signal.aborted) return
          setSettled({ q, data })
          setLastData(data)
        },
        (error: unknown) => {
          if (controller.signal.aborted || axios.isCancel(error)) return
          // 429, lỗi mạng: ô tìm kiếm vẫn dùng được, chỉ ẩn phần gợi ý
          setSettled({ q, data: null })
        },
      )
    }, SUGGEST_DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [q, active])

  if (!active) return { status: 'idle' }
  if (settled?.q !== q) return { status: 'loading', q, data: lastData }
  return settled.data ? { status: 'success', q, data: settled.data } : { status: 'error', q }
}
