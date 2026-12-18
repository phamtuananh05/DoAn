import { useCallback, useState } from 'react'
import { getCartRecommendations } from '../../api/recommendations'
import { addToCartErrorMessage } from '../../cart/cartMessages'
import { useCart } from '../../hooks/useCart'
import type { BookSummary } from '../../types/catalog'
import { CartIcon } from '../icons'
import { RecommendationSection } from '../recommendations/RecommendationSection'
import { Button } from '../ui/Button'
import { useToast } from '../ui/toastContext'

// Số khung giữ chỗ khi đang tải (bằng số sách tối đa của API, CART_LIMIT)
const SHELF_SKELETONS = 6

/**
 * "Có thể bạn cần thêm" ở giỏ hàng (04-goi-y.md mục 7), hiện cả khi giỏ rỗng (sách phổ biến).
 * - `bookIds`: sách đang trong giỏ. Khóa bộ nhớ đệm gồm tập id này nên đổi giỏ thì tự tải lại;
 *   đổi số lượng không đổi khóa (server cũng không xóa đệm khi cộng dồn số lượng).
 * - `sendBookIds`: chỉ khách vãng lai gửi `book_ids`; khách hàng để server đọc giỏ của tài khoản.
 * - `onAdded`: sau khi thêm một sách gợi ý vào giỏ, trang tải lại giỏ.
 */
export function CartRecommendations({
  bookIds,
  sendBookIds,
  onAdded,
}: {
  bookIds: number[]
  sendBookIds: boolean
  onAdded: () => void
}) {
  const { addToCart } = useCart()
  const { showToast } = useToast()
  const [busyId, setBusyId] = useState<number | null>(null)
  const idsKey = [...bookIds].sort((a, b) => a - b).join(',')
  const load = useCallback(
    () => getCartRecommendations(sendBookIds && idsKey ? idsKey.split(',').map(Number) : undefined),
    [sendBookIds, idsKey],
  )

  async function handleAdd(book: BookSummary) {
    setBusyId(book.id)
    const result = await addToCart(book, 1)
    setBusyId(null)
    if (result.ok) {
      showToast('Đã thêm vào giỏ hàng')
      onAdded()
      return
    }
    showToast(addToCartErrorMessage(result), 'error')
  }

  return (
    <RecommendationSection
      headingId="cart-recommendations"
      title="Có thể bạn cần thêm"
      cacheKey={`cart:${idsKey}`}
      group="user"
      load={load}
      skeletonCount={SHELF_SKELETONS}
      renderAction={(book) => (
        <Button
          variant="secondary"
          size="sm"
          className="w-full"
          onClick={() => void handleAdd(book)}
          loading={busyId === book.id}
          disabled={busyId !== null}
          // Nhiều nút cùng chữ: tên đọc được có thêm tên sách, vẫn bắt đầu bằng chữ hiển thị
          aria-label={`Thêm vào giỏ: ${book.title}`}
        >
          <CartIcon />
          Thêm vào giỏ
        </Button>
      )}
    />
  )
}
