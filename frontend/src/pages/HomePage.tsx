import { useAuth } from '../hooks/useAuth'

// Trang chủ tạm; B11b hiển thị sách mới
export function HomePage() {
  const { user } = useAuth()
  return (
    <section className="rounded-card border border-border bg-surface p-6 sm:p-8">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">Nhà sách</h1>
      <p className="mt-2 text-text-muted">
        {user ? `Xin chào, ${user.full_name}.` : 'Chào mừng bạn đến với nhà sách trực tuyến.'}
      </p>
    </section>
  )
}
