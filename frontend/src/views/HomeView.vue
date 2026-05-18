<template>
  <div class="home-view">
    <!-- 左侧控制面板 -->
    <div class="side-panel">
      <el-card class="panel-card">
        <template #header>
          <div class="card-header">
            <span>台风列表</span>
            <el-select v-model="selectedYear" placeholder="选择年份" size="small" @change="handleYearChange">
              <el-option label="全部年份" :value="null" />
              <el-option v-for="year in years" :key="year" :label="year" :value="year" />
            </el-select>
          </div>
        </template>

        <!-- 活跃台风 -->
        <div v-if="activeTyphoons.length > 0" class="active-section">
          <div class="section-title">
            <el-icon><Warning /></el-icon>
            活跃台风
          </div>
          <el-table :data="activeTyphoons" size="small" highlight-current-row @current-change="handleTyphoonSelect">
            <el-table-column prop="tfbh" label="编号" width="80" />
            <el-table-column prop="name" label="名称" width="80" />
            <el-table-column prop="name_en" label="英文名" width="100" />
          </el-table>
        </div>

        <!-- 台风列表 -->
        <div class="list-section">
          <div class="section-title">台风记录</div>
          <el-table
            :data="typhoonList"
            size="small"
            height="400"
            highlight-current-row
            @current-change="handleTyphoonSelect"
          >
            <el-table-column prop="tfbh" label="编号" width="80" />
            <el-table-column prop="name" label="名称" width="80" />
            <el-table-column prop="name_en" label="英文名" width="100" />
            <el-table-column prop="max_wind_speed" label="最大风速" width="80">
              <template #default="{ row }">
                {{ row.max_wind_speed ? row.max_wind_speed + ' m/s' : '-' }}
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-card>

      <!-- 预报机构筛选 -->
      <el-card class="panel-card" v-if="forecastOrgs.length > 0">
        <template #header>预报机构</template>
        <el-checkbox-group v-model="selectedOrgs">
          <el-checkbox v-for="org in forecastOrgs" :key="org.code" :label="org.code">
            <span :style="{ color: org.color }">{{ org.short_name || org.name }}</span>
          </el-checkbox>
        </el-checkbox-group>
      </el-card>
    </div>

    <!-- 地图区域 -->
    <div class="map-container">
      <div id="typhoon-map" class="map-view"></div>

      <!-- 图例 -->
      <div class="legend-panel">
        <div class="legend-title">强度图例</div>
        <div class="legend-items">
          <div v-for="legend in powerLegends" :key="legend.code" class="legend-item">
            <span class="legend-dot" :style="{ background: legend.color }"></span>
            <span class="legend-label">{{ legend.label }}</span>
          </div>
        </div>
      </div>

      <!-- 当前台风信息 -->
      <div class="info-panel" v-if="currentTyphoon">
        <el-card shadow="hover">
          <div class="typhoon-info">
            <div class="info-header">
              <h3>{{ currentTyphoon.name }} ({{ currentTyphoon.name_en }})</h3>
              <el-tag :type="currentTyphoon.is_active ? 'danger' : 'info'">
                {{ currentTyphoon.is_active ? '活跃' : '已消亡' }}
              </el-tag>
            </div>
            <div class="info-body">
              <div class="info-row">
                <span>编号:</span> {{ currentTyphoon.tfbh }}
              </div>
              <div class="info-row">
                <span>生成时间:</span> {{ formatDate(currentTyphoon.start_time) }}
              </div>
              <div class="info-row">
                <span>消亡时间:</span> {{ formatDate(currentTyphoon.end_time) }}
              </div>
              <div class="info-row">
                <span>最低气压:</span> {{ currentTyphoon.min_pressure || '-' }} hPa
              </div>
              <div class="info-row">
                <span>最大风速:</span> {{ currentTyphoon.max_wind_speed || '-' }} m/s
              </div>
            </div>
          </div>
        </el-card>
      </div>
    </div>

    <!-- 右侧详情面板 -->
    <div class="detail-panel" v-if="livePath.length > 0">
      <el-card class="panel-card">
        <template #header>
          <div class="card-header">实况路径</div>
        </template>

        <!-- 动画控制 -->
        <div class="animation-controls">
          <el-button-group>
            <el-button :icon="isPlaying ? 'VideoPause' : 'VideoPlay'" @click="toggleAnimation" />
            <el-button icon="RefreshLeft" @click="resetAnimation" />
          </el-button-group>
          <el-slider v-model="animProgress" :max="100" @change="handleSeek" />
          <el-select v-model="animSpeed" size="small" style="width: 80px">
            <el-option label="1x" :value="1" />
            <el-option label="2x" :value="2" />
            <el-option label="4x" :value="4" />
          </el-select>
        </div>

        <!-- 实况点列表 -->
        <el-table :data="livePath" size="small" height="300" highlight-current-row @current-change="handlePointSelect">
          <el-table-column prop="pass_time" label="时间" width="150">
            <template #default="{ row }">
              {{ formatDateTime(row.pass_time) }}
            </template>
          </el-table-column>
          <el-table-column prop="strong" label="强度" width="80" />
          <el-table-column prop="wind_speed" label="风速" width="80">
            <template #default="{ row }">
              {{ row.wind_speed || '-' }} m/s
            </template>
          </el-table-column>
          <el-table-column prop="pressure" label="气压" width="80">
            <template #default="{ row }">
              {{ row.pressure || '-' }} hPa
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { VideoPlay, VideoPause, Warning } from '@element-plus/icons-vue'
import { useTyphoonStore, type TyphoonInfo, type LivePoint } from '@/stores/typhoon'
import { useMap } from '@/composables/useMap'
import { useAnimation } from '@/composables/useAnimation'
import dayjs from 'dayjs'

const store = useTyphoonStore()
const { map, isReady, initMap, addWarningLines, drawTyphoonPoints, drawWindCircles, drawForecastPath, clearAll, setCenter } = useMap()
const { isPlaying, progress: animProgress, speed: animSpeed, startAnimation, stopAnimation, seekTo } = useAnimation()

// 状态
const selectedYear = ref<number | null>(null)
const selectedOrgs = ref<string[]>(['CMA', 'JMA'])
const currentTyphoon = ref<TyphoonInfo | null>(null)
const livePath = ref<LivePoint[]>([])
const forecastData = ref<any>(null)

// 计算属性
const years = computed(() => store.years)
const activeTyphoons = computed(() => store.activeTyphoons)
const typhoonList = computed(() => store.typhoonList)
const forecastOrgs = computed(() => store.forecastOrgs)
const powerLegends = computed(() => store.powerLegends)

// 初始化
onMounted(async () => {
  await store.init()

  // 初始化地图（需要替换为实际的高德 API Key）
  // await initMap('typhoon-map', 'YOUR_AMAP_API_KEY', 'YOUR_SECURITY_CODE')
  // addWarningLines()

  // 加载台风列表
  await store.fetchTyphoonList()
})

// 年份筛选
async function handleYearChange(year: number | null) {
  await store.fetchTyphoonList({ year })
}

// 选择台风
async function handleTyphoonSelect(row: TyphoonInfo | null) {
  if (!row) return

  currentTyphoon.value = row
  clearAll()

  // 加载路径数据
  const pathData = await store.fetchLivePath(row.tfbh)
  if (pathData) {
    livePath.value = pathData.points as LivePoint[]

    // 绘制路径
    if (isReady.value) {
      drawTyphoonPoints(livePath.value, powerLegends.value)
    }
  }

  // 加载预报数据
  const forecast = await store.getForecastData(row.tfbh)
  if (forecast && isReady.value) {
    forecastData.value = forecast
    forecast.agencies.forEach((agency: any) => {
      if (selectedOrgs.value.includes(agency.org)) {
        drawForecastPath(agency, agency.points)
      }
    })
  }
}

// 选择实况点
function handlePointSelect(row: LivePoint | null) {
  if (!row || !isReady.value) return
  setCenter(row.lon, row.lat, 8)
  drawWindCircles(row)
}

// 动画控制
function toggleAnimation() {
  if (isPlaying.value) {
    stopAnimation()
  } else {
    startAnimation(livePath.value, (point, index) => {
      setCenter(point.lon, point.lat, 6)
      drawWindCircles(point)
    })
  }
}

function resetAnimation() {
  stopAnimation()
  if (livePath.value.length > 0 && isReady.value) {
    drawTyphoonPoints(livePath.value, powerLegends.value)
  }
}

function handleSeek(value: number) {
  const index = Math.floor((value / 100) * (livePath.value.length - 1))
  seekTo(index, livePath.value, (point) => {
    setCenter(point.lon, point.lat, 6)
    drawWindCircles(point)
  })
}

// 格式化日期
function formatDate(date: string | null) {
  return date ? dayjs(date).format('YYYY-MM-DD') : '-'
}

function formatDateTime(date: string) {
  return dayjs(date).format('MM-DD HH:mm')
}

// 获取预报数据
async function getForecastData(tfbh: string) {
  try {
    const data = await store.fetchForecastOrgs()
    // 这里需要调用 API 获取预报数据
    return null
  } catch (e) {
    return null
  }
}
</script>

<style scoped>
.home-view {
  display: flex;
  height: 100%;
  background: #f5f7fa;
}

.side-panel {
  width: 320px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow-y: auto;
}

.panel-card {
  flex-shrink: 0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 8px 0;
  font-weight: 600;
  color: #303133;
}

.active-section {
  margin-bottom: 16px;
}

.map-container {
  flex: 1;
  position: relative;
}

.map-view {
  width: 100%;
  height: 100%;
}

.legend-panel {
  position: absolute;
  bottom: 20px;
  left: 20px;
  background: #fff;
  padding: 12px;
  border-radius: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.legend-title {
  font-weight: 600;
  margin-bottom: 8px;
}

.legend-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.legend-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.legend-label {
  font-size: 12px;
}

.info-panel {
  position: absolute;
  top: 20px;
  right: 320px;
  max-width: 300px;
}

.typhoon-info {
  font-size: 14px;
}

.info-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.info-header h3 {
  font-size: 16px;
  margin: 0;
}

.info-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.info-row {
  display: flex;
  justify-content: space-between;
}

.detail-panel {
  width: 320px;
  padding: 12px;
  overflow-y: auto;
}

.animation-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.animation-controls .el-slider {
  flex: 1;
}
</style>