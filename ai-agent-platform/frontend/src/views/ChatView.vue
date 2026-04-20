<!-- frontend/src/views/ChatView.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import ConversationOutline from '@/components/chat/ConversationOutline.vue'
import MessageItem from '@/components/chat/MessageItem.vue'
import { onMounted } from 'vue'

const chatStore = useChatStore()

// 注入测试数据，触发大纲与消息渲染
onMounted(() => {
  chatStore.addMessage({ role: 'user', content: '请帮我分析一下这份劳动合同的风险点，特别是关于试用期的部分。', files: [], timestamp: Date.now() - 120000 })
  chatStore.addMessage({ role: 'assistant', content: '收到，正在为您分析劳动合同中的常见风险条款...\n\n1. **试用期规定**：需注意试用期长度是否符合合同期限要求（如1年合同试用期不得超过2个月）。\n2. **竞业限制**：检查是否约定了合理的经济补偿。\n3. **违约金条款**：除专项培训和竞业限制外，企业不得随意约定违约金。', timestamp: Date.now() - 60000 })
  chatStore.addMessage({ role: 'user', content: '这份文件里还提到了保密协议，具体怎么理解？', files: ['保密协议_v2.pdf'], timestamp: Date.now() })
})
</script>

<template>
  <div class="chat-layout">
    <main class="chat-main">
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
    <ConversationOutline />
  </div>
</template>

<style scoped>
.chat-layout { display: flex; height: 100%; width: 100%; position: relative; }
.chat-main { flex: 1; overflow-y: auto; padding: 40px 80px 40px 40px; }
.message-list { max-width: 800px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
</style>