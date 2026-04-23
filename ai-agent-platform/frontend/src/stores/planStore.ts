// frontend/src/stores/planStore.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'
import axios from 'axios'

export interface PlanStep {
  id: string
  title: string
  description: string
  status: 'todo' | 'doing' | 'done' | 'error'
}

export const usePlanStore = defineStore('plan', () => {
  const steps = ref<PlanStep[]>([])
  const isGenerating = ref(false)
  const errorMsg = ref('')
  const currentGoal = ref('')

  async function generatePlan(goal: string, modelId: number) {
    isGenerating.value = true
    errorMsg.value = ''
    currentGoal.value = goal
    try {
      const res = await axios.post('/api/plan/generate', { goal, model_id: modelId })
      steps.value = res.data.data.steps
    } catch (e: any) {
      errorMsg.value = e.response?.data?.detail || '生成计划失败'
    } finally {
      isGenerating.value = false
    }
  }

  function updateStepStatus(id: string, status: PlanStep['status']) {
    const step = steps.value.find(s => s.id === id)
    if (step) step.status = status
  }

  function clearPlan() {
    steps.value = []
    currentGoal.value = ''
    errorMsg.value = ''
  }

  return { 
    steps, 
    isGenerating, 
    errorMsg, 
    currentGoal,
    generatePlan, 
    updateStepStatus, 
    clearPlan 
  }
})