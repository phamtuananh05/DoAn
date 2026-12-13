import { useState, type FormEvent } from 'react'
import { Navigate, useSearchParams } from 'react-router'
import { getApiError } from '../api/errors'
import { LoadingScreen } from '../components/LoadingScreen'
import { useAuth } from '../hooks/useAuth'
import { homePathFor, safeNext } from '../lib/redirect'

const NOTICE_MESSAGES = {
  sessionExpired: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
  accountLocked: 'Tài khoản của bạn đã bị khóa.',
} as const

function loginErrorMessage(err: unknown): string {
  const apiError = getApiError(err)
  if (!apiError) return 'Không kết nối được máy chủ. Vui lòng thử lại.'
  if (apiError.code === 'TOO_MANY_REQUESTS') {
    const retryAfter = apiError.details.retry_after
    return typeof retryAfter === 'number' && retryAfter > 0
      ? `Bạn thử quá nhiều lần. Vui lòng thử lại sau ${Math.ceil(retryAfter)} giây.`
      : 'Bạn thử quá nhiều lần. Vui lòng thử lại sau.'
  }
  // INVALID_CREDENTIALS, ACCOUNT_LOCKED, VALIDATION_ERROR...: server đã trả thông báo tiếng Việt
  return apiError.message
}

// Trang đăng nhập tối giản ở B10; B11 hoàn thiện giao diện
export function LoginPage() {
  const { status, user, notice: noticeKey, login } = useAuth()
  const [searchParams] = useSearchParams()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (status === 'loading') return <LoadingScreen />
  // Đã đăng nhập (kể cả vừa đăng nhập xong): chuyển tới `next` hoặc trang chính theo vai trò
  if (status === 'authenticated' && user) {
    return <Navigate to={safeNext(searchParams.get('next')) ?? homePathFor(user.role)} replace />
  }

  const notice = noticeKey ? NOTICE_MESSAGES[noticeKey] : null

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    setSubmitting(true)
    setError(null)
    try {
      await login({ email: email.trim(), password })
    } catch (err) {
      setError(loginErrorMessage(err))
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-sm rounded-xl bg-white p-6 shadow-sm">
      <h1 className="text-xl font-semibold">Đăng nhập</h1>
      {notice && !error && (
        <p role="status" className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-4">
        <label className="flex flex-col gap-1 text-sm">
          Email
          <input
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-base focus:border-emerald-600 focus:outline-none"
          />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          Mật khẩu
          <input
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-2 text-base focus:border-emerald-600 focus:outline-none"
          />
        </label>
        <button
          type="submit"
          disabled={submitting}
          className="rounded-md bg-emerald-600 px-4 py-2 font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? 'Đang đăng nhập…' : 'Đăng nhập'}
        </button>
      </form>
    </div>
  )
}
