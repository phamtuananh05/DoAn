import { useAuth } from '../hooks/useAuth'

// Trang chủ tạm ở B10; B11 hiển thị sách
export function HomePage() {
  const { user } = useAuth()
  return (
    <section className="rounded-xl bg-white p-6 shadow-sm">
      <h1 className="text-2xl font-semibold">Nhà sách</h1>
      <p className="mt-2 text-slate-600">
        {user ? `Xin chào, ${user.full_name}.` : 'Chào mừng bạn đến với nhà sách trực tuyến.'}
      </p>
    </section>
  )
}
