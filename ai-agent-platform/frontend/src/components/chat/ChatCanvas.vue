<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ConversationOutline from './ConversationOutline.vue'
import MessageItem from './MessageItem.vue'
import InputArea from './InputArea.vue'
import RecycleBinDrawer from './RecycleBinDrawer.vue'
import { nextTick, ref, watch, computed } from 'vue'
import { NButton, NIcon } from 'naive-ui'
import { TrashOutline } from '@vicons/ionicons5'

const showRecycleBin = ref(false)
const chatStore = useChatStore()
const messageListRef = ref<HTMLElement | null>(null)

const isNearBottom = computed(() => {
  if (!messageListRef.value) return true
  const { scrollTop, scrollHeight, clientHeight } = messageListRef.value
  return scrollHeight - (scrollTop + clientHeight) < 50
})

const scrollToBottom = async () => {
  if (!messageListRef.value) return
  await nextTick()
  messageListRef.value.scrollTop = messageListRef.value.scrollHeight
}

watch(() => chatStore.messages.map(m => m.content).join(''), () => {
  if (chatStore.isStreaming && isNearBottom.value) requestAnimationFrame(scrollToBottom)
}, { flush: 'post' })

watch(() => chatStore.isStreaming, (newVal) => {
  if (!newVal && messageListRef.value) nextTick(scrollToBottom)
})
</script>

<template>
  <div class="chat-canvas">
    <header class="canvas-header">
      <span class="brand-title">AI Agent 对话</span>
    </header>

    <main class="canvas-main" ref="messageListRef">
      <div class="message-list">
        <MessageItem
          v-for="msg in chatStore.messages"
          :key="msg.id"
          :messageId="msg.id"
          :role="msg.role"
          :content="msg.content"
          :timestamp="msg.timestamp"
          :files="msg.files"
        />
      </div>
    </main>

    <footer class="canvas-footer">
      <!-- 🔹 左下角回收站按钮：确保 pointer-events 正常 -->
      <div class="footer-toolbar">
        <n-button text size="small" @click="showRecycleBin = true" class="recycle-btn-left" style="pointer-events: auto;">
          <template #icon><n-icon><TrashOutline /></n-icon></template>
          回收站
        </n-button>
      </div>
      <InputArea />
    </footer>

    <ConversationOutline />
    <!-- 🔹 正确绑定 v-model:show -->
    <RecycleBinDrawer v-model:show="showRecycleBin" />
  </div>
</template>

<style scoped>
.chat-canvas { display: flex; flex-direction: column; height: 100%; width: 100%; background: #18181c; position: relative; }
.canvas-header { height: 48px; flex-shrink: 0; z-index: 10; display: flex; align-items: center; padding: 0 16px; border-bottom: 1px solid #333; background: #1c1c20; }
.brand-title { font-size: 15px; font-weight: 600; color: #eee; }
.canvas-main { flex: 1; overflow-y: auto; padding: 20px 260px 20px 20px; scroll-behavior: smooth; }
.message-list { max-width: 800px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; padding-bottom: 20px; }
.canvas-footer { flex-shrink: 0; z-index: 10; background: rgba(24, 24, 24, 0.95); border-top: 1px solid #333; }
.canvas-main::-webkit-scrollbar { width: 6px; } 
.canvas-main::-webkit-scrollbar-thumb { background: #444; border-radius: 3px; }

/* 左下角工具栏 */
.footer-toolbar { display: flex; justify-content: flex-start; padding: 6px 16px; background: rgba(24, 24, 24, 0.5); border-bottom: 1px solid #333; }
.recycle-btn-left { color: #888; transition: color 0.2s; }
.recycle-btn-left:hover { color: #ff4d4f; }
</style>