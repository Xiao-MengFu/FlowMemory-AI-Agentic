<!-- frontend/src/components/chat/RecycleBinDrawer.vue -->
<script setup lang="ts">
import { useChatStore } from '@/stores/chatStore'
import { NDrawer, NDrawerContent, NList, NListItem, NButton, NIcon, NTime, NEmpty } from 'naive-ui'
// ✅ 修复：将不存在的 RestoreOutline 替换为 RefreshOutline
import { RefreshOutline, TrashOutline, CloseOutline } from '@vicons/ionicons5'
import { computed } from 'vue'

const chatStore = useChatStore()

// 控制抽屉显示
const props = defineProps<{
  show: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
}>()

const visible = computed({
  get: () => props.show,
  set: (val) => emit('update:show', val)
})

// 计算可恢复的项目
const recoverableItems = computed(() => chatStore.recoverableItems)

// 恢复消息
const handleRestore = (idx: number) => {
  chatStore.restoreFromRecycle(idx)
}

// 永久删除
const handlePermanentDelete = (idx: number) => {
  chatStore.recycleBin.splice(idx, 1)
}
</script>

<template>
  <n-drawer v-model:show="visible" placement="right" :width="360">
    <n-drawer-content title="回收站" closable>
      <!-- 清空过期按钮 -->
      <div class="drawer-header-actions">
        <n-button size="small" text type="error" @click="chatStore.clearRecycle()">
          清空过期
        </n-button>
      </div>

      <n-empty
        v-if="recoverableItems.length === 0"
        description="回收站为空"
        size="small"
        style="margin-top: 40px"
      />

      <n-list v-else hoverable clickable>
        <n-list-item
          v-for="(item, idx) in recoverableItems"
          :key="item.message.id"
        >
          <div class="recycle-item">
            <div class="item-header">
              <span class="role-badge" :class="item.message.role">
                {{ item.message.role === 'user' ? '👤 我' : '🤖 助手' }}
              </span>
              <n-time :time="item.deletedAt" type="relative" />
            </div>
            
            <div class="item-content">
              {{ item.message.content.slice(0, 80) }}
              {{ item.message.content.length > 80 ? '...' : '' }}
            </div>
            
            <div class="item-meta">
              <span class="source">来自: {{ item.originalBranchId }}</span>
            </div>
            
            <div class="item-actions">
              <!-- ✅ 修复：图标组件名同步更新 -->
              <n-button size="small" type="primary" @click="handleRestore(idx)">
                <template #icon>
                  <n-icon><RefreshOutline /></n-icon>
                </template>
                恢复
              </n-button>
              <n-button size="small" type="error" @click="handlePermanentDelete(idx)">
                <template #icon>
                  <n-icon><TrashOutline /></n-icon>
                </template>
                删除
              </n-button>
            </div>
          </div>
        </n-list-item>
      </n-list>

      <template #footer>
        <div class="drawer-footer">
          <span class="hint">💡 消息删除后保留 7 天，过期自动清除</span>
        </div>
      </template>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
/* ... 样式保持不变 ... */
.recycle-item { padding: 8px 0; }
.item-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.role-badge { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: #f0f0f0; color: #666; }
.role-badge.user { background: #e6f4ff; color: #1677ff; }
.role-badge.assistant { background: #f6ffed; color: #52c41a; }
.item-content { font-size: 13px; color: #333; line-height: 1.5; margin-bottom: 6px; white-space: pre-wrap; }
.item-meta { font-size: 11px; color: #999; margin-bottom: 8px; }
.item-actions { display: flex; gap: 8px; }
.drawer-footer { text-align: center; padding: 8px 0; }
.hint { font-size: 12px; color: #999; }
.drawer-header-actions { text-align: right; margin-bottom: 8px; }
</style>