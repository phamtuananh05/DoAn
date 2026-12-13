import { useCallback, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { changePassword, getPreferredCategories, putPreferredCategories, updateMe } from '../api/auth'
import { getCategories } from '../api/catalog'
import { getApiError } from '../api/errors'
import { CheckIcon } from '../components/icons'
import { LoadingScreen } from '../components/LoadingScreen'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextArea, TextField } from '../components/ui/fields'
import { ErrorState } from '../components/ui/states'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { errorMessage, fieldErrors } from '../lib/apiMessages'
import type { User } from '../types/auth'
import type { CategoryBrief } from '../types/catalog'

type Tab = 'profile' | 'password' | 'categories'

const TAB_LABELS: Record<Tab, string> = {
  profile: 'Thông tin',
  password: 'Đổi mật khẩu',
  categories: 'Thể loại quan tâm',
}

const FULL_NAME_MAX = 100
const ADDRESS_MAX = 255
const PASSWORD_MIN = 8
const PHONE_PATTERN = /^0\d{9}$/

// Lấy lỗi theo trường của VALIDATION_ERROR; lỗi không thuộc trường nào trong form thì trả riêng
function splitFieldErrors<F extends string>(err: unknown, fields: readonly F[]) {
  const all = fieldErrors(err)
  const byField: Partial<Record<F, string>> = {}
  let other: string | undefined
  for (const [key, message] of Object.entries(all)) {
    if ((fields as readonly string[]).includes(key)) byField[key as F] = message
    else other ??= message
  }
  return { byField, other }
}

// ---------- Thông tin cá nhân (UC10) ----------

const PROFILE_FIELDS = ['full_name', 'phone', 'address'] as const
type ProfileField = (typeof PROFILE_FIELDS)[number]
type ProfileValues = Record<ProfileField, string>

function validateProfile(values: ProfileValues): Partial<Record<ProfileField, string>> {
  const errors: Partial<Record<ProfileField, string>> = {}
  const fullName = values.full_name.trim()
  if (!fullName) errors.full_name = 'Vui lòng nhập họ tên.'
  else if (fullName.length > FULL_NAME_MAX) errors.full_name = `Họ tên tối đa ${FULL_NAME_MAX} ký tự.`
  const phone = values.phone.trim()
  if (phone && !PHONE_PATTERN.test(phone)) errors.phone = 'Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.'
  if (values.address.trim().length > ADDRESS_MAX) errors.address = `Địa chỉ tối đa ${ADDRESS_MAX} ký tự.`
  return errors
}

function ProfileForm({ user }: { user: User }) {
  const { updateUser } = useAuth()
  const [values, setValues] = useState<ProfileValues>({
    full_name: user.full_name,
    phone: user.phone,
    address: user.address,
  })
  const [errors, setErrors] = useState<Partial<Record<ProfileField, string>>>({})
  const [formError, setFormError] = useState('')
  const [saved, setSaved] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  function update(field: ProfileField, value: string) {
    setValues((prev) => ({ ...prev, [field]: value }))
    setSaved(false)
    if (errors[field]) setErrors((prev) => ({ ...prev, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    const clientErrors = validateProfile(values)
    setErrors(clientErrors)
    setFormError('')
    setSaved(false)
    if (Object.keys(clientErrors).length > 0) return

    setSubmitting(true)
    try {
      const updated = await updateMe({
        full_name: values.full_name.trim(),
        phone: values.phone.trim(),
        address: values.address.trim(),
      })
      updateUser(updated)
      setValues({ full_name: updated.full_name, phone: updated.phone, address: updated.address })
      setSaved(true)
    } catch (err) {
      const { byField, other } = splitFieldErrors(err, PROFILE_FIELDS)
      setErrors(byField)
      if (Object.keys(byField).length === 0 || other) setFormError(other ?? errorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-4">
      {formError && <Alert>{formError}</Alert>}
      {saved && <Alert variant="success">Đã lưu thông tin cá nhân.</Alert>}
      <TextField label="Email" value={user.email} disabled readOnly hint="Email dùng để đăng nhập, không đổi được." />
      <TextField
        label="Họ tên"
        autoComplete="name"
        value={values.full_name}
        error={errors.full_name}
        maxLength={FULL_NAME_MAX}
        onChange={(e) => update('full_name', e.target.value)}
      />
      <TextField
        label="Số điện thoại"
        type="tel"
        inputMode="tel"
        autoComplete="tel"
        value={values.phone}
        error={errors.phone}
        hint="Dùng để điền sẵn khi đặt hàng."
        onChange={(e) => update('phone', e.target.value)}
      />
      <TextArea
        label="Địa chỉ nhận hàng mặc định"
        autoComplete="street-address"
        value={values.address}
        error={errors.address}
        maxLength={ADDRESS_MAX}
        onChange={(e) => update('address', e.target.value)}
      />
      <Button type="submit" loading={submitting} loadingText="Đang lưu…" className="self-start">
        Lưu thông tin
      </Button>
    </form>
  )
}

// ---------- Đổi mật khẩu (UC10) ----------

const PASSWORD_FIELDS = ['old_password', 'new_password', 'new_password_confirm'] as const
type PasswordField = (typeof PASSWORD_FIELDS)[number]
type PasswordValues = Record<PasswordField, string>

const EMPTY_PASSWORDS: PasswordValues = { old_password: '', new_password: '', new_password_confirm: '' }

function validatePasswords(values: PasswordValues): Partial<Record<PasswordField, string>> {
  const errors: Partial<Record<PasswordField, string>> = {}
  if (!values.old_password) errors.old_password = 'Vui lòng nhập mật khẩu hiện tại.'
  if (values.new_password.length < PASSWORD_MIN) {
    errors.new_password = `Mật khẩu phải có ít nhất ${PASSWORD_MIN} ký tự.`
  } else if (/^\d+$/.test(values.new_password)) {
    errors.new_password = 'Mật khẩu không được chỉ gồm chữ số.'
  }
  if (values.new_password_confirm !== values.new_password) {
    errors.new_password_confirm = 'Mật khẩu nhập lại không khớp.'
  }
  return errors
}

function PasswordForm() {
  const [values, setValues] = useState<PasswordValues>(EMPTY_PASSWORDS)
  const [errors, setErrors] = useState<Partial<Record<PasswordField, string>>>({})
  const [formError, setFormError] = useState('')
  const [saved, setSaved] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  function update(field: PasswordField, value: string) {
    setValues((prev) => ({ ...prev, [field]: value }))
    setSaved(false)
    if (errors[field]) setErrors((prev) => ({ ...prev, [field]: undefined }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    const clientErrors = validatePasswords(values)
    setErrors(clientErrors)
    setFormError('')
    setSaved(false)
    if (Object.keys(clientErrors).length > 0) return

    setSubmitting(true)
    try {
      // Access token mới được lưu trong bộ nhớ (api/auth.ts); các thiết bị khác bị đăng xuất
      await changePassword({ old_password: values.old_password, new_password: values.new_password })
      setValues(EMPTY_PASSWORDS)
      setSaved(true)
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError?.code === 'WRONG_PASSWORD') {
        setErrors({ old_password: apiError.message })
      } else {
        const { byField, other } = splitFieldErrors(err, PASSWORD_FIELDS)
        setErrors(byField)
        if (Object.keys(byField).length === 0 || other) setFormError(other ?? errorMessage(err))
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-4">
      {formError && <Alert>{formError}</Alert>}
      {saved && (
        <Alert variant="success">Đã đổi mật khẩu. Các thiết bị khác đã đăng nhập sẽ phải đăng nhập lại.</Alert>
      )}
      <TextField
        label="Mật khẩu hiện tại"
        type="password"
        autoComplete="current-password"
        value={values.old_password}
        error={errors.old_password}
        onChange={(e) => update('old_password', e.target.value)}
      />
      <TextField
        label="Mật khẩu mới"
        type="password"
        autoComplete="new-password"
        value={values.new_password}
        error={errors.new_password}
        hint={`Ít nhất ${PASSWORD_MIN} ký tự, không chỉ gồm chữ số.`}
        onChange={(e) => update('new_password', e.target.value)}
      />
      <TextField
        label="Nhập lại mật khẩu mới"
        type="password"
        autoComplete="new-password"
        value={values.new_password_confirm}
        error={errors.new_password_confirm}
        onChange={(e) => update('new_password_confirm', e.target.value)}
      />
      <Button type="submit" loading={submitting} loadingText="Đang đổi…" className="self-start">
        Đổi mật khẩu
      </Button>
    </form>
  )
}

// ---------- Thể loại quan tâm (UC11) ----------

function CategoriesForm({ categories, initialIds }: { categories: CategoryBrief[]; initialIds: number[] }) {
  const [selected, setSelected] = useState<number[]>(initialIds)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  function toggle(id: number) {
    setSaved(false)
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  async function handleSave() {
    setSubmitting(true)
    setError('')
    setSaved(false)
    try {
      const result = await putPreferredCategories(selected)
      setSelected(result.map((c) => c.id))
      setSaved(true)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-text-muted">
        {selected.length === 0
          ? 'Bạn chưa chọn thể loại nào. Chọn vài thể loại để nhận gợi ý sách hợp với bạn hơn.'
          : `Đã chọn ${selected.length} thể loại. Gợi ý sách sẽ ưu tiên các thể loại này.`}
      </p>
      {error && <Alert>{error}</Alert>}
      {saved && <Alert variant="success">Đã lưu thể loại quan tâm.</Alert>}
      <ul className="flex flex-wrap gap-2" aria-label="Thể loại">
        {categories.map((category) => {
          const checked = selected.includes(category.id)
          return (
            <li key={category.id}>
              <button
                type="button"
                aria-pressed={checked}
                onClick={() => toggle(category.id)}
                className={`inline-flex min-h-10 items-center gap-1.5 rounded-full border px-4 text-sm font-medium transition-colors ${
                  checked
                    ? 'border-primary bg-primary-soft text-primary'
                    : 'border-border-strong bg-surface text-text hover:border-primary'
                }`}
              >
                {checked && <CheckIcon width={16} height={16} />}
                {category.name}
              </button>
            </li>
          )
        })}
      </ul>
      <Button onClick={() => void handleSave()} loading={submitting} loadingText="Đang lưu…" className="self-start">
        Lưu thể loại
      </Button>
    </div>
  )
}

function CategoriesTab() {
  const load = useCallback(() => Promise.all([getCategories(), getPreferredCategories()]), [])
  const data = useAsync(load)
  if (!data.data) {
    return data.error ? <ErrorState error={data.error} onRetry={data.reload} /> : <LoadingScreen />
  }
  const [categories, preferred] = data.data
  return <CategoriesForm categories={categories} initialIds={preferred.map((c) => c.id)} />
}

// ---------- Trang tài khoản ----------

function readTab(value: string | null, tabs: Tab[]): Tab {
  return tabs.find((tab) => tab === value) ?? 'profile'
}

// Tài khoản (UC10, UC11), nằm dưới RequireAuth. Thể loại quan tâm chỉ dành cho khách hàng (👤).
export function AccountPage() {
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  if (!user) return null
  const tabs: Tab[] = user.role === 'admin' ? ['profile', 'password'] : ['profile', 'password', 'categories']
  const tab = readTab(searchParams.get('tab'), tabs)

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-4">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">Tài khoản</h1>
      {/* Trên điện thoại các tab cuộn ngang */}
      <nav aria-label="Mục tài khoản" className="-mx-4 overflow-x-auto px-4">
        <ul className="flex w-max gap-2">
          {tabs.map((value) => {
            const active = value === tab
            return (
              <li key={value}>
                <Link
                  to={{ search: value === 'profile' ? '' : `?tab=${value}` }}
                  aria-current={active ? 'page' : undefined}
                  className={`inline-flex min-h-10 items-center rounded-full border px-4 text-sm font-medium whitespace-nowrap ${
                    active
                      ? 'border-primary bg-primary text-on-primary'
                      : 'border-border-strong bg-surface text-text hover:bg-surface-muted'
                  }`}
                >
                  {TAB_LABELS[value]}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
      <section aria-label={TAB_LABELS[tab]} className="rounded-card border border-border bg-surface p-4 sm:p-6">
        {tab === 'profile' && <ProfileForm user={user} />}
        {tab === 'password' && <PasswordForm />}
        {tab === 'categories' && <CategoriesTab />}
      </section>
    </div>
  )
}
