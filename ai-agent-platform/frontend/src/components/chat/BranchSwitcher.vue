<!-- frontend/src/components/chat/BranchSwitcher.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NButton, NIcon, NBadge } from 'naive-ui'
// ✅ 导入正确的图标名称（带 Outline 后缀）
import { ArrowBackOutline, ArrowForwardOutline } from '@vicons/ionicons5'
import { RestoreOutline, TrashOutline, CloseOutline } from '@vicons/ionicons5'
import { computed } from 'vue'

const chatStore = useChatStore()

// 计算当前分支的相邻分支信息
const siblingBranches = computed(() => {
  const current = chatStore.activeBranch
  if (!current) return []
  return Array.from(chatStore.branches.values())
    .filter(b => b.parentBranchId === current.parentBranchId && b.id !== current.id)
    .sort((a, b) => a.version - b.version)
})

const hasPrev = computed(() => {
  const current = chatStore.activeBranch
  if (!current) return false
  return siblingBranches.value.some(b => b.version < current.version)
})

const hasNext = computed(() => {
  const current = chatStore.activeBranch
  if (!current) return false
  return siblingBranches.value.some(b => b.version > current.version)
})

const prevBranch = computed(() => {
  if (!hasPrev.value) return null
  const current = chatStore.activeBranch!
  return siblingBranches.value.filter(b => b.version < current.version).pop() || null
})

const nextBranch = computed(() => {
  if (!hasNext.value) return null
  const current = chatStore.activeBranch!
  return siblingBranches.value.find(b => b.version > current.version) || null
})

const handleSwitch = (branchId: string) => {
  chatStore.switchBranch(branchId)
}
</script>

<template>
  <div class="branch-switcher">
    <!-- 上一个分支按钮 -->
    <n-button
      text
      :disabled="!hasPrev"
      @click="prevBranch && handleSwitch(prevBranch.id)"
      title="上一个版本"
    >
      <template #icon>
        <n-icon><ArrowBackOutline /></n-icon>
      </template>
    </n-button>

    <!-- 分支版本标签 -->
    <n-badge :value="chatStore.branchVersionLabel" :max="99" type="info" show-zero>
      <span class="branch-title">{{ chatStore.activeBranch?.name || '对话' }}</span>
    </n-badge>

    <!-- 下一个分支按钮 -->
    <n-button
      text
      :disabled="!hasNext"
      @click="nextBranch && handleSwitch(nextBranch.id)"
      title="下一个版本"
    >
      <template #icon>
        <n-icon><ArrowForwardOutline /></n-icon>
      </template>
    </n-button>
  </div>
</template>

<style scoped>
.branch-switcher {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: rgba(30, 30, 30, 0.8);
  border-bottom: 1px solid #333;
}

.branch-title {
  font-size: 14px;
  font-weight: 500;
  color: #eee;
  margin: 0 4px;
}

.n-button {
  color: #aaa;
}
.n-button:disabled {
  color: #555;
  cursor: not-allowed;
}
.n-button:not(:disabled):hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.1);
}
</style>