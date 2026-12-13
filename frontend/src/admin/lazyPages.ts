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
