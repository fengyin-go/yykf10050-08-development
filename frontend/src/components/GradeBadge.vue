<template>
  <span class="grade-badge" :class="`grade-${normalized}`" :title="rawText" :data-testid="testId">
    {{ normalized || '—' }}
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    level?: string | number | null
    testId?: string
  }>(),
  { level: null, testId: 'grade-badge' },
)

const rawText = computed(() => (props.level === null || props.level === undefined ? '无等级' : String(props.level)))
const normalized = computed(() => {
  const text = rawText.value
  if (text.includes('高')) return '高'
  if (text.includes('中')) return '中'
  if (text.includes('低')) return '低'
  return text || ''
})
</script>

<style scoped>
.grade-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 2.2em;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  border: 1px solid transparent;
  white-space: nowrap;
}
.grade-高 { background: #fee4e2; color: #b42318; border-color: #fecdca; }
.grade-中 { background: #fef0c7; color: #93370d; border-color: #fce4a6; }
.grade-低 { background: #dcfae6; color: #067647; border-color: #abefc6; }
.grade- { background: #f2f4f7; color: #667085; border-color: #e4e7ec; }
</style>
