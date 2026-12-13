// Kiểu dữ liệu của API quản trị (03-api.md mục 10)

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
