import { ref, onUnmounted } from 'vue'

// 高德地图类型声明
declare global {
  interface Window {
    AMap: any
    _AMapSecurityConfig: { securityJsCode: string }
  }
}

export interface MapOptions {
  center?: [number, number]
  zoom?: number
  mapStyle?: string
}

export function useMap(options: MapOptions = {}) {
  const map = ref<any>(null)
  const isReady = ref(false)
  const markers = ref<any[]>([])
  const polylines = ref<any[]>([])
  const circles = ref<any[]>([])
  const polygons = ref<any[]>([])

  const defaultOptions = {
    center: [122.5, 25.0],
    zoom: 5,
    mapStyle: 'amap://styles/normal'
  }

  // 初始化地图
  async function initMap(containerId: string, apiKey: string, securityCode?: string) {
    if (securityCode) {
      window._AMapSecurityConfig = { securityJsCode: securityCode }
    }

    // 动态加载高德地图 JS
    if (!window.AMap) {
      await loadAMapScript(apiKey)
    }

    map.value = new window.AMap.Map(containerId, {
      ...defaultOptions,
      ...options,
      viewMode: '2D'
    })

    // 添加控件
    map.value.addControl(new window.AMap.Scale())
    map.value.addControl(new window.AMap.ToolBar({
      position: 'RB'
    }))

    isReady.value = true
    return map.value
  }

  // 加载高德地图脚本
  function loadAMapScript(key: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = `https://webapi.amap.com/maps?v=2.0&key=${key}&callback=onAMapLoaded`
      script.onerror = reject
      window.onAMapLoaded = () => {
        resolve()
        delete window.onAMapLoaded
      }
      document.head.appendChild(script)
    })
  }

  // 添加警戒线
  function addWarningLines() {
    if (!map.value || !window.AMap) return

    // 24小时警戒线
    const line24Coords = [
      [105, 0], [119, 18], [119, 11], [127, 11], [127, 34.5], [105, 34.5], [105, 0]
    ]
    const line24 = new window.AMap.Polyline({
      path: line24Coords,
      strokeColor: '#1E90FF',
      strokeWeight: 2,
      strokeStyle: 'dashed',
      strokeDasharray: [10, 5],
      zIndex: 10
    })
    map.value.add(line24)

    // 48小时警戒线
    const line48Coords = [
      [132, 34], [132, 22], [120, 22], [120, 0], [105, 0]
    ]
    const line48 = new window.AMap.Polyline({
      path: line48Coords,
      strokeColor: '#FFD700',
      strokeWeight: 2,
      strokeStyle: 'dashed',
      strokeDasharray: [10, 5],
      zIndex: 10
    })
    map.value.add(line48)

    // 添加警戒线标签
    const label24 = new window.AMap.Text({
      text: '24小时警戒线',
      position: [127, 22.75],
      offset: new window.AMap.Pixel(-60, -10),
      style: { 'background-color': '#1E90FF', 'color': '#fff', 'padding': '2px 8px', 'font-size': '12px' }
    })
    map.value.add(label24)

    const label48 = new window.AMap.Text({
      text: '48小时警戒线',
      position: [132, 17],
      offset: new window.AMap.Pixel(-60, -10),
      style: { 'background-color': '#FFD700', 'color': '#333', 'padding': '2px 8px', 'font-size': '12px' }
    })
    map.value.add(label48)
  }

  // 绘制台风路径点
  function drawTyphoonPoints(points: any[], legends: any[]) {
    if (!map.value || !window.AMap) return

    clearMarkers()
    clearPolylines()

    const legendMap = new Map(legends.map(l => [l.code, l]))

    // 绘制路径线
    const pathCoords = points.map(p => [p.lon, p.lat])
    const polyline = new window.AMap.Polyline({
      path: pathCoords,
      strokeColor: '#FF4500',
      strokeWeight: 3,
      zIndex: 20
    })
    map.value.add(polyline)
    polylines.value.push(polyline)

    // 绘制每个点
    points.forEach((point, index) => {
      const legend = legendMap.get(point.strong) || { color: '#999', label: '未知' }
      
      const marker = new window.AMap.CircleMarker({
        center: [point.lon, point.lat],
        radius: 6,
        fillColor: legend.color,
        fillOpacity: 0.8,
        strokeColor: '#333',
        strokeWeight: 1,
        zIndex: 30,
        extData: point
      })

      // 点击显示详情
      marker.on('click', () => {
        showPointInfo(point, index)
      })

      map.value.add(marker)
      markers.value.push(marker)
    })

    // 自动缩放到路径范围
    if (pathCoords.length > 0) {
      map.value.setFitView([...polylines.value, ...markers.value], false, [50, 50, 50, 50])
    }
  }

  // 绘制风圈
  function drawWindCircles(point: any, color: string = '#00BFFF') {
    if (!map.value || !window.AMap) return

    // 解析风圈数据
    const parseCircle = (circleStr: string | null) => {
      if (!circleStr) return null
      try {
        return JSON.parse(circleStr)
      } catch {
        return null
      }
    }

    const circlesData = [
      { key: 'circle7', color: '#00BFFF', opacity: 0.3 },
      { key: 'circle10', color: '#FFD700', opacity: 0.4 },
      { key: 'circle12', color: '#FF4500', opacity: 0.5 }
    ]

    circlesData.forEach(({ key, color, opacity }) => {
      const circleData = parseCircle(point[key])
      if (!circleData) return

      // 绘制四象限风圈（简化为椭圆）
      const ne = circleData.ne || 0
      const se = circleData.se || 0
      const sw = circleData.sw || 0
      const nw = circleData.nw || 0

      // 平均半径
      const avgRadius = ((ne + se + sw + nw) / 4) * 1000 // 转换为米

      if (avgRadius > 0) {
        const circle = new window.AMap.Circle({
          center: [point.lon, point.lat],
          radius: avgRadius,
          fillColor: color,
          fillOpacity: opacity,
          strokeColor: color,
          strokeWeight: 1,
          strokeOpacity: 0.8,
          zIndex: 25
        })
        map.value.add(circle)
        circles.value.push(circle)
      }
    })
  }

  // 显示点信息
  function showPointInfo(point: any, index: number) {
    if (!map.value) return

    const content = `
      <div style="padding: 10px; font-size: 14px;">
        <div style="font-weight: bold; margin-bottom: 8px;">第 ${index + 1} 点</div>
        <div>时间: ${point.pass_time}</div>
        <div>位置: ${point.lon}°E, ${point.lat}°N</div>
        <div>风速: ${point.wind_speed || '-'} m/s</div>
        <div>气压: ${point.pressure || '-'} hPa</div>
        <div>强度: ${point.strong || '-'}</div>
        <div>移向: ${point.move_dir || '-'} (${point.move_speed || '-'} km/h)</div>
      </div>
    `

    const infoWindow = new window.AMap.InfoWindow({
      content,
      offset: new window.AMap.Pixel(0, -30)
    })
    infoWindow.open(map.value, [point.lon, point.lat])
  }

  // 绘制预报路径
  function drawForecastPath(agency: any, points: any[]) {
    if (!map.value || !window.AMap || points.length === 0) return

    const coords = points.map(p => [p.lon, p.lat])
    const isDashed = agency.line_style === 'dashed'

    const line = new window.AMap.Polyline({
      path: coords,
      strokeColor: agency.color,
      strokeWeight: 2,
      strokeStyle: isDashed ? 'dashed' : 'solid',
      strokeDasharray: isDashed ? [8, 4] : [],
      zIndex: 15,
      extData: { org: agency.org }
    })
    map.value.add(line)
    polylines.value.push(line)

    // 绘制预报点
    points.forEach(p => {
      const marker = new window.AMap.CircleMarker({
        center: [p.lon, p.lat],
        radius: 4,
        fillColor: agency.color,
        fillOpacity: 0.7,
        strokeColor: '#333',
        strokeWeight: 1,
        zIndex: 20
      })
      map.value.add(marker)
      markers.value.push(marker)
    })
  }

  // 清除所有图层
  function clearMarkers() {
    markers.value.forEach(m => map.value?.remove(m))
    markers.value = []
  }

  function clearPolylines() {
    polylines.value.forEach(l => map.value?.remove(l))
    polylines.value = []
  }

  function clearCircles() {
    circles.value.forEach(c => map.value?.remove(c))
    circles.value = []
  }

  function clearAll() {
    clearMarkers()
    clearPolylines()
    clearCircles()
  }

  // 设置视图中心
  function setCenter(lon: number, lat: number, zoom?: number) {
    if (map.value) {
      map.value.setCenter([lon, lat])
      if (zoom) map.value.setZoom(zoom)
    }
  }

  // 组件卸载时清理
  onUnmounted(() => {
    if (map.value) {
      map.value.destroy()
      map.value = null
    }
  })

  return {
    map,
    isReady,
    initMap,
    addWarningLines,
    drawTyphoonPoints,
    drawWindCircles,
    drawForecastPath,
    showPointInfo,
    clearMarkers,
    clearPolylines,
    clearCircles,
    clearAll,
    setCenter
  }
}