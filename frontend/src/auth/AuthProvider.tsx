import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { login as apiLogin, logout as apiLogout } from '../api/auth'
import { onAuthEvent, type AuthEvent } from '../api/authEvents'
import { invalidateRecommendations } from '../recommendations/cache'
import type { LoginPayload, User } from '../types/auth'
import { runAfterLogin } from './afterLogin'
import { AuthContext, type AuthContextValue, type AuthStatus } from './AuthContext'
import { bootstrapSession } from './bootstrap'

interface AuthState {
  status: AuthStatus
  user: User | null
  notice: AuthEvent | null
}

const GUEST: AuthState = { status: 'guest', user: null, notice: null }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading', user: null, notice: null })
  // Tăng mỗi khi phiên thay đổi (đăng nhập, đăng xuất, hết phiên) để kết quả khôi phục phiên
  // về muộn không ghi đè trạng thái mới hơn
  const sessionVersion = useRef(0)

  // Interceptor báo hết phiên hoặc tài khoản bị khóa: về khách vãng lai.
  // Chuyển trang do AuthEventsListener (bên trong router) đảm nhận.
  // Đăng ký trước khi khôi phục phiên để không lỡ ACCOUNT_LOCKED từ lần refresh đầu tiên.
  useEffect(
    () =>
      onAuthEvent((event) => {
        sessionVersion.current += 1
        invalidateRecommendations('all')
        setState({ ...GUEST, notice: event })
      }),
    [],
  )

  useEffect(() => {
    const version = sessionVersion.current
    void bootstrapSession().then((user) => {
      if (sessionVersion.current !== version) return
      setState((prev) => (user ? { status: 'authenticated', user, notice: null } : { ...GUEST, notice: prev.notice }))
    })
  }, [])

  const login = useCallback(async (payload: LoginPayload): Promise<User> => {
    const { user } = await apiLogin(payload)
    sessionVersion.current += 1
    // Chờ gộp giỏ, chuyển thể loại xong mới báo đã đăng nhập để các trang đọc dữ liệu mới
    await runAfterLogin(user)
    // Gợi ý đã lưu thuộc phiên trước: bỏ hết
    invalidateRecommendations('all')
    setState({ status: 'authenticated', user, notice: null })
    return user
  }, [])

  const logout = useCallback(async (): Promise<void> => {
    sessionVersion.current += 1
    try {
      await apiLogout()
    } catch {
      // Phía trình duyệt vẫn đăng xuất (token đã bị xóa trong apiLogout)
    }
    invalidateRecommendations('all')
    setState(GUEST)
  }, [])

  const clearNotice = useCallback(() => {
    setState((prev) => (prev.notice ? { ...prev, notice: null } : prev))
  }, [])

  const updateUser = useCallback((user: User) => {
    // Chỉ cập nhật khi vẫn là người đang đăng nhập (phiên có thể đã đổi trong lúc chờ API)
    setState((prev) => (prev.status === 'authenticated' && prev.user?.id === user.id ? { ...prev, user } : prev))
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, login, logout, clearNotice, updateUser }),
    [state, login, logout, clearNotice, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
