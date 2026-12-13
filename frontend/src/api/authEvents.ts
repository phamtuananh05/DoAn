// Interceptor chạy ngoài React nên báo sự kiện phiên đăng nhập qua bộ phát này;
// AuthProvider đăng ký nghe để cập nhật trạng thái và chuyển trang.

export type AuthEvent = 'sessionExpired' | 'accountLocked'

type Listener = (event: AuthEvent) => void

const listeners = new Set<Listener>()

export function onAuthEvent(listener: Listener): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function emitAuthEvent(event: AuthEvent): void {
  for (const listener of [...listeners]) listener(event)
}
