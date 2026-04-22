<!-- frontend/src/components/chat/InputArea.vue -->
<script setup lang="ts">
import { ref } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, NUpload, useMessage } from 'naive-ui'
import { Send, CloudUpload } from '@vicons/ionicons5'
import axios from 'axios'
console.log('✅ InputArea 组件已加载')

const chatStore = useChatStore()
const message = useMessage()

const inputValue = ref('')
const isSending = ref(false)

// 简单模拟文件上传（实际项目中需处理文件二进制或 Base64）
const uploadFileRef = ref()

const handleSend = async () => {
  if (!inputValue.value.trim() || isSending.value) return
  isSending.value = true
  chatStore.addMessage({ role: 'user', content: inputValue.value, timestamp: Date.now() })
  inputValue.value = ''
  
  const formData = new FormData()
  formData.append('agent_id', '1') // 替换为实际 Agent ID
  formData.append('message', chatStore.messages[chatStore.messages.length - 1].content)
  
  await chatStore.handleStreamChat(formData)
  isSending.value = false
}

const handleKeyDown = (e: KeyboardEvent) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="input-area">
    <div class="input-container">
      <!-- <n-upload ref="uploadFileRef" :show-file-list="false" :multiple="false" :max="1">
        <template #trigger>
          <n-button quaternary circle size="medium">
            <template #icon><n-icon :component="CloudUpload" /></template>
          </n-button>
        </template>
      </n-upload> -->
      
      <n-input
        v-model:value="inputValue"
        type="textarea"
        :rows="1"
        placeholder="输入消息... (Shift+Enter 换行)"
        :autosize="{ minRows: 1, maxRows: 4 }"
        @keydown="handleKeyDown"
        class="chat-input"
      />
      
      <n-button
        type="primary"
        circle
        size="medium"
        :loading="isSending"
        :disabled="!inputValue.trim() && !isSending"
        @click="handleSend"
      >
        <template #icon><n-icon :component="Send" /></template>
      </n-button>
    </div>
  </div>
</template>

<style scoped>
.input-area {
  padding: 16px;
  background: rgba(24, 24, 24, 0.95);
  backdrop-filter: blur(10px);
  border-top: 1px solid #333;
}

.input-container {
  max-width: 800px;
  margin: 0 auto;
  display: flex;
  align-items: flex-end;
  gap: 12px;
  background: #2c2c2e;
  padding: 8px 12px;
  border-radius: 12px;
  border: 1px solid #444;
}

.chat-input {
  flex: 1;
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}
.chat-input :deep(.n-input-wrapper) {
  background: transparent !important;
  color: #eee;
}
</style>