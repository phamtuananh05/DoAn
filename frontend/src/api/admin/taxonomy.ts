import type {
  TaxonomyItemMap,
  TaxonomyKind,
  TaxonomyListParams,
  TaxonomyPayload,
} from '../../types/admin'
import type { Paginated } from '../../types/api'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Thể loại, tác giả, nhà xuất bản ở trang quản trị (03-api.md mục 10.1); ba loại dùng chung một dạng API

export async function getTaxonomyList<K extends TaxonomyKind>(
  kind: K,
  params: TaxonomyListParams = {},
): Promise<Paginated<TaxonomyItemMap[K]>> {
  const response = await apiClient.get<Paginated<TaxonomyItemMap[K]>>(`/admin/${kind}`, {
    params: compactParams(params),
  })
  return response.data
}

// Tên trùng (thể loại, NXB) trả VALIDATION_ERROR ở trường name
export async function createTaxonomy<K extends TaxonomyKind>(
  kind: K,
  payload: TaxonomyPayload,
): Promise<TaxonomyItemMap[K]> {
  const response = await apiClient.post<TaxonomyItemMap[K]>(`/admin/${kind}`, payload)
  return response.data
}

export async function updateTaxonomy<K extends TaxonomyKind>(
  kind: K,
  id: number,
  payload: TaxonomyPayload,
): Promise<TaxonomyItemMap[K]> {
  const response = await apiClient.patch<TaxonomyItemMap[K]>(`/admin/${kind}/${id}`, payload)
  return response.data
}

// Còn sách liên kết (kể cả sách bị ẩn) thì trả 400 IN_USE, details.book_count
export async function deleteTaxonomy(kind: TaxonomyKind, id: number): Promise<void> {
  await apiClient.delete(`/admin/${kind}/${id}`)
}
