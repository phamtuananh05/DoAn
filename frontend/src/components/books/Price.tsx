import { formatPrice } from '../../lib/format'

// Giá tiền dạng 86.000đ, màu giá
export function Price({ amount, className = 'text-base' }: { amount: number; className?: string }) {
  return <span className={`font-bold text-price ${className}`}>{formatPrice(amount)}</span>
}
