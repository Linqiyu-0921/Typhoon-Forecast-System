<template>
  <div class="analysis-view">
    <!-- 左侧：分析面板 -->
    <div class="analysis-panel">
      <!-- 相似性分析 -->
      <el-card class="panel-card">
        <template #header>
          <div class="card-header">
            <el-icon><Connection /></el-icon>
            路径相似性分析
          </div>
        </template>
        <el-form label-position="top" size="small">
          <el-form-item label="选择台风">
            <el-select v-model="simForm.tfbh" placeholder="输入台风编号" filterable>
              <el-option
                v-for="t in typhoonList"
                :key="t.tfbh"
                :label="`${t.tfbh} ${t.name}`"
                :value="t.tfbh"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="返回数量">
            <el-slider v-model="simForm.topK" :min="5" :max="50" :step="5" show-input />
          </el-form-item>
          <el-form-item label="权重配置">
            <div class="weight-config">
              <div class="weight-row">
                <span>DTW:</span>
                <el-slider v-model="simForm.weights.dtw" :min="0" :max="100" />
              </div>
              <div class="weight-row">
                <span>Hausdorff:</span>
                <el-slider v-model="simForm.weights.hausdorff" :min="0" :max="100" />
              </div>
              <div class="weight-row">
                <span>Fréchet:</span>
                <el-slider v-model="simForm.weights.frechet" :min="0" :max="100" />
              </div>
            </div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="simLoading" @click="runSimilarity">
              开始分析
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 登陆概率热力图 -->
      <el-card class="panel-card">
        <template #header>
          <div class="card-header">
            <el-icon><MapLocation /></el-icon>
            登陆概率热力图
          </div>
        </template>
        <el-form label-position="top" size="small">
          <el-form-item label="月份筛选">
            <el-select v-model="heatmapForm.month" placeholder="选择月份" clearable>
              <el-option v-for="m in 12" :key="m" :label="`${m}月`" :value="m" />
            </el-select>
          </el-form-item>
          <el-form-item label="网格分辨率">
            <el-select v-model="heatmapForm.gridResolution">
              <el-option label="粗 (2°)" :value="2" />
              <el-option label="中 (1°)" :value="1" />
              <el-option label="细 (0.5°)" :value="0.5" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="runHeatmap">
              生成热力图
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>

      <!-- 风速气压分析 -->
      <el-card class="panel-card">
        <template #header>
          <div class="card-header">
            <el-icon><TrendCharts /></el-icon>
            风速气压分析
          </div>
        </template>
        <el-form label-position="top" size="small">
          <el-form-item label="选择台风">
            <el-select v-model="wpForm.tfbh" placeholder="输入台风编号" filterable>
              <el-option
                v-for="t in typhoonList"
                :key="t.tfbh"
                :label="`${t.tfbh} ${t.name}`"
                :value="t.tfbh"
              />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="loadWindPressure">
              查看图表
            </el-button>
          </el-form-item>
        </el-form>
      </el-card>
    </div>

    <!-- 右侧：分析结果展示 -->
    <div class="analysis-result">
      <!-- 相似性分析结果 -->
      <el-card v-if="simResults.length > 0" class="result-card">
        <template #header>
          <span>相似台风 Top {{ simResults.length }}</span>
        </template>
        <el-table :data="simResults" stripe size="small">
          <el-table-column prop="target_tfbh" label="编号" width="80" />
          <el-table-column prop="target_name" label="名称" width="80" />
          <el-table-column prop="target_year" label="年份" width="60" />
          <el-table-column prop="similarity" label="相似度" width="80">
            <template #default="{ row }">
              <el-progress :percentage="row.similarity" :stroke-width="10" :color="getSimilarityColor(row.similarity)" />
            </template>
          </el-table-column>
          <el-table-column prop="dtw_score" label="DTW" width="80" />
          <el-table-column prop="hausdorff_score" label="Hausdorff" width="90" />
          <el-table-column prop="frechet_score" label="Fréchet" width="80" />
        </el-table>
      </el-card>

      <!-- 风速气压图表 -->
      <el-card v-if="wpData" class="result-card">
        <template #header>
          <span>{{ wpData.tfbh }} 风速气压变化</span>
        </template>
        <div ref="wpChartRef" class="chart-container"></div>
      </el-card>

      <!-- 空状态 -->
      <el-empty v-if="simResults.length === 0 && !wpData" description="选择分析参数后开始分析" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, nextTick, watch } from 'vue'
import { Connection, MapLocation, TrendCharts } from '@element-plus/icons-vue'
import { useTyphoonStore } from '@/stores/typhoon'
import { api } from '@/api'
import * as echarts from 'echarts'

const store = useTyphoonStore()
const typhoonList = ref<any[]>([])

// 相似性分析表单
const simForm = reactive({
  tfbh: '',
  topK: 10,
  weights: { dtw: 40, hausdorff: 30, frechet: 30 }
})
const simLoading = ref(false)
const simResults = ref<any[]>([])

// 热力图表单
const heatmapForm = reactive({
  month: null as number | null,
  gridResolution: 1
})

// 风速气压表单
const wpForm = reactive({ tfbh: '' })
const wpData = ref<any>(null)
const wpChartRef = ref<HTMLElement>()

onMounted(async () => {
  await store.init()
  await store.fetchTyphoonList()
  typhoonList.value = store.typhoonList
})

// 运行相似性分析
async function runSimilarity() {
  if (!simForm.tfbh) return
  simLoading.value = true
  try {
    const totalWeight = simForm.weights.dtw + simForm.weights.hausdorff + simForm.weights.frechet
    const result = await api.analyzeSimilarity(simForm.tfbh, simForm.topK)
    simResults.value = result?.similar_tracks || []
  } finally {
    simLoading.value = false
  }
}

// 生成热力图
async function runHeatmap() {
  try {
    await api.getLandfallHeatmap(heatmapForm.month || undefined)
  } catch (e) {
    console.error('热力图生成失败', e)
  }
}

// 加载风速气压图
async function loadWindPressure() {
  if (!wpForm.tfbh) return
  try {
    wpData.value = await api.getWindPressureData(wpForm.tfbh)
    await nextTick()
    renderWindPressureChart()
  } catch (e) {
    console.error('加载风速气压数据失败', e)
  }
}

// 渲染 ECharts 图表
function renderWindPressureChart() {
  if (!wpChartRef.value || !wpData.value) return

  const chart = echarts.init(wpChartRef.value)
  const option = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['风速 (m/s)', '气压 (hPa)'] },
    grid: { left: 60, right: 60, bottom: 30, top: 40 },
    xAxis: {
      type: 'category',
      data: wpData.value.times,
      axisLabel: { rotate: 45, fontSize: 10 }
    },
    yAxis: [
      {
        type: 'value',
        name: '风速 (m/s)',
        position: 'left',
        axisLabel: { color: '#FF6B6B' }
      },
      {
        type: 'value',
        name: '气压 (hPa)',
        position: 'right',
        axisLabel: { color: '#4ECDC4' },
        inverse: true
      }
    ],
    series: [
      {
        name: '风速 (m/s)',
        type: 'line',
        yAxisIndex: 0,
        data: wpData.value.wind_speeds,
        smooth: true,
        lineStyle: { color: '#FF6B6B', width: 2 },
        itemStyle: { color: '#FF6B6B' },
        areaStyle: { color: 'rgba(255,107,107,0.1)' }
      },
      {
        name: '气压 (hPa)',
        type: 'line',
        yAxisIndex: 1,
        data: wpData.value.pressures,
        smooth: true,
        lineStyle: { color: '#4ECDC4', width: 2 },
        itemStyle: { color: '#4ECDC4' },
        areaStyle: { color: 'rgba(78,205,196,0.1)' }
      }
    ]
  }
  chart.setOption(option)

  // 响应式
  const resizeObserver = new ResizeObserver(() => chart.resize())
  resizeObserver.observe(wpChartRef.value)
}

function getSimilarityColor(value: number): string {
  if (value >= 80) return '#67C23A'
  if (value >= 60) return '#E6A23C'
  if (value >= 40) return '#F56C6C'
  return '#909399'
}
</script>

<style scoped>
.analysis-view {
  display: flex;
  height: 100%;
  padding: 16px;
  gap: 16px;
}

.analysis-panel {
  width: 340px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.panel-card {
  flex-shrink: 0;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}

.weight-config {
  width: 100%;
}

.weight-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.weight-row span {
  width: 80px;
  font-size: 12px;
}

.weight-row .el-slider {
  flex: 1;
}

.analysis-result {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-card {
  flex-shrink: 0;
}

.chart-container {
  width: 100%;
  height: 400px;
}
</style>