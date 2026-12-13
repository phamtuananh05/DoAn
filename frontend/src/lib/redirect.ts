import type { Role } from '../types/auth'

export const LOGIN_PATH = '/login'

export function loginPathWithNext(currentPath: string): string {
  return `${LOGIN_PATH}?next=${encodeURIComponent(currentPath)}`
}

// Chỉ nhận đường dẫn nội bộ: bắt đầu bằng một dấu "/" (chặn "//evil.com", "/\evil.com")
export function safeNext(next: string | null): string | null {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return null
  if (next === LOGIN_PATH || next.startsWith(`${LOGIN_PATH}?`)) return null
  return next
}

export function homePathFor(role: Role): string {
  return role === 'admin' ? '/admin' : '/'
}
