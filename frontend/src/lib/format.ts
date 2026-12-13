import type { OrderStatus } from '../types/order'

// Tiền VNĐ là số nguyên; hiển thị dạng 86.000đ
export function formatPrice(amount: number): string {
  const sign = amount < 0 ? '-' : ''
  const digits = String(Math.abs(Math.round(amount)))
  return `${sign}${digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.')}đ`
}

const DATE_TIME_FORMAT = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Ho_Chi_Minh',
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

function dateParts(iso: string): Record<string, string> | null {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return null
  const parts: Record<string, string> = {}
  for (const part of DATE_TIME_FORMAT.formatToParts(date)) parts[part.type] = part.value
  return parts
}

// 15/01/2027 14:30 theo giờ Việt Nam
export function formatDateTime(iso: string): string {
  const p = dateParts(iso)
  return p ? `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}` : ''
}

// 15/01/2027 theo giờ Việt Nam
export function formatDate(iso: string): string {
  const p = dateParts(iso)
  return p ? `${p.day}/${p.month}/${p.year}` : ''
}

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  pending: 'Chờ xác nhận',
  confirmed: 'Đã xác nhận',
  shipping: 'Đang giao',
  completed: 'Hoàn thành',
  cancelled: 'Đã hủy',
}
