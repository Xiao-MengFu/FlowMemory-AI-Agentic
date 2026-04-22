<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ChatCanvas from '@/components/chat/ChatCanvas.vue'
import { onMounted, computed } from 'vue'
import { NEmpty, NIcon } from 'naive-ui'
import { SparklesOutline } from '@vicons/ionicons5'

const chatStore = useChatStore()

// 初始化默认分支
onMounted(() => {
  chatStore.initDefaultBranch()
  console.log('✅ ChatView 已加载，分支初始化完成')
})

// 检查是否为空状态
const isEmpty = computed(() => chatStore.messages.length === 0)
</script>

<template>
  <div class="chat-view-container">
    <ChatCanvas />
    
    <!-- 空状态欢迎屏 -->
    <Transition name="fade">
      <div v-if="isEmpty" class="empty-state-overlay">
        <div class="empty-content">
          <n-icon size="48" color="#888" :component="SparklesOutline" />
          <h2>欢迎使用 AI Agent 搭建平台</h2>
          <p>请在下方输入框输入消息开始对话</p>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.chat-view-container {
  position: relative;
  width: 100%;
  height: 100vh;
  background-color: #18181c;
  overflow: hidden;
}

.empty-state-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  z-index: 0;
}

.empty-content {
  text-align: center;
  opacity: 0.6;
}

.empty-content h2 {
  margin: 16px 0 8px;
  font-size: 24px;
  font-weight: 600;
  color: #e0e0e0;
}

.empty-content p {
  font-size: 14px;
  color: #888;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.5s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>