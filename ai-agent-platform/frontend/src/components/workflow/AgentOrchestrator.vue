<!-- frontend/src/components/workflow/AgentOrchestrator.vue -->
<script setup lang="ts">
import { ref } from 'vue'
import { useWorkflowStore } from '@/stores/workflowStore'
import { NCard, NForm, NFormItem, NInput, NInputNumber, NButton, NSelect, NTag, NDivider, NSpace, NTimeline, NTimelineItem, useMessage } from 'naive-ui'

const message = useMessage()
const workflowStore = useWorkflowStore()
const newAgentKey = ref('')
const newAgentId = ref(0)
const newAgentDesc = ref('')
const testQuery = ref('')
const testSessionId = ref(`sess_${Date.now()}`)

const handleAddAgent = () => {
  if (!newAgentKey.value || !newAgentId.value) return
  workflowStore.addSubAgent(newAgentKey.value, newAgentId.value, newAgentDesc.value || '未描述')
  newAgentKey.value = ''
  newAgentId.value = 0
  newAgentDesc.value = ''
  message.success('子智能体已添加')
}

const handleRunTest = () => {
  if (!testQuery.value.trim()) return
  workflowStore.runHandoff(testQuery.value, testSessionId.value)
}
</script>

<template>
  <n-card title="🤝 多智能体协同编排" size="small" class="workflow-card">
    <n-divider title-placement="left">子智能体池</n-divider>
    <div class="agent-grid">
      <n-tag v-for="(agent, key) in workflowStore.config.subAgents" :key="key" closable @close="workflowStore.removeSubAgent(key)" type="info">
        {{ key }} (ID: {{ agent.id }}) - {{ agent.desc }}
      </n-tag>
      <n-empty v-if="Object.keys(workflowStore.config.subAgents).length === 0" description="暂无子智能体" size="small" />
    </div>
    
    <n-form inline class="add-form" size="small">
      <n-form-item label="标识">
        <n-input v-model:value="newAgentKey" placeholder="如: coder" style="width: 100px" />
      </n-form-item>
      <n-form-item label="ID">
        <n-input-number v-model:value="newAgentId" :min="1" style="width: 80px" />
      </n-form-item>
      <n-form-item label="描述">
        <n-input v-model:value="newAgentDesc" placeholder="领域描述" />
      </n-form-item>
      <n-button type="primary" size="small" @click="handleAddAgent">添加</n-button>
    </n-form>

    <n-divider title-placement="left">路由提示词</n-divider>
    <n-input v-model:value="workflowStore.config.routingPrompt" type="textarea" :rows="3" placeholder="使用 {agents_desc} 占位符动态注入智能体描述" />
    
    <n-space justify="end" style="margin-top: 8px">
      <n-button @click="workflowStore.config.handoffChain = Object.keys(workflowStore.config.subAgents)">自动排链</n-button>
      <n-button type="primary" :loading="workflowStore.isConfiguring" @click="workflowStore.saveConfig">💾 保存并应用</n-button>
    </n-space>

    <n-divider title-placement="left">🧪 测试交接链</n-divider>
    <n-input v-model:value="testQuery" placeholder="输入测试问题..." style="margin-bottom: 8px" />
    <n-space align="center">
      <n-input v-model:value="testSessionId" size="small" style="width: 160px" />
      <n-button type="info" :loading="workflowStore.isExecuting" :disabled="workflowStore.config.handoffChain.length === 0" @click="handleRunTest">
        🚀 执行交接
      </n-button>
    </n-space>

    <div v-if="workflowStore.executionLog.length > 0" class="exec-log">
      <n-timeline size="small">
        <n-timeline-item v-for="step in workflowStore.executionLog" :key="step.step" :title="`Step ${step.step}: ${step.agent}`" :content="`输出长度: ${step.output_len}`" />
      </n-timeline>
      <pre class="final-response">{{ workflowStore.executionResult?.final_response }}</pre>
    </div>
  </n-card>
</template>

<style scoped>
.workflow-card { max-width: 800px; margin: 20px auto; background: #1e1e22; border: 1px solid #333; }
.agent-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; min-height: 30px; }
.add-form { background: #252529; padding: 10px; border-radius: 8px; margin-bottom: 12px; }
.exec-log { margin-top: 16px; background: #18181c; padding: 12px; border-radius: 8px; border: 1px solid #333; }
.final-response { white-space: pre-wrap; color: #ccc; font-size: 13px; margin-top: 8px; }
</style>