import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/api'

export interface TyphoonInfo {
  id: number
  tfbh: string
  name: string
  name_en: string
  year: number
  is_active: boolean
  start_time: string | null
  end_time: string | null
  min_pressure: number | null
  max_wind_speed: number | null
  landfall_count: number
}

export interface LivePoint {
  id: number
  tfbh: string
  lon: number
  lat: number
  wind_speed: number | null
  wind_grade: number | null
  pressure: number | null
  move_speed: number | null
  move_dir: string | null
  strong: string | null
  circle7: string | null
  circle10: string | null
  circle12: string | null
  pass_time: string
}

export interface ForecastOrg {
  code: string
  name: string
  short_name: string | null
  color: string
  line_style: string
}

export interface PowerLegend {
  code: string
  label: string
  color: string
  wind_min: number | null
  wind_max: number | null
}

export const useTyphoonStore = defineStore('typhoon', () => {
  // 状态
  const years = ref<number[]>([])
  const activeTyphoons = ref<TyphoonInfo[]>([])
  const typhoonList = ref<TyphoonInfo[]>([])
  const currentTyphoon = ref<TyphoonInfo | null>(null)
  const livePath = ref<LivePoint[]>([])
  const forecastOrgs = ref<ForecastOrg[]>([])
  const powerLegends = ref<PowerLegend[]>([])
  const selectedYear = ref<number | null>(null)
  const selectedTfbh = ref<string | null>(null)

  // 计算属性
  const hasActiveTyphoon = computed(() => activeTyphoons.value.length > 0)

  // Actions
  async function fetchYears() {
    try {
      years.value = await api.getYears() as number[]
    } catch (e) {
      console.error('获取年份失败', e)
    }
  }

  async function fetchActiveTyphoons() {
    try {
      activeTyphoons.value = await api.getActiveTyphoons() as TyphoonInfo[]
    } catch (e) {
      console.error('获取活跃台风失败', e)
    }
  }

  async function fetchTyphoonList(params: { year?: number; is_active?: boolean; keyword?: string } = {}) {
    try {
      const result = await api.getTyphoonList({ ...params, page: 1, page_size: 100 })
      typhoonList.value = result.items as TyphoonInfo[]
    } catch (e) {
      console.error('获取台风列表失败', e)
    }
  }

  async function fetchTyphoonDetail(tfbh: string) {
    try {
      const data = await api.getTyphoonDetail(tfbh)
      currentTyphoon.value = data
      selectedTfbh.value = tfbh
    } catch (e) {
      console.error('获取台风详情失败', e)
    }
  }

  async function fetchLivePath(tfbh: string) {
    try {
      const data = await api.getTyphoonPath(tfbh)
      livePath.value = data.points as LivePoint[]
      return data
    } catch (e) {
      console.error('获取实况路径失败', e)
      return null
    }
  }

  async function fetchForecastOrgs() {
    try {
      forecastOrgs.value = await api.getForecastOrgs() as ForecastOrg[]
    } catch (e) {
      console.error('获取预报机构失败', e)
    }
  }

  async function fetchPowerLegends() {
    try {
      powerLegends.value = await api.getPowerLegends() as PowerLegend[]
    } catch (e) {
      console.error('获取强度图例失败', e)
    }
  }

  // 初始化
  async function init() {
    await Promise.all([
      fetchYears(),
      fetchForecastOrgs(),
      fetchPowerLegends()
    ])
  }

  return {
    // 状态
    years,
    activeTyphoons,
    typhoonList,
    currentTyphoon,
    livePath,
    forecastOrgs,
    powerLegends,
    selectedYear,
    selectedTfbh,
    hasActiveTyphoon,
    // Actions
    fetchYears,
    fetchActiveTyphoons,
    fetchTyphoonList,
    fetchTyphoonDetail,
    fetchLivePath,
    fetchForecastOrgs,
    fetchPowerLegends,
    init
  }
})