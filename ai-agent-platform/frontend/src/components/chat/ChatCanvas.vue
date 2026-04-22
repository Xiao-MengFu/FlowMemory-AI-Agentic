<!-- frontend/src/components/chat/ChatCanvas.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ConversationOutline from './ConversationOutline.vue'
import MessageItem from './MessageItem.vue'
import BranchSwitcher from './BranchSwitcher.vue'
import InputArea from './InputArea.vue'
import { nextTick, onUpdated, ref, watch } from 'vue'
import RecycleBinDrawer from './RecycleBinDrawer.vue'
import { NButton, NIcon } from 'naive-ui'
import { TrashOutline } from '@vicons/ionicons5'

const showRecycleBin = ref(false)
const chatStore = useChatStore()
const messageListRef = ref<HTMLElement | null>(null)

// 自动滚动到底部
const scrollToBottom = () => {
  if (messageListRef.value) {
    messageListRef.value.scrollTop = messageListRef.value.scrollHeight
  }
}

// 监听消息变化自动滚动
watch(
  () => chatStore.messages.value?.length,
  () => {
    nextTick(scrollToBottom)
  }
)
</script>

<template>
  <div class="chat-canvas">
    <!-- 顶部：分支切换器 -->
    <header class="canvas-header">
      <BranchSwitcher />
    </header>

    <!-- 中部：消息列表 -->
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

    <!-- 底部：输入区域 -->
    <footer class="canvas-footer">
      <div class="footer-toolbar">
        <!-- 回收站入口按钮 -->
        <n-button text size="small" @click="showRecycleBin = true" title="回收站">
          <template #icon>
            <n-icon><TrashOutline /></n-icon>
          </template>
          回收站
        </n-button>
      </div>
      <InputArea />
    </footer>

    <!-- 右侧：对话大纲 -->
    <ConversationOutline />
    <!-- 回收站抽屉 -->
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
  padding: 20px 80px 20px 20px; /* 右侧留白给大纲 */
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
  min-height: 80px;  /* 给输入框预留空间 */
  border-top: 1px solid #333;
}

/* 滚动条样式 */
.canvas-main::-webkit-scrollbar {
  width: 6px;
}
.canvas-main::-webkit-scrollbar-thumb {
  background: #444;
  border-radius: 3px;
}

.footer-toolbar {
  display: flex;
  justify-content: flex-end;
  padding: 4px 16px;
  background: rgba(24, 24, 24, 0.5);
  border-bottom: 1px solid #333;
}

.canvas-footer {
  flex-shrink: 0;
  z-index: 10;
  background: rgba(24, 24, 24, 0.95);
  min-height: 80px;
  border-top: 1px solid #333;
}
</style>