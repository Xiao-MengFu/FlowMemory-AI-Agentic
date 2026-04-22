// frontend/src/stores/chatStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  files?: string[]
  timestamp: number
  branchId: string  // 所属分支
  version: number   // 消息版本 (用于分支追踪)
}

export interface Branch {
  id: string
  name: string
  parentBranchId: string | null
  version: number        // 当前是第几个分支 (1,2,3...)
  totalVersions: number  // 该节点总分支数
  messages: Message[]
  createdAt: number
}

export interface OutlineNode {
  id: string        // 消息 ID
  summary: string   // 自动生成的摘要 (前 20 字)
  anchor: string    // DOM 锚点 ID
  level: number     // 嵌套层级 (预留)
  timestamp: number
}

export interface RecycleItem {
  message: Message
  deletedAt: number
  originalBranchId: string
}

export const useChatStore = defineStore('chat', () => {
  // ========== 核心状态 ==========
  const branches = ref<Map<string, Branch>>(new Map())
  const activeBranchId = ref<string>('main')
  const recycleBin = ref<RecycleItem[]>([])
  const outlineNodes = ref<OutlineNode[]>([])
  
  // ========== 计算属性 ==========
  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
  
  // 计算当前分支的版本显示 "2/3"
  const branchVersionLabel = computed(() => {
    const branch = activeBranch.value
    if (!branch) return '1/1'
    return `${branch.version}/${branch.totalVersions}`
  })
  
  // ========== 分支管理 ==========
  function createBranch(parentId: string, baseMessages?: Message[]): string {
    const parent = branches.value.get(parentId)
    if (!parent) throw new Error(`Parent branch not found: ${parentId}`)
    
    const newBranchId = `branch_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
    const newVersion = parent.totalVersions + 1
    
    const newBranch: Branch = {
      id: newBranchId,
      name: `分支 ${newVersion}`,
      parentBranchId: parentId,
      version: newVersion,
      totalVersions: newVersion,  // 后续同步更新 siblings
      messages: baseMessages ? [...baseMessages] : [],
      createdAt: Date.now()
    }
    
    // 更新父分支的 totalVersions (同步所有 siblings)
    parent.totalVersions = newVersion
    branches.value.set(parentId, parent)
    branches.value.set(newBranchId, newBranch)
    
    // 自动切换到新分支
    activeBranchId.value = newBranchId
    
    return newBranchId
  }
  
  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) {
      activeBranchId.value = branchId
      // 触发大纲重新计算
      computeOutlineNodes()
    }
  }
  
  function getSiblingBranches(branchId: string): Branch[] {
    const branch = branches.value.get(branchId)
    if (!branch?.parentBranchId) return []
    
    const siblings: Branch[] = []
    for (const b of branches.value.values()) {
      if (b.parentBranchId === branch.parentBranchId && b.id !== branchId) {
        siblings.push(b)
      }
    }
    return siblings.sort((a, b) => a.version - b.version)
  }
  
  // ========== 消息管理 ==========
  function addMessage(msg: Omit<Message, 'id' | 'branchId' | 'version'>) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    
    const newMsg: Message = {
      ...msg,
      id: crypto.randomUUID(), // ✅ 添加此行
      branchId: activeBranchId.value,
      version: branch.messages.length + 1
    }
    
    branch.messages.push(newMsg)
    branches.value.set(activeBranchId.value, branch)
    
    // 自动更新大纲
    computeOutlineNodes()
    
    return newMsg.id
  }
  
  function updateMessage(msgId: string, content: string) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return false
    
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1) return false
    
    // 创建新版本消息 (保留历史)
    const originalMsg = branch.messages[idx]
    const updatedMsg: Message = {
      ...originalMsg,
      content,
      version: originalMsg.version + 0.1  // 小数版本表示修订
    }
    
    branch.messages[idx] = updatedMsg
    branches.value.set(activeBranchId.value, branch)
    
    computeOutlineNodes()
    return true
  }
  
  // ========== 回收站 (软删除) ==========
  function softDelete(messageIds: string[]) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    
    for (const msgId of messageIds) {
      const idx = branch.messages.findIndex(m => m.id === msgId)
      if (idx !== -1) {
        const msg = branch.messages[idx]
        // 移入回收站
        recycleBin.value.push({
          message: { ...msg },
          deletedAt: Date.now(),
          originalBranchId: activeBranchId.value
        })
        // 从当前分支移除
        branch.messages.splice(idx, 1)
      }
    }
    
    branches.value.set(activeBranchId.value, branch)
    computeOutlineNodes()
  }
  
  function restoreFromRecycle(recycleIdx: number) {
    const item = recycleBin.value[recycleIdx]
    if (!item) return
    
    const branch = branches.value.get(item.originalBranchId)
    if (branch) {
      branch.messages.push(item.message)
      branches.value.set(item.originalBranchId, branch)
    }
    
    recycleBin.value.splice(recycleIdx, 1)
    
    if (item.originalBranchId === activeBranchId.value) {
      computeOutlineNodes()
    }
  }
  
  function clearRecycle(olderThanDays: number = 7) {
    const cutoff = Date.now() - olderThanDays * 24 * 60 * 60 * 1000
    recycleBin.value = recycleBin.value.filter(item => item.deletedAt > cutoff)
  }
  
  // 批量删除（支持级联：删除用户消息时同步删除紧随其后的助手回复）
  function batchDelete(messageIds: string[]) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    
    const idsToDelete = new Set(messageIds)
    
    // 级联逻辑：如果删除的是用户消息，查找紧随其后的助手消息一并删除
    for (let i = 0; i < branch.messages.length; i++) {
      const msg = branch.messages[i]
      if (idsToDelete.has(msg.id) && msg.role === 'user') {
        // 查找下一条助手消息
        if (i + 1 < branch.messages.length && branch.messages[i + 1].role === 'assistant') {
          idsToDelete.add(branch.messages[i + 1].id)
        }
      }
    }
    
    // 执行软删除
    softDelete(Array.from(idsToDelete))
  }

  // 获取回收站中可恢复的消息（7 天内）
  const recoverableItems = computed(() => {
    const cutoff = Date.now() - 7 * 24 * 60 * 60 * 1000
    return recycleBin.value.filter(item => item.deletedAt > cutoff)
  })

  // ========== 大纲导航 ==========
  function computeOutlineNodes() {
    const msgs = messages.value
    outlineNodes.value = msgs
      .filter(m => m.role === 'user')  // 仅用户消息作为导航节点
      .map((m, idx) => ({
        id: m.id,
        summary: m.content.slice(0, 20) + (m.content.length > 20 ? '...' : ''),
        anchor: `msg-${m.id}`,
        level: 0,
        timestamp: m.timestamp
      }))
  }
  
  function scrollToMessage(msgId: string) {
    const el = document.getElementById(`msg-${msgId}`)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      // 高亮动画
      el.classList.add('highlight')
      setTimeout(() => el.classList.remove('highlight'), 2000)
    }
  }
  
  // ========== 初始化 ==========
  function initDefaultBranch() {
    if (branches.value.size === 0) {
      const mainBranch: Branch = {
        id: 'main',
        name: '主对话',
        parentBranchId: null,
        version: 1,
        totalVersions: 1,
        messages: [],
        createdAt: Date.now()
      }
      branches.value.set('main', mainBranch)
      activeBranchId.value = 'main'
    }
  }
  
  // 自动初始化
  initDefaultBranch()
  
  return {
    // 状态
    branches, activeBranchId, recycleBin, outlineNodes,
    // 计算属性
    activeBranch, messages, branchVersionLabel,
    // 分支操作
    createBranch, switchBranch, getSiblingBranches,
    // 消息操作
    addMessage, updateMessage,
    // 回收站
    softDelete, restoreFromRecycle, clearRecycle,
    // 大纲
    computeOutlineNodes, scrollToMessage
  }
})