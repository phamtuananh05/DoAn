import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'
import { register } from '../api/auth'
import { getCategories } from '../api/catalog'
import { getApiError } from '../api/errors'
import { AuthCard } from '../components/AuthCard'
import { LoadingScreen } from '../components/LoadingScreen'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextField } from '../components/ui/fields'
import { useAuth } from '../hooks/useAuth'
import { errorMessage, fieldErrors } from '../lib/apiMessages'
import { getGuestPreferences } from '../lib/guestStorage'
import { homePathFor, safeNext } from '../lib/redirect'
import type { LoginLocationState } from './LoginPage'

type Field = 'full_name' | 'email' | 'password' | 'password_confirm'
type Errors = Partial<Record<Field, string>>

const FULL_NAME_MAX = 100
const PASSWORD_MIN = 8
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

interface FormValues {
  full_name: string
  email: string
  password: string
  password_confirm: string
}

// Kiểm tra phía trình duyệt theo 03-api.md mục 1.7; server vẫn kiểm tra lại
function validate(values: FormValues): Errors {
  const errors: Errors = {}
  const fullName = values.full_name.trim()
  if (!fullName) errors.full_name = 'Vui lòng nhập họ tên.'
  else if (fullName.length > FULL_NAME_MAX) errors.full_name = `Họ tên tối đa ${FULL_NAME_MAX} ký tự.`
  if (!values.email.trim()) errors.email = 'Vui lòng nhập email.'
  else if (!EMAIL_PATTERN.test(values.email.trim())) errors.email = 'Email không đúng định dạng.'
  if (values.password.length < PASSWORD_MIN) errors.password = `Mật khẩu phải có ít nhất ${PASSWORD_MIN} ký tự.`
  else if (/^\d+$/.test(values.password)) errors.password = 'Mật khẩu không được chỉ gồm chữ số.'
  if (values.password_confirm !== values.password) errors.password_confirm = 'Mật khẩu nhập lại không khớp.'
  return errors
}

// Thể loại quan tâm của khách vãng lai, chỉ giữ id còn tồn tại (id sai làm API đăng ký trả 400).
// Không lấy được danh sách thể loại thì không gửi: luồng sau đăng nhập sẽ chuyển sau (BR13).
async function guestCategoryIds(): Promise<number[]> {
  const ids = getGuestPreferences().category_ids
  if (ids.length === 0) return []
  try {
    const existing = new Set((await getCategories()).map((c) => c.id))
    return ids.filter((id) => existing.has(id))
  } catch {
    return []
  }
}

export function RegisterPage() {
  const { status, user, login } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [values, setValues] = useState<FormValues>({ full_name: '', email: '', password: '', password_confirm: '' })
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (status === 'loading') return <LoadingScreen />
  // Đã đăng nhập (kể cả vừa tự đăng nhập sau khi đăng ký): về `next` hoặc trang chính
  if (status === 'authenticated' && user) {
    return <Navigate to={safeNext(searchParams.get('next')) ?? homePathFor(user.role)} replace />
  }

  const next = searchParams.get('next')
  const loginPath = next ? `/login?next=${encodeURIComponent(next)}` : '/login'

  function update(field: Field, value: string) {
    setValues((prev) => ({ ...prev, [field]: value }))
    if (errors[field]) setErrors((prev) => ({ ...prev, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    const clientErrors = validate(values)
    setErrors(clientErrors)
    setFormError(null)
    if (Object.keys(clientErrors).length > 0) return

    setSubmitting(true)
    const email = values.email.trim()
    const categoryIds = await guestCategoryIds()
    try {
      await register({
        email,
        password: values.password,
        full_name: values.full_name.trim(),
        ...(categoryIds.length > 0 ? { preferred_category_ids: categoryIds } : {}),
      })
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError?.code === 'EMAIL_EXISTS') {
        setErrors({ email: apiError.message })
      } else if (apiError?.code === 'VALIDATION_ERROR') {
        const { full_name, email: emailError, password, ...rest } = fieldErrors(err)
        setErrors({ full_name, email: emailError, password })
        const other = Object.values(rest)[0]
        if (other) setFormError(other)
      } else {
        setFormError(errorMessage(err))
      }
      setSubmitting(false)
      return
    }

    // API đăng ký không cấp token: tự đăng nhập bằng thông tin vừa nhập, chạy luồng sau đăng nhập
    // (gộp giỏ hàng khách vãng lai). Thành công thì trang tự chuyển (nhánh authenticated ở trên).
    try {
      await login({ email, password: values.password })
    } catch {
      const state: LoginLocationState = { registeredEmail: email }
      void navigate(loginPath, { replace: true, state })
    }
  }

  return (
    <AuthCard
      title="Tạo tài khoản"
      subtitle="Đăng ký để đặt hàng, lưu sách yêu thích và nhận gợi ý hợp với bạn."
      footer={
        <>
          Đã có tài khoản?{' '}
          <Link to={loginPath} className="font-medium text-primary hover:underline">
            Đăng nhập
          </Link>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {formError && <Alert variant="error">{formError}</Alert>}
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
          <TextField
            label="Họ tên"
            name="full_name"
            autoComplete="name"
            maxLength={FULL_NAME_MAX}
            value={values.full_name}
            error={errors.full_name}
            onChange={(e) => update('full_name', e.target.value)}
          />
          <TextField
            label="Email"
            type="email"
            name="email"
            autoComplete="email"
            value={values.email}
            error={errors.email}
            onChange={(e) => update('email', e.target.value)}
          />
          <TextField
            label="Mật khẩu"
            type="password"
            name="password"
            autoComplete="new-password"
            hint={`Tối thiểu ${PASSWORD_MIN} ký tự, không chỉ gồm chữ số.`}
            value={values.password}
            error={errors.password}
            onChange={(e) => update('password', e.target.value)}
          />
          <TextField
            label="Nhập lại mật khẩu"
            type="password"
            name="password_confirm"
            autoComplete="new-password"
            value={values.password_confirm}
            error={errors.password_confirm}
            onChange={(e) => update('password_confirm', e.target.value)}
          />
          <Button type="submit" loading={submitting} loadingText="Đang tạo tài khoản…" className="mt-2 w-full">
            Đăng ký
          </Button>
        </form>
      </div>
    </AuthCard>
  )
}
