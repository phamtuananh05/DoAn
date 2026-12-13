import { createContext } from 'react'
import type { AuthEvent } from '../api/authEvents'
import type { LoginPayload, User } from '../types/auth'

// loading: đang khôi phục phiên lúc khởi động; chưa biết là khách vãng lai hay đã đăng nhập
export type AuthStatus = 'loading' | 'authenticated' | 'guest'

export interface AuthContextValue {
  status: AuthStatus
  user: User | null
  // Lý do bị đăng xuất ngoài ý muốn, trang đăng nhập hiển thị; xóa khi đăng nhập hoặc rời trang đăng nhập
  notice: AuthEvent | null
  clearNotice: () => void
  // Đăng nhập và chạy luồng sau đăng nhập; lỗi API được ném lại cho form xử lý
  login: (payload: LoginPayload) => Promise<User>
  logout: () => Promise<void>
  // Thay thông tin người dùng sau khi sửa hồ sơ (tên ở header đổi ngay)
  updateUser: (user: User) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
