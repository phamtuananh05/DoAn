import type { TaxonomyItem, TaxonomyKind } from '../types/admin'

export interface TaxonomyConfig {
  kind: TaxonomyKind
  // Tiêu đề trang, chữ thường dùng trong câu ("thể loại")
  title: string
  noun: string
  // Độ dài tối đa của tên (03-api.md mục 10.1)
  nameMaxLength: number
  // Trường văn bản thêm: mô tả (thể loại) hoặc tiểu sử (tác giả); NXB không có
  textField: { key: 'description' | 'bio'; label: string } | null
  showSlug: boolean
}

export const TAXONOMY_CONFIGS: Record<TaxonomyKind, TaxonomyConfig> = {
  categories: {
    kind: 'categories',
    title: 'Thể loại',
    noun: 'thể loại',
    nameMaxLength: 100,
    textField: { key: 'description', label: 'Mô tả' },
    showSlug: true,
  },
  authors: {
    kind: 'authors',
    title: 'Tác giả',
    noun: 'tác giả',
    nameMaxLength: 150,
    textField: { key: 'bio', label: 'Tiểu sử' },
    showSlug: false,
  },
  publishers: {
    kind: 'publishers',
    title: 'Nhà xuất bản',
    noun: 'nhà xuất bản',
    nameMaxLength: 150,
    textField: null,
    showSlug: false,
  },
}

// Mô tả (thể loại) / tiểu sử (tác giả) của một mục; NXB không có trường này
export function taxonomyText(item: TaxonomyItem, key: 'description' | 'bio'): string {
  if (key === 'description' && 'description' in item) return item.description
  if (key === 'bio' && 'bio' in item) return item.bio
  return ''
}
