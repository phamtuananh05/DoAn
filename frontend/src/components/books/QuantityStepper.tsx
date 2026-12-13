import { useId } from 'react'

// Chọn số lượng: − số +; chặn trong [1, max] (max là tồn kho)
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

  function commit(next: number) {
    if (Number.isNaN(next)) return
    onChange(Math.min(upper, Math.max(1, Math.trunc(next))))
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
          value={value}
          disabled={disabled}
          onChange={(e) => commit(e.target.valueAsNumber)}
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
