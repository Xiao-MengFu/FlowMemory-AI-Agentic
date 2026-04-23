<!-- frontend/src/components/chat/MessageItem.vue -->
<script setup lang="ts">
import { ref, computed } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, NTooltip } from 'naive-ui'
import { CreateOutline, CopyOutline, TrashOutline, Send, CloseOutline } from '@vicons/ionicons5'
import MarkdownIt from 'markdown-it'

interface Props { 
  messageId: string
  role: 'user' | 'assistant'
  content: string
  timestamp: number
}

const props = defineProps<Props>()
const chatStore = useChatStore()

const isEditing = ref(false)
const editContent = ref('')
const showCopyToast = ref(false)

const md = new MarkdownIt({ html: true, linkify: true })
const renderedContent = computed(() => md.render(props.content))

// 版本计算逻辑
const versionInfo = computed(() => {
  if (props.role !== 'user') return null
  const branch = chatStore.activeBranch
  if (!branch) return null
  const msgIndex = branch.messages.findIndex(m => m.id === props.messageId)
  if (msgIndex === -1) return null

  const siblings = Array.from(chatStore.branches.values()).filter(b => {
    const isSameRoot = b.divergeAtIndex === null && msgIndex === 0
    const isDivergedHere = b.divergeAtIndex === msgIndex
    return (isSameRoot || isDivergedHere) && (b.id === branch.id || b.parentBranchId === branch.id || branch.parentBranchId === b.id)
  }).sort((a, b) => a.version - b.version)

  if (siblings.length <= 1) return null
  const currentIndex = siblings.findIndex(b => b.id === branch.id)
  return { 
    current: currentIndex + 1, 
    total: siblings.length, 
    hasPrev: currentIndex > 0, 
    hasNext: currentIndex < siblings.length - 1, 
    prevId: siblings[currentIndex - 1]?.id, 
    nextId: siblings[currentIndex + 1]?.id 
  }
})

const handleEdit = () => { 
  editContent.value = props.content
  isEditing.value = true 
}

const handleCancel = () => { 
  isEditing.value = false 
}

// 编辑后发送（创建分支）
const handleSendEdit = async () => {
  if (!editContent.value.trim()) return
  const branch = chatStore.activeBranch
  if (!branch) return
  const msgIndex = branch.messages.findIndex(m => m.id === props.messageId)
  isEditing.value = false
  await chatStore.forkAndResend(msgIndex, editContent.value.trim())
}

// 复制功能
const handleCopy = async () => {
  try {
    await navigator.clipboard.writeText(props.content)
    showCopyToast.value = true
    setTimeout(() => showCopyToast.value = false, 2000)
  } catch (err) {
    console.error('复制失败:', err)
  }
}

// 删除功能
const handleDelete = () => {
  if (confirm('确定要删除这条消息吗？')) {
    chatStore.softDelete(props.messageId)
  }
}
</script>

<template>
  <div class="message-item" :id="`msg-${messageId}`">
    <div class="avatar" :class="role">
      {{ role === 'user' ? '👤' : '🤖' }}
    </div>
    
    <div class="content-wrapper">
      <!-- 编辑模式 -->
      <div v-if="isEditing" class="edit-box">
        <NInput 
          v-model:value="editContent" 
          type="textarea" 
          :rows="3" 
          autofocus
          placeholder="请输入修改后的内容..."
        />
        <div class="edit-actions">
          <NButton size="small" @click="handleCancel">
            <template #icon>
              <NIcon><CloseOutline /></NIcon>
            </template>
            取消
          </NButton>
          <NButton type="primary" size="small" @click="handleSendEdit">
            <template #icon>
              <NIcon><Send /></NIcon>
            </template>
            发送
          </NButton>
        </div>
      </div>

      <!-- 显示模式 -->
      <template v-else>
        <div class="bubble" :class="role">
          <div class="bubble-content" v-html="renderedContent" />
        </div>
        
        <!-- 时间和版本信息 -->
        <div class="meta-row">
          <span class="time">{{ new Date(timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }}</span>
          
          <!-- 版本切换器 -->
          <div v-if="versionInfo" class="version-switcher">
            <NButton 
              size="tiny" 
              text 
              :disabled="!versionInfo.hasPrev" 
              @click="chatStore.switchBranch(versionInfo.prevId!)"
            >
              ◀
            </NButton>
            <span>{{ versionInfo.current }} / {{ versionInfo.total }}</span>
            <NButton 
              size="tiny" 
              text 
              :disabled="!versionInfo.hasNext" 
              @click="chatStore.switchBranch(versionInfo.nextId!)"
            >
              ▶
            </NButton>
          </div>
        </div>

        <!-- 工具栏（仅用户消息显示）-->
        <div v-if="role === 'user'" class="toolbar">
          <NTooltip trigger="hover" placement="top">
            <template #trigger>
              <NButton 
                text 
                size="tiny" 
                @click="handleEdit"
                class="toolbar-btn"
              >
                <template #icon>
                  <NIcon :component="CreateOutline" />
                </template>
              </NButton>
            </template>
            编辑
          </NTooltip>
          
          <NTooltip trigger="hover" placement="top">
            <template #trigger>
              <NButton 
                text 
                size="tiny" 
                @click="handleCopy"
                class="toolbar-btn"
              >
                <template #icon>
                  <NIcon :component="CopyOutline" />
                </template>
              </NButton>
            </template>
            {{ showCopyToast ? '已复制' : '复制' }}
          </NTooltip>
          
          <NTooltip trigger="hover" placement="top">
            <template #trigger>
              <NButton 
                text 
                size="tiny" 
                type="error"
                @click="handleDelete"
                class="toolbar-btn"
              >
                <template #icon>
                  <NIcon :component="TrashOutline" />
                </template>
              </NButton>
            </template>
            删除
          </NTooltip>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.message-item { 
  display: flex; 
  gap: 12px; 
  padding: 12px 0;
  position: relative;
}

.avatar { 
  width: 32px; 
  height: 32px; 
  border-radius: 50%; 
  display: flex; 
  align-items: center; 
  justify-content: center; 
  font-size: 16px;
  flex-shrink: 0;
}

.avatar.user { 
  background: #2c3e50;
  color: #aaa;
}

.avatar.assistant { 
  background: #1677ff;
  color: #fff;
}

.content-wrapper { 
  flex: 1; 
  min-width: 0;
  display: flex; 
  flex-direction: column; 
  gap: 6px; 
}

.bubble { 
  padding: 10px 14px; 
  border-radius: 12px; 
  font-size: 14px; 
  line-height: 1.6; 
  white-space: pre-wrap; 
  word-break: break-word;
}

.bubble.user { 
  background: #2a2a2d; 
  color: #e0e0e0;
  border-top-left-radius: 4px;
}

.bubble.assistant { 
  background: #1e1e22; 
  color: #ccc;
  border-top-right-radius: 4px;
  border: 1px solid #333;
}

.meta-row { 
  display: flex; 
  align-items: center; 
  gap: 10px; 
  padding-left: 4px; 
}

.time { 
  font-size: 11px; 
  color: #666; 
}

/* 版本切换器 */
.version-switcher {
  display: inline-flex; 
  align-items: center; 
  gap: 6px;
  background: #2a2a2d; 
  border: 1px dashed #444; 
  padding: 2px 8px; 
  border-radius: 16px;
  font-size: 12px; 
  color: #4facfe;
}

.version-switcher .n-button { 
  background: none; 
  border: none; 
  color: #888; 
  padding: 0 4px; 
}

.version-switcher .n-button:hover:not(:disabled) { 
  color: #fff; 
}

.version-switcher .n-button:disabled { 
  color: #444; 
  cursor: not-allowed; 
}

/* 编辑框 */
.edit-box { 
  background: #222226; 
  padding: 10px; 
  border-radius: 8px; 
  border: 1px solid #444; 
}

.edit-actions { 
  display: flex; 
  justify-content: flex-end; 
  gap: 8px; 
  margin-top: 8px; 
}

/* 工具栏 */
.toolbar { 
  position: absolute; 
  top: 8px; 
  right: 8px; 
  opacity: 0; 
  transition: opacity 0.2s;
  display: flex; 
  gap: 4px;
  background: rgba(30, 30, 34, 0.9);
  padding: 4px;
  border-radius: 6px;
  border: 1px solid #333;
}

.message-item:hover .toolbar { 
  opacity: 1; 
}

.toolbar-btn {
  color: #888;
  transition: all 0.2s;
}

.toolbar-btn:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.1);
}

.toolbar-btn[type="error"]:hover {
  background: rgba(255, 77, 79, 0.2);
  color: #ff4d4f;
}

/* 复制提示 */
.copy-toast {
  position: fixed;
  bottom: 100px;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(0, 0, 0, 0.8);
  color: #fff;
  padding: 8px 16px;
  border-radius: 4px;
  font-size: 12px;
  z-index: 1000;
}
</style>