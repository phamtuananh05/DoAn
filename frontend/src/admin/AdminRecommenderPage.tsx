import { useCallback, useEffect, useRef, useState } from 'react'
import { getRecommenderStatus, getTrainingRuns, trainRecommender } from '../api/admin/recommender'
import { getApiError } from '../api/errors'
import { AdminPageHeader } from '../components/admin/AdminPageHeader'
import { DataTable, type Column } from '../components/admin/DataTable'
import { FilterBar } from '../components/admin/FilterBar'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/fields'
import { Pagination } from '../components/ui/Pagination'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/states'
import { useToast } from '../components/ui/toastContext'
import { useAsync } from '../hooks/useAsync'
import { useListParams } from '../hooks/useListParams'
import { errorMessage } from '../lib/apiMessages'
import { formatDateTime } from '../lib/format'
import type {
  ModelStatus,
  ModelType,
  RecommenderStatus,
  TrainingRun,
  TrainingStatus,
  TrainingTrigger,
  TrainModelType,
} from '../types/recommender'

// Kích thước trang mặc định của API (03-api.md mục 1.4)
const PAGE_SIZE = 20
const FILTER_KEYS = ['model_type'] as const
// Khi có lần huấn luyện đang chạy, gọi lại trạng thái sau mỗi khoảng này (03-api.md mục 10.3)
export const STATUS_POLL_MS = 3000

const MODEL_TYPES: ModelType[] = ['tfidf', 'svd']
const MODEL_LABELS: Record<ModelType, string> = { tfidf: 'TF-IDF', svd: 'SVD' }
const MODEL_DESCRIPTIONS: Record<ModelType, string> = {
  tfidf: 'Content-based: so khớp nội dung sách (tên, tác giả, thể loại, NXB, mô tả), dùng cả cho tìm kiếm.',
  svd: 'Collaborative: học từ hành vi của khách hàng (xem, giỏ hàng, yêu thích, mua, đánh giá).',
}
const TRAIN_OPTIONS: { value: TrainModelType; label: string }[] = [
  { value: 'all', label: 'Cả TF-IDF và SVD' },
  { value: 'tfidf', label: 'Chỉ TF-IDF' },
  { value: 'svd', label: 'Chỉ SVD' },
]
const TRIGGER_LABELS: Record<TrainingTrigger, string> = {
  schedule: 'Định kỳ',
  manual: 'Thủ công',
  data_change: 'Sách thay đổi',
}
const STATUS_LABELS: Record<TrainingStatus, string> = {
  running: 'Đang chạy',
  success: 'Thành công',
  failed: 'Thất bại',
}
const STATUS_CLASSES: Record<TrainingStatus, string> = {
  running: 'bg-info-soft text-info',
  success: 'bg-success-soft text-success',
  failed: 'bg-danger-soft text-danger',
}

const numberFormat = new Intl.NumberFormat('vi-VN')

function StatusBadge({ status }: { status: TrainingStatus }) {
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${STATUS_CLASSES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}

function metricNumber(run: TrainingRun, key: string): number | null {
  const value = run.metrics?.[key]
  return typeof value === 'number' ? value : null
}

function formatCount(value: number | null): string {
  return value === null ? '—' : numberFormat.format(value)
}

function formatSeconds(value: number | null): string {
  return value === null ? '—' : `${value.toLocaleString('vi-VN', { maximumFractionDigits: 2 })} giây`
}

// Chỉ số chính của một lần huấn luyện, theo loại mô hình
function runMetrics(run: TrainingRun): { label: string; value: string }[] {
  if (run.model_type === 'tfidf') {
    return [
      { label: 'Số sách', value: formatCount(run.num_books) },
      { label: 'Từ vựng gợi ý', value: formatCount(metricNumber(run, 'vocab_size')) },
      { label: 'Từ vựng tìm kiếm', value: formatCount(metricNumber(run, 'search_vocab_size')) },
      { label: 'Thời gian', value: formatSeconds(metricNumber(run, 'build_seconds')) },
    ]
  }
  const density = metricNumber(run, 'density')
  const rmse = metricNumber(run, 'rmse_train')
  return [
    { label: 'Người dùng', value: formatCount(run.num_users) },
    { label: 'Sách', value: formatCount(run.num_books) },
    { label: 'Cặp người dùng – sách', value: formatCount(run.num_interactions) },
    {
      label: 'Mật độ',
      value: density === null ? '—' : `${(density * 100).toLocaleString('vi-VN', { maximumFractionDigits: 2 })}%`,
    },
    {
      label: 'RMSE trên tập huấn luyện',
      value: rmse === null ? '—' : rmse.toLocaleString('vi-VN', { maximumFractionDigits: 4 }),
    },
    { label: 'Thời gian', value: formatSeconds(metricNumber(run, 'build_seconds')) },
  ]
}

function ModelCard({ modelType, status }: { modelType: ModelType; status: ModelStatus }) {
  const { current, latest } = status
  // Lần gần nhất khác mô hình đang dùng (đang chạy hoặc thất bại) thì hiện thêm
  const showLatest = latest !== null && latest.id !== current?.id
  return (
    <section
      aria-labelledby={`model-${modelType}`}
      className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={`model-${modelType}`} className="text-lg font-semibold text-text">
          {MODEL_LABELS[modelType]}
        </h2>
        {status.is_running && <StatusBadge status="running" />}
      </div>
      <p className="text-sm text-text-muted">{MODEL_DESCRIPTIONS[modelType]}</p>
      {current ? (
        <>
          <p className="text-sm text-text">
            Mô hình đang dùng: huấn luyện xong lúc{' '}
            <span className="font-medium">{current.finished_at ? formatDateTime(current.finished_at) : '—'}</span> (
            {TRIGGER_LABELS[current.trigger].toLowerCase()})
          </p>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3">
            {runMetrics(current).map((item) => (
              <div key={item.label} className="flex flex-col">
                <dt className="text-text-muted">{item.label}</dt>
                <dd className="font-medium text-text">{item.value}</dd>
              </div>
            ))}
          </dl>
        </>
      ) : (
        <p className="rounded-control bg-warning-soft px-3 py-2 text-sm text-warning">
          Chưa có mô hình đang dùng: gợi ý dùng phương án dự phòng
          {modelType === 'svd' ? ' (Content-based, sở thích, phổ biến).' : ' (sở thích, phổ biến).'}
        </p>
      )}
      {showLatest && (
        <div className="flex flex-col gap-1 border-t border-border pt-3 text-sm">
          <p className="flex flex-wrap items-center gap-2">
            <span className="text-text-muted">Lần gần nhất ({formatDateTime(latest.started_at)}):</span>
            <StatusBadge status={latest.status} />
          </p>
          {latest.error_message && <p className="break-words text-danger">{latest.error_message}</p>}
        </div>
      )}
    </section>
  )
}

function isTypeRunning(status: RecommenderStatus | null, modelType: TrainModelType): boolean {
  if (!status) return false
  if (modelType === 'all') return status.is_running
  return status.models[modelType].is_running
}

// Mô hình gợi ý (UC25): mô hình đang dùng, lịch sử huấn luyện, "Huấn luyện lại ngay"
export function AdminRecommenderPage() {
  const { showToast } = useToast()
  const status = useAsync(getRecommenderStatus)
  const { page, filters, hasFilters, setFilters, clearFilters, setPage } = useListParams(FILTER_KEYS)
  const { model_type: modelTypeFilter } = filters
  const loadRuns = useCallback(
    () => getTrainingRuns({ model_type: modelTypeFilter, page: page > 1 ? page : undefined }),
    [modelTypeFilter, page],
  )
  const runs = useAsync(loadRuns)
  const [trainType, setTrainType] = useState<TrainModelType>('all')
  const [submitting, setSubmitting] = useState(false)

  const statusData = status.data
  const running = statusData?.is_running ?? false
  const { reload: reloadStatus } = status
  const { reload: reloadRuns } = runs

  // Đang có lần chạy thì gọi lại trạng thái sau mỗi STATUS_POLL_MS (lỗi mạng thì vẫn thử lại)
  useEffect(() => {
    if (!running) return
    const timer = window.setTimeout(reloadStatus, STATUS_POLL_MS)
    return () => window.clearTimeout(timer)
  }, [running, statusData, status.error, reloadStatus])

  // Trạng thái chạy đổi (bắt đầu hoặc xong) thì tải lại lịch sử
  const wasRunning = useRef<boolean | null>(null)
  useEffect(() => {
    if (!statusData) return
    if (wasRunning.current !== null && wasRunning.current !== statusData.is_running) reloadRuns()
    wasRunning.current = statusData.is_running
  }, [statusData, reloadRuns])

  async function train() {
    setSubmitting(true)
    try {
      const result = await trainRecommender(trainType)
      showToast(result.run_ids.length > 1 ? 'Đã bắt đầu huấn luyện TF-IDF và SVD' : 'Đã bắt đầu huấn luyện')
    } catch (err) {
      showToast(errorMessage(err), 'error')
      // 409: trạng thái trên trang đã cũ; tải lại để tắt nút
      if (getApiError(err)?.code !== 'TRAINING_RUNNING') return
    } finally {
      setSubmitting(false)
    }
    reloadStatus()
    reloadRuns()
  }

  const trainDisabled = !statusData || isTypeRunning(statusData, trainType)

  const columns: Column<TrainingRun>[] = [
    { key: 'model', header: 'Mô hình', className: 'whitespace-nowrap', cell: (row) => MODEL_LABELS[row.model_type] },
    { key: 'status', header: 'Trạng thái', cell: (row) => <StatusBadge status={row.status} /> },
    {
      key: 'trigger',
      header: 'Nguồn',
      cell: (row) => (
        <div className="flex min-w-28 flex-col">
          <span>{TRIGGER_LABELS[row.trigger]}</span>
          {row.triggered_by && (
            <span className="text-text-muted">{row.triggered_by.full_name || row.triggered_by.email}</span>
          )}
        </div>
      ),
    },
    {
      key: 'started',
      header: 'Bắt đầu',
      className: 'whitespace-nowrap',
      cell: (row) => formatDateTime(row.started_at),
    },
    {
      key: 'duration',
      header: 'Thời gian chạy',
      className: 'whitespace-nowrap text-right',
      cell: (row) => formatSeconds(row.duration_seconds),
    },
    {
      key: 'data',
      header: 'Dữ liệu',
      cell: (row) =>
        row.model_type === 'tfidf' ? (
          <span className="whitespace-nowrap">{formatCount(row.num_books)} sách</span>
        ) : (
          <span className="whitespace-nowrap">
            {formatCount(row.num_users)} người dùng, {formatCount(row.num_books)} sách
          </span>
        ),
    },
    {
      key: 'note',
      header: 'Ghi chú',
      cell: (row) =>
        row.error_message ? (
          <p className="min-w-48 max-w-md break-words text-text-muted">{row.error_message}</p>
        ) : (
          <span className="text-text-muted">—</span>
        ),
    },
  ]

  const totalPages = runs.data ? Math.max(1, Math.ceil(runs.data.count / PAGE_SIZE)) : 1
  const empty = hasFilters ? (
    <EmptyState
      title="Không có kết quả phù hợp"
      description="Không có lần huấn luyện nào khớp với bộ lọc hiện tại."
      action={
        <Button variant="secondary" onClick={clearFilters}>
          Xóa bộ lọc
        </Button>
      }
    />
  ) : (
    <EmptyState title="Chưa có lần huấn luyện nào" />
  )

  return (
    <div className="flex flex-col gap-4">
      <AdminPageHeader
        title="Mô hình gợi ý"
        description="Huấn luyện tự động lúc 02:00 hằng ngày; TF-IDF tính lại sau khi sách thay đổi."
      />

      {statusData ? (
        <>
          <div className="flex flex-col gap-3 rounded-card border border-border bg-surface p-4 sm:flex-row sm:items-end">
            <div className="sm:w-56">
              <Select
                label="Mô hình cần huấn luyện"
                value={trainType}
                onChange={(event) => setTrainType(event.target.value as TrainModelType)}
              >
                {TRAIN_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </div>
            <Button loading={submitting} disabled={trainDisabled} onClick={() => void train()}>
              Huấn luyện lại ngay
            </Button>
            {isTypeRunning(statusData, trainType) && (
              <p role="status" className="text-sm text-text-muted">
                Đang huấn luyện, trang tự cập nhật khi xong.
              </p>
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {MODEL_TYPES.map((modelType) => (
              <ModelCard key={modelType} modelType={modelType} status={statusData.models[modelType]} />
            ))}
          </div>

          <p className="text-sm text-text-muted">
            Dữ liệu hiện có: {numberFormat.format(statusData.data.num_customers)} khách hàng,{' '}
            {numberFormat.format(statusData.data.num_active_books)} sách đang bán,{' '}
            {numberFormat.format(statusData.data.num_interactions)} lượt tương tác.
          </p>
        </>
      ) : status.error ? (
        <ErrorState error={status.error} onRetry={reloadStatus} />
      ) : (
        <div aria-busy="true" aria-label="Đang tải trạng thái mô hình" className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      )}

      <h2 className="text-lg font-semibold text-text">Lịch sử huấn luyện</h2>
      <FilterBar hasFilters={hasFilters} onClear={clearFilters}>
        <div className="sm:w-44">
          <Select
            label="Mô hình"
            value={modelTypeFilter}
            onChange={(event) => setFilters({ model_type: event.target.value })}
          >
            <option value="">Tất cả</option>
            <option value="tfidf">TF-IDF</option>
            <option value="svd">SVD</option>
          </Select>
        </div>
      </FilterBar>
      <DataTable
        caption="Lịch sử huấn luyện"
        columns={columns}
        rows={runs.data?.results ?? null}
        rowKey={(row) => row.id}
        loading={runs.loading}
        error={runs.error}
        onRetry={reloadRuns}
        empty={empty}
      />
      <Pagination page={page} totalPages={totalPages} onChange={setPage} />
    </div>
  )
}
