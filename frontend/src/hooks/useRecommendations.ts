import { useCallback, useSyncExternalStore } from 'react'
import {
  getRecommendationVersion,
  loadWithCache,
  subscribeRecommendationCache,
  type RecommendationGroup,
} from '../recommendations/cache'
import { useAsync, type AsyncState } from './useAsync'
import { useAuth } from './useAuth'

/**
 * Tải một danh sách gợi ý qua bộ nhớ đệm phía client (src/recommendations/cache.ts).
 * - `key` mô tả đủ tham số của request (ví dụ `home:1,4`); khóa thật có thêm người dùng hiện tại.
 * - `load` bọc bằng useCallback theo tham số, giống useAsync.
 * - Chờ khôi phục phiên xong mới gọi để request đầu tiên đã có token.
 * - Nhóm của khóa bị xóa (invalidateRecommendations) thì tự tải lại; nhóm khác không bị ảnh hưởng.
 */
export function useRecommendations<T>(
  key: string,
  group: RecommendationGroup,
  load: () => Promise<T>,
  options: { enabled?: boolean } = {},
): AsyncState<T> {
  const { status, user } = useAuth()
  const version = useSyncExternalStore(subscribeRecommendationCache, () => getRecommendationVersion(group))
  const fullKey = `${user?.id ?? 'guest'}:${key}`
  const cachedLoad = useCallback(
    // `version` nằm trong khóa để đổi phiên bản là có hàm tải mới (useAsync gọi lại)
    () => loadWithCache(`${fullKey}#${version}`, group, load),
    [fullKey, version, group, load],
  )
  return useAsync(cachedLoad, { enabled: status !== 'loading' && (options.enabled ?? true) })
}
