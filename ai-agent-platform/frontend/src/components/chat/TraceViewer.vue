<!-- frontend/src/components/chat/TraceViewer.vue -->
<script setup lang="ts">
import { computed, watch } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NTimeline, NTimelineItem, NTag, NCode, NEmpty, NButton, NIcon, NScrollbar } from 'naive-ui'
import { RefreshOutline, FlashOutline, CubeOutline, ChatbubbleEllipsesOutline } from '@vicons/ionicons5'

const props = defineProps<{ show: boolean; sessionId?: string }>()
const emit = defineEmits<{ (e: 'update:show', val: boolean): void }>()
const chatStore = useChatStore()

const visible = computed({ get: () => props.show, set: v => emit('update:show', v) })
const steps = computed(() => chatStore.currentTraceSteps)

const stepIconMap: Record<string, any> = {
  react_execution: ChatbubbleEllipsesOutline,
  tool_call: CubeOutline,
  memory_retrieval: FlashOutline
}
const stepColorMap: Record<string, 'info' | 'success' | 'warning'> = {
  react_execution: 'info',
  tool_call: 'success',
  memory_retrieval: 'warning'
}

const formatJson = (data: any) => {
  try {
    if (typeof data === 'string') return JSON.stringify(JSON.parse(data), null, 2)
    return JSON.stringify(data, null, 2)
  } catch { return String(data) }
}
const formatTime = (ts: string) => ts ? new Date(ts).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '-'

const refreshTrace = () => { if (props.sessionId) chatStore.fetchTrace(props.sessionId) }

watch(() => props.sessionId, (newId) => { if (newId && visible.value) chatStore.fetchTrace(newId) })
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="450">
    <NDrawerContent title="📋 智能体执行追踪" closable>
      <template #header-extra>
        <NButton text @click="refreshTrace" :disabled="!props.sessionId"><template #icon><NIcon><RefreshOutline /></NIcon></template>刷新</NButton>
      </template>

      <NEmpty v-if="steps.length === 0" description="暂无执行记录，请开启‘执行追踪’并发起新对话" class="empty-trace" />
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
            <div class="metric-row" v-if="step.latency_ms || step.token_usage">
              <NTag v-if="step.latency_ms" size="small" type="warning" round>⏱️ {{ step.latency_ms }}ms</NTag>
              <NTag v-if="step.token_usage" size="small" type="info" round>🪙 Total: {{ step.token_usage.total_tokens || 0 }}</NTag>
            </div>
            <div class="data-block" v-if="step.input_data">
              <span class="label">📥 Input</span>
              <NCode :code="formatJson(step.input_data)" language="json" trim />
            </div>
            <div class="data-block" v-if="step.output_data">
              <span class="label">📤 Output</span>
              <NCode :code="formatJson(step.output_data)" language="json" trim />
            </div>
          </NTimelineItem>
        </NTimeline>
      </NScrollbar>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.empty-trace { margin-top: 100px; opacity: 0.6; }
.metric-row { display: flex; gap: 8px; margin-bottom: 8px; }
.data-block { margin-top: 8px; }
.label { font-size: 11px; color: #888; font-weight: 500; }
:deep(.n-code) { background: #2a2a2d !important; border: 1px solid #333; font-size: 11px !important; max-height: 150px; }
</style>