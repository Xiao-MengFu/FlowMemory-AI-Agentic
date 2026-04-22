<!-- frontend/src/components/chat/BranchSwitcher.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NButton, NIcon, NBadge, NTooltip } from 'naive-ui'
import { ArrowBackOutline, ArrowForwardOutline, RefreshOutline } from '@vicons/ionicons5'
import { computed } from 'vue'

const chatStore = useChatStore()
const current = computed(() => chatStore.activeBranch)

// 获取同级分支（共享同一父节点）
const siblings = computed(() => {
  if (!current.value?.parentBranchId) return []
  return Array.from(chatStore.branches.values())
    .filter(b => b.parentBranchId === current.value!.parentBranchId && b.id !== current.value!.id)
    .sort((a, b) => a.version - b.version)
})

const hasPrev = computed(() => siblings.value.some(b => b.version < current.value!.version))
const hasNext = computed(() => siblings.value.some(b => b.version > current.value!.version))
const prevBranch = computed(() => siblings.value.filter(b => b.version < current.value!.version).pop() || null)
const nextBranch = computed(() => siblings.value.find(b => b.version > current.value!.version) || null)
</script>

<template>
  <div class="branch-switcher">
    <n-button text size="small" :disabled="!hasPrev" @click="prevBranch && chatStore.switchBranch(prevBranch.id)" title="上一版本">
      <template #icon><n-icon><ArrowBackOutline /></n-icon></template>
    </n-button>
    
    <n-badge :value="chatStore.branchVersionLabel" :max="99" type="info" show-zero>
      <span class="branch-title">{{ current?.name || '对话' }}</span>
    </n-badge>
    
    <n-button text size="small" :disabled="!hasNext" @click="nextBranch && chatStore.switchBranch(nextBranch.id)" title="下一版本">
      <template #icon><n-icon><ArrowForwardOutline /></n-icon></template>
    </n-button>

    <n-tooltip trigger="hover" placement="bottom">
      <template #trigger>
        <n-button text size="small" @click="chatStore.createBranch(current!.id, chatStore.messages.slice(0, chatStore.messages.length - 1))" title="基于当前历史开启新分支">
          <template #icon><n-icon><RefreshOutline /></n-icon></template>
        </n-button>
      </template>
      开启平行分支
    </n-tooltip>
  </div>
</template>

<style scoped>
.branch-switcher { display: flex; align-items: center; gap: 12px; padding: 8px 16px; background: rgba(20, 20, 24, 0.8); border-bottom: 1px solid #333; }
.branch-title { font-size: 14px; font-weight: 500; color: #eee; margin: 0 4px; }
.n-button { color: #888; transition: color 0.2s; }
.n-button:disabled { color: #444; cursor: not-allowed; }
.n-button:not(:disabled):hover { color: #fff; background: rgba(255, 255, 255, 0.1); border-radius: 4px; }
</style>