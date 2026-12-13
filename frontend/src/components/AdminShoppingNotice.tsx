import { Alert } from './ui/Alert'

// Tài khoản quản trị vào trang mua hàng (giỏ, thanh toán, đơn hàng): API 👤 trả 403 nên không gọi API
export function AdminShoppingNotice({ title }: { title: string }) {
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-semibold text-text sm:text-2xl">{title}</h1>
      <Alert variant="info">Tài khoản quản trị không dùng chức năng mua hàng.</Alert>
    </div>
  )
}
