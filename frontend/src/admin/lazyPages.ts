import { lazy } from 'react'

// Trang quản trị tải riêng (React.lazy, chunk riêng): khách hàng không phải tải code quản trị và Recharts.
// Chỉ router.tsx import file này; khu khách hàng không import gì từ src/admin/, src/components/admin/.
export const AdminHomePage = lazy(() => import('./AdminHomePage').then((m) => ({ default: m.AdminHomePage })))
export const TaxonomyAdminPage = lazy(() =>
  import('./TaxonomyAdminPage').then((m) => ({ default: m.TaxonomyAdminPage })),
)
export const AdminBooksPage = lazy(() => import('./AdminBooksPage').then((m) => ({ default: m.AdminBooksPage })))
export const AdminBookFormPage = lazy(() =>
  import('./AdminBookFormPage').then((m) => ({ default: m.AdminBookFormPage })),
)
export const AdminOrdersPage = lazy(() => import('./AdminOrdersPage').then((m) => ({ default: m.AdminOrdersPage })))
export const AdminOrderDetailPage = lazy(() =>
  import('./AdminOrderDetailPage').then((m) => ({ default: m.AdminOrderDetailPage })),
)
export const AdminUsersPage = lazy(() => import('./AdminUsersPage').then((m) => ({ default: m.AdminUsersPage })))
export const AdminReviewsPage = lazy(() => import('./AdminReviewsPage').then((m) => ({ default: m.AdminReviewsPage })))
export const AdminRecommenderPage = lazy(() =>
  import('./AdminRecommenderPage').then((m) => ({ default: m.AdminRecommenderPage })),
)
