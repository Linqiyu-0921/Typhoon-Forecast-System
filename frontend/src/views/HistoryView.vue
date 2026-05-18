<template>
  <div class="history-view">
    <el-card class="search-card">
      <el-form :inline="true">
        <el-form-item label="年份">
          <el-select v-model="queryParams.year" placeholder="选择年份" clearable>
            <el-option v-for="year in years" :key="year" :label="year" :value="year" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="queryParams.keyword" placeholder="台风名称/编号" clearable />
        </el-form-item>
        <el-form-item label="强度">
          <el-select v-model="queryParams.intensity" placeholder="最低强度" clearable>
            <el-option label="热带低压" value="TD" />
            <el-option label="热带风暴" value="TS" />
            <el-option label="强热带风暴" value="STS" />
            <el-option label="台风" value="TY" />
            <el-option label="强台风" value="STY" />
            <el-option label="超强台风" value="SuperTY" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">搜索</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="result-card">
      <el-table :data="typhoonList" v-loading="loading" stripe>
        <el-table-column prop="tfbh" label="台风编号" width="100" />
        <el-table-column prop="name" label="中文名称" width="100" />
        <el-table-column prop="name_en" label="英文名称" width="120" />
        <el-table-column prop="year" label="年份" width="80" />
        <el-table-column prop="start_time" label="生成时间" width="120">
          <template #default="{ row }">
            {{ formatDate(row.start_time) }}
          </template>
        </el-table-column>
        <el-table-column prop="end_time" label="消亡时间" width="120">
          <template #default="{ row }">
            {{ formatDate(row.end_time) }}
          </template>
        </el-table-column>
        <el-table-column prop="max_wind_speed" label="最大风速" width="100">
          <template #default="{ row }">
            {{ row.max_wind_speed ? row.max_wind_speed + ' m/s' : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="min_pressure" label="最低气压" width="100">
          <template #default="{ row }">
            {{ row.min_pressure ? row.min_pressure + ' hPa' : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="landfall_count" label="登陆次数" width="80" />
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button type="primary" link @click="handleView(row)">查看详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="queryParams.page"
        v-model:page-size="queryParams.page_size"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @change="handleSearch"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useTyphoonStore, type TyphoonInfo } from '@/stores/typhoon'
import { api } from '@/api'
import dayjs from 'dayjs'

const router = useRouter()
const store = useTyphoonStore()

const loading = ref(false)
const typhoonList = ref<TyphoonInfo[]>([])
const total = ref(0)

const queryParams = reactive({
  year: null as number | null,
  keyword: '',
  intensity: null as string | null,
  page: 1,
  page_size: 20
})

const years = computed(() => store.years)

onMounted(async () => {
  await store.fetchYears()
  handleSearch()
})

async function handleSearch() {
  loading.value = true
  try {
    const result = await api.getTyphoonList({
      year: queryParams.year,
      keyword: queryParams.keyword,
      page: queryParams.page,
      page_size: queryParams.page_size
    })
    typhoonList.value = result.items
    total.value = result.total
  } finally {
    loading.value = false
  }
}

function handleReset() {
  queryParams.year = null
  queryParams.keyword = ''
  queryParams.intensity = null
  queryParams.page = 1
  handleSearch()
}

function handleView(row: TyphoonInfo) {
  router.push({ path: '/', query: { tfbh: row.tfbh } })
}

function formatDate(date: string | null) {
  return date ? dayjs(date).format('YYYY-MM-DD') : '-'
}
</script>

<style scoped>
.history-view {
  padding: 20px;
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.search-card {
  flex-shrink: 0;
}

.result-card {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.result-card .el-table {
  flex: 1;
}

.el-pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>