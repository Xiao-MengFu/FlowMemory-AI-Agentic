// frontend/src/stores/workflowStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface SubAgentConfig { id: number; desc: string }
export interface WorkflowConfig {
  routerId: number
  subAgents: Record<string, SubAgentConfig>
  routingPrompt: string
  handoffChain: string[]
}

export interface ExecutionLog {
  agent: string
  step: number
  output_len: number
  trace: any[]
}

export const useWorkflowStore = defineStore('workflow', () => {
  const config = ref<WorkflowConfig>({
    routerId: 1,
    subAgents: { coder: { id: 2, desc: '代码生成专家' }, reviewer: { id: 3, desc: '代码审查专家' } },
    routingPrompt: '你是一个任务路由助手。请分析用户问题，分配给最合适的子智能体。\n可用智能体：\n{agents_desc}',
    handoffChain: []
  })
  
  const isConfiguring = ref(false)
  const isExecuting = ref(false)
  const executionResult = ref<any>(null)
  const executionLog = ref<ExecutionLog[]>([])

  async function saveConfig() {
    isConfiguring.value = true
    const formData = new FormData()
    formData.append('router_id', String(config.value.routerId))
    formData.append('sub_agents_json', JSON.stringify(config.value.subAgents))
    formData.append('routing_prompt', config.value.routingPrompt)
    try {
      await axios.post('/api/workflow/configure', formData)
    } finally { isConfiguring.value = false }
  }

  async function runHandoff(initialQuery: string, sessionId: string) {
    if (config.value.handoffChain.length === 0) return
    isExecuting.value = true
    const formData = new FormData()
    formData.append('chain_json', JSON.stringify(config.value.handoffChain))
    formData.append('initial_query', initialQuery)
    formData.append('session_id', sessionId)
    try {
      const res = await axios.post('/api/workflow/handoff', formData)
      executionResult.value = res.data.data
      executionLog.value = res.data.data?.execution_log || []
    } finally { isExecuting.value = false }
  }

  function addSubAgent(key: string, id: number, desc: string) {
    config.value.subAgents[key] = { id, desc }
  }

  function removeSubAgent(key: string) {
    delete config.value.subAgents[key]
    config.value.handoffChain = config.value.handoffChain.filter(k => k !== key)
  }

  return {
    config, isConfiguring, isExecuting, executionResult, executionLog,
    saveConfig, runHandoff, addSubAgent, removeSubAgent
  }
})