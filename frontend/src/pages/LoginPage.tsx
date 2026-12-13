import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router'
import { AuthCard } from '../components/AuthCard'
import { LoadingScreen } from '../components/LoadingScreen'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextField } from '../components/ui/fields'
import { useAuth } from '../hooks/useAuth'
import { errorMessage } from '../lib/apiMessages'
import { homePathFor, safeNext } from '../lib/redirect'

const NOTICE_MESSAGES = {
  sessionExpired: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  accountLocked: 'Tài khoản của bạn đã bị khóa.',
} as const

// Trang đăng ký chuyển sang khi đã tạo tài khoản nhưng tự đăng nhập không thành công
export interface LoginLocationState {
  registeredEmail?: string
}

function readLocationState(state: unknown): LoginLocationState {
  if (typeof state !== 'object' || state === null) return {}
  const email = (state as Record<string, unknown>).registeredEmail
  return typeof email === 'string' ? { registeredEmail: email } : {}
}

export function LoginPage() {
  const { status, user, notice: noticeKey, login } = useAuth()
  const [searchParams] = useSearchParams()
  const location = useLocation()
  const { registeredEmail } = readLocationState(location.state)
  const [email, setEmail] = useState(registeredEmail ?? '')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (status === 'loading') return <LoadingScreen />
  // Đã đăng nhập (kể cả vừa đăng nhập xong): chuyển tới `next` hoặc trang chính theo vai trò
  if (status === 'authenticated' && user) {
    return <Navigate to={safeNext(searchParams.get('next')) ?? homePathFor(user.role)} replace />
  }

  const notice = noticeKey ? NOTICE_MESSAGES[noticeKey] : null
  const next = searchParams.get('next')
  const registerPath = next ? `/register?next=${encodeURIComponent(next)}` : '/register'

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    setSubmitting(true)
    setError(null)
    try {
      await login({ email: email.trim(), password })
    } catch (err) {
      // INVALID_CREDENTIALS, ACCOUNT_LOCKED, 429...: server đã trả thông báo tiếng Việt
      setError(errorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <AuthCard
      title="Đăng nhập"
      subtitle="Chào mừng bạn quay lại nhà sách."
      footer={
        <>
          Chưa có tài khoản?{' '}
          <Link to={registerPath} className="font-medium text-primary hover:underline">
            Đăng ký ngay
          </Link>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {registeredEmail && !error && (
          <Alert variant="success">Đăng ký thành công. Vui lòng đăng nhập để tiếp tục.</Alert>
        )}
        {notice && !error && <Alert variant="warning">{notice}</Alert>}
        {error && <Alert variant="error">{error}</Alert>}
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <TextField
            label="Email"
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <TextField
            label="Mật khẩu"
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <Button type="submit" loading={submitting} loadingText="Đang đăng nhập…" className="mt-2 w-full">
            Đăng nhập
          </Button>
        </form>
      </div>
    </AuthCard>
  )
}
