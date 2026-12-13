import { Link } from 'react-router'

export function ForbiddenPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-slate-50 p-4 text-center">
      <h1 className="text-2xl font-semibold text-slate-900">Không có quyền truy cập</h1>
      <p className="text-slate-600">Trang này chỉ dành cho quản trị viên.</p>
      <Link to="/" className="text-emerald-700 hover:underline">
        Về trang chủ
      </Link>
    </div>
  )
}
