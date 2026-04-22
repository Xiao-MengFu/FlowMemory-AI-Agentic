<!-- frontend/src/views/ChatView.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ChatCanvas from '@/components/chat/ChatCanvas.vue'
import { onMounted } from 'vue'

const chatStore = useChatStore()

// 注入测试数据（仅开发环境，生产环境可移除）
onMounted(() => {
  // 如果已有消息则不重复注入
  if (chatStore.messages.length === 0) {
    chatStore.addMessage({ 
      role: 'user', 
      content: '请帮我分析一下这份劳动合同的风险点，特别是关于试用期的部分。', 
      files: [], 
      timestamp: Date.now() - 120000 
    })
    chatStore.addMessage({ 
      role: 'assistant', 
      content: '收到，正在为您分析劳动合同中的常见风险条款...\n\n1. **试用期规定**：需注意试用期长度是否符合合同期限要求（如1年合同试用期不得超过2个月）。\n2. **竞业限制**：检查是否约定了合理的经济补偿。\n3. **违约金条款**：除专项培训和竞业限制外，企业不得随意约定违约金。', 
      timestamp: Date.now() - 60000 
    })
    chatStore.addMessage({ 
      role: 'user', 
      content: '这份文件里还提到了保密协议，具体怎么理解？', 
      files: ['保密协议_v2.pdf'], 
      timestamp: Date.now() 
    })
  }
})
</script>

<template>
  <!-- ChatCanvas 已包含完整布局：Header + MessageList + InputArea + Outline -->
  <ChatCanvas />
</template>

<style scoped>
/* 如果需要全局样式，可在此添加 */
</style>