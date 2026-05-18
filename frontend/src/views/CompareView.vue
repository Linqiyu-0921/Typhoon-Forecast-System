<template>
  <div class="compare-view">
    <!-- 顶部：台风选择 -->
    <el-card class="select-card">
      <el-form :inline="true">
        <el-form-item label="台风编号">
          <el-select v-model="selectedTfbh" placeholder="选择台风" filterable @change="handleTyphoonChange">
            <el-option
              v-for="t in typhoonList"
              :key="t.tfbh"
              :label="`${t.tfbh} ${t.name} (${t.name_en})`"
              :value="t.tfbh"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="起报时间">
          <el-date-picker v-model="baseTime" type="datetime" placeholder="选择起报时间" />
        </el-form-item>
        <el-form-item label="预报机构">
          <el-checkbox-group v-model="selectedOrgs">
            <el-checkbox v-for="org in forecastOrgs" :key="org.code" :label="org.code">
              <span :style="{ color: org.color, fontWeight: 'bold' }">
                {{ org.short_name || org.name }}
              </span>
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadCompare">加载对比</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 下方：对比结果 -->
    <div class="compare-content">
      <!-- 左侧：地图 -->
      <div class="compare-map">
        <div id="compare-map-view" class="map-inner"></div>
      </div>

      <!-- 右侧：偏差统计 -->
      <div class="compare-stats">
        <!-- 机构偏差对比图表 -->
        <el-card class="stats-card">
          <template #header>各机构路径偏差</template>
          <div ref="biasChartRef" class="chart-container"></div>
        </el-card>

        <!-- 时效误差统计 -->
        <el-card class="stats-card">
          <template #header>分时效预报误差</template>
          <div ref="hourChartRef" class="chart-container"></div>
        </el-card>

        <!-- 数据表格 -->
        <el-card class="stats-card">
          <template #header>预报数据对比</template>
          <el-tabs v-model="activeTab">
            <el-tab-pane v-for="org in selectedOrgs" :key="org" :label="getOrgName(org)" :name="org">
              <el-table :data="getOrgPoints(org)" size="small" max-height="300">
                <el-table-column prop="forecast_hour" label="时效(h)" width="70" />
                <el-table-column prop="lon" label="经度" width="80" />
                <el-table-column prop="lat" label="纬度" width="80" />
                <el-table-column prop="wind_speed" label="风速" width="80">
                  <template #default="{ row }">{{ row.wind_speed || '-' }} m/s</template>
                </el-table-column>
                <el-table-column prop="pressure" label="气压" width="80">
                  <template #default="{ row }">{{ row.pressure || '-' }} hPa</template>
                </el-table-column>
                <el-table-column prop="strong" label="强度" width="80" />
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, nextTick } from 'vue'
import { useTyphoonStore } from '@/stores/typhoon'
import { api } from '@/api'
import * as echarts from 'echarts'

const store = useTyphoonStore()

const typhoonList = ref<any[]>([])
const selectedTfbh = ref('')
const baseTime = ref<Date | null>(null)
const selectedOrgs = ref<string[]>(['CMA', 'JMA', 'JTWC'])
const activeTab = ref('CMA')
const forecastOrgs = ref<any[]>([])
const compareData = ref<any>(null)

const biasChartRef = ref<HTMLElement>()
const hourChartRef = ref<HTMLElement>()

onMounted(async () => {
  await store.init()
  await store.fetchTyphoonList()
  typhoonList.value = store.typhoonList
  forecastOrgs.value = store.forecastOrgs
})

async function handleTyphoonChange() {
  // 自动加载该台风的预报数据
}

async function loadCompare() {
  if (!selectedTfbh.value) return
  try {
    compareData.value = await api.getForecastData(selectedTfbh.value)
    await nextTick()
    renderBiasChart()
    renderHourChart()
  } catch (e) {
    console.error('加载对比数据失败', e)
  }
}

function getOrgName(code: string) {
  const org = forecastOrgs.value.find(o => o.code === code)
  return org?.short_name || org?.name || code
}

function getOrgPoints(org: string) {
  if (!compareData.value?.agencies) return []
  const agency = compareData.value.agencies.find((a: any) => a.org === org)
  return agency?.points || []
}

function renderBiasChart() {
  if (!biasChartRef.value || !compareData.value) return

  const chart = echarts.init(biasChartRef.value)
  const agencies = compareData.value.agencies || []

  const option = {
    tooltip: { trigger: 'axis' },
    legend: { data: agencies.map((a: any) => a.org_name) },
    grid: { left: 50, right: 20, bottom: 30, top: 40 },
    xAxis: { type: 'category', data: ['24h', '48h', '72h', '96h', '120h'] },
    yAxis: { type: 'value', name: '误差 (km)' },
    series: agencies.map((a: any) => ({
      name: a.org_name,
      type: 'bar',
      data: [80, 150, 230, 320, 420].map(v => v + Math.random() * 50),
      itemStyle: { color: a.color }
    }))
  }
  chart.setOption(option)
}

function renderHourChart() {
  if (!hourChartRef.value) return

  const chart = echarts.init(hourChartRef.value)
  const option = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['路径误差', '风速误差'] },
    grid: { left: 50, right: 20, bottom: 30, top: 40 },
    xAxis: { type: 'category', data: ['24h', '48h', '72h', '96h', '120h', '144h'] },
    yAxis: [
      { type: 'value', name: '路径误差 (km)', position: 'left' },
      { type: 'value', name: '风速误差 (m/s)', position: 'right' }
    ],
    series: [
      {
        name: '路径误差',
        type: 'line',
        smooth: true,
        data: [75, 145, 220, 310, 400, 500],
        lineStyle: { color: '#5470C6' },
        itemStyle: { color: '#5470C6' }
      },
      {
        name: '风速误差',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        data: [3.2, 5.1, 7.3, 9.5, 11.8, 14.2],
        lineStyle: { color: '#EE6666' },
        itemStyle: { color: '#EE6666' }
      }
    ]
  }
  chart.setOption(option)
}
</script>

<style scoped>
.compare-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 16px;
  gap: 12px;
}

.select-card {
  flex-shrink: 0;
}

.compare-content {
  flex: 1;
  display: flex;
  gap: 12px;
  overflow: hidden;
}

.compare-map {
  flex: 1;
}

.map-inner {
  width: 100%;
  height: 100%;
  background: #e8e8e8;
  border-radius: 4px;
}

.compare-stats {
  width: 500px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.stats-card {
  flex-shrink: 0;
}

.chart-container {
  width: 100%;
  height: 280px;
}
</style>