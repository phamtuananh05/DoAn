// Kiểu dữ liệu API quản trị mô hình gợi ý (03-api.md mục 10.3)

import type { UserBrief } from './admin'

export type ModelType = 'tfidf' | 'svd'
// "Huấn luyện lại ngay": all tạo hai lần chạy (tfidf, svd)
export type TrainModelType = ModelType | 'all'
export type TrainingStatus = 'running' | 'success' | 'failed'
export type TrainingTrigger = 'schedule' | 'manual' | 'data_change'

// Một dòng model_training_runs; metrics khác nhau theo loại mô hình
export interface TrainingRun {
  id: number
  model_type: ModelType
  status: TrainingStatus
  trigger: TrainingTrigger
  triggered_by: UserBrief | null
  num_users: number | null
  num_books: number | null
  num_interactions: number | null
  metrics: Record<string, unknown> | null
  artifact_path: string
  error_message: string
  started_at: string
  finished_at: string | null
  duration_seconds: number | null
}

export interface ModelStatus {
  // Mô hình đang dùng (lần thành công mới nhất còn file); null thì gợi ý dùng phương án dự phòng
  current: TrainingRun | null
  latest: TrainingRun | null
  is_running: boolean
}

export interface RecommenderStatus {
  models: Record<ModelType, ModelStatus>
  // Số liệu hiện tại trong cơ sở dữ liệu
  data: {
    num_customers: number
    num_active_books: number
    num_interactions: number
  }
  is_running: boolean
}

// Giá trị bộ lọc lấy nguyên từ URL; server kiểm tra model_type
export interface TrainingRunListParams {
  model_type?: string
  page?: number
}

export interface TrainResponse {
  run_ids: number[]
}
