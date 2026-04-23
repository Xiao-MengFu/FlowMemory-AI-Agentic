<!-- frontend/src/components/chat/ChatCanvas.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ConversationOutline from './ConversationOutline.vue'
import MessageItem from './MessageItem.vue'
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
      <div class="header-left">
        <span class="brand-title">AI Agent 对话</span>
      </div>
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
      <div class="footer-toolbar">
        <n-button text size="small" @click="showRecycleBin = true" title="回收站">
          <template #icon><n-icon><TrashOutline /></n-icon></template> 回收站
        </n-button>
      </div>
      <InputArea />
    </footer>

    <ConversationOutline />
    <RecycleBinDrawer v-model:show="showRecycleBin" />
  </div>

    <!-- 🔹 独立回收站悬浮按钮 -->
    <div class="recycle-fab" @click="showRecycleBin = true">
      <NIcon size="20" :component="TrashOutline" />
      <span>回收站</span>
    </div>
</template>

<style scoped>
.chat-canvas { display: flex; flex-direction: column; height: 100%; width: 100%; background: #18181c; position: relative; }
.canvas-header { height: 48px; flex-shrink: 0; z-index: 10; display: flex; align-items: center; padding: 0 16px; border-bottom: 1px solid #333; background: #1c1c20; }
.brand-title { font-size: 15px; font-weight: 600; color: #eee; }

/* ✅ 增加右侧 padding-right: 260px，给大纲留位置 */
.canvas-main { flex: 1; overflow-y: auto; padding: 20px 260px 20px 20px; scroll-behavior: smooth; }

.message-list { max-width: 800px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; padding-bottom: 20px; }
.canvas-footer { flex-shrink: 0; z-index: 10; background: rgba(24, 24, 24, 0.95); min-height: 80px; border-top: 1px solid #333; }
.canvas-main::-webkit-scrollbar { width: 6px; } .canvas-main::-webkit-scrollbar-thumb { background: #444; border-radius: 3px; }
.footer-toolbar { display: flex; justify-content: flex-end; padding: 4px 16px; background: rgba(24, 24, 24, 0.5); border-bottom: 1px solid #333; }
.recycle-fab {
  position: fixed;
  bottom: 24px;
  right: 24px;
  width: 56px;
  height: 56px;
  background: #2a2a2d;
  border: 1px solid #444;
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #888;
  font-size: 10px;
  gap: 2px;
  cursor: pointer;
  z-index: 100; /* 最高层级 */
  transition: all 0.2s;
  box-shadow: 0 4px 12px rgba(0,0,0,0.4);
}
.recycle-fab:hover {
  background: #333;
  color: #fff;
  transform: translateY(-2px);
}
</style>