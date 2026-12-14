// Khoảng ngày của bảng điều khiển thống kê. Ngày dạng YYYY-MM-DD theo giờ Việt Nam (03-api.md mục 10.4).

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/
const DAY_MS = 86_400_000

// Hôm nay theo giờ Việt Nam (en-CA cho dạng YYYY-MM-DD)
export function todayInVietnam(now: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now)
}

function toUtcTime(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`)
}

export function isIsoDate(value: string): boolean {
  if (!ISO_DATE.test(value)) return false
  const time = toUtcTime(value)
  // Loại ngày không có thật (2026-02-30)
  return !Number.isNaN(time) && new Date(time).toISOString().slice(0, 10) === value
}

export function addDays(iso: string, days: number): string {
  return new Date(toUtcTime(iso) + days * DAY_MS).toISOString().slice(0, 10)
}

// Số ngày tính cả hai đầu
export function daysInclusive(from: string, to: string): number {
  return Math.round((toUtcTime(to) - toUtcTime(from)) / DAY_MS) + 1
}

// Lùi n tháng, giữ ngày (31/03 lùi 1 tháng → 28 hoặc 29/02)
export function addMonths(iso: string, months: number): string {
  const [year, month, day] = iso.split('-').map(Number)
  const target = new Date(Date.UTC(year, month - 1 + months, 1))
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate()
  target.setUTCDate(Math.min(day, lastDay))
  return target.toISOString().slice(0, 10)
}
