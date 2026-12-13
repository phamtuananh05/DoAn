import { Link } from 'react-router'
import { EmptyState } from '../components/ui/states'
import { buttonClasses } from '../components/ui/buttonClasses'

export function ForbiddenPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <EmptyState
        title="Không có quyền truy cập"
        description="Trang này chỉ dành cho quản trị viên."
        action={
          <Link to="/" className={buttonClasses('primary')}>
            Về trang chủ
          </Link>
        }
      />
    </div>
  )
}
