// Kiểu dữ liệu của API quản trị (03-api.md mục 10)

import type { Role } from './auth'
import type { AuthorBrief, BookSummary, CategoryBrief, PublisherBrief } from './catalog'
import type { OrderDetail, OrderListItem, OrderStatus } from './order'

// ===== Thể loại, tác giả, nhà xuất bản (mục 10.1) =====
// book_count đếm cả sách bị ẩn; còn sách thì xóa trả 400 IN_USE

export interface AdminCategory {
  id: number
  name: string
  slug: string
  description: string
  book_count: number
}

export interface AdminAuthor {
  id: number
  name: string
  bio: string
  book_count: number
}

export interface AdminPublisher {
  id: number
  name: string
  book_count: number
}

export type TaxonomyKind = 'categories' | 'authors' | 'publishers'

export interface TaxonomyItemMap {
  categories: AdminCategory
  authors: AdminAuthor
  publishers: AdminPublisher
}

export type TaxonomyItem = TaxonomyItemMap[TaxonomyKind]

// POST gửi đủ, PATCH gửi một phần. description chỉ cho thể loại, bio chỉ cho tác giả.
export interface TaxonomyPayload {
  name?: string
  description?: string
  bio?: string
}

export interface TaxonomyListParams {
  search?: string
  page?: number
  page_size?: number
}

// ===== Sách (mục 10.1) =====

// Dòng sách ở trang quản trị: định dạng sách chung (mục 3) thêm NXB, thể loại, trạng thái
export interface AdminBook extends BookSummary {
  publisher: PublisherBrief
  categories: CategoryBrief[]
  is_active: boolean
  created_at: string
  updated_at: string
}

// Kết quả GET /admin/books/{id}, POST, PATCH và tải ảnh bìa
export interface AdminBookDetail extends AdminBook {
  description: string
  publish_year: number | null
  pages: number | null
}

// POST gửi đủ trường bắt buộc; PATCH chỉ gửi trường đã đổi.
// stock là giá trị tuyệt đối; author_ids theo đúng thứ tự hiển thị.
export interface AdminBookPayload {
  title?: string
  description?: string
  price?: number
  stock?: number
  publisher_id?: number
  author_ids?: number[]
  category_ids?: number[]
  publish_year?: number | null
  pages?: number | null
  is_active?: boolean
}

// Giá trị bộ lọc lấy nguyên từ URL; server kiểm tra (is_active, low_stock: "true" | "false")
export interface AdminBookListParams {
  search?: string
  is_active?: string
  low_stock?: string
  page?: number
}

export type EntityOption = AuthorBrief | PublisherBrief

// ===== Đơn hàng, người dùng, đánh giá (mục 10.2) =====

// Người dùng rút gọn gắn vào đơn hàng và đánh giá
export interface UserBrief {
  id: number
  email: string
  full_name: string
}

// Dòng đơn: định dạng lịch sử đơn (mục 7) thêm người nhận và chủ đơn
export interface AdminOrder extends OrderListItem {
  recipient_name: string
  recipient_phone: string
  user: UserBrief
}

// Chi tiết đơn (snapshot lúc đặt) kèm chủ đơn; cũng là kết quả của PATCH .../status
export interface AdminOrderDetail extends OrderDetail {
  user: UserBrief
}

// from, to: YYYY-MM-DD theo giờ Việt Nam, tính cả hai đầu; gửi một hoặc cả hai
export interface AdminOrderListParams {
  search?: string
  status?: string
  from?: string
  to?: string
  page?: number
}

export interface AdminUser {
  id: number
  email: string
  full_name: string
  phone: string
  role: Role
  is_active: boolean
  date_joined: string
}

export interface AdminUserListParams {
  search?: string
  role?: string
  is_active?: string
  page?: number
}

export interface AdminReview {
  id: number
  rating: number
  comment: string
  is_visible: boolean
  created_at: string
  updated_at: string
  user: UserBrief
  book: { id: number; title: string; slug: string }
}

export interface AdminReviewListParams {
  is_visible?: string
  book?: string
  page?: number
}

// ===== Thống kê (mục 10.4) =====
// from, to dạng YYYY-MM-DD theo giờ Việt Nam; gửi cả hai hoặc không gửi (mặc định 30 ngày gần nhất)

export interface StatsRange {
  from?: string
  to?: string
}

export type RevenueGroupBy = 'day' | 'month'

// change_percent = null khi kỳ trước bằng 0 (không chia cho 0): hiển thị "—"
export interface StatsMetric {
  value: number
  previous: number
  change_percent: number | null
}

export interface StatsOverview {
  period: { from: string; to: string }
  previous_period: { from: string; to: string }
  revenue: StatsMetric
  orders: StatsMetric
  new_customers: StatsMetric
  // Số sách đang hiển thị hiện tại, không so sánh kỳ trước
  books: number
}

// period: YYYY-MM-DD (theo ngày) hoặc YYYY-MM (theo tháng); orders là số đơn hoàn thành
export interface RevenuePoint {
  period: string
  revenue: number
  orders: number
}

// Gồm cả sách đã ẩn (is_active = false)
export interface TopBookStat {
  book: { id: number; title: string; slug: string; cover_image: string | null; is_active: boolean }
  quantity: number
  revenue: number
}

export interface OrderStatusCount {
  status: OrderStatus
  count: number
}
