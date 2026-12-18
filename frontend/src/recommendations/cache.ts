// Bộ nhớ đệm gợi ý phía client: chỉ trong bộ nhớ (không dùng localStorage), mất khi tải lại trang.
// Giúp quay lại trang không phải chờ tải lại; sau hành vi làm đổi gợi ý thì xóa để khối đang hiển thị
// tự tải lại (cùng các hành vi xóa đệm phía server, 04-goi-y.md mục 9.2).
//
// Hai nhóm khóa:
// - 'user': phụ thuộc hành vi người dùng ("Dành cho bạn", gợi ý ở giỏ, gợi ý khi ô tìm kiếm rỗng).
// - 'shared': bán chạy, đánh giá cao, sách tương tự, "Người đọc sách này cũng thích". Chỉ đổi khi
//   người dùng mua sách (sách đã mua bị loại ở mọi danh sách) hoặc đổi người dùng.

export type RecommendationGroup = 'user' | 'shared'
export type InvalidateScope = 'user' | 'all'

// Thời gian giữ một kết quả. Ngắn hơn bộ nhớ đệm của server, đủ cho việc chuyển qua lại giữa các trang.
export const CLIENT_CACHE_TTL_MS = 60_000

interface Entry {
  group: RecommendationGroup
  value: unknown
  expiresAt: number
}

const entries = new Map<string, Entry>()
// Request đang chạy theo khóa: hai khối cùng khóa (hoặc StrictMode gọi hai lần) dùng chung một request
const inflight = new Map<string, { group: RecommendationGroup; version: number; promise: Promise<unknown> }>()
const versions: Record<RecommendationGroup, number> = { user: 0, shared: 0 }
const listeners = new Set<() => void>()
// Tăng khi dọn toàn bộ (test): request bắt đầu trước đó không được lưu kết quả
let generation = 0

export function subscribeRecommendationCache(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

// Phiên bản của nhóm: tăng mỗi lần nhóm bị xóa, khối đang hiển thị dùng để biết cần tải lại
export function getRecommendationVersion(group: RecommendationGroup): number {
  return versions[group]
}

/**
 * Xóa bộ nhớ đệm sau hành vi làm đổi gợi ý.
 * - 'user': xem sách, thêm/xóa giỏ, yêu thích, đánh giá, đổi thể loại quan tâm.
 * - 'all': đặt hàng, hủy đơn, đổi người dùng.
 */
export function invalidateRecommendations(scope: InvalidateScope): void {
  const groups: RecommendationGroup[] = scope === 'all' ? ['user', 'shared'] : ['user']
  for (const [key, entry] of entries) {
    if (groups.includes(entry.group)) entries.delete(key)
  }
  for (const group of groups) versions[group] += 1
  for (const [key, request] of inflight) {
    if (groups.includes(request.group)) inflight.delete(key)
  }
  for (const listener of listeners) listener()
}

/**
 * Xóa riêng các khóa khớp `match` (nhận khóa đầy đủ đang lưu), không tăng phiên bản nhóm nên các khối
 * đang hiển thị không tải lại. Ví dụ: khách hàng vừa tìm kiếm thì bỏ gợi ý ô tìm kiếm rỗng
 * (`recent_keywords` đã cũ), "Dành cho bạn" vẫn giữ nguyên.
 */
export function forgetCachedRecommendations(match: (key: string) => boolean): void {
  for (const key of entries.keys()) {
    if (match(key)) entries.delete(key)
  }
  for (const key of inflight.keys()) {
    if (match(key)) inflight.delete(key)
  }
}

/**
 * Đọc từ bộ nhớ đệm, chưa có (hoặc hết hạn) thì gọi `load` và lưu lại. Không lưu lỗi.
 * Kết quả của request bắt đầu trước lần xóa gần nhất vẫn trả cho người gọi nhưng không được lưu.
 */
export function loadWithCache<T>(key: string, group: RecommendationGroup, load: () => Promise<T>): Promise<T> {
  const fullKey = `${group}|${key}`
  const cached = entries.get(fullKey)
  if (cached && cached.expiresAt > Date.now()) return Promise.resolve(cached.value as T)
  entries.delete(fullKey)

  const version = versions[group]
  const startedIn = generation
  const running = inflight.get(fullKey)
  if (running && running.version === version) return running.promise as Promise<T>

  const promise = load().then(
    (value) => {
      // Khóa đã bị xóa trong lúc chờ (invalidate, forget) thì không lưu kết quả cũ
      if (versions[group] === version && generation === startedIn && inflight.get(fullKey)?.promise === promise) {
        entries.set(fullKey, { group, value, expiresAt: Date.now() + CLIENT_CACHE_TTL_MS })
      }
      if (inflight.get(fullKey)?.promise === promise) inflight.delete(fullKey)
      return value
    },
    (error: unknown) => {
      if (inflight.get(fullKey)?.promise === promise) inflight.delete(fullKey)
      throw error
    },
  )
  inflight.set(fullKey, { group, version, promise })
  return promise
}

// Chỉ dùng trong test: các test độc lập với nhau
export function resetRecommendationCache(): void {
  entries.clear()
  inflight.clear()
  generation += 1
  versions.user = 0
  versions.shared = 0
}
