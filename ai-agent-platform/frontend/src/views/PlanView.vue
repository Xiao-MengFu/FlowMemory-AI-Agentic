<script setup lang="ts">
import { ref } from 'vue'
import { usePlanStore } from '@/stores/planStore'
import { NCard, NInput, NButton, NTag, NSpace, NList, NListItem, NEmpty, NInputNumber, useMessage, NProgress } from 'naive-ui'

const message = useMessage()
const planStore = usePlanStore()
const goal = ref('')
const modelId = ref(1)

const handleGenerate = () => {
  if (!goal.value.trim()) {
    message.warning('请输入任务目标')
    return
  }
  planStore.generatePlan(goal.value, modelId.value)
}

// 模拟执行所有步骤
const handleExecuteAll = async () => {
  for (const step of planStore.steps) {
    if (step.status === 'todo') {
      planStore.updateStepStatus(step.id, 'doing')
      // 模拟延迟
      await new Promise(r => setTimeout(r, 800))
      planStore.updateStepStatus(step.id, 'done')
    }
  }
  message.success('所有步骤执行完成')
}
</script>

<template>
  <div class="plan-view">
    <n-card title="📋 自主任务规划 (Plan)" size="small" class="config-card">
      <n-space vertical>
        <div>
          <span style="margin-right: 8px; color: #ccc;">任务目标:</span>
          <n-input 
            v-model:value="goal" 
            type="textarea" 
            :rows="2"
            placeholder="例如：帮我写一个 Python 爬虫抓取新闻标题并保存为 CSV" 
            style="width: 100%; margin-top: 8px;" 
          />
        </div>
        <div style="display: flex; align-items: center; gap: 12px;">
          <span style="color: #ccc;">使用模型 ID:</span>
          <n-input-number v-model:value="modelId" :min="1" size="small" />
          <n-button type="primary" :loading="planStore.isGenerating" @click="handleGenerate">
            🤖 生成计划
          </n-button>
          <n-button @click="planStore.clearPlan">🗑️ 清空</n-button>
        </div>
      </n-space>
    </n-card>

    <n-card title="🚀 执行步骤" size="small" style="margin-top: 16px" v-if="planStore.steps.length > 0">
      <template #header-extra>
        <n-button size="small" type="success" @click="handleExecuteAll">▶️ 一键执行</n-button>
      </template>
      
      <n-list hoverable>
        <n-list-item v-for="step in planStore.steps" :key="step.id">
          <n-space align="center" style="width: 100%;">
            <n-tag :type="step.status === 'done' ? 'success' : step.status === 'doing' ? 'info' : step.status === 'error' ? 'error' : 'default'" size="medium">
              {{ step.status }}
            </n-tag>
            <div style="flex: 1;">
              <div style="font-weight: bold; color: #eee;">{{ step.title }}</div>
              <div style="font-size: 12px; color: #888; margin-top: 4px;">{{ step.description }}</div>
            </div>
          </n-space>
        </n-list-item>
      </n-list>
    </n-card>
    
    <n-empty v-else-if="!planStore.isGenerating" description="输入目标并点击「生成计划」开始" style="margin-top: 40px" />
  </div>
</template>

<style scoped>
.plan-view { max-width: 900px; margin: 0 auto; padding: 20px; }
.config-card { background: #1e1e22; border: 1px solid #333; }
</style>