<!-- frontend/src/components/pipeline/PipelineEditor.vue -->
<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { VueFlow, useVueFlow, type Edge, type Node } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { NButton, NSpace, NCard, NTag, NAlert, useMessage } from 'naive-ui'
import axios from 'axios'
import NodeConfigDrawer from './NodeConfigDrawer.vue'

const message = useMessage()
const { project, addNodes, addEdges, findNode } = useVueFlow()

// ✅ 确保所有响应式变量正确定义
const nodes = ref<Node[]>([
  { 
    id: 'input-1', 
    type: 'input', 
    label: '📥 用户输入', 
    position: { x: 50, y: 100 }, 
    data: {} 
  },
  { 
    id: 'agent-1', 
    type: 'default', 
    label: '🤖 AI 智能体', 
    position: { x: 300, y: 100 }, 
    data: { agentId: 1, prompt: '' } 
  },
  { 
    id: 'output-1', 
    type: 'output', 
    label: '📤 最终回复', 
    position: { x: 600, y: 100 }, 
    data: {} 
  },
])

const edges = ref<Edge[]>([
  { id: 'e1-2', source: 'input-1', target: 'agent-1' },
  { id: 'e2-3', source: 'agent-1', target: 'output-1' },
])

// ✅ 明确定义配置抽屉状态
const showConfigDrawer = ref<boolean>(false)
const selectedNode = ref<any>(null)

// 拖拽添加节点逻辑
const onDragStart = (event: DragEvent, nodeType: string, label: string) => {
  event.dataTransfer?.setData('application/vueflow', JSON.stringify({ type: nodeType, label }))
  event.dataTransfer.effectAllowed = 'move'
}

const onDrop = (event: DragEvent) => {
  const data = event.dataTransfer?.getData('application/vueflow')
  if (!data) return
  const { type, label } = JSON.parse(data)
  const position = project({ x: event.clientX - 300, y: event.clientY })
  
  const newNode: Node = {
    id: `${type}-${Date.now()}`,
    type: 'default',
    position,
    label: label,
    data: { agentId: 1, prompt: '' }
  }
  nodes.value.push(newNode)
}

// 节点点击打开配置抽屉
const onNodeClick = ({ node }: any) => {
  if (node.type !== 'input' && node.type !== 'output') {
    selectedNode.value = node
    showConfigDrawer.value = true
  }
}

// 保存节点配置
const handleSaveNodeConfig = (newData: any) => {
  if (selectedNode.value) {
    const node = findNode(selectedNode.value.id)
    if (node) {
      node.data = newData
    }
  }
  showConfigDrawer.value = false
}

// 连接节点
const onConnect = (params: any) => {
  edges.value.push({ id: `e-${params.source}-${params.target}`, ...params })
}

// 执行 Pipeline
const isRunning = ref(false)
const executionResult = ref<any>(null)

const runPipeline = async () => {
  isRunning.value = true
  executionResult.value = null
  try {
    const payload = {
      graph: { nodes: nodes.value, edges: edges.value },
      inputs: { query: '请解释一下 AgentScope 的核心概念' }
    }
    const res = await axios.post('/api/pipeline/execute', payload)
    executionResult.value = res.data.data
    message.success('工作流执行成功')
  } catch (e: any) {
    message.error('执行失败：' + e.response?.data?.detail || e.message)
  } finally {
    isRunning.value = false
  }
}
</script>

<template>
  <div class="pipeline-container">
    <!-- 开发环境提示 -->
    <!-- <NAlert type="warning" title="💡 开发环境提示" style="margin-bottom: 12px">
      确保已在 /api/agents 创建智能体，或运行种子脚本：<br>
      <code>python -m backend.scripts.seed_default_agent</code>
    </NAlert> -->
    
    <div class="sidebar">
      <h3>节点库</h3>
      <div 
        class="node-item"
        draggable
        @dragstart="e => onDragStart(e, 'agent', '🤖 AI 智能体')"
      >
        🤖 AI 智能体
      </div>
      <div 
        class="node-item"
        draggable
        @dragstart="e => onDragStart(e, 'tool', '🛠️ 工具调用')"
      >
        🛠️ 工具调用
      </div>
      
      <div class="actions">
        <n-button type="primary" block :loading="isRunning" @click="runPipeline">🚀 执行工作流</n-button>
      </div>

      <div v-if="executionResult" class="result-panel">
        <h3>执行结果</h3>
        <pre>{{ JSON.stringify(executionResult, null, 2) }}</pre>
      </div>
    </div>

    <div class="canvas">
      <VueFlow 
        v-model:nodes="nodes" 
        v-model:edges="edges" 
        :default-viewport="{ zoom: 1, x: 0, y: 0 }" 
        @drop="onDrop" 
        @connect="onConnect"
        @node-click="onNodeClick"
      >
        <Background />
        <Controls />
      </VueFlow>
    </div>

    <!-- 挂载配置抽屉 - 确保 props 正确传递 -->
    <NodeConfigDrawer 
      v-if="selectedNode"
      :show="showConfigDrawer" 
      :node="selectedNode" 
      @update:show="showConfigDrawer = $event"
      @save="handleSaveNodeConfig" 
    />
  </div>
</template>

<style scoped>
.pipeline-container { display: flex; height: 100vh; background: #121212; }
.sidebar { width: 250px; background: #1e1e22; padding: 16px; border-right: 1px solid #333; display: flex; flex-direction: column; gap: 12px; }
.node-item { padding: 10px; background: #2a2a2e; border: 1px solid #444; border-radius: 6px; cursor: grab; text-align: center; color: #eee; }
.node-item:hover { background: #333; border-color: #666; }
.actions { margin-top: 16px; }
.canvas { flex: 1; background: #121212; }
.result-panel { margin-top: 20px; background: #111; padding: 10px; border-radius: 6px; max-height: 300px; overflow: auto; }
.result-panel pre { color: #0f0; font-size: 12px; white-space: pre-wrap; }
</style>