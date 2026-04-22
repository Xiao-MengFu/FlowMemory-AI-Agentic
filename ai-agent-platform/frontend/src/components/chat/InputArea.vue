<!-- frontend/src/components/chat/InputArea.vue -->
<script setup lang="ts">
import { ref } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, NUpload, NTooltip, useMessage, type UploadFileInfo } from 'naive-ui'
import { Send, PaperPlane } from '@vicons/ionicons5'
console.log('✅ InputArea 组件已加载')

const chatStore = useChatStore()
const message = useMessage()

const inputValue = ref('')
const isSending = ref(false)
const attachedFiles = ref<UploadFileInfo[]>([])

// Naive UI 上传配置（仅预览不自动提交）
const uploadProps = {
  accept: '.png,.jpg,.jpeg,.gif,.webp,.txt,.md,.csv',
  multiple: true,
  max: 5,
  showFileList: true,
  customRequest: () => true, // 拦截默认请求，改为手动提交
  onFinish: ({ file }: { file: UploadFileInfo }) => {
    attachedFiles.value.push(file)
    return file
  }
}

// 构建 FormData 并调用流式接口
const handleSend = async () => {
  if (!inputValue.value.trim() && attachedFiles.value.length === 0) return
  if (isSending.value || chatStore.isStreaming) return

  isSending.value = true
  const textContent = inputValue.value.trim()

  try {
    const formData = new FormData()
    formData.append('agent_id', '1') // 🔧 替换为实际选择的 Agent ID
    formData.append('message', textContent)

    // 附加多模态文件
    for (const file of attachedFiles.value) {
      if (file.file) formData.append('files', file.file)
    }

    // 调用 Pinia Store 真实流式接口
    await chatStore.handleStreamChat(formData)
  } catch (error: any) {
    message.error(`发送失败: ${error.message || '未知错误'}`)
    // 若失败，清空临时附件以防数据丢失
    chatStore.addMessage({
      role: 'assistant',
      content: `⚠️ 请求失败: ${error.message}`,
      timestamp: Date.now()
    })
  } finally {
    isSending.value = false
    inputValue.value = ''
    attachedFiles.value = []
  }
}

const handleKeyDown = (e: KeyboardEvent) => {
  // Ctrl+Enter 或 Cmd+Enter 发送，Shift+Enter 换行
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    handleSend()
  }
}
</script>

<template>
  <div class="input-area">
    <div class="input-container">
      <!-- 文件上传区域 -->
      <n-upload
        v-bind="uploadProps"
        :show-file-list="false"
        @update:file-list="attachedFiles = $event"
      >
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-button text size="large" class="upload-btn">
              <template #icon><n-icon><PaperPlane /></n-icon></template>
            </n-button>
          </template>
          上传附件 (图片/文本)
        </n-tooltip>
      </n-upload>

      <!-- 已选文件标签展示 -->
      <div v-if="attachedFiles.length > 0" class="attached-tags">
        <span v-for="f in attachedFiles" :key="f.id" class="file-tag">
          📎 {{ f.name }}
          <span class="remove" @click="attachedFiles = attachedFiles.filter(x => x.id !== f.id)">×</span>
        </span>
      </div>

      <!-- 多行文本输入 -->
      <n-input
        v-model:value="inputValue"
        type="textarea"
        :rows="1"
        placeholder="输入消息... (Shift+Enter 换行, Ctrl+Enter 发送)"
        :autosize="{ minRows: 1, maxRows: 4 }"
        @keydown="handleKeyDown"
        class="chat-input"
        :disabled="isSending || chatStore.isStreaming"
      />
      
      <n-button
        type="primary"
        circle
        size="medium"
        :loading="isSending || chatStore.isStreaming"
        :disabled="(!inputValue.trim() && attachedFiles.length === 0) || isSending || chatStore.isStreaming"
        @click="handleSend"
      >
        <template #icon>
          <n-icon><Send /></n-icon>
        </template>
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
  position: relative;
}

.attached-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  position: absolute;
  top: -30px;
  left: 12px;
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
}

.file-tag .remove {
  cursor: pointer;
  color: #ff4d4f;
  font-weight: bold;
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
.upload-btn { color: #888; padding: 4px; }
.upload-btn:hover { color: #fff; }
</style>