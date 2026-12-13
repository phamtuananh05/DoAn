// Kiểu dữ liệu của API quản trị (03-api.md mục 10)

import type { AuthorBrief, BookSummary, CategoryBrief, PublisherBrief } from './catalog'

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
