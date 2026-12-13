// Dữ liệu của khách vãng lai lưu trên trình duyệt (03-api.md mục 1.2, BR03, BR13, BR14).
// localStorage CHỈ chứa ba khóa dưới đây; không bao giờ lưu token.
// Mọi truy cập đều bọc try/catch: storage bị tắt, hết dung lượng hoặc dữ liệu hỏng
// thì bỏ qua và dùng giá trị mặc định, không làm hỏng ứng dụng.
import type { GuestCartItem } from '../types/cart'

export const STORAGE_KEYS = {
  guestCart: 'bookstore.guestCart',
  preferredCategories: 'bookstore.preferredCategories',
  searchHistory: 'bookstore.searchHistory',
} as const

// Khớp giới hạn 100 id của GET /api/books?ids= và 100 phần tử của POST /api/cart/merge
export const GUEST_CART_LIMIT = 100
export const SEARCH_HISTORY_LIMIT = 10

// ---------- Hàm nền ----------

function removeKey(key: string): void {
  try {
    localStorage.removeItem(key)
  } catch {
    // storage không dùng được: không có gì để xóa
  }
}

// parse trả null nghĩa là dữ liệu hỏng: xóa khóa và trả giá trị mặc định
function readJson<T>(key: string, parse: (raw: unknown) => T | null, fallback: T): T {
  let text: string | null
  try {
    text = localStorage.getItem(key)
  } catch {
    return fallback
  }
  if (text === null) return fallback
  try {
    const value = parse(JSON.parse(text))
    if (value !== null) return value
  } catch {
    // JSON sai cú pháp: xử lý như dữ liệu hỏng
  }
  removeKey(key)
  return fallback
}

function writeJson(key: string, value: unknown): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(value))
    return true
  } catch {
    return false
  }
}

function isPositiveInt(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 1
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

// ---------- Giỏ hàng ----------

// Lọc từng phần tử: phần tử sai bị bỏ, book_id trùng thì lấy số lượng lớn nhất
function parseGuestCart(raw: unknown): GuestCartItem[] | null {
  if (!Array.isArray(raw)) return null
  const items: GuestCartItem[] = []
  const indexById = new Map<number, number>()
  for (const entry of raw) {
    if (!isRecord(entry) || !isPositiveInt(entry.book_id) || !isPositiveInt(entry.quantity)) {
      continue
    }
    const existing = indexById.get(entry.book_id)
    if (existing !== undefined) {
      items[existing].quantity = Math.max(items[existing].quantity, entry.quantity)
      continue
    }
    if (items.length >= GUEST_CART_LIMIT) continue
    indexById.set(entry.book_id, items.length)
    items.push({ book_id: entry.book_id, quantity: entry.quantity })
  }
  return items
}

export type GuestCartResult =
  | { ok: true; items: GuestCartItem[] }
  // Cùng nghĩa với lỗi OUT_OF_STOCK của API giỏ hàng (BR04): không tự cắt số lượng
  | { ok: false; reason: 'OUT_OF_STOCK'; available: number; inCart: number }
  | { ok: false; reason: 'CART_FULL' | 'NOT_IN_CART' | 'INVALID_QUANTITY' | 'STORAGE_ERROR' }

export function getGuestCart(): GuestCartItem[] {
  return readJson(STORAGE_KEYS.guestCart, parseGuestCart, [])
}

function saveGuestCart(items: GuestCartItem[]): GuestCartResult {
  return writeJson(STORAGE_KEYS.guestCart, items)
    ? { ok: true, items }
    : { ok: false, reason: 'STORAGE_ERROR' }
}

// Thêm sách: đã có thì cộng dồn; dòng mới đứng đầu (giống giỏ trên server)
export function addGuestCartItem(bookId: number, quantity: number, stock: number): GuestCartResult {
  if (!isPositiveInt(bookId) || !isPositiveInt(quantity)) {
    return { ok: false, reason: 'INVALID_QUANTITY' }
  }
  const items = getGuestCart()
  const existing = items.find((item) => item.book_id === bookId)
  const inCart = existing?.quantity ?? 0
  if (inCart + quantity > stock) {
    return { ok: false, reason: 'OUT_OF_STOCK', available: stock, inCart }
  }
  if (existing) {
    return saveGuestCart(
      items.map((item) => (item.book_id === bookId ? { ...item, quantity: inCart + quantity } : item)),
    )
  }
  if (items.length >= GUEST_CART_LIMIT) return { ok: false, reason: 'CART_FULL' }
  return saveGuestCart([{ book_id: bookId, quantity }, ...items])
}

// Đặt lại số lượng (≥ 1); muốn bỏ sách thì dùng removeGuestCartItem
export function setGuestCartQuantity(bookId: number, quantity: number, stock: number): GuestCartResult {
  if (!isPositiveInt(quantity)) return { ok: false, reason: 'INVALID_QUANTITY' }
  const items = getGuestCart()
  if (!items.some((item) => item.book_id === bookId)) return { ok: false, reason: 'NOT_IN_CART' }
  if (quantity > stock) return { ok: false, reason: 'OUT_OF_STOCK', available: stock, inCart: quantity }
  return saveGuestCart(items.map((item) => (item.book_id === bookId ? { ...item, quantity } : item)))
}

export function removeGuestCartItem(bookId: number): GuestCartResult {
  return saveGuestCart(getGuestCart().filter((item) => item.book_id !== bookId))
}

// Bỏ các sách không còn được GET /api/books?ids= trả về (sách bị ẩn hoặc không tồn tại)
export function pruneGuestCart(returnedIds: Iterable<number>): GuestCartItem[] {
  const keep = new Set(returnedIds)
  const items = getGuestCart()
  const kept = items.filter((item) => keep.has(item.book_id))
  if (kept.length !== items.length) writeJson(STORAGE_KEYS.guestCart, kept)
  return kept
}

export function clearGuestCart(): void {
  removeKey(STORAGE_KEYS.guestCart)
}

// ---------- Thể loại quan tâm ----------

export interface GuestPreferences {
  category_ids: number[]
  // Đã trả lời hộp chọn thể loại (chọn hoặc "Bỏ qua"): không hiện lại
  answered: boolean
}

const EMPTY_PREFERENCES: GuestPreferences = { category_ids: [], answered: false }

function parsePreferences(raw: unknown): GuestPreferences | null {
  if (!isRecord(raw) || !Array.isArray(raw.category_ids)) return null
  const ids = [...new Set(raw.category_ids.filter(isPositiveInt))]
  return { category_ids: ids, answered: raw.answered === true }
}

export function getGuestPreferences(): GuestPreferences {
  return readJson(STORAGE_KEYS.preferredCategories, parsePreferences, EMPTY_PREFERENCES)
}

export function setGuestPreferences(preferences: GuestPreferences): boolean {
  const ids = [...new Set(preferences.category_ids.filter(isPositiveInt))]
  return writeJson(STORAGE_KEYS.preferredCategories, {
    category_ids: ids,
    answered: preferences.answered,
  })
}

// ---------- Lịch sử tìm kiếm ----------

function normalizeKeyword(keyword: string): string {
  return keyword.trim().replace(/\s+/g, ' ')
}

function parseSearchHistory(raw: unknown): string[] | null {
  if (!Array.isArray(raw)) return null
  const result: string[] = []
  const seen = new Set<string>()
  for (const entry of raw) {
    if (typeof entry !== 'string') continue
    const keyword = normalizeKeyword(entry)
    const key = keyword.toLowerCase()
    if (!keyword || seen.has(key)) continue
    seen.add(key)
    result.push(keyword)
    if (result.length >= SEARCH_HISTORY_LIMIT) break
  }
  return result
}

export function getSearchHistory(): string[] {
  return readJson(STORAGE_KEYS.searchHistory, parseSearchHistory, [])
}

// Từ khóa mới nhất đứng đầu; trùng (không phân biệt hoa thường) thì đưa lên đầu
export function addSearchHistory(keyword: string): string[] {
  const normalized = normalizeKeyword(keyword)
  const current = getSearchHistory()
  if (!normalized) return current
  const next = [
    normalized,
    ...current.filter((item) => item.toLowerCase() !== normalized.toLowerCase()),
  ].slice(0, SEARCH_HISTORY_LIMIT)
  writeJson(STORAGE_KEYS.searchHistory, next)
  return next
}

export function clearSearchHistory(): void {
  removeKey(STORAGE_KEYS.searchHistory)
}
