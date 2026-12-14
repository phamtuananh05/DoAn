import type {
  OrderStatusCount,
  RevenueGroupBy,
  RevenuePoint,
  StatsOverview,
  StatsRange,
  TopBookStat,
} from '../../types/admin'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Thống kê ở bảng điều khiển quản trị (03-api.md mục 10.4).
// from, to gửi cả hai hoặc không gửi; trang chỉ truyền khoảng đã kiểm tra.

export async function getStatsOverview(range: StatsRange = {}): Promise<StatsOverview> {
  const response = await apiClient.get<StatsOverview>('/admin/stats/overview', { params: compactParams(range) })
  return response.data
}

// Theo ngày tối đa 366 ngày (quá thì server trả 400): trang tự chuyển sang theo tháng
export async function getStatsRevenue(range: StatsRange, groupBy: RevenueGroupBy): Promise<RevenuePoint[]> {
  const response = await apiClient.get<RevenuePoint[]>('/admin/stats/revenue', {
    params: compactParams({ ...range, group_by: groupBy }),
  })
  return response.data
}

export async function getStatsTopBooks(range: StatsRange, limit: number): Promise<TopBookStat[]> {
  const response = await apiClient.get<TopBookStat[]>('/admin/stats/top-books', {
    params: compactParams({ ...range, limit }),
  })
  return response.data
}

// Toàn thời gian, luôn đủ 5 trạng thái theo thứ tự vòng đời
export async function getStatsOrdersByStatus(): Promise<OrderStatusCount[]> {
  const response = await apiClient.get<OrderStatusCount[]>('/admin/stats/orders-by-status')
  return response.data
}
