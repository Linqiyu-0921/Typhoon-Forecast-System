import { ref, reactive } from 'vue'
import { useTyphoonStore } from '@/stores/typhoon'
import type { LivePoint } from '@/stores/typhoon'

export function useAnimation() {
  const store = useTyphoonStore()

  const isPlaying = ref(false)
  const currentIndex = ref(0)
  const speed = ref(1)  // 倍速
  const animationTimer = ref<number | null>(null)
  const progress = ref(0)  // 0-100

  // 开始播放
  function startAnimation(points: LivePoint[], onFrame: (point: LivePoint, index: number) => void) {
    if (points.length === 0) return

    stopAnimation()
    isPlaying.value = true
    currentIndex.value = 0

    const interval = 500 / speed.value  // 基础间隔 500ms

    animationTimer.value = window.setInterval(() => {
      if (currentIndex.value >= points.length - 1) {
        stopAnimation()
        return
      }

      currentIndex.value++
      progress.value = Math.round((currentIndex.value / (points.length - 1)) * 100)
      onFrame(points[currentIndex.value], currentIndex.value)
    }, interval)
  }

  // 暂停
  function pauseAnimation() {
    if (animationTimer.value) {
      clearInterval(animationTimer.value)
      animationTimer.value = null
    }
    isPlaying.value = false
  }

  // 停止
  function stopAnimation() {
    pauseAnimation()
    currentIndex.value = 0
    progress.value = 0
  }

  // 跳转到指定帧
  function seekTo(index: number, points: LivePoint[], onFrame: (point: LivePoint, index: number) => void) {
    if (index < 0 || index >= points.length) return
    currentIndex.value = index
    progress.value = Math.round((index / (points.length - 1)) * 100)
    onFrame(points[index], index)
  }

  // 设置速度
  function setSpeed(s: number) {
    speed.value = s
  }

  return {
    isPlaying,
    currentIndex,
    speed,
    progress,
    startAnimation,
    pauseAnimation,
    stopAnimation,
    seekTo,
    setSpeed
  }
}