<!-- /frontend/src/components/chat/ConversationOutline.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NPopover, NIcon } from 'naive-ui'
import { ListOutline } from '@vicons/ionicons5'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

const chatStore = useChatStore()
const activeNodeId = ref<string>('')
const observer = ref<IntersectionObserver | null>(null)

// ✅ 修复：使用 ?. 防止初始化瞬间 undefined 报错
const hasOutline = computed(() => (chatStore.outlineNodes?.length || 0) > 0)

const updateObservation = () => {
  if (!observer.value) return
  observer.value.disconnect()
  chatStore.outlineNodes?.forEach(node => {
    const el = document.getElementById(`msg-${node.id}`)
    if (el) observer.value?.observe(el)
  })
}

watch(() => chatStore.outlineNodes?.length || 0, updateObservation)

onMounted(() => {
  observer.value = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        activeNodeId.value = entry.target.id.replace('msg-', '')
      }
    })
  }, { rootMargin: '-10% 0px -30% 0px', threshold: 0.1 })
  updateObservation()
})

onUnmounted(() => { observer.value?.disconnect() })

const handleClick = (id: string) => {
  chatStore.scrollToMessage(id)
  activeNodeId.value = id
}
</script>

<template>
  <div class="outline-panel" v-if="hasOutline">
    <div class="outline-header">
      <NIcon :component="ListOutline" />
      <span>对话大纲</span>
    </div>
    <div class="outline-list">
      <div
        v-for="node in chatStore.outlineNodes"
        :key="node.id"
        class="outline-item"
        :class="{ active: activeNodeId === node.id }"
        @click="handleClick(node.id)"
      >
        <n-popover trigger="hover" placement="right">
          <template #trigger>
            <span class="summary-text">{{ node.summary }}</span>
          </template>
          <pre class="preview-text">{{ node.summary }}</pre>
        </n-popover>
      </div>
    </div>
  </div>
</template>

<style scoped>
.outline-panel {
  position: fixed; right: 20px; top: 80px; bottom: 80px;
  width: 240px; background: #1e1e22; backdrop-filter: blur(10px);
  border-radius: 12px; border: 1px solid #333;
  display: flex; flex-direction: column; overflow: hidden; z-index: 90;
}
.outline-header { padding: 12px 16px; border-bottom: 1px solid #333; display: flex; align-items: center; gap: 8px; font-weight: 600; color: #ccc; font-size: 14px; }
.outline-list { flex: 1; overflow-y: auto; padding: 8px; }
.outline-list::-webkit-scrollbar { width: 4px; }
.outline-list::-webkit-scrollbar-thumb { background: #444; border-radius: 2px; }
.outline-item { padding: 8px 12px; margin-bottom: 4px; border-radius: 6px; cursor: pointer; font-size: 13px; color: #888; transition: all 0.2s; border-left: 3px solid transparent; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.outline-item:hover { background: #2a2a2d; color: #ddd; }
.outline-item.active { background: rgba(22, 119, 255, 0.15); color: #4facfe; border-left-color: #1677ff; font-weight: 500; }
.summary-text { display: block; }
.preview-text { font-family: monospace; white-space: pre-wrap; word-break: break-all; margin: 0; font-size: 12px; color: #aaa; background: #222; padding: 8px; border-radius: 4px; }
</style>