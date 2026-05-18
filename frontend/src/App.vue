<template>
  <div class="app-layout">
    <el-container>
      <!-- 顶部导航 -->
      <el-header class="app-header">
        <div class="header-left">
          <h1 class="app-title">🌀 WebGIS 台风预报系统</h1>
        </div>
        <el-menu
          :default-active="activeRoute"
          mode="horizontal"
          :ellipsis="false"
          class="header-menu"
          router
        >
          <el-menu-item index="/">
            <el-icon><Monitor /></el-icon>实时监控
          </el-menu-item>
          <el-menu-item index="/history">
            <el-icon><Clock /></el-icon>历史查询
          </el-menu-item>
          <el-menu-item index="/analysis">
            <el-icon><DataAnalysis /></el-icon>深度分析
          </el-menu-item>
          <el-menu-item index="/compare">
            <el-icon><TrendCharts /></el-icon>预报对比
          </el-menu-item>
        </el-menu>
        <div class="header-right">
          <el-tag v-if="activeCount > 0" type="danger" effect="dark">
            {{ activeCount }} 个活跃台风
          </el-tag>
          <el-tag v-else type="success" effect="dark">暂无活跃台风</el-tag>
        </div>
      </el-header>

      <!-- 主内容 -->
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Monitor, Clock, DataAnalysis, TrendCharts } from '@element-plus/icons-vue'
import { useTyphoonStore } from '@/stores/typhoon'

const route = useRoute()
const store = useTyphoonStore()

const activeRoute = computed(() => route.path)
const activeCount = computed(() => store.activeTyphoons.length)

onMounted(() => {
  store.init()
  store.fetchActiveTyphoons()
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body, #app {
  width: 100%;
  height: 100%;
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

.app-layout {
  height: 100vh;
  display: flex;
  flex-direction: column;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(135deg, #1a237e 0%, #283593 100%);
  color: #fff;
  padding: 0 20px;
  height: 56px !important;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

.app-title {
  font-size: 18px;
  font-weight: 600;
  white-space: nowrap;
}

.header-menu {
  background: transparent;
  border-bottom: none;
  flex: 1;
  margin: 0 40px;
}

.header-menu .el-menu-item {
  color: rgba(255, 255, 255, 0.8);
  border-bottom: 2px solid transparent;
}

.header-menu .el-menu-item:hover,
.header-menu .el-menu-item.is-active {
  color: #fff;
  background: rgba(255, 255, 255, 0.1);
  border-bottom-color: #64B5F6;
}

.header-right {
  display: flex;
  align-items: center;
}

.app-main {
  flex: 1;
  padding: 0 !important;
  overflow: hidden;
}
</style>