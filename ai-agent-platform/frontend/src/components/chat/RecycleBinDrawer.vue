<!-- frontend/src/components/chat/RecycleBinDrawer.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NList, NListItem, NButton, NTime, NEmpty } from 'naive-ui'
import { RefreshOutline, TrashOutline } from '@vicons/ionicons5'
import { computed } from 'vue'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ (e: 'update:show', val: boolean): void }>()

const chatStore = useChatStore()
// ✅ 修复：直接使用 Store 的 recoverableItems
const recoverableItems = computed(() => chatStore.recoverableItems)

const visible = computed({
  get: () => props.show,
  set: (val) => emit('update:show', val)
})

const handleRestore = (idx: number) => chatStore.restoreFromRecycle(idx)
const handlePermanentDelete = (idx: number) => chatStore.recycleBin.splice(idx, 1)
</script>

<template>
  <n-drawer v-model:show="visible" width="360" placement="right">
    <n-drawer-content title="回收站" closable>
      <n-empty v-if="recoverableItems.length === 0" description="空空如也" />
      <n-list v-else hoverable>
        <n-list-item v-for="(item, idx) in recoverableItems" :key="idx">
          <div class="recycle-item">
            <div class="item-header">
              <span>{{ item.message.role === 'user' ? '👤' : '🤖' }}</span>
              <n-time :time="item.deletedAt" type="relative" />
            </div>
            <div class="item-content">{{ item.message.content.slice(0, 50) }}...</div>
            <div class="item-actions">
              <n-button size="small" @click="handleRestore(idx)"><template #icon><n-icon><RefreshOutline /></n-icon></template>恢复</n-button>
              <n-button size="small" type="error" @click="handlePermanentDelete(idx)"><template #icon><n-icon><TrashOutline /></n-icon></template>彻底删除</n-button>
            </div>
          </div>
        </n-list-item>
      </n-list>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.recycle-item { display: flex; flex-direction: column; gap: 6px; }
.item-header { display: flex; justify-content: space-between; font-size: 12px; color: #888; }
.item-content { font-size: 14px; color: #ccc; }
.item-actions { display: flex; gap: 8px; }
</style>