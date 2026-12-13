import { useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { onAuthEvent } from '../api/authEvents'
import { useAuth } from '../hooks/useAuth'
import { LOGIN_PATH, loginPathWithNext } from '../lib/redirect'

// Hết phiên hoặc tài khoản bị khóa (interceptor báo): chuyển về trang đăng nhập; thông báo lấy từ
// `notice` của AuthProvider. Cùng sự kiện có thể đến nhiều lần (mỗi request bị chặn một lần):
// replace và cùng đích nên không chồng lịch sử.
export function AuthEventsListener() {
  const navigate = useNavigate()
  const location = useLocation()
  const { notice, clearNotice } = useAuth()
  const locationRef = useRef(location)
  const previousPath = useRef(location.pathname)

  useEffect(() => {
    locationRef.current = location
    // Rời trang đăng nhập mà không đăng nhập thì bỏ thông báo, lần sau vào không hiện lại
    if (previousPath.current === LOGIN_PATH && location.pathname !== LOGIN_PATH && notice) clearNotice()
    previousPath.current = location.pathname
  }, [location, notice, clearNotice])

  useEffect(
    () =>
      onAuthEvent(() => {
        const { pathname, search } = locationRef.current
        if (pathname === LOGIN_PATH) return
        void navigate(loginPathWithNext(pathname + search), { replace: true })
      }),
    [navigate],
  )

  return null
}
