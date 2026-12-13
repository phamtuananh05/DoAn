import { getPreferredCategories, putPreferredCategories } from '../api/auth'
import { mergeCart } from '../api/cart'
import { getCategories } from '../api/catalog'
import { clearGuestCart, getGuestCart, getGuestPreferences } from '../lib/guestStorage'
import type { User } from '../types/auth'

// Gộp giỏ khách vãng lai vào tài khoản (03-api.md mục 5). Lỗi thì giữ giỏ khách để thử lại lần sau.
async function mergeGuestCart(): Promise<void> {
  const items = getGuestCart()
  if (items.length === 0) return
  try {
    await mergeCart(items)
    clearGuestCart()
  } catch {
    // Giữ giỏ khách; không chặn đăng nhập
  }
}

// BR13: tài khoản chưa có thể loại quan tâm thì chuyển thể loại khách vãng lai đã chọn vào.
// Lọc theo danh sách thể loại hiện có vì PUT trả 400 nếu có id không tồn tại.
// Giữ nguyên dữ liệu localStorage (dùng lại khi đăng xuất).
async function transferGuestPreferences(): Promise<void> {
  const { category_ids: guestIds } = getGuestPreferences()
  if (guestIds.length === 0) return
  try {
    const current = await getPreferredCategories()
    if (current.length > 0) return
    const existing = new Set((await getCategories()).map((category) => category.id))
    const ids = guestIds.filter((id) => existing.has(id))
    if (ids.length === 0) return
    await putPreferredCategories(ids)
  } catch {
    // Không chặn đăng nhập
  }
}

// Luồng sau đăng nhập: chỉ cho khách hàng (hai API là 👤, quản trị viên nhận 403).
// Hai việc độc lập, chạy song song; không bao giờ ném lỗi.
export async function runAfterLogin(user: User): Promise<void> {
  if (user.role !== 'customer') return
  await Promise.all([mergeGuestCart(), transferGuestPreferences()])
}
