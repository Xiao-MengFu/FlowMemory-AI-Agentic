<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useChatStore, type TraceStep } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NTimeline, NTimelineItem, NTag, NCode, NEmpty, NButton, NIcon, NScrollbar } from 'naive-ui'
import { TimeOutline, FlashOutline, CubeOutline, ChatbubbleEllipsesOutline } from '@vicons/ionicons5'

const props = defineProps<{ show: boolean; sessionId?: string }>()
const emit = defineEmits<{ (e: 'update:show', val: boolean): void }>()
const chatStore = useChatStore()

const visible = computed({ get: () => props.show, set: v => emit('update:show', v) })
const steps = computed(() => chatStore.currentTraceSteps)

// 步骤类型图标映射
const stepIconMap: Record<string, any> = {
  think: ChatbubbleEllipsesOutline,
  act: CubeOutline,
  reply: ChatbubbleEllipsesOutline,
  memory_retrieval: FlashOutline,
  tool_call: CubeOutline
}

// 步骤类型颜色映射
const stepColorMap: Record<string, 'info' | 'success' | 'warning' | 'error'> = {
  think: 'info',
  act: 'success',
  reply: 'info',
  memory_retrieval: 'warning',
  tool_call: 'success'
}

// 格式化 JSON 数据
const formatJson = (data: any) => {
  try {
    if (typeof data === 'string') {
      const parsed = JSON.parse(data)
      return JSON.stringify(parsed, null, 2)
    }
    return JSON.stringify(data, null, 2)
  } catch {
    return String(data)
  }
}

// 格式化时间
const formatTime = (ts: string) => {
  if (!ts) return '-'
  return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

// 刷新追踪数据
const refreshTrace = async () => {
  if (props.sessionId) {
    await chatStore.fetchTrace(props.sessionId)
  }
}

watch(() => props.sessionId, (newId) => {
  if (newId && visible.value) {
    chatStore.fetchTrace(newId)
  }
})
</script>

<template>
  <n-drawer v-model:show="visible" width="520" placement="right">
    <n-drawer-content title="🔍 执行追踪详情" closable>
      <template #header-extra>
        <n-button size="small" text @click="refreshTrace" :disabled="!sessionId">🔄 刷新</n-button>
      </template>

      <n-empty v-if="steps.length === 0" description="暂无执行追踪记录">
        <template #extra>
          <n-button size="small" type="primary" @click="refreshTrace" :disabled="!sessionId">重新加载</n-button>
        </template>
      </n-empty>

      <n-scrollbar style="max-height: calc(100vh - 160px)" v-else>
        <n-timeline>
          <n-timeline-item 
            v-for="step in steps" 
            :key="step.id"
            :type="stepColorMap[step.step_type] || 'info'"
            :title="`#${step.step_index} ${step.step_type}`"
            :time="formatTime(step.timestamp)"
            :icon="stepIconMap[step.step_type]"
          >
            <div class="step-details">
              <!-- Token 消耗 -->
              <div v-if="step.token_usage?.total_tokens" class="metric-row">
                <n-tag size="small" type="info">🪙 {{ step.token_usage.total_tokens }} tokens</n-tag>
                <n-tag size="small" type="warning">⏱️ {{ step.latency_ms }}ms</n-tag>
              </div>

              <!-- 输入数据 -->
              <div class="data-block">
                <span class="label">📥 输入:</span>
                <n-code :code="formatJson(step.input_data)" language="json" :trim="false" />
              </div>

              <!-- 输出数据 -->
              <div class="data-block">
                <span class="label">📤 输出:</span>
                <n-code :code="formatJson(step.output_data)" language="json" :trim="false" />
              </div>
            </div>
          </n-timeline-item>
        </n-timeline>
      </n-scrollbar>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.step-details { display: flex; flex-direction: column; gap: 12px; padding: 4px 0; }
.metric-row { display: flex; gap: 8px; flex-wrap: wrap; }
.data-block { display: flex; flex-direction: column; gap: 6px; }
.label { font-size: 12px; color: #888; font-weight: 500; }
.n-code { font-size: 11px !important; max-height: 200px; overflow: auto; background: #1a1a1e !important; }
.n-code :deep(code) { white-space: pre-wrap !important; word-break: break-all !important; }
</style>