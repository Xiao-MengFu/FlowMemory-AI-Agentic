<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NList, NListItem, NButton, NIcon, NEmpty, NTime } from 'naive-ui'
import { RefreshOutline, TrashOutline } from '@vicons/ionicons5'
import { computed } from 'vue'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ (e: 'update:show', val: boolean): void }>()
const chatStore = useChatStore()

const visible = computed({ get: () => props.show, set: v => emit('update:show', v) })
const recoverableItems = computed(() => chatStore.recoverableItems)

const handleRestore = (binId: string) => chatStore.restoreFromRecycle(binId)

const handlePermanentDelete = (binId: string) => {
  const idx = chatStore.recycleBin.findIndex(i => i.id === binId)
  if (idx !== -1) chatStore.recycleBin.splice(idx, 1)
}
</script>

<template>
  <n-drawer v-model:show="visible" width="380" placement="right">
    <n-drawer-content title="🗑️ 回收站 (QA对)" closable>
      <n-empty v-if="recoverableItems.length === 0" description="回收站为空，删除的用户消息将显示在此处" />
      <n-list v-else hoverable>
        <n-list-item v-for="item in recoverableItems" :key="item.id">
          <div class="recycle-qa">
            <div class="qa-header">
              <span class="role user">👤 我</span>
              <n-time :time="item.deletedAt" type="relative" />
            </div>
            <div class="qa-block user">{{ item.userMessage.content.slice(0, 80) }}{{ item.userMessage.content.length > 80 ? '...' : '' }}</div>
            
            <div v-if="item.assistantMessage" class="qa-block assistant">
              <span class="role ai">🤖 AI:</span>
              {{ item.assistantMessage.content.slice(0, 80) }}{{ item.assistantMessage.content.length > 80 ? '...' : '' }}
            </div>

            <div class="qa-actions">
              <n-button size="small" type="primary" @click="handleRestore(item.id)">
                <template #icon><n-icon><RefreshOutline /></n-icon></template>恢复
              </n-button>
              <n-button size="small" type="error" @click="handlePermanentDelete(item.id)">
                <template #icon><n-icon><TrashOutline /></n-icon></template>彻底删除
              </n-button>
            </div>
          </div>
        </n-list-item>
      </n-list>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.recycle-qa { display: flex; flex-direction: column; gap: 6px; padding: 4px 0; }
.qa-header { display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: #666; }
.role { font-weight: bold; margin-right: 4px; opacity: 0.8; }
.role.user { color: #4facfe; } .role.ai { color: #aaa; }
.qa-block { font-size: 13px; line-height: 1.4; color: #ccc; }
.qa-block.user { padding-left: 4px; border-left: 2px solid #4facfe; }
.qa-block.assistant { padding-left: 8px; border-left: 2px solid #444; color: #999; }
.qa-actions { display: flex; gap: 8px; margin-top: 8px; }
</style>