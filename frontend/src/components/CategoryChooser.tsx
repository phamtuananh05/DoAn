import { useState } from 'react'
import { useLocation } from 'react-router'
import { getCategories } from '../api/catalog'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useGuestPreferences } from '../hooks/useGuestPreferences'
import type { CategoryBrief } from '../types/catalog'
import { CheckIcon } from './icons'
import { Button } from './ui/Button'
import { Modal } from './ui/Modal'

// Không hiện hộp chọn khi người dùng đang đăng nhập / đăng ký
const HIDDEN_PATHS = new Set(['/login', '/register'])

function ChooserDialog({
  categories,
  initialIds,
  firstVisit,
  onSave,
  onCancel,
}: {
  categories: CategoryBrief[]
  initialIds: number[]
  firstVisit: boolean
  onSave: (categoryIds: number[]) => void
  onCancel: () => void
}) {
  // Đánh dấu sẵn lựa chọn cũ (bỏ thể loại không còn tồn tại)
  const [selected, setSelected] = useState(() =>
    initialIds.filter((id) => categories.some((category) => category.id === id)),
  )

  function toggle(id: number) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  // Lần đầu: đóng hộp = "Bỏ qua" (không hiện lại). Mở lại: đóng = giữ nguyên lựa chọn cũ.
  const dismiss = firstVisit ? () => onSave([]) : onCancel

  return (
    <Modal
      title="Bạn thích đọc thể loại nào?"
      description="Chọn một vài thể loại để chúng tôi giới thiệu sách hợp với bạn hơn."
      onClose={dismiss}
      footer={
        <>
          <Button variant="ghost" onClick={dismiss}>
            {firstVisit ? 'Bỏ qua' : 'Hủy'}
          </Button>
          {/* Lần đầu phải chọn ít nhất một thể loại; mở lại thì được bỏ hết (gợi ý sách phổ biến) */}
          <Button disabled={firstVisit && selected.length === 0} onClick={() => onSave(selected)}>
            {selected.length > 0 ? `Lưu (${selected.length})` : 'Lưu'}
          </Button>
        </>
      }
    >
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
    </Modal>
  )
}

/**
 * Hộp chọn thể loại quan tâm của khách vãng lai (UC01): tự hiện ở lần truy cập đầu; sau đó chỉ hiện
 * khi khách mở lại (liên kết ở khối "Dành cho bạn"). Thể loại chuyển vào tài khoản khi đăng ký
 * hoặc đăng nhập (BR13).
 */
export function CategoryChooser() {
  const { status } = useAuth()
  const { pathname } = useLocation()
  const { answered, chooserOpen, categoryIds, closeChooser, savePreferences } = useGuestPreferences()

  const visible = (chooserOpen || !answered) && status === 'guest' && !HIDDEN_PATHS.has(pathname)
  const categories = useAsync(getCategories, { enabled: visible })

  // Đợi có danh sách thể loại mới hiện; lỗi tải hoặc chưa có thể loại thì không chặn trang
  if (!visible || categories.loading || !categories.data || categories.data.length === 0) return null

  return (
    <ChooserDialog
      categories={categories.data}
      initialIds={categoryIds}
      firstVisit={!answered}
      onSave={savePreferences}
      onCancel={closeChooser}
    />
  )
}
