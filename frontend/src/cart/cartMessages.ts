import { errorMessage } from '../lib/apiMessages'
import { GUEST_CART_LIMIT } from '../lib/guestStorage'
import type { AddToCartResult } from './cartContext'

// Thông báo tiếng Việt cho lần thêm giỏ không thành công
export function addToCartErrorMessage(result: Exclude<AddToCartResult, { ok: true }>): string {
  switch (result.reason) {
    case 'OUT_OF_STOCK':
      if (result.available <= 0) return 'Sách đã hết hàng.'
      return result.inCart > 0
        ? `Chỉ còn ${result.available} cuốn (giỏ đã có ${result.inCart}).`
        : `Chỉ còn ${result.available} cuốn.`
    case 'BOOK_UNAVAILABLE':
      return 'Sách này hiện không còn bán.'
    case 'CART_FULL':
      return `Giỏ hàng đã có ${GUEST_CART_LIMIT} đầu sách. Vui lòng bỏ bớt trước khi thêm.`
    case 'STORAGE_ERROR':
      return 'Trình duyệt không cho lưu giỏ hàng. Vui lòng kiểm tra cài đặt hoặc đăng nhập để mua hàng.'
    case 'INVALID_QUANTITY':
      return 'Số lượng không hợp lệ.'
    case 'ERROR':
      return errorMessage(result.error)
  }
}
