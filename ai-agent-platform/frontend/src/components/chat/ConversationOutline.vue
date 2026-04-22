<!-- frontend/src/components/chat/ConversationOutline.vue -->
<script setup lang="ts">
import { useChatStore, type OutlineNode } from '@/stores/chatStore'
import { NPopover, NButton } from 'naive-ui'
import { List as ListIcon } from '@vicons/ionicons5'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

const chatStore = useChatStore()

// 当前高亮的大纲节点 ID
const activeNodeId = ref<string>('')

// 滚动监听器
const observer = ref<IntersectionObserver | null>(null)

// 计算属性：过滤掉空的大纲（如果没有用户消息）
const hasOutline = computed(() => chatStore.outlineNodes.length > 0)

// 监听大纲数据变化，重新绑定观察者
watch(
  () => chatStore.outlineNodes.length,
  () => {
    updateObservation()
  }
)

// 初始化 IntersectionObserver
onMounted(() => {
  const options = {
    root: null, // 视口
    rootMargin: '0px',
    threshold: 0.5 // 元素 50% 可见时触发
  }

  observer.value = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        // 提取 ID (格式: msg-uuid)
        const msgId = entry.target.id.replace('msg-', '')
        activeNodeId.value = msgId
      }
    })
  }, options)

  updateObservation()
})

onUnmounted(() => {
  observer.value?.disconnect()
})

// 更新观察目标
const updateObservation = () => {
  if (!observer.value) return
  
  // 先断开旧连接
  observer.value.disconnect()
  
  // 重新观察所有大纲对应的 DOM 节点
  chatStore.outlineNodes.forEach((node) => {
    const el = document.getElementById(`msg-${node.id}`)
    if (el) {
      observer.value?.observe(el)
    }
  })
}

// 处理点击跳转
const handleNodeClick = (nodeId: string) => {
  chatStore.scrollToMessage(nodeId)
  activeNodeId.value = nodeId
}
</script>

<template>
  <div class="outline-panel" v-if="hasOutline">
    <div class="outline-header">
      <n-icon :component="ListIcon" size="18" />
      <span class="title">对话大纲</span>
    </div>
    
    <div class="outline-list">
      <div
        v-for="node in chatStore.outlineNodes"
        :key="node.id"
        class="outline-item"
        :class="{ active: activeNodeId === node.id }"
        @click="handleNodeClick(node.id)"
      >
        <!-- Hover 预览完整 Prompt -->
        <n-popover trigger="hover" placement="left" :width="300">
          <template #trigger>
            <span class="summary-text">{{ node.summary }}</span>
          </template>
          <div class="popover-content">
            <div class="label">完整 Prompt:</div>
            <pre class="preview-text">{{ node.fullText || node.summary }}</pre>
          </div>
        </n-popover>
      </div>
    </div>
  </div>
</template>

<style scoped>
.outline-panel {
  position: fixed;
  right: 20px;
  top: 80px;
  /* ✅ 修复：增加底部间距，防止与 Footer 输入区重叠 */
  bottom: 120px; 
  width: 240px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  z-index: 100;
  transition: all 0.3s ease;
}

.outline-header {
  padding: 12px 16px;
  border-bottom: 1px solid #eee;
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #333;
}

.outline-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

/* 隐藏滚动条但保留功能 */
.outline-list::-webkit-scrollbar {
  width: 4px;
}
.outline-list::-webkit-scrollbar-thumb {
  background: #ccc;
  border-radius: 2px;
}

.outline-item {
  padding: 8px 12px;
  margin-bottom: 4px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  color: #666;
  transition: all 0.2s;
  border-left: 3px solid transparent;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.outline-item:hover {
  background: #f0f0f0;
  color: #333;
}

/* 激活状态 */
.outline-item.active {
  background: #e6f4ff;
  color: #1677ff;
  border-left-color: #1677ff;
  font-weight: 500;
}

.summary-text {
  display: block;
}

.popover-content {
  max-height: 200px;
  overflow-y: auto;
}

.label {
  font-weight: bold;
  margin-bottom: 4px;
  color: #333;
}

.preview-text {
  font-family: monospace;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 0;
  font-size: 12px;
  color: #555;
  background: #f9f9f9;
  padding: 8px;
  border-radius: 4px;
}

/* 移动端适配：隐藏大纲 */
@media (max-width: 768px) {
  .outline-panel {
    display: none;
  }
}
</style>