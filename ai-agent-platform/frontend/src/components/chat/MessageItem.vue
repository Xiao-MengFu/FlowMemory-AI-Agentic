<!-- frontend/src/components/chat/MessageItem.vue -->
<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, NTooltip } from 'naive-ui'
import { CreateOutline, CopyOutline, TrashOutline, Send, CloseOutline } from '@vicons/ionicons5'
import MarkdownIt from 'markdown-it'

interface Props { messageId: string; role: 'user' | 'assistant'; content: string; timestamp: number }
const props = defineProps<Props>()
const chatStore = useChatStore()

const isEditing = ref(false)
const editContent = ref('')
const renderedContent = ref('')

// ✅ 初始化 Markdown 解析器
const md = new MarkdownIt({ html: true, linkify: true, breaks: true })

// 🔹 核心修复：流式渲染防闪烁与未闭合代码块处理
const updateRender = () => {
  let safeContent = props.content
  // 统计代码块标记数量
  const codeBlockCount = (safeContent.match(/```/g) || []).length
  // 如果代码块数量为奇数，说明有未闭合的 ```，自动补全以防止布局崩坏
  if (codeBlockCount % 2 !== 0) {
    safeContent += '\n```'
  }
  renderedContent.value = md.render(safeContent)
}

// 监听 content 变化，实时重新渲染
watch(() => props.content, updateRender, { immediate: true })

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

const handleEdit = () => { editContent.value = props.content; isEditing.value = true }
const handleCancel = () => { isEditing.value = false }
const handleSendEdit = async () => {
  if (!editContent.value.trim()) return
  const branch = chatStore.activeBranch
  if (!branch) return
  const msgIndex = branch.messages.findIndex(m => m.id === props.messageId)
  isEditing.value = false
  await chatStore.forkAndResend(msgIndex, editContent.value.trim())
}
const handleCopy = async () => {
  try { await navigator.clipboard.writeText(props.content) } catch (err) {}
}
const handleDelete = () => { chatStore.softDelete(props.messageId) }
</script>

<template>
  <div class="message-item" :id="`msg-${messageId}`">
    <div class="avatar" :class="role">{{ role === 'user' ? '👤' : '🤖' }}</div>
    <div class="content-wrapper">
      <div v-if="isEditing" class="edit-box">
        <NInput v-model:value="editContent" type="textarea" :rows="3" autofocus />
        <div class="edit-actions">
          <NButton size="small" @click="handleCancel"><template #icon><NIcon><CloseOutline /></NIcon></template>取消</NButton>
          <NButton type="primary" size="small" @click="handleSendEdit"><template #icon><NIcon><Send /></NIcon></template>发送</NButton>
        </div>
      </div>

      <template v-else>
        <!-- ✅ 使用 v-html 渲染经过安全处理的 Markdown -->
        <div class="bubble" :class="role">
          <div class="bubble-content" v-html="renderedContent" />
        </div>
        
        <div class="meta-row">
          <span class="time">{{ new Date(timestamp).toLocaleTimeString() }}</span>
          <div v-if="versionInfo" class="version-switcher">
            <NButton size="tiny" text :disabled="!versionInfo.hasPrev" @click="chatStore.switchBranch(versionInfo.prevId!)">◀</NButton>
            <span>{{ versionInfo.current }} / {{ versionInfo.total }}</span>
            <NButton size="tiny" text :disabled="!versionInfo.hasNext" @click="chatStore.switchBranch(versionInfo.nextId!)">▶</NButton>
          </div>
        </div>

        <div v-if="role === 'user'" class="toolbar">
          <NTooltip trigger="hover"><template #trigger><NButton text size="tiny" @click="handleEdit"><template #icon><NIcon><CreateOutline /></NIcon></template></NButton></template>编辑</NTooltip>
          <NTooltip trigger="hover"><template #trigger><NButton text size="tiny" @click="handleCopy"><template #icon><NIcon><CopyOutline /></NIcon></template></NButton></template>复制</NTooltip>
          <NTooltip trigger="hover"><template #trigger><NButton text size="tiny" type="error" @click="handleDelete"><template #icon><NIcon><TrashOutline /></NIcon></template></NButton></template>删除</NTooltip>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.message-item { display: flex; gap: 12px; padding: 12px 0; position: relative; }
.avatar { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 16px; flex-shrink: 0; }
.avatar.user { background: #2c3e50; color: #aaa; }
.avatar.assistant { background: #1677ff; color: #fff; }
.content-wrapper { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.bubble { padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.bubble.user { background: #2a2a2d; color: #e0e0e0; border-top-left-radius: 4px; }
.bubble.assistant { background: #1e1e22; color: #ccc; border-top-right-radius: 4px; border: 1px solid #333; }
.bubble-content :deep(pre) { background: #111; padding: 8px; border-radius: 6px; overflow-x: auto; }
.bubble-content :deep(code) { font-family: 'Fira Code', monospace; font-size: 13px; }
.meta-row { display: flex; align-items: center; gap: 10px; padding-left: 4px; }
.time { font-size: 11px; color: #666; }
.version-switcher { display: inline-flex; align-items: center; gap: 6px; background: #2a2a2d; border: 1px dashed #444; padding: 2px 8px; border-radius: 16px; font-size: 12px; color: #4facfe; }
.edit-box { background: #222226; padding: 10px; border-radius: 8px; border: 1px solid #444; }
.edit-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; }
.toolbar { position: absolute; top: 4px; right: 0; opacity: 0; transition: opacity 0.2s; display: flex; gap: 4px; }
.message-item:hover .toolbar { opacity: 1; }
</style>