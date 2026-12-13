import { getMe, refreshSession } from '../api/auth'
import { clearAccessToken } from '../api/tokenStore'
import type { User } from '../types/auth'

let bootstrapPromise: Promise<User | null> | null = null

// Khôi phục phiên khi tải lại trang (03-api.md mục 1.2): refresh bằng cookie rồi lấy thông tin
// người dùng. Chỉ chạy một lần cho mỗi lần tải trang: StrictMode chạy effect hai lần nhưng
// refresh token xoay vòng, gọi refresh hai lần sẽ làm lần sau bị từ chối và mất phiên.
// Lỗi thì là khách vãng lai (trả null), không báo hết phiên.
export function bootstrapSession(): Promise<User | null> {
  if (!bootstrapPromise) {
    bootstrapPromise = refreshSession()
      .then(() => getMe())
      .catch(() => {
        clearAccessToken()
        return null
      })
  }
  return bootstrapPromise
}

// Chỉ dùng trong test: cho phép khởi động lại nhiều lần trong cùng một tiến trình
export function resetBootstrapSession(): void {
  bootstrapPromise = null
}
