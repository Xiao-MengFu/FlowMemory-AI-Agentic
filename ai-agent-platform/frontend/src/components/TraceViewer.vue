<!-- frontend/src/components/TraceViewer.vue -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { NDrawer, NDrawerContent, NList, NListItem, NTag, NEmpty, NCollapse, NCollapseItem } from 'naive-ui'
import axios from 'axios'

const props = defineProps<{ show: boolean; sessionId: string | null }>()
const emit = defineEmits<{ 'update:show': [v: boolean] }>()
const visible = ref(false)
const steps = ref<any[]>([])
const loading = ref(false)

watch(() => props.show, async (val) => {
  visible.value = val
  if (val && props.sessionId) await fetchTrace()
})

async function fetchTrace() {
  if (!props.sessionId) return
  loading.value = true
  try {
    const res = await axios.get(`/api/tracing/${props.sessionId}`)
    steps.value = res.data.data?.steps || []
  } catch (e) { steps.value = [] } finally { loading.value = false }
}
</script>

<template>
  <n-drawer v-model:show="visible" width="480" placement="right">
    <n-drawer-content title="执行追踪 Trace Viewer" closable>
      <n-empty v-if="!loading && steps.length === 0" description="暂无追踪记录" />
      <n-list v-else hoverable>
        <n-list-item v-for="step in steps" :key="step.index">
          <n-collapse>
            <n-collapse-item :title="`${step.index}. ${step.type.toUpperCase()}`" :name="step.index">
              <n-space vertical>
                <div class="trace-meta">耗时: {{ step.latency_ms }}ms | Token: {{ step.tokens.total || '-' }}</div>
                <n-tag size="small" type="info">Input</n-tag>
                <pre class="trace-block">{{ step.input }}</pre>
                <n-tag size="small" type="success">Output</n-tag>
                <pre class="trace-block">{{ step.output }}</pre>
              </n-space>
            </n-collapse-item>
          </n-collapse>
        </n-list-item>
      </n-list>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.trace-meta { font-size: 12px; color: #888; margin-bottom: 6px; }
.trace-block { background: #222; padding: 8px; border-radius: 4px; font-size: 12px; max-height: 150px; overflow: auto; white-space: pre-wrap; }
</style>