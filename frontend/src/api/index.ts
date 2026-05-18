import axios from 'axios'
import type { AxiosInstance, AxiosRequestConfig, AxiosResponse } from 'axios'
import { ElMessage } from 'element-plus'

const BASE_URL = '/api/v1'

const instance: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截
instance.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截
instance.interceptors.response.use(
  (response: AxiosResponse) => {
    const { code, msg, data } = response.data
    if (code === 200) {
      return data
    } else {
      ElMessage.error(msg || '请求失败')
      return Promise.reject(new Error(msg))
    }
  },
  (error) => {
    const msg = error.response?.data?.msg || error.message || '网络错误'
    ElMessage.error(msg)
    return Promise.reject(error)
  }
)

// API 请求封装
export const api = {
  // 台风列表
  getTyphoonList: (params: { year?: number; is_active?: boolean; keyword?: string; page?: number; page_size?: number }) =>
    instance.get('/typhoons/list', { params }),

  // 活跃台风
  getActiveTyphoons: () => instance.get('/typhoons/active'),

  // 年份列表
  getYears: () => instance.get('/typhoons/years'),

  // 台风详情
  getTyphoonDetail: (tfbh: string) => instance.get(`/typhoons/${tfbh}`),

  // 实况路径
  getTyphoonPath: (tfbh: string) => instance.get(`/typhoons/${tfbh}/path`),

  // 登陆点
  getLandPoints: (tfbh: string) => instance.get(`/typhoons/${tfbh}/land`),

  // 风速气压图数据
  getWindPressureData: (tfbh: string) => instance.get(`/typhoons/${tfbh}/wind-pressure`),

  // 预报数据
  getForecastData: (tfbh: string, baseTime?: string) =>
    instance.get(`/forecast/${tfbh}/agencies`, { params: { base_time: baseTime } }),

  // 预报机构
  getForecastOrgs: () => instance.get('/forecast/orgs'),

  // 强度图例
  getPowerLegends: () => instance.get('/legends/power'),

  // 相似性分析
  analyzeSimilarity: (tfbh: string, topK: number = 10) =>
    instance.post('/analysis/similarity', { tfbh, top_k: topK }),

  // 登陆概率热力图
  getLandfallHeatmap: (month?: number) =>
    instance.post('/analysis/heatmap/landfall', { month }),

  // 健康检查
  healthCheck: () => instance.get('/health')
}

export default instance