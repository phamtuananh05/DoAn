import type { ReactNode } from 'react'

// Khung chung của trang đăng nhập và đăng ký
export function AuthCard({ title, subtitle, children, footer }: {
  title: string
  subtitle?: ReactNode
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <div className="mx-auto w-full max-w-md">
      <div className="rounded-card border border-border bg-surface p-6 shadow-sm sm:p-8">
        <h1 className="text-xl font-semibold text-text sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 text-text-muted">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
      {footer && <div className="mt-4 text-center text-text-muted">{footer}</div>}
    </div>
  )
}
