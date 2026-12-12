import axios from 'axios'

// Mọi lời gọi API đi qua instance này. Interceptor xác thực bổ sung ở B10.
export const apiClient = axios.create({
  baseURL: '/api',
  withCredentials: true,
})
