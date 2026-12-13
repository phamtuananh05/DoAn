import { Link } from 'react-router'
import { EmptyState } from '../components/ui/states'
import { buttonClasses } from '../components/ui/buttonClasses'

export function NotFoundPage() {
  return (
    <div className="py-8">
      <EmptyState
        title="Không tìm thấy trang"
        description="Đường dẫn không tồn tại hoặc đã bị thay đổi."
        action={
          <Link to="/" className={buttonClasses('primary')}>
            Về trang chủ
          </Link>
        }
      />
    </div>
  )
}
