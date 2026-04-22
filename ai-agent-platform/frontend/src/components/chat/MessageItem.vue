<!-- frontend/src/components/chat/MessageItem.vue -->
<script setup lang="ts">
import { ref, computed } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NInput, NIcon, NTooltip } from 'naive-ui'
import { CreateOutline, CopyOutline, TrashOutline, SaveOutline, CloseOutline } from '@vicons/ionicons5'
import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'

interface Props { messageId: string; role: 'user' | 'assistant'; content: string; timestamp: number; files?: string[] }
const props = defineProps<Props>()
const chatStore = useChatStore()

const isEditing = ref(false)
const editContent = ref('')
const showCopyToast = ref(false)

const md = new MarkdownIt({
  html: true,
  linkify: true,
  highlight: (str: string, lang: string) => {
    if (lang && hljs.getLanguage(lang)) {
      try { return hljs.highlight(str, { language: lang }).value } catch (e) { /* ignore */ }
    }
    return md.utils.escapeHtml(str)
  }
})

const renderedContent = computed(() => md.render(props.content))
const formattedTime = computed(() => new Date(props.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }))

// 版本检查逻辑
const hasMultipleVersions = computed(() => {
  const branch = chatStore.activeBranch
  if (!branch || props.role !== 'user') return false
  const msgIndex = branch.messages.findIndex(m => m.id === props.messageId)
  if (msgIndex === -1) return false
  const siblings = Array.from(chatStore.branches.values())
    .filter(b => b.divergeAtIndex === msgIndex || (b.divergeAtIndex === null && msgIndex === 0))
    .filter(b => b.parentBranchId === branch.parentBranchId || b.id === branch.id)
  return siblings.length > 1
})

const versionInfo = computed(() => {
  const branch = chatStore.activeBranch
  if (!branch || props.role !== 'user') return null
  const msgIndex = branch.messages.findIndex(m => m.id === props.messageId)
  if (msgIndex === -1) return null
  const siblings = Array.from(chatStore.branches.values())
    .filter(b => b.divergeAtIndex === msgIndex || (b.divergeAtIndex === null && msgIndex === 0))
    .filter(b => b.parentBranchId === branch.parentBranchId || b.id === branch.id)
    .sort((a, b) => a.version - b.version)
  const currentIndex = siblings.findIndex(b => b.id === branch.id)
  return {
    current: currentIndex + 1, total: siblings.length,
    hasPrev: currentIndex > 0, hasNext: currentIndex < siblings.length - 1,
    prevId: siblings[currentIndex - 1]?.id, nextId: siblings[currentIndex + 1]?.id
  }
})

const handleEdit = () => { editContent.value = props.content; isEditing.value = true }
const handleSave = () => {
  if (editContent.value.trim() && props.role === 'user') {
    chatStore.updateMessage(props.messageId, editContent.value.trim())
    isEditing.value = false
  }
}
const handleCancel = () => { isEditing.value = false; editContent.value = props.content }
const handleCopy = async () => {
  try {
    await navigator.clipboard.writeText(props.content)
    showCopyToast.value = true
    setTimeout(() => showCopyToast.value = false, 2000)
  } catch {}
}
const handleDelete = () => chatStore.softDelete([props.messageId])

const switchVersion = (direction: -1 | 1) => {
  const info = versionInfo.value
  if (!info) return
  if (direction === -1 && info.hasPrev && info.prevId) chatStore.switchBranch(info.prevId)
  else if (direction === 1 && info.hasNext && info.nextId) chatStore.switchBranch(info.nextId)
}
</script>

<template>
  <div class="message-item" :id="`msg-${messageId}`">
    <div class="avatar" :class="role">{{ role === 'user' ? '👤' : '🤖' }}</div>
    <div class="content">
      <template v-if="isEditing && role === 'user'">
        <div class="edit-box">
          <n-input v-model:value="editContent" type="textarea" :rows="3" placeholder="修改提示词后将重新推理..." />
          <div class="edit-actions">
            <n-button size="small" type="primary" @click="handleSave"><template #icon><n-icon><SaveOutline /></n-icon></template> 保存</n-button>
            <n-button size="small" text @click="handleCancel">取消</n-button>
          </div>
        </div>
      </template>
      <template v-else>
        <div class="bubble" :class="role">{{ content }}</div>
        <div class="meta">{{ formattedTime }}</div>

        <!-- ✅ 恢复：悬浮工具栏（编辑/复制/删除） -->
        <div v-if="role === 'user' && !isEditing" class="toolbar">
          <n-tooltip trigger="hover"><template #trigger>
            <n-button text size="tiny" @click="handleEdit"><template #icon><n-icon><CreateOutline /></n-icon></template></n-button>
          </template>编辑</n-tooltip>
          
          <n-tooltip trigger="hover"><template #trigger>
            <n-button text size="tiny" @click="handleCopy"><template #icon><n-icon><CopyOutline /></n-icon></template></n-button>
          </template>{{ showCopyToast ? '已复制' : '复制' }}</n-tooltip>

          <n-button text size="tiny" type="error" @click="handleDelete"><template #icon><n-icon><TrashOutline /></n-icon></template></n-button>
        </div>

        <!-- ✅ 恢复：版本切换器 < n/m > -->
        <div v-if="hasMultipleVersions && versionInfo" class="version-switcher">
          <n-button size="small" text @click="switchVersion(-1)" :disabled="!versionInfo.hasPrev">◀</n-button>
          <span>{{ versionInfo.current }}/{{ versionInfo.total }}</span>
          <n-button size="small" text @click="switchVersion(1)" :disabled="!versionInfo.hasNext">▶</n-button>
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
.content { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.bubble { padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.bubble.user { background: #2a2a2d; color: #e0e0e0; border-top-left-radius: 4px; }
.bubble.assistant { background: #1e1e22; color: #ccc; border-top-right-radius: 4px; border: 1px solid #333; }
.meta { font-size: 11px; color: #666; padding-left: 4px; }

/* 深色编辑框 */
.edit-box { background: #222226; padding: 10px; border-radius: 8px; border: 1px solid #444; }
.edit-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; }
.edit-box :deep(.n-input-wrapper) { background: #1a1a1e !important; color: #e0e0e0 !important; border-color: #444 !important; }

/* 工具栏 */
.toolbar { position: absolute; top: 4px; right: 0; opacity: 0; transition: opacity 0.2s; }
.message-item:hover .toolbar { opacity: 1; }

/* 版本切换器 */
.version-switcher { display: inline-flex; align-items: center; gap: 6px; background: #2a2a2d; border: 1px dashed #444; padding: 4px 10px; border-radius: 20px; margin-top: 6px; width: fit-content; }
.version-switcher .n-button { background: none; border: none; color: #888; cursor: pointer; padding: 2px 6px; font-size: 14px; }
.version-switcher .n-button:hover:not(:disabled) { color: #4facfe; }
.version-switcher .n-button:disabled { color: #444; cursor: not-allowed; }
.version-switcher span { font-size: 12px; color: #4facfe; font-weight: bold; }
</style>