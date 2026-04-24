<!-- frontend/src/components/pipeline/NodeConfigDrawer.vue -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { NDrawer, NDrawerContent, NForm, NFormItem, NInput, NInputNumber, NButton, NSpace, useMessage } from 'naive-ui'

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
  <!-- ✅ 修复：将 v-model:show="show" 改为显式绑定 :show 和 @update:show -->
  <!-- 避免子组件直接修改只读 Prop，符合 Vue3 单向数据流规范 -->
  <NDrawer :show="props.show" @update:show="(val) => emit('update:show', val)" placement="right" width="450">
    <NDrawerContent :title="`当前节点: ${props.node?.label || '未选择'} (ID: ${props.node?.id || '-'})`" closable>
      <div class="config-panel">
        <n-form label-placement="left" label-width="80">
          <n-form-item label="Agent ID">
            <n-input-number v-model:value="localData.agentId" :min="1" placeholder="关联的智能体ID" style="width: 100%" />
          </n-form-item>
          
          <n-form-item label="系统提示词">
            <n-input v-model:value="localData.prompt" type="textarea" :rows="4" placeholder="留空则使用默认提示词" />
          </n-form-item>
          
          <n-form-item label="启用工具">
            <n-input v-model:value="localData.toolNames" placeholder="多个工具用逗号分隔，如: search, calculator" />
          </n-form-item>
        </n-form>
      </div>
      
      <template #footer>
        <n-space justify="end">
          <n-button @click="emit('update:show', false)">取消</n-button>
          <n-button type="primary" @click="handleSave">保存配置</n-button>
        </n-space>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.config-panel { padding: 10px 0; }
</style>