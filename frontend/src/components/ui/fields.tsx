import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'

// Ô nhập luôn >= 16px để Safari trên iPhone không tự phóng to khi chạm vào
const CONTROL_CLASSES =
  'w-full rounded-control border bg-surface px-3 py-2 text-base text-text placeholder:text-text-muted ' +
  'focus:outline-2 focus:outline-offset-0 focus:outline-primary disabled:bg-surface-muted'

function controlClasses(hasError: boolean): string {
  return `${CONTROL_CLASSES} ${hasError ? 'border-danger' : 'border-border-strong focus:border-primary'}`
}

interface FieldShellProps {
  id: string
  label: ReactNode
  error?: string
  hint?: ReactNode
  children: ReactNode
}

function FieldShell({ id, label, error, hint, children }: FieldShellProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium text-text">
        {label}
      </label>
      {children}
      {hint && !error && (
        <p id={`${id}-hint`} className="text-sm text-text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

function describedBy(id: string, error?: string, hint?: ReactNode): string | undefined {
  if (error) return `${id}-error`
  if (hint) return `${id}-hint`
  return undefined
}

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode
  error?: string
  hint?: ReactNode
}

export function TextField({ label, error, hint, id: idProp, ...props }: TextFieldProps) {
  const autoId = useId()
  const id = idProp ?? autoId
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        className={controlClasses(Boolean(error))}
        {...props}
      />
    </FieldShell>
  )
}

interface TextAreaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: ReactNode
  error?: string
  hint?: ReactNode
}

export function TextArea({ label, error, hint, id: idProp, rows = 3, ...props }: TextAreaProps) {
  const autoId = useId()
  const id = idProp ?? autoId
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <textarea
        id={id}
        rows={rows}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        className={controlClasses(Boolean(error))}
        {...props}
      />
    </FieldShell>
  )
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: ReactNode
  error?: string
  hint?: ReactNode
}

export function Select({ label, error, hint, id: idProp, children, ...props }: SelectProps) {
  const autoId = useId()
  const id = idProp ?? autoId
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        className={controlClasses(Boolean(error))}
        {...props}
      >
        {children}
      </select>
    </FieldShell>
  )
}

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: ReactNode
}

export function Checkbox({ label, className = '', ...props }: CheckboxProps) {
  return (
    <label className={`inline-flex min-h-10 cursor-pointer items-center gap-2 text-base text-text ${className}`}>
      <input type="checkbox" className="h-4 w-4 accent-primary" {...props} />
      {label}
    </label>
  )
}
