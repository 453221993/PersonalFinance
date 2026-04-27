<template>
  <span class="animated-num" :class="{ 'mono': mono }">{{ formatted }}</span>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  value: { type: Number, required: true },
  decimals: { type: Number, default: 2 },
  prefix: { type: String, default: '' },
  suffix: { type: String, default: '' },
  separator: { type: Boolean, default: true },
  duration: { type: Number, default: 1100 },
  mono: { type: Boolean, default: true },
  signed: { type: Boolean, default: false }
})

const display = ref(0)
let raf = null
let startTime = 0
let startVal = 0
let endVal = props.value

function easeOutExpo(t) {
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t)
}

function step(ts) {
  if (!startTime) startTime = ts
  const elapsed = ts - startTime
  const progress = Math.min(elapsed / props.duration, 1)
  display.value = startVal + (endVal - startVal) * easeOutExpo(progress)
  if (progress < 1) {
    raf = requestAnimationFrame(step)
  } else {
    raf = null
    display.value = endVal
  }
}

function animateTo(target) {
  if (raf) cancelAnimationFrame(raf)
  startTime = 0
  startVal = display.value
  endVal = target
  raf = requestAnimationFrame(step)
}

onMounted(() => animateTo(props.value))
watch(() => props.value, (v) => animateTo(v))
onBeforeUnmount(() => raf && cancelAnimationFrame(raf))

const formatted = computed(() => {
  const v = display.value
  const sign = props.signed && v > 0 ? '+' : ''
  const fixed = Math.abs(v).toFixed(props.decimals)
  let intStr, decStr
  if (props.decimals > 0) {
    [intStr, decStr] = fixed.split('.')
  } else {
    intStr = fixed
    decStr = ''
  }
  if (props.separator) {
    intStr = intStr.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  }
  const negSign = v < 0 ? '-' : ''
  const num = decStr ? `${intStr}.${decStr}` : intStr
  return `${negSign}${sign}${props.prefix}${num}${props.suffix}`
})
</script>

<style scoped>
.animated-num {
  font-feature-settings: "tnum", "lnum";
  font-variant-numeric: tabular-nums;
}
.animated-num.mono {
  font-family: var(--font-mono);
}
</style>
