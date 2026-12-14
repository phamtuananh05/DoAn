import { useState } from 'react'
import { useLocation } from 'react-router'
import { getCategories } from '../api/catalog'
import { useAuth } from '../hooks/useAuth'
import { useAsync } from '../hooks/useAsync'
import { getGuestPreferences, setGuestPreferences } from '../lib/guestStorage'
import { invalidateRecommendations } from '../recommendations/cache'
import { CheckIcon } from './icons'
import { Button } from './ui/Button'
import { Modal } from './ui/Modal'

// Không hiện hộp chọn khi người dùng đang đăng nhập / đăng ký
const HIDDEN_PATHS = new Set(['/login', '/register'])

/**
 * Hộp chọn thể loại quan tâm lần đầu truy cập (UC01), chỉ cho khách vãng lai.
 * Lưu hay "Bỏ qua" đều ghi answered = true nên không hiện lại. Thể loại chuyển vào tài khoản
 * khi đăng ký hoặc đăng nhập (BR13).
 */
export function CategoryChooser() {
  const { status } = useAuth()
  const { pathname } = useLocation()
  // Đọc localStorage một lần khi dựng layout; trả lời xong thì đóng trong phiên này kể cả khi ghi lỗi
  const [pending, setPending] = useState(() => !getGuestPreferences().answered)
  const [selected, setSelected] = useState<number[]>([])

  const visible = pending && status === 'guest' && !HIDDEN_PATHS.has(pathname)
  const categories = useAsync(getCategories, { enabled: visible })

  // Đợi có danh sách thể loại mới hiện; lỗi tải hoặc chưa có thể loại thì không chặn trang
  if (!visible || categories.loading || !categories.data || categories.data.length === 0) return null

  function answer(categoryIds: number[]) {
    setGuestPreferences({ category_ids: categoryIds, answered: true })
    invalidateRecommendations('user')
    setPending(false)
  }

  function toggle(id: number) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  return (
    <Modal
      title="Bạn thích đọc thể loại nào?"
      description="Chọn một vài thể loại để chúng tôi giới thiệu sách hợp với bạn hơn."
      onClose={() => answer([])}
      footer={
        <>
          <Button variant="ghost" onClick={() => answer([])}>
            Bỏ qua
          </Button>
          <Button disabled={selected.length === 0} onClick={() => answer(selected)}>
            {selected.length > 0 ? `Lưu (${selected.length})` : 'Lưu'}
          </Button>
        </>
      }
    >
      <ul className="flex flex-wrap gap-2" aria-label="Thể loại">
        {categories.data.map((category) => {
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
    </Modal>
  )
}
