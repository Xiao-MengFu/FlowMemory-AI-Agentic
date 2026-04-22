<!-- frontend/src/components/chat/ChatCanvas.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ConversationOutline from './ConversationOutline.vue'
import MessageItem from './MessageItem.vue'
import BranchSwitcher from './BranchSwitcher.vue'
import InputArea from './InputArea.vue'
import { nextTick, ref, watch, computed } from 'vue'
import RecycleBinDrawer from './RecycleBinDrawer.vue'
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

watch(
  () => chatStore.messages.map(m => m.content).join(''),
  () => {
    if (chatStore.isStreaming && isNearBottom.value) {
      requestAnimationFrame(scrollToBottom)
    }
  },
  { flush: 'post' }
)

watch(
  () => chatStore.isStreaming,
  (newVal) => {
    if (!newVal && messageListRef.value) {
      nextTick(scrollToBottom)
    }
  }
)
</script>

<template>
  <div class="chat-canvas">
    <header class="canvas-header">
      <BranchSwitcher />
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
      <!-- ✅ 修复：回收站按钮移至左下角 -->
      <div class="footer-toolbar">
        <n-button text size="small" @click="showRecycleBin = true" title="回收站">
          <template #icon><n-icon><TrashOutline /></n-icon></template>
          回收站
        </n-button>
      </div>
      <InputArea />
    </footer>

    <ConversationOutline />
    <RecycleBinDrawer v-model:show="showRecycleBin" />
  </div>
</template>

<style scoped>
.chat-canvas {
  display: flex;
  flex-direction: column;
  height: 100%;
  width: 100%;
  background: #18181c;
  position: relative;
}

.canvas-header {
  height: 48px;
  flex-shrink: 0;
  z-index: 10;
}

.canvas-main {
  flex: 1;
  overflow-y: auto;
  padding: 20px 20px 20px 80px;
  scroll-behavior: smooth;
}

.message-list {
  max-width: 800px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 20px;
}

.canvas-footer {
  flex-shrink: 0;
  z-index: 10;
  background: rgba(24, 24, 24, 0.95);
  min-height: 80px;
  border-top: 1px solid #333;
}

/* ✅ 修复：工具栏左对齐，不再挤到右侧 */
.footer-toolbar {
  display: flex;
  justify-content: flex-start;
  padding: 4px 16px;
  background: rgba(24, 24, 24, 0.5);
  border-bottom: 1px solid #333;
}

.canvas-main::-webkit-scrollbar { width: 6px; }
.canvas-main::-webkit-scrollbar-thumb { background: #444; border-radius: 3px; }
</style>