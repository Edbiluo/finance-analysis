import axios from 'axios'

export const api = axios.create({
  baseURL: '',
  timeout: 30000,
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error('API请求失败:', err.message)
    return Promise.reject(err)
  }
)
