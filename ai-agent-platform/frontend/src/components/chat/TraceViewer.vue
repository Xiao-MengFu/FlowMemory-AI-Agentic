<!-- frontend/src/components/chat/TraceViewer.vue -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useChatStore, type TraceStep } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NTimeline, NTimelineItem, NTag, NEmpty, NCode, NButton, NIcon, NScrollbar, NSpace } from 'naive-ui'
import { RefreshOutline, CubeOutline, ChatbubbleEllipsesOutline, FlashOutline } from '@vicons/ionicons5'

const props = defineProps<{ show: boolean; sessionId?: string }>()
const emit = defineEmits<{ (e: 'update:show', val: boolean): void }>()
const chatStore = useChatStore()

const visible = computed({ get: () => props.show, set: (val) => emit('update:show', val) })

// 获取 Store 中的追踪步骤
const steps = computed(() => {
  // 优先使用 Store 中的当前 Session 步骤，如果没有则尝试用 SessionId 拉取
  return chatStore.currentTraceSteps.length > 0 
    ? chatStore.currentTraceSteps 
    : []
})

// 图标映射
const stepIconMap: Record<string, any> = {
  react_inference: ChatbubbleEllipsesOutline,
  tool_call: CubeOutline,
  memory_retrieval: FlashOutline,
  react_execution: CubeOutline
}

const stepColorMap: Record<string, 'info' | 'success' | 'warning' | 'error'> = {
  react_inference: 'info',
  tool_call: 'success',
  memory_retrieval: 'warning',
  react_execution: 'success',
  error: 'error'
}

// 辅助函数
const formatJson = (data: any) => {
  if (typeof data === 'string') {
    try { return JSON.stringify(JSON.parse(data), null, 2) } catch {}
  }
  return typeof data === 'object' ? JSON.stringify(data, null, 2) : String(data)
}

const formatTime = (ts?: string) => {
  if (!ts) return '-'
  try {
    return new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch { return '-' }
}

// 监听 props.show，自动加载追踪
watch(() => props.show, (val) => {
  if (val && chatStore.currentTraceSteps.length === 0 && props.sessionId) {
    chatStore.fetchTrace(props.sessionId)
  }
})

// 手动刷新
const refreshTrace = () => {
  if (props.sessionId) chatStore.fetchTrace(props.sessionId)
}
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="450">
    <NDrawerContent title="📋 智能体执行追踪 (Trace)" closable>
      <template #header-extra>
        <NButton text @click="refreshTrace" :disabled="!props.sessionId">
          <template #icon><NIcon><RefreshOutline /></NIcon></template>
          刷新
        </NButton>
      </template>

      <NEmpty v-if="steps.length === 0" description="暂无执行记录，请确保已开启‘执行追踪’开关并发起新对话" class="empty-trace" />
      
      <NScrollbar v-else style="height: 100%">
        <NTimeline>
          <NTimelineItem 
            v-for="(step, index) in steps" 
            :key="step.id || index"
            :type="stepColorMap[step.step_type] || 'info'"
            :title="`Step ${step.step_index}: ${step.step_type}`"
            :time="formatTime(step.timestamp)"
            :icon="stepIconMap[step.step_type]"
          >
            <!-- 指标数据 -->
            <NSpace vertical size="small" style="margin-bottom: 8px;">
              <div v-if="step.latency_ms" class="metric-row">
                <NTag size="small" type="warning" round>⏱️ {{ step.latency_ms }}ms</NTag>
              </div>
              <div v-if="step.token_usage" class="metric-row">
                <NTag size="small" type="info" round>🪙 Total: {{ step.token_usage.total_tokens || 0 }}</NTag>
              </div>
            </NSpace>

            <!-- 输入数据预览 -->
            <div class="data-block" v-if="step.input_data">
              <span class="label">📥 Input</span>
              <NCode :code="formatJson(step.input_data)" language="json" trim show-line-numbers />
            </div>

            <!-- 输出数据预览 -->
            <div class="data-block" v-if="step.output_data">
              <span class="label">📤 Output</span>
              <NCode :code="formatJson(step.output_data)" language="json" trim show-line-numbers />
            </div>
          </NTimelineItem>
        </NTimeline>
      </NScrollbar>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.empty-trace { margin-top: 100px; opacity: 0.6; }
.metric-row { display: flex; gap: 8px; }
.data-block { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.label { font-size: 11px; color: #888; font-weight: 500; text-transform: uppercase; }
:deep(.n-code) { background: #2a2a2d !important; border: 1px solid #333; font-size: 11px !important; max-height: 200px; overflow: auto; }
:deep(.n-code code) { white-space: pre-wrap !important; word-break: break-all !important; }
</style>