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

// 处理文件选择
const handleFileSelect = (event: Event) => {
  const input = event.target as HTMLInputElement
  if (input.files && input.files.length > 0) {
    attachedFiles.value = Array.from(input.files)
  }
}

// 移除文件
const removeFile = (idx: number) => {
  attachedFiles.value.splice(idx, 1)
}

// 触发文件选择
const triggerFileSelect = () => {
  fileInputRef.value?.click()
}

// 发送消息
const handleSend = async () => {
  if (!inputValue.value.trim() && attachedFiles.value.length === 0) return
  if (isSending.value || chatStore.isStreaming) return

  console.log('📤 发送消息:', inputValue.value)
  
  const content = inputValue.value.trim()
  
  try {
    isSending.value = true
    
    // 1. 添加用户消息到 store
    chatStore.addMessage({
      role: 'user',
      content: content,
      files: attachedFiles.value.map(f => f.name),
      timestamp: Date.now()
    })
    
    // 2. 清空输入框和文件
    inputValue.value = ''
    attachedFiles.value = []
    if (fileInputRef.value) {
      fileInputRef.value.value = ''
    }
    
    // ✅ 修复：等待 DOM 更新后，强制重置输入框高度
    await nextTick()
    if (inputRef.value) {
      // 触发 Naive UI Input 组件的内部重置逻辑
      const textarea = inputRef.value.$el?.querySelector('textarea')
      if (textarea) {
        textarea.style.height = 'auto'
      }
    }
    
    // 3. 模拟助手回复（后续对接真实 API）
    setTimeout(() => {
      chatStore.addMessage({
        role: 'assistant',
        content: `✅ 收到你的消息：${content}\n\n（这是模拟回复，后端对接后会显示真实 AI 响应）`,
        timestamp: Date.now()
      })
      isSending.value = false
    }, 1000)
    
  } catch (error) {
    console.error('发送失败:', error)
    message.error('发送失败，请重试')
    isSending.value = false
  }
}

// 处理键盘事件
const handleKeyDown = (e: KeyboardEvent) => {
  // Enter 发送，Shift+Enter 换行
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

// ✅ 修复：输入框内容变化时，确保 placeholder 正常显示
const handleInputUpdate = (value: string) => {
  inputValue.value = value
}
</script>

<template>
  <div class="input-area">
    <div class="input-container">
      <!-- 隐藏的文件输入 -->
      <input
        ref="fileInputRef"
        type="file"
        multiple
        accept=".png,.jpg,.jpeg,.gif,.webp,.txt,.md,.csv"
        @change="handleFileSelect"
        class="hidden-file-input"
      />
      
      <!-- 上传按钮 -->
      <NButton 
        text 
        size="large" 
        @click="triggerFileSelect"
        class="upload-btn"
        title="上传附件"
      >
        <template #icon>
          <NIcon>
            <AttachOutline />
          </NIcon>
        </template>
      </NButton>

      <!-- 已选文件标签 -->
      <div v-if="attachedFiles.length > 0" class="attached-tags">
        <span 
          v-for="(file, idx) in attachedFiles" 
          :key="file.name + idx" 
          class="file-tag"
        >
          📎 {{ file.name }}
          <span class="remove" @click="removeFile(idx)">×</span>
        </span>
      </div>

      <!-- 文本输入框 -->
      <NInput
        ref="inputRef"
        v-model:value="inputValue"
        type="textarea"
        :rows="1"
        placeholder="输入消息... (Shift+Enter 换行)"
        :autosize="{ minRows: 1, maxRows: 4 }"
        @keydown="handleKeyDown"
        @update:value="handleInputUpdate"
        class="chat-input"
        :disabled="isSending || chatStore.isStreaming"
      />
      
      <NButton
        type="primary"
        circle
        size="medium"
        :loading="isSending || chatStore.isStreaming"
        :disabled="(!inputValue.trim() && attachedFiles.length === 0) || isSending || chatStore.isStreaming"
        @click="handleSend"
        class="send-btn"
      >
        <template #icon>
          <NIcon>
            <Send />
          </NIcon>
        </template>
      </NButton>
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
  position: relative;
}

.hidden-file-input {
  display: none;
}

.attached-tags {
  position: absolute;
  top: -32px;
  left: 52px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-width: calc(100% - 120px);
  z-index: 5;
}

.file-tag {
  font-size: 12px;
  background: #444;
  padding: 2px 8px;
  border-radius: 4px;
  color: #eee;
  display: flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.file-tag .remove {
  cursor: pointer;
  color: #ff4d4f;
  font-weight: bold;
  margin-left: 4px;
}

.chat-input {
  flex: 1;
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}

/* ✅ 修复：确保 placeholder 正确显示 */
.chat-input :deep(.n-input-wrapper) {
  background: transparent !important;
  color: #eee;
}

.chat-input :deep(textarea) {
  background: transparent !important;
  color: #eee;
  resize: none;
  /* 确保 placeholder 位置正确 */
  &::placeholder {
    color: #888;
    opacity: 1;
  }
}

.upload-btn {
  color: #888;
  padding: 4px;
  flex-shrink: 0;
}

.upload-btn:hover {
  color: #fff;
}

.send-btn {
  flex-shrink: 0;
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>