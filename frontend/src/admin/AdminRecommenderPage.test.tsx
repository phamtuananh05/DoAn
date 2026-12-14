import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getRecommenderStatus, getTrainingRuns, trainRecommender } from '../api/admin/recommender'
import { getMe, refreshSession } from '../api/auth'
import { resetBootstrapSession } from '../auth/bootstrap'
import { apiError, makeUser, paginated, renderApp } from '../test/utils'
import type { ModelStatus, RecommenderStatus, TrainingRun } from '../types/recommender'
import { STATUS_POLL_MS } from './AdminRecommenderPage'

vi.mock('../api/auth')
vi.mock('../api/cart')
vi.mock('../api/catalog')
vi.mock('../api/admin/recommender')

function makeRun(overrides: Partial<TrainingRun> = {}): TrainingRun {
  return {
    id: 1,
    model_type: 'tfidf',
    status: 'success',
    trigger: 'manual',
    triggered_by: { id: 9, email: 'admin@example.com', full_name: 'Quản trị viên' },
    num_users: null,
    num_books: 161,
    num_interactions: null,
    metrics: { vocab_size: 12000, search_vocab_size: 11000, build_seconds: 0.5 },
    artifact_path: 'tfidf/a.joblib',
    error_message: '',
    started_at: '2026-12-14T19:00:00Z',
    finished_at: '2026-12-14T19:00:01Z',
    duration_seconds: 1,
    ...overrides,
  }
}

const SVD_RUN = makeRun({
  id: 2,
  model_type: 'svd',
  num_users: 300,
  num_books: 161,
  num_interactions: 10136,
  metrics: { density: 0.2099, rmse_train: 1.1448, build_seconds: 0.34 },
  artifact_path: 'svd/b.joblib',
})

function modelStatus(current: TrainingRun | null, latest = current, isRunning = false): ModelStatus {
  return { current, latest, is_running: isRunning }
}

function makeStatus(overrides: Partial<RecommenderStatus['models']> = {}): RecommenderStatus {
  const models = { tfidf: modelStatus(makeRun()), svd: modelStatus(SVD_RUN), ...overrides }
  return {
    models,
    data: { num_customers: 301, num_active_books: 161, num_interactions: 52000 },
    is_running: models.tfidf.is_running || models.svd.is_running,
  }
}

const RUNNING_TFIDF = makeRun({ id: 3, status: 'running', finished_at: null, duration_seconds: null })

beforeEach(() => {
  resetBootstrapSession()
  vi.mocked(refreshSession).mockResolvedValue('token')
  vi.mocked(getMe).mockResolvedValue(makeUser('admin'))
  vi.mocked(getTrainingRuns).mockResolvedValue(paginated([makeRun(), SVD_RUN]))
})

afterEach(() => {
  vi.useRealTimers()
})

describe('trang Mô hình gợi ý', () => {
  it('hiện mô hình đang dùng, chỉ số, số liệu dữ liệu và lịch sử', async () => {
    vi.mocked(getRecommenderStatus).mockResolvedValue(makeStatus())
    renderApp('/admin/recommender')

    const svd = await screen.findByRole('region', { name: 'SVD' })
    expect(within(svd).getByText('300')).toBeInTheDocument()
    expect(within(svd).getByText('20,99%')).toBeInTheDocument()
    expect(within(svd).getByText('1,1448')).toBeInTheDocument()
    const tfidf = screen.getByRole('region', { name: 'TF-IDF' })
    expect(within(tfidf).getByText('12.000')).toBeInTheDocument()
    expect(screen.getByText(/301 khách hàng, 161 sách đang bán, 52.000 lượt tương tác/)).toBeInTheDocument()

    const table = await screen.findByRole('table', { name: 'Lịch sử huấn luyện' })
    expect(within(table).getAllByText('Thành công')).toHaveLength(2)
    expect(within(table).getAllByText('Quản trị viên')).toHaveLength(2)
    expect(getTrainingRuns).toHaveBeenCalledWith({ model_type: '', page: undefined })
    expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeEnabled()
  })

  it('chưa có mô hình thì báo dùng phương án dự phòng; lần lỗi gần nhất hiện thông báo lỗi', async () => {
    const failed = makeRun({ id: 7, model_type: 'svd', status: 'failed', error_message: 'Chưa đủ dữ liệu' })
    vi.mocked(getRecommenderStatus).mockResolvedValue(makeStatus({ svd: modelStatus(null, failed) }))
    renderApp('/admin/recommender')

    const svd = await screen.findByRole('region', { name: 'SVD' })
    expect(within(svd).getByText(/Chưa có mô hình đang dùng/)).toBeInTheDocument()
    expect(within(svd).getByText('Thất bại')).toBeInTheDocument()
    expect(within(svd).getByText('Chưa đủ dữ liệu')).toBeInTheDocument()
  })

  it('bấm huấn luyện: running thì tắt nút và tự cập nhật đến khi success', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    vi.mocked(getRecommenderStatus)
      .mockResolvedValueOnce(makeStatus())
      .mockResolvedValueOnce(makeStatus({ tfidf: modelStatus(makeRun(), RUNNING_TFIDF, true) }))
      .mockResolvedValue(makeStatus({ tfidf: modelStatus(makeRun({ id: 3 })) }))
    vi.mocked(trainRecommender).mockResolvedValue({ run_ids: [3] })
    renderApp('/admin/recommender')

    await user.selectOptions(await screen.findByLabelText('Mô hình cần huấn luyện'), 'tfidf')
    await user.click(screen.getByRole('button', { name: 'Huấn luyện lại ngay' }))

    expect(trainRecommender).toHaveBeenCalledWith('tfidf')
    expect(await screen.findByText('Đã bắt đầu huấn luyện')).toBeInTheDocument()
    expect(await screen.findByText('Đang huấn luyện, trang tự cập nhật khi xong.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeDisabled()
    // Đổi sang SVD (không chạy) thì bấm được
    await user.selectOptions(screen.getByLabelText('Mô hình cần huấn luyện'), 'svd')
    expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeEnabled()
    await user.selectOptions(screen.getByLabelText('Mô hình cần huấn luyện'), 'all')
    expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeDisabled()
    const runsCalls = vi.mocked(getTrainingRuns).mock.calls.length

    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_MS)
    })

    await waitFor(() => expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeEnabled())
    expect(getRecommenderStatus).toHaveBeenCalledTimes(3)
    // Xong thì tải lại lịch sử
    await waitFor(() => expect(vi.mocked(getTrainingRuns).mock.calls.length).toBeGreaterThan(runsCalls))
    // Không còn chạy thì không gọi lại trạng thái nữa
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_MS * 3)
    })
    expect(getRecommenderStatus).toHaveBeenCalledTimes(3)
  })

  it('409 TRAINING_RUNNING: báo lỗi và tải lại trạng thái để tắt nút', async () => {
    const user = userEvent.setup()
    vi.mocked(getRecommenderStatus)
      .mockResolvedValueOnce(makeStatus())
      .mockResolvedValue(makeStatus({ svd: modelStatus(SVD_RUN, SVD_RUN, true) }))
    vi.mocked(trainRecommender).mockRejectedValue(
      apiError(409, 'TRAINING_RUNNING', 'Đang có lần huấn luyện SVD chạy, vui lòng đợi hoàn tất.', {
        model_types: ['svd'],
      }),
    )
    renderApp('/admin/recommender')

    await user.click(await screen.findByRole('button', { name: 'Huấn luyện lại ngay' }))

    expect(trainRecommender).toHaveBeenCalledWith('all')
    expect(await screen.findByText('Đang có lần huấn luyện SVD chạy, vui lòng đợi hoàn tất.')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Huấn luyện lại ngay' })).toBeDisabled())
  })

  it('lọc lịch sử theo loại mô hình', async () => {
    const user = userEvent.setup()
    vi.mocked(getRecommenderStatus).mockResolvedValue(makeStatus())
    renderApp('/admin/recommender')

    await user.selectOptions(await screen.findByLabelText('Mô hình'), 'svd')

    await waitFor(() => expect(getTrainingRuns).toHaveBeenLastCalledWith({ model_type: 'svd', page: undefined }))
  })

  it('có mục "Mô hình gợi ý" trong menu quản trị', async () => {
    vi.mocked(getRecommenderStatus).mockResolvedValue(makeStatus())
    renderApp('/admin/recommender')
    const links = await screen.findAllByRole('link', { name: 'Mô hình gợi ý' })
    expect(links[0]).toHaveAttribute('href', '/admin/recommender')
  })
})
