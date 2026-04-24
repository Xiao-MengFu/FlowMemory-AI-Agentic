<!-- frontend/src/components/chat/InputArea.vue -->
<script setup lang="ts">
import { ref, nextTick } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, useMessage } from 'naive-ui'
import { Send, AttachOutline } from '@vicons/ionicons5'

const chatStore = useChatStore()
const message = useMessage()
const fileInputRef = ref<HTMLInputElement | null>(null)
const inputRef = ref<any>(null)

const inputValue = ref('')
const isSending = ref(false)
const attachedFiles = ref<File[]>([])

const handleFileSelect = (event: Event) => {
  const input = event.target as HTMLInputElement
  if (input.files?.length) attachedFiles.value = Array.from(input.files)
}
const removeFile = (idx: number) => attachedFiles.value.splice(idx, 1)
const triggerFileSelect = () => fileInputRef.value?.click()

const handleSend = async () => {
  if ((!inputValue.value.trim() && attachedFiles.value.length === 0) || isSending.value || chatStore.isStreaming) return

  const content = inputValue.value.trim()
  isSending.value = true
  try {
    // 🔹 直接调用 Store 的真实 SSE 流式方法
    await chatStore.sendMessage(content, attachedFiles.value.length > 0 ? attachedFiles.value : undefined)
    
    inputValue.value = ''
    attachedFiles.value = []
    if (fileInputRef.value) fileInputRef.value.value = ''
    await nextTick()
    const textarea = inputRef.value?.$el?.querySelector('textarea')
    if (textarea) textarea.style.height = 'auto'
  } catch (err: any) {
    message.error('发送失败: ' + (err.message || '未知错误'))
  } finally {
    isSending.value = false
  }
}

const handleKeyDown = (e: KeyboardEvent) => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() }
}
</script>

<template>
  <div class="input-area">
    <div class="input-container">
      <input ref="fileInputRef" type="file" multiple class="hidden-file-input" @change="handleFileSelect" accept=".txt,.md,.pdf,.png,.jpg,.jpeg,.webp" />
      
      <NButton text size="large" @click="triggerFileSelect" class="upload-btn" title="上传附件">
        <template #icon><NIcon><AttachOutline /></NIcon></template>
      </NButton>

      <div v-if="attachedFiles.length > 0" class="attached-tags">
        <span v-for="(file, idx) in attachedFiles" :key="file.name + idx" class="file-tag">
          📎 {{ file.name }} <span class="remove" @click="removeFile(idx)">×</span>
        </span>
      </div>

      <NInput
        ref="inputRef"
        v-model:value="inputValue"
        type="textarea"
        :rows="1"
        placeholder="输入消息... (Shift+Enter 换行)"
        :autosize="{ minRows: 1, maxRows: 4 }"
        @keydown="handleKeyDown"
        class="chat-input"
        :disabled="chatStore.isStreaming"
      />
      
      <NButton
        type="primary"
        circle
        size="medium"
        :loading="isSending || chatStore.isStreaming"
        :disabled="(!inputValue.trim() && attachedFiles.length === 0)"
        @click="handleSend"
        class="send-btn"
      >
        <template #icon><NIcon><Send /></NIcon></template>
      </NButton>
    </div>
  </div>
</template>

<style scoped>
.input-area { padding: 16px; background: rgba(24, 24, 24, 0.95); backdrop-filter: blur(10px); border-top: 1px solid #333; }
.input-container { max-width: 800px; margin: 0 auto; display: flex; align-items: flex-end; gap: 12px; background: #2c2c2e; padding: 8px 12px; border-radius: 12px; border: 1px solid #444; position: relative; }
.hidden-file-input { display: none; }
.attached-tags { position: absolute; top: -32px; left: 52px; display: flex; flex-wrap: wrap; gap: 6px; max-width: calc(100% - 120px); z-index: 5; }
.file-tag { font-size: 12px; background: #444; padding: 2px 8px; border-radius: 4px; color: #eee; display: flex; align-items: center; gap: 4px; }
.file-tag .remove { cursor: pointer; color: #ff4d4f; font-weight: bold; margin-left: 4px; }
.chat-input { flex: 1; }
.chat-input :deep(.n-input-wrapper) { background: transparent !important; color: #eee; }
.chat-input :deep(textarea) { background: transparent !important; color: #eee; resize: none; }
.chat-input :deep(textarea)::placeholder { color: #888; opacity: 1; }
.upload-btn { color: #888; padding: 4px; flex-shrink: 0; }
.upload-btn:hover { color: #fff; }
.send-btn { flex-shrink: 0; }
</style>