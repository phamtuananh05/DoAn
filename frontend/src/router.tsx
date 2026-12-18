import { createBrowserRouter, type RouteObject } from 'react-router'
import {
  AdminBookFormPage,
  AdminBooksPage,
  AdminHomePage,
  AdminOrderDetailPage,
  AdminOrdersPage,
  AdminRecommenderPage,
  AdminReviewsPage,
  AdminUsersPage,
  TaxonomyAdminPage,
} from './admin/lazyPages'
import { AdminLayout } from './components/AdminLayout'
import { AccountPage } from './pages/AccountPage'
import { CustomerLayout } from './components/CustomerLayout'
import { RequireAdmin } from './components/RequireAdmin'
import { RequireAuth } from './components/RequireAuth'
import { RootLayout } from './components/RootLayout'
import { BookDetailPage } from './pages/BookDetailPage'
import { BooksPage } from './pages/BooksPage'
import { CartPage } from './pages/CartPage'
import { CheckoutPage } from './pages/CheckoutPage'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { OrderDetailPage } from './pages/OrderDetailPage'
import { OrdersPage } from './pages/OrdersPage'
import { RegisterPage } from './pages/RegisterPage'
import { SearchPage } from './pages/SearchPage'
import { WishlistPage } from './pages/WishlistPage'


// Khu khách hàng và khu quản trị tách riêng; B11/B12 thêm trang vào hai nhánh này.
// Trang cần đăng nhập của khách hàng (B11) đặt dưới <RequireAuth />.
export const routes: RouteObject[] = [
  {
    element: <RootLayout />,
    children: [
      {
        element: <CustomerLayout />,
        children: [
          { index: true, element: <HomePage /> },
          { path: 'books', element: <BooksPage /> },
          { path: 'books/:slug', element: <BookDetailPage /> },
          // Kết quả tìm kiếm (04-goi-y.md mục 8, trạng thái 3 và 4)
          { path: 'search', element: <SearchPage /> },
          // Giỏ hàng công khai (BR03): khách vãng lai dùng localStorage
          { path: 'cart', element: <CartPage /> },
          { path: 'login', element: <LoginPage /> },
          { path: 'register', element: <RegisterPage /> },
          {
            element: <RequireAuth />,
            children: [
              { path: 'checkout', element: <CheckoutPage /> },
              { path: 'orders', element: <OrdersPage /> },
              { path: 'orders/:code', element: <OrderDetailPage /> },
              { path: 'wishlist', element: <WishlistPage /> },
              { path: 'account', element: <AccountPage /> },
            ],
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
      {
        path: 'admin',
        element: <RequireAdmin />,
        children: [
          {
            element: <AdminLayout />,
            children: [
              { index: true, element: <AdminHomePage /> },
              { path: 'books', element: <AdminBooksPage /> },
              { path: 'books/new', element: <AdminBookFormPage /> },
              { path: 'books/:id', element: <AdminBookFormPage /> },
              // key theo loại để đổi trang thì dựng lại từ đầu (không giữ hộp thoại, trạng thái cũ)
              { path: 'categories', element: <TaxonomyAdminPage key="categories" kind="categories" /> },
              { path: 'authors', element: <TaxonomyAdminPage key="authors" kind="authors" /> },
              { path: 'publishers', element: <TaxonomyAdminPage key="publishers" kind="publishers" /> },
              { path: 'orders', element: <AdminOrdersPage /> },
              { path: 'orders/:code', element: <AdminOrderDetailPage /> },
              { path: 'users', element: <AdminUsersPage /> },
              { path: 'reviews', element: <AdminReviewsPage /> },
              { path: 'recommender', element: <AdminRecommenderPage /> },
              { path: '*', element: <NotFoundPage /> },
            ],
          },
        ],
      },
    ],
  },
]

export function createAppRouter() {
  return createBrowserRouter(routes)
}
