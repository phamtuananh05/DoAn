import { useCallback, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from 'recharts'
import type { NameType, ValueType } from 'recharts/types/component/DefaultTooltipContent'
import { getStatsOrdersByStatus, getStatsOverview, getStatsRevenue, getStatsTopBooks } from '../api/admin/stats'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { ChartPanel, SegmentedButtons } from '../components/admin/ChartPanel'
import { DataTable, type Column } from '../components/admin/DataTable'
import { StatCard } from '../components/admin/StatCard'
import { BookCover } from '../components/books/BookCover'
import { OrderStatusBadge } from '../components/orders/OrderStatusBadge'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextField } from '../components/ui/fields'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/states'
import { useAsync, type AsyncState } from '../hooks/useAsync'
import { CHART_COLORS, ORDER_STATUS_CHART_COLORS } from '../lib/chartTheme'
import { addDays, addMonths, daysInclusive, isIsoDate, todayInVietnam } from '../lib/dateRange'
import { formatCompactPrice, formatPeriod, formatPrice, ORDER_STATUS_LABELS } from '../lib/format'
import type {
  OrderStatusCount,
  RevenueGroupBy,
  RevenuePoint,
  StatsOverview,
  StatsRange,
  TopBookStat,
} from '../types/admin'

// Mặc định của API khi không gửi from/to: 30 ngày gần nhất (03-api.md mục 10.4)
const DEFAULT_DAYS = 30
// Theo ngày tối đa 366 ngày; dài hơn thì chỉ xem theo tháng
const MAX_DAILY_DAYS = 366
const TOP_BOOKS_LIMIT = 10

type PresetKey = '7d' | '30d' | '90d' | '12m'

const PRESETS: { value: PresetKey; label: string }[] = [
  { value: '7d', label: '7 ngày' },
  { value: '30d', label: '30 ngày' },
  { value: '90d', label: '90 ngày' },
  { value: '12m', label: '12 tháng' },
]

// Khoảng của nút có sẵn, kết thúc hôm nay (tính cả hai đầu). 30 ngày là mặc định: không gửi from/to.
function presetRange(key: PresetKey, today: string): StatsRange {
  switch (key) {
    case '7d':
      return { from: addDays(today, -6), to: today }
    case '90d':
      return { from: addDays(today, -89), to: today }
    case '12m':
      return { from: addDays(addMonths(today, -12), 1), to: today }
    default:
      return {}
  }
}

interface RangeState {
  range: StatsRange
  days: number
  // from/to trên URL không hợp lệ (thiếu một đầu, sai định dạng, from > to) thì dùng mặc định
  invalid: boolean
}

function readRange(params: URLSearchParams): RangeState {
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  if (!from && !to) return { range: {}, days: DEFAULT_DAYS, invalid: false }
  if (isIsoDate(from) && isIsoDate(to) && from <= to) return { range: { from, to }, days: daysInclusive(from, to), invalid: false }
  return { range: {}, days: DEFAULT_DAYS, invalid: true }
}

// Bảng điều khiển thống kê (UC26): số liệu tổng quan, doanh thu, sách bán chạy, đơn theo trạng thái
export function AdminHomePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { range, days, invalid } = readRange(searchParams)
  const { from, to } = range
  const monthOnly = days > MAX_DAILY_DAYS
  const groupBy: RevenueGroupBy = monthOnly || searchParams.get('group_by') === 'month' ? 'month' : 'day'

  const today = todayInVietnam()
  const activePreset =
    PRESETS.find(({ value }) => {
      const preset = presetRange(value, today)
      return preset.from === from && preset.to === to
    })?.value ?? null

  const overview = useAsync(useCallback(() => getStatsOverview(from && to ? { from, to } : {}), [from, to]))
  const revenue = useAsync(
    useCallback(() => getStatsRevenue(from && to ? { from, to } : {}, groupBy), [from, to, groupBy]),
  )
  const topBooks = useAsync(
    useCallback(() => getStatsTopBooks(from && to ? { from, to } : {}, TOP_BOOKS_LIMIT), [from, to]),
  )
  const statuses = useAsync(getStatsOrdersByStatus)

  function updateParams(patch: Record<string, string | null>) {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      for (const [key, value] of Object.entries(patch)) {
        if (value) next.set(key, value)
        else next.delete(key)
      }
      return next
    })
  }

  function selectPreset(key: PresetKey) {
    const preset = presetRange(key, todayInVietnam())
    updateParams({ from: preset.from ?? null, to: preset.to ?? null, group_by: key === '12m' ? 'month' : null })
  }

  function applyCustomRange(nextFrom: string, nextTo: string) {
    updateParams({ from: nextFrom, to: nextTo, group_by: null })
  }

  const totalRevenue = revenue.data ? revenue.data.reduce((sum, point) => sum + point.revenue, 0) : 0
  const totalCompleted = revenue.data ? revenue.data.reduce((sum, point) => sum + point.orders, 0) : 0
  const totalOrders = statuses.data ? statuses.data.reduce((sum, row) => sum + row.count, 0) : 0

  return (
    <div className="flex flex-col gap-6">
      <AdminPageHeader title="Tổng quan" description="Doanh thu và sách bán chạy tính theo đơn hoàn thành." />

      <section aria-label="Khoảng thời gian" className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4">
        <div className="flex flex-wrap items-end gap-3">
          <SegmentedButtons
            label="Khoảng có sẵn"
            options={PRESETS}
            value={activePreset}
            onChange={selectPreset}
          />
          <CustomRangeForm key={`${from ?? ''}|${to ?? ''}`} initialFrom={from ?? ''} initialTo={to ?? ''} onApply={applyCustomRange} />
        </div>
        {invalid && (
          <Alert variant="warning">Khoảng thời gian trên đường dẫn không hợp lệ, đang xem 30 ngày gần nhất.</Alert>
        )}
      </section>

      <OverviewSection state={overview} />

      <ChartPanel
        title="Doanh thu theo thời gian"
        description={
          revenue.data && totalRevenue > 0
            ? `Tổng ${formatPrice(totalRevenue)} từ ${totalCompleted} đơn hoàn thành`
            : 'Chỉ tính đơn hoàn thành, không gồm phí vận chuyển'
        }
        actions={
          <SegmentedButtons
            label="Gộp doanh thu"
            options={[
              {
                value: 'day',
                label: 'Theo ngày',
                disabled: monthOnly,
                title: monthOnly ? 'Khoảng trên 366 ngày chỉ xem theo tháng' : undefined,
              },
              { value: 'month', label: 'Theo tháng' },
            ]}
            value={groupBy}
            onChange={(value) => updateParams({ group_by: value === 'month' ? 'month' : null })}
          />
        }
        loading={revenue.loading}
        error={revenue.error}
        onRetry={revenue.reload}
        empty={
          revenue.data && totalRevenue === 0 ? (
            <EmptyState title="Chưa có doanh thu" description="Không có đơn hoàn thành trong khoảng này." />
          ) : null
        }
        chart={() => <RevenueChart data={revenue.data ?? []} />}
        table={() => <RevenueTable data={revenue.data ?? []} groupBy={groupBy} />}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <ChartPanel
          title="Sách bán chạy"
          description={`Top ${TOP_BOOKS_LIMIT} theo số lượng bán trong khoảng đang xem`}
          loading={topBooks.loading}
          error={topBooks.error}
          onRetry={topBooks.reload}
          empty={
            topBooks.data && topBooks.data.length === 0 ? (
              <EmptyState title="Chưa có sách bán ra" description="Không có đơn hoàn thành trong khoảng này." />
            ) : null
          }
          chart={() => <TopBooksChart data={topBooks.data ?? []} />}
          table={() => <TopBooksTable data={topBooks.data ?? []} />}
        />
        <ChartPanel
          title="Đơn theo trạng thái"
          description={statuses.data ? `Toàn thời gian, ${totalOrders} đơn` : 'Toàn thời gian'}
          loading={statuses.loading}
          error={statuses.error}
          onRetry={statuses.reload}
          empty={
            statuses.data && totalOrders === 0 ? <EmptyState title="Chưa có đơn hàng nào" /> : null
          }
          chart={() => <StatusChart data={statuses.data ?? []} />}
          table={() => <StatusTable data={statuses.data ?? []} />}
        />
      </div>
    </div>
  )
}

// Hai ô ngày tự chọn; chỉ cập nhật URL khi bấm "Xem" và đủ hai đầu hợp lệ (gửi cả hai hoặc không gửi)
function CustomRangeForm({
  initialFrom,
  initialTo,
  onApply,
}: {
  initialFrom: string
  initialTo: string
  onApply: (from: string, to: string) => void
}) {
  const [from, setFrom] = useState(initialFrom)
  const [to, setTo] = useState(initialTo)
  const [error, setError] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!isIsoDate(from) || !isIsoDate(to)) {
      setError('Chọn đủ ngày bắt đầu và ngày kết thúc.')
      return
    }
    if (from > to) {
      setError('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')
      return
    }
    setError('')
    onApply(from, to)
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-wrap items-start gap-3">
      <div className="w-40">
        <TextField
          label="Từ ngày"
          type="date"
          value={from}
          max={to || undefined}
          onChange={(event) => setFrom(event.target.value)}
        />
      </div>
      <div className="w-40">
        <TextField
          label="Đến ngày"
          type="date"
          value={to}
          min={from || undefined}
          onChange={(event) => setTo(event.target.value)}
          error={error || undefined}
        />
      </div>
      {/* Thẳng hàng với ô nhập: nhãn 20px + khoảng cách 6px */}
      <Button type="submit" variant="secondary" className="mt-6.5">
        Xem
      </Button>
    </form>
  )
}

function OverviewSection({ state }: { state: AsyncState<StatsOverview> }) {
  const { data, loading, error, reload } = state
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data) {
    return (
      <div aria-busy="true" aria-label="Đang tải số liệu tổng quan" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-28 w-full" />
        ))}
      </div>
    )
  }
  const count = (value: number) => value.toLocaleString('vi-VN')
  return (
    <section aria-label="Số liệu tổng quan" aria-busy={loading || undefined} className="flex flex-col gap-3">
      <p className="text-sm text-text-muted">
        Từ {formatPeriod(data.period.from)} đến {formatPeriod(data.period.to)}, so với kỳ trước{' '}
        {formatPeriod(data.previous_period.from)} – {formatPeriod(data.previous_period.to)}
      </p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Doanh thu" value={data.revenue.value} metric={data.revenue} format={formatPrice} />
        <StatCard label="Đơn hàng" value={data.orders.value} metric={data.orders} format={count} />
        <StatCard label="Khách hàng mới" value={data.new_customers.value} metric={data.new_customers} format={count} />
        <StatCard label="Sách đang bán" value={data.books} format={count} />
      </div>
    </section>
  )
}

// ===== Doanh thu =====

const AXIS_TICK = { fill: CHART_COLORS.axis, fontSize: 12 }

function RevenueChart({ data }: { data: RevenuePoint[] }) {
  // Tooltip tìm điểm theo nhãn (period) để có cả số đơn
  function renderTooltip({ active, label }: Pick<TooltipContentProps<ValueType, NameType>, 'active' | 'label'>) {
    const point = active ? data.find((item) => item.period === label) : undefined
    if (!point) return null
    return (
      <div className="rounded-control border border-border bg-surface px-3 py-2 text-sm shadow-sm">
        <p className="font-medium text-text">{formatPeriod(point.period)}</p>
        <p className="text-text">Doanh thu: {formatPrice(point.revenue)}</p>
        <p className="text-text-muted">Số đơn: {point.orders}</p>
      </div>
    )
  }
  return (
    <div className="h-72 w-full" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis
            dataKey="period"
            tickFormatter={(value: string) => formatPeriod(value, true)}
            tick={AXIS_TICK}
            stroke={CHART_COLORS.grid}
            minTickGap={12}
          />
          <YAxis tickFormatter={formatCompactPrice} tick={AXIS_TICK} stroke={CHART_COLORS.grid} width={56} />
          <Tooltip content={renderTooltip} cursor={{ fill: CHART_COLORS.cursor }} />
          <Bar dataKey="revenue" name="Doanh thu" fill={CHART_COLORS.bar} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function RevenueTable({ data, groupBy }: { data: RevenuePoint[]; groupBy: RevenueGroupBy }) {
  const columns: Column<RevenuePoint>[] = [
    {
      key: 'period',
      header: groupBy === 'month' ? 'Tháng' : 'Ngày',
      className: 'whitespace-nowrap',
      cell: (row) => formatPeriod(row.period),
    },
    { key: 'revenue', header: 'Doanh thu', className: 'text-right whitespace-nowrap', cell: (row) => formatPrice(row.revenue) },
    { key: 'orders', header: 'Số đơn', className: 'text-right', cell: (row) => row.orders },
  ]
  return (
    <div className="max-h-96 overflow-y-auto">
      <DataTable caption="Doanh thu theo thời gian" columns={columns} rows={data} rowKey={(row) => row.period} empty={null} />
    </div>
  )
}

// ===== Sách bán chạy =====

const TITLE_TICK_LENGTH = 22

function shortTitle(title: string): string {
  return title.length > TITLE_TICK_LENGTH ? `${title.slice(0, TITLE_TICK_LENGTH - 1)}…` : title
}

function TopBooksChart({ data }: { data: TopBookStat[] }) {
  const rows = data.map((item, index) => ({ key: `${index + 1}. ${item.book.title}`, quantity: item.quantity }))
  return (
    <div className="w-full" style={{ height: rows.length * 36 + 32 }} aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid horizontal={false} stroke={CHART_COLORS.grid} />
          <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} stroke={CHART_COLORS.grid} />
          <YAxis
            type="category"
            dataKey="key"
            tickFormatter={shortTitle}
            tick={AXIS_TICK}
            stroke={CHART_COLORS.grid}
            width={150}
          />
          <Tooltip
            cursor={{ fill: CHART_COLORS.cursor }}
            formatter={(value) => [value, 'Số lượng']}
            contentStyle={{ backgroundColor: CHART_COLORS.tooltipBackground, borderColor: CHART_COLORS.grid }}
          />
          <Bar dataKey="quantity" name="Số lượng" fill={CHART_COLORS.bar} radius={[0, 4, 4, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function TopBooksTable({ data }: { data: TopBookStat[] }) {
  const ranked = data.map((item, index) => ({ ...item, rank: index + 1 }))
  const columns: Column<(typeof ranked)[number]>[] = [
    { key: 'rank', header: 'Hạng', className: 'text-right', cell: (row) => row.rank },
    {
      key: 'book',
      header: 'Sách',
      cell: (row) => (
        <div className="flex min-w-48 items-center gap-3">
          <div className="w-10 shrink-0">
            <BookCover src={row.book.cover_image} title={row.book.title} />
          </div>
          <div className="flex flex-col gap-1">
            <Link to={`/admin/books/${row.book.id}`} className="font-medium text-primary hover:text-primary-hover">
              {row.book.title}
            </Link>
            {!row.book.is_active && (
              <span className="inline-flex w-fit rounded-full bg-surface-muted px-2 py-0.5 text-xs text-text-muted">
                Đã ẩn
              </span>
            )}
          </div>
        </div>
      ),
    },
    { key: 'quantity', header: 'Số lượng', className: 'text-right', cell: (row) => row.quantity },
    { key: 'revenue', header: 'Doanh thu', className: 'text-right whitespace-nowrap', cell: (row) => formatPrice(row.revenue) },
  ]
  return <DataTable caption="Sách bán chạy" columns={columns} rows={ranked} rowKey={(row) => row.book.id} empty={null} />
}

// ===== Đơn theo trạng thái =====

function StatusChart({ data }: { data: OrderStatusCount[] }) {
  const rows = data.map((row) => ({ ...row, label: ORDER_STATUS_LABELS[row.status] }))
  return (
    <div className="h-56 w-full" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid horizontal={false} stroke={CHART_COLORS.grid} />
          <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} stroke={CHART_COLORS.grid} />
          <YAxis type="category" dataKey="label" tick={AXIS_TICK} stroke={CHART_COLORS.grid} width={110} />
          <Tooltip
            cursor={{ fill: CHART_COLORS.cursor }}
            formatter={(value) => [value, 'Số đơn']}
            contentStyle={{ backgroundColor: CHART_COLORS.tooltipBackground, borderColor: CHART_COLORS.grid }}
          />
          <Bar dataKey="count" name="Số đơn" radius={[0, 4, 4, 0]}>
            {rows.map((row) => (
              <Cell key={row.status} fill={ORDER_STATUS_CHART_COLORS[row.status]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function StatusTable({ data }: { data: OrderStatusCount[] }) {
  const columns: Column<OrderStatusCount>[] = [
    { key: 'status', header: 'Trạng thái', cell: (row) => <OrderStatusBadge status={row.status} /> },
    { key: 'count', header: 'Số đơn', className: 'text-right', cell: (row) => row.count },
  ]
  return <DataTable caption="Đơn theo trạng thái" columns={columns} rows={data} rowKey={(row) => row.status} empty={null} />
}
