<script setup lang="ts">
import { ref, computed } from 'vue'
import { NCard, NStatistic, NProgress, NTag, NButton, NIcon } from 'naive-ui'
import { PieChartOutline, CashOutline } from '@vicons/ionicons5'

interface Props {
  totalTokens: number
  promptTokens: number
  completionTokens: number
  requestCount: number
  estimatedCost?: number
}

const props = defineProps<Props>()

// 计算百分比
const promptRatio = computed(() => 
  props.totalTokens > 0 ? Math.round((props.promptTokens / props.totalTokens) * 100) : 0
)
const completionRatio = computed(() => 
  props.totalTokens > 0 ? Math.round((props.completionTokens / props.totalTokens) * 100) : 0
)

// 估算成本 (按 $0.01/1K tokens 粗略计算)
const estimatedCost = computed(() => 
  props.estimatedCost ?? (props.totalTokens * 0.01 / 1000).toFixed(4)
)
</script>

<template>
  <n-card size="small" title="📊 Token 统计" class="token-panel">
    <div class="stats-grid">
      <n-statistic label="总消耗" :value="totalTokens.toLocaleString()" />
      <n-statistic label="请求次数" :value="requestCount" />
      <n-statistic label="估算成本" :value="`$${estimatedCost}`" />
    </div>

    <div class="progress-section">
      <div class="progress-label">
        <span>📥 Prompt: {{ promptTokens.toLocaleString() }} ({{ promptRatio }}%)</span>
        <span>📤 Completion: {{ completionTokens.toLocaleString() }} ({{ completionRatio }}%)</span>
      </div>
      <n-progress 
        type="line" 
        :percentage="promptRatio" 
        :indicator-placement="'inside'"
        processing
        color="#4facfe"
        rail-color="#333"
      />
      <n-progress 
        type="line" 
        :percentage="completionRatio" 
        :indicator-placement="'inside'"
        processing
        color="#00f2fe"
        rail-color="#333"
        style="margin-top: 8px"
      />
    </div>

    <div class="tips">
      <n-tag size="small" type="warning">💡 成本为估算值，实际以模型厂商账单为准</n-tag>
    </div>
  </n-card>
</template>

<style scoped>
.token-panel { background: #1e1e22; border: 1px solid #333; }
.stats-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }
.stats-grid :deep(.n-statistic) { text-align: center; }
.stats-grid :deep(.n-statistic-value) { font-size: 18px !important; }
.progress-section { margin: 12px 0; }
.progress-label { display: flex; justify-content: space-between; font-size: 12px; color: #888; margin-bottom: 8px; }
.tips { text-align: center; margin-top: 8px; }
</style>