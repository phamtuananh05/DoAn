import { Link } from 'react-router'

export function NotFoundPage() {
  return (
    <div className="flex flex-col items-center gap-3 py-16 text-center">
      <h1 className="text-2xl font-semibold text-slate-900">Không tìm thấy trang</h1>
      <p className="text-slate-600">Đường dẫn không tồn tại hoặc đã bị thay đổi.</p>
      <Link to="/" className="text-emerald-700 hover:underline">
        Về trang chủ
      </Link>
    </div>
  )
}
