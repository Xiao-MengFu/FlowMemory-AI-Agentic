<script setup lang="ts">
import { ref, watch } from 'vue'
import { NDrawer, NDrawerContent, NForm, NFormItem, NInput, NInputNumber, NButton, useMessage } from 'naive-ui'

const props = defineProps<{ show: boolean; node: any }>()
const emit = defineEmits<{ 
  'update:show': [val: boolean], 
  'save': [nodeData: any] 
}>()

const message = useMessage()
const localData = ref({
  agentId: 1,
  prompt: '',
  toolNames: ''
})

// 监听节点变化，同步数据到表单
watch(() => props.node, (newNode) => {
  if (newNode && newNode.data) {
    localData.value = {
      agentId: newNode.data.agentId || 1,
      prompt: newNode.data.prompt || '',
      toolNames: newNode.data.toolNames || ''
    }
  }
}, { immediate: true })

const handleSave = () => {
  if (!localData.value.agentId) {
    message.warning('Agent ID 不能为空')
    return
  }
  // 将工具名称字符串转为数组
  const tools = localData.value.toolNames.split(',').map(t => t.trim()).filter(t => t)
  
  emit('save', {
    ...props.node.data,
    agentId: localData.value.agentId,
    prompt: localData.value.prompt,
    toolNames: tools
  })
  emit('update:show', false)
}
</script>

<template>
  <n-drawer v-model:show="props.show" width="400" placement="right">
    <n-drawer-content title="🛠️ 节点配置" closable>
      <div v-if="props.node" class="config-panel">
        <p class="node-info">当前节点: {{ props.node.label }} (ID: {{ props.node.id }})</p>
        
        <n-form label-placement="left" label-width="80">
          <n-form-item label="Agent ID">
            <n-input-number v-model:value="localData.agentId" :min="1" placeholder="关联的智能体ID" />
          </n-form-item>
          
          <n-form-item label="系统提示词">
            <n-input 
              v-model:value="localData.prompt" 
              type="textarea" 
              :rows="4" 
              placeholder="留空则使用默认提示词" 
            />
          </n-form-item>
          
          <n-form-item label="启用工具">
            <n-input 
              v-model:value="localData.toolNames" 
              placeholder="多个工具用逗号分隔，如: search, calculator" 
            />
          </n-form-item>
        </n-form>
      </div>
      
      <template #footer>
        <n-space justify="end">
          <n-button @click="emit('update:show', false)">取消</n-button>
          <n-button type="primary" @click="handleSave">保存配置</n-button>
        </n-space>
      </template>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.config-panel { padding: 10px 0; }
.node-info { font-size: 12px; color: #888; margin-bottom: 16px; background: #252529; padding: 8px; border-radius: 4px; }
</style>