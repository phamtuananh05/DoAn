import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { addCartItem, getCart } from '../api/cart'
import { getApiError } from '../api/errors'
import { useAuth } from '../hooks/useAuth'
import { addGuestCartItem, getGuestCart } from '../lib/guestStorage'
import { CartContext, type AddToCartResult, type CartContextValue } from './cartContext'

function detailNumber(details: Record<string, unknown>, key: string): number {
  const value = details[key]
  return typeof value === 'number' ? value : 0
}

// Giữ số đầu sách trong giỏ cho huy hiệu header và gộp việc thêm giỏ của hai loại người dùng.
// Tài khoản quản trị không dùng giỏ (API giỏ là 👤): không gọi API, count = 0.
export function CartProvider({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const [count, setCount] = useState(0)
  const [version, setVersion] = useState(0)
  // Mỗi lần tải một số thứ tự; kết quả về muộn của lần cũ bị bỏ
  const latest = useRef(0)
  const isCustomer = status === 'authenticated' && user?.role === 'customer'
  const isGuest = status === 'guest'

  useEffect(() => {
    const request = ++latest.current
    function apply(value: number) {
      if (latest.current === request) setCount(value)
    }
    // Luôn cập nhật bất đồng bộ (không setState đồng bộ trong effect); lỗi thì coi như giỏ rỗng
    Promise.resolve()
      .then(async () => {
        if (isGuest) return getGuestCart().length
        if (isCustomer) return (await getCart()).items.length
        return 0
      })
      .then(apply, () => apply(0))
  }, [isGuest, isCustomer, user?.id, version])

  const refreshCount = useCallback(() => setVersion((v) => v + 1), [])

  const addToCart = useCallback<CartContextValue['addToCart']>(
    async (book, quantity): Promise<AddToCartResult> => {
      if (!isCustomer) {
        const result = addGuestCartItem(book.id, quantity, book.stock)
        if (result.ok) {
          latest.current++
          setCount(result.items.length)
          return { ok: true }
        }
        if (result.reason === 'OUT_OF_STOCK') {
          return { ok: false, reason: 'OUT_OF_STOCK', available: result.available, inCart: result.inCart }
        }
        // NOT_IN_CART không xảy ra khi thêm; gộp chung với số lượng sai
        return { ok: false, reason: result.reason === 'NOT_IN_CART' ? 'INVALID_QUANTITY' : result.reason }
      }
      try {
        const cart = await addCartItem(book.id, quantity)
        latest.current++
        setCount(cart.items.length)
        return { ok: true }
      } catch (error) {
        const apiError = getApiError(error)
        if (apiError?.code === 'OUT_OF_STOCK') {
          return {
            ok: false,
            reason: 'OUT_OF_STOCK',
            available: detailNumber(apiError.details, 'available'),
            inCart: detailNumber(apiError.details, 'in_cart'),
          }
        }
        if (apiError?.code === 'BOOK_UNAVAILABLE') return { ok: false, reason: 'BOOK_UNAVAILABLE' }
        return { ok: false, reason: 'ERROR', error }
      }
    },
    [isCustomer],
  )

  const value = useMemo<CartContextValue>(
    () => ({ count, refreshCount, addToCart }),
    [count, refreshCount, addToCart],
  )

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>
}
