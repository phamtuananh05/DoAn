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

// % thay đổi so với kỳ trước: +50,0% / −25,0% / 0,0%; null (kỳ trước bằng 0) → "—", không hiện 0% hay ∞
export function formatChangePercent(value: number | null): string {
  if (value === null) return '—'
  const text = Math.abs(value).toFixed(1).replace('.', ',')
  if (value > 0) return `+${text}%`
  if (value < 0) return `−${text}%`
  return `${text}%`
}

function trimDecimal(value: number): string {
  return (Math.round(value * 10) / 10).toString().replace('.', ',')
}

// Tiền rút gọn cho trục biểu đồ: 1,5 tỷ / 1,5tr / 150k / 500đ
export function formatCompactPrice(amount: number): string {
  const abs = Math.abs(amount)
  const sign = amount < 0 ? '-' : ''
  if (abs >= 1_000_000_000) return `${sign}${trimDecimal(abs / 1_000_000_000)} tỷ`
  if (abs >= 1_000_000) return `${sign}${trimDecimal(abs / 1_000_000)}tr`
  if (abs >= 1_000) return `${sign}${trimDecimal(abs / 1_000)}k`
  return `${sign}${abs}đ`
}

// Kỳ thống kê: "2026-12-01" → 01/12/2026, "2026-12" → 12/2026 (short bỏ năm của ngày: 01/12)
export function formatPeriod(period: string, short = false): string {
  const [year, month, day] = period.split('-')
  if (!day) return `${month}/${year}`
  return short ? `${day}/${month}` : `${day}/${month}/${year}`
}
