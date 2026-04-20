<!-- frontend/src/components/chat/MessageItem.vue -->
<script setup lang="ts">
import { ref, computed } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NPopover, NInput, NIcon } from 'naive-ui'
import { 
  CreateOutline, 
  CopyOutline, 
  TrashOutline, 
  SaveOutline,
  CloseOutline,
  GitBranchOutline
} from '@vicons/ionicons5'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'

// Props
interface Props {
  messageId: string
  role: 'user' | 'assistant'
  content: string
  timestamp: number
  files?: string[]
}

const props = defineProps<Props>()

// Store
const chatStore = useChatStore()

// State
const isEditing = ref(false)
const editContent = ref(props.content)
const showCopyToast = ref(false)

// Markdown 渲染器
const md = new MarkdownIt({
  html: true,
  linkify: true,
  highlight: (str: string, lang: string) => {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(str, { language: lang }).value
      } catch (e) {
        console.error('Highlight error:', e)
      }
    }
    return md.utils.escapeHtml(str)
  }
})

// 计算属性
const renderedContent = computed(() => {
  return md.render(props.content)
})

const formattedTime = computed(() => {
  return new Date(props.timestamp).toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit'
  })
})

// 方法
const handleEdit = () => {
  editContent.value = props.content
  isEditing.value = true
}

const handleSave = () => {
  if (editContent.value.trim() && props.role === 'user') {
    const success = chatStore.updateMessage(props.messageId, editContent.value.trim())
    if (success) {
      isEditing.value = false
    }
  }
}

const handleCancel = () => {
  isEditing.value = false
  editContent.value = props.content
}

const handleCopy = async () => {
  try {
    await navigator.clipboard.writeText(props.content)
    showCopyToast.value = true
    setTimeout(() => {
      showCopyToast.value = false
    }, 2000)
  } catch (err) {
    console.error('Copy failed:', err)
  }
}

const handleCreateBranch = () => {
  // 创建新分支，从当前消息开始
  const branch = chatStore.activeBranch
  if (branch) {
    const messages = branch.messages.slice(
      0,
      branch.messages.findIndex(m => m.id === props.messageId) + 1
    )
    chatStore.createBranch(branch.id, messages)
  }
}

const handleDelete = () => {
  chatStore.softDelete([props.messageId])
}
</script>

<template>
  <div 
    :id="`msg-${messageId}`"
    class="message-item"
    :class="[role, { editing: isEditing }]"
  >
    <!-- 消息头像 -->
    <div class="message-avatar">
      <div class="avatar-placeholder" :class="role">
        {{ role === 'user' ? '👤' : '🤖' }}
      </div>
    </div>

    <!-- 消息内容区域 -->
    <div class="message-content">
      <!-- 编辑模式 -->
      <template v-if="isEditing && role === 'user'">
        <div class="edit-mode">
          <n-input
            v-model:value="editContent"
            type="textarea"
            :rows="3"
            placeholder="编辑你的问题..."
            @keydown.meta.enter="handleSave"
          />
          <div class="edit-actions">
            <n-button size="small" type="primary" @click="handleSave">
              <template #icon>
                <n-icon><SaveOutline /></n-icon>
              </template>
              保存
            </n-button>
            <n-button size="small" @click="handleCancel">
              <template #icon>
                <n-icon><CloseOutline /></n-icon>
              </template>
              取消
            </n-button>
          </div>
        </div>
      </template>

      <!-- 显示模式 -->
      <template v-else>
        <!-- 用户消息 -->
        <div v-if="role === 'user'" class="user-message">
          <div class="message-text">{{ content }}</div>
          <!-- 文件附件 -->
          <div v-if="files && files.length > 0" class="message-files">
            <div v-for="(file, idx) in files" :key="idx" class="file-tag">
              📎 {{ file }}
            </div>
          </div>
        </div>

        <!-- 助手消息（Markdown 渲染） -->
        <div v-else class="assistant-message">
          <div class="markdown-body" v-html="renderedContent"></div>
        </div>

        <!-- 时间戳 -->
        <div class="message-time">{{ formattedTime }}</div>
      </template>

      <!-- 悬浮工具栏（仅用户消息） -->
      <div v-if="role === 'user' && !isEditing" class="message-toolbar">
        <n-button text size="small" @click="handleEdit" title="编辑">
          <template #icon>
            <n-icon><CreateOutline /></n-icon>
          </template>
        </n-button>
        
        <n-popover trigger="hover">
          <template #trigger>
            <n-button text size="small" @click="handleCopy" title="复制">
              <template #icon>
                <n-icon><CopyOutline /></n-icon>
              </template>
            </n-button>
          </template>
          <span v-if="showCopyToast">已复制！</span>
          <span v-else>复制内容</span>
        </n-popover>

        <n-button text size="small" @click="handleCreateBranch" title="创建分支">
          <template #icon>
            <n-icon><GitBranchOutline /></n-icon>
          </template>
        </n-button>

        <n-button text size="small" @click="handleDelete" title="删除" type="error">
          <template #icon>
            <n-icon><TrashOutline /></n-icon>
          </template>
        </n-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.message-item {
  display: flex;
  gap: 12px;
  padding: 16px;
  margin-bottom: 8px;
  border-radius: 8px;
  transition: background-color 0.2s;
  position: relative;
}

.message-item:hover {
  background-color: #f9f9f9;
}

/* 高亮动画 */
.message-item.highlight {
  background-color: #e6f4ff;
  animation: highlight-pulse 2s ease-in-out;
}

@keyframes highlight-pulse {
  0%, 100% { background-color: #e6f4ff; }
  50% { background-color: #bae0ff; }
}

.message-avatar {
  flex-shrink: 0;
}

.avatar-placeholder {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  background-color: #e0e0e0;
}

.avatar-placeholder.assistant {
  background-color: #1677ff;
  color: white;
}

.message-content {
  flex: 1;
  min-width: 0;
  position: relative;
}

/* 编辑模式 */
.edit-mode {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.edit-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

/* 用户消息 */
.user-message {
  background-color: #f0f2f5;
  padding: 12px 16px;
  border-radius: 12px;
  border-top-left-radius: 4px;
}

.message-text {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.6;
}

.message-files {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.file-tag {
  background-color: #e6f4ff;
  color: #1677ff;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
}

/* 助手消息 */
.assistant-message {
  padding: 12px 16px;
  border-radius: 12px;
  border-top-right-radius: 4px;
}

.markdown-body {
  font-size: 14px;
  line-height: 1.6;
}

.markdown-body :deep(pre) {
  background-color: #f6f8fa;
  padding: 12px;
  border-radius: 6px;
  overflow-x: auto;
}

.markdown-body :deep(code) {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 13px;
}

.markdown-body :deep(p) {
  margin: 8px 0;
}

/* 时间戳 */
.message-time {
  font-size: 12px;
  color: #999;
  margin-top: 4px;
}

/* 悬浮工具栏 */
.message-toolbar {
  position: absolute;
  top: 8px;
  right: 8px;
  display: flex;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.2s;
  background-color: rgba(255, 255, 255, 0.9);
  padding: 4px;
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.message-item:hover .message-toolbar {
  opacity: 1;
}

.message-toolbar .n-button {
  color: #666;
}

.message-toolbar .n-button:hover {
  color: #1677ff;
}

.message-toolbar .n-button[type="error"]:hover {
  color: #ff4d4f;
}
</style>