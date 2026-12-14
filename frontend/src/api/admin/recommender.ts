import type { Paginated } from '../../types/api'
import type {
  RecommenderStatus,
  TrainingRun,
  TrainingRunListParams,
  TrainModelType,
  TrainResponse,
} from '../../types/recommender'
import { apiClient } from '../client'
import { compactParams } from '../params'

// Mô hình gợi ý ở trang quản trị (03-api.md mục 10.3, UC25)

export async function getRecommenderStatus(): Promise<RecommenderStatus> {
  const response = await apiClient.get<RecommenderStatus>('/admin/recommender/status')
  return response.data
}

export async function getTrainingRuns(params: TrainingRunListParams = {}): Promise<Paginated<TrainingRun>> {
  const response = await apiClient.get<Paginated<TrainingRun>>('/admin/recommender/runs', {
    params: compactParams(params),
  })
  return response.data
}

// "Huấn luyện lại ngay": 202 kèm run_ids; đang có lần chạy cùng loại thì 409 TRAINING_RUNNING
export async function trainRecommender(modelType: TrainModelType): Promise<TrainResponse> {
  const response = await apiClient.post<TrainResponse>('/admin/recommender/train', { model_type: modelType })
  return response.data
}
