import { useId, useState } from 'react'

// Chọn số lượng: − số +; chặn trong [1, max] (max là tồn kho).
// Nút −/+ báo ngay; gõ tay chỉ báo khi rời ô hoặc nhấn Enter (gõ "10" không gửi "1" rồi "10").
export function QuantityStepper({
  value,
  max,
  onChange,
  disabled = false,
  label = 'Số lượng',
  itemName,
}: {
  value: number
  max: number
  onChange: (value: number) => void
  disabled?: boolean
  label?: string
  // Dòng giỏ hàng: nhãn ẩn (chỉ cho trình đọc màn hình) và nút ghi rõ tên sách
  itemName?: string
}) {
  const id = useId()
  const upper = Math.max(1, max)
  const suffix = itemName ? ` ${itemName}` : ''
  // Chữ đang gõ trong ô; đồng bộ lại khi giá trị từ ngoài đổi (nút −/+, server trả giỏ mới)
  const [draft, setDraft] = useState(String(value))
  const [lastValue, setLastValue] = useState(value)
  if (lastValue !== value) {
    setLastValue(value)
    setDraft(String(value))
  }

  function commit(next: number) {
    const clamped = Math.min(upper, Math.max(1, Math.trunc(next)))
    setDraft(String(clamped))
    if (clamped !== value) onChange(clamped)
  }

  // Rời ô hoặc Enter: số hợp lệ thì báo, rỗng hoặc sai thì trả về giá trị cũ
  function commitDraft() {
    const next = Number(draft)
    if (draft.trim() === '' || !Number.isFinite(next)) {
      setDraft(String(value))
      return
    }
    commit(next)
  }

  const buttonClasses =
    'flex h-10 w-10 items-center justify-center text-lg text-text hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-40'

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className={itemName ? 'sr-only' : 'text-sm font-medium text-text'}>
        {label}
        {suffix}
      </label>
      <div className="inline-flex w-fit items-center overflow-hidden rounded-control border border-border-strong bg-surface">
        <button
          type="button"
          aria-label={`Giảm số lượng${suffix}`}
          className={buttonClasses}
          disabled={disabled || value <= 1}
          onClick={() => commit(value - 1)}
        >
          −
        </button>
        <input
          id={id}
          type="number"
          inputMode="numeric"
          min={1}
          max={upper}
          value={draft}
          disabled={disabled}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commitDraft}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              commitDraft()
            }
          }}
          className="h-10 w-14 border-x border-border-strong bg-surface text-center text-base text-text [appearance:textfield] focus:outline-2 focus:outline-primary [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
        />
        <button
          type="button"
          aria-label={`Tăng số lượng${suffix}`}
          className={buttonClasses}
          disabled={disabled || value >= upper}
          onClick={() => commit(value + 1)}
        >
          +
        </button>
      </div>
    </div>
  )
}
