// frontend/src/stores/chatStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  files?: string[]
  timestamp: number
  branchId: string
  version: number
}

export interface Branch {
  id: string
  name: string
  parentBranchId: string | null
  version: number
  totalVersions: number
  messages: Message[]
  createdAt: number
}

export interface OutlineNode {
  id: string
  summary: string
  anchor: string
  level: number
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
  const activeBranchId = ref('main')
  const recycleBin = ref<RecycleItem[]>([])
  const outlineNodes = ref<OutlineNode[]>([])
  
  // ✅ 新增：流式状态控制
  const isStreaming = ref(false)

  // ========== 计算属性 ==========
  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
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
      totalVersions: newVersion,
      messages: baseMessages ? [...baseMessages] : [],
      createdAt: Date.now()
    }

    parent.totalVersions = newVersion
    branches.value.set(parentId, parent)
    branches.value.set(newBranchId, newBranch)
    activeBranchId.value = newBranchId
    return newBranchId
  }

  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) {
      activeBranchId.value = branchId
      computeOutlineNodes()
    }
  }

  // ========== 消息管理 ==========
  function addMessage(msg: Omit<Message, 'id' | 'branchId' | 'version'>): string | undefined {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    const newMsg: Message = {
      ...msg,
      id: crypto.randomUUID(),
      branchId: activeBranchId.value,
      version: branch.messages.length + 1
    }
    branch.messages.push(newMsg)
    computeOutlineNodes()
    return newMsg.id
  }

  // ✅ 新增：流式追加内容（性能优化，避免全量替换）
  function appendToMessage(msgId: string, chunk: string) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    const msg = branch.messages.find(m => m.id === msgId)
    if (msg) {
      msg.content += chunk
    }
  }

  function updateMessage(msgId: string, content: string) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return false
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1) return false
    branch.messages[idx].content = content
    computeOutlineNodes()
    return true
  }

  // ✅ 核心：真实 SSE 流式对话对接
  async function handleStreamChat(formData: FormData) {
    if (isStreaming.value) return
    isStreaming.value = true

    // 1. 预先插入空助手消息占位
    const assistantId = addMessage({
      role: 'assistant',
      content: '',
      timestamp: Date.now()
    })
    if (!assistantId) {
      isStreaming.value = false
      return
    }

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        body: formData
      })

      if (!response.ok) throw new Error(`HTTP ${response.status}: ${response.statusText}`)

      const reader = response.body?.getReader()
      if (!reader) throw new Error('ReadableStream not supported')

      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        // ✅ 稳健解析：累积缓冲 + 按行切割 + 过滤不完整数据
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || '' // 保留末尾可能不完整的行

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed.startsWith('data: ')) continue

          const dataStr = trimmed.slice(6).trim()
          if (dataStr === '[DONE]') continue

          try {
            const event = JSON.parse(dataStr)
            if (event.type === 'token') {
              appendToMessage(assistantId, event.content)
            } else if (event.type === 'error') {
              appendToMessage(assistantId, `\n\n⚠️ ${event.message}`)
              break
            } else if (event.type === 'session_end' || event.type === 'done') {
              break
            }
          } catch (e) {
            // 忽略解析错误（如网络分包导致的畸形 JSON）
          }
        }
      }
    } catch (error: any) {
      console.error('SSE Stream Error:', error)
      appendToMessage(assistantId, `\n\n⚠️ 连接中断或请求失败: ${error.message || 'Unknown Error'}`)
    } finally {
      isStreaming.value = false
    }
  }

  // ========== 回收站管理 ==========
  function softDelete(messageIds: string[]) {
    const branch = branches.value.get(activeBranchId.value)
    if (!branch) return
    const idsToDelete = new Set(messageIds)

    // 级联删除：用户消息紧随的助手消息一并移除
    for (let i = 0; i < branch.messages.length; i++) {
      const msg = branch.messages[i]
      if (idsToDelete.has(msg.id) && msg.role === 'user' && i + 1 < branch.messages.length) {
        if (branch.messages[i + 1].role === 'assistant') {
          idsToDelete.add(branch.messages[i + 1].id)
        }
      }
    }

    for (const msgId of idsToDelete) {
      const idx = branch.messages.findIndex(m => m.id === msgId)
      if (idx !== -1) {
        recycleBin.value.push({
          message: { ...branch.messages[idx] },
          deletedAt: Date.now(),
          originalBranchId: activeBranchId.value
        })
        branch.messages.splice(idx, 1)
      }
    }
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
    if (item.originalBranchId === activeBranchId.value) computeOutlineNodes()
  }

  const recoverableItems = computed(() => {
    const cutoff = Date.now() - 7 * 24 * 60 * 60 * 1000
    return recycleBin.value.filter(item => item.deletedAt > cutoff)
  })

  // ========== 大纲导航 ==========
  function computeOutlineNodes() {
    outlineNodes.value = messages.value
      .filter(m => m.role === 'user')
      .map((m) => ({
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
      el.classList.add('highlight')
      setTimeout(() => el.classList.remove('highlight'), 2000)
    }
  }

  // ========== 初始化 ==========
  function initDefaultBranch() {
    if (branches.value.size === 0) {
      branches.value.set('main', {
        id: 'main', name: '主对话', parentBranchId: null,
        version: 1, totalVersions: 1, messages: [], createdAt: Date.now()
      })
      activeBranchId.value = 'main'
    }
  }
  initDefaultBranch()

  return {
    branches, activeBranchId, recycleBin, outlineNodes, isStreaming,
    activeBranch, messages, branchVersionLabel,
    createBranch, switchBranch, addMessage, appendToMessage, updateMessage,
    softDelete, restoreFromRecycle, recoverableItems,
    computeOutlineNodes, scrollToMessage,
    handleStreamChat, // ✅ 暴露流式对话方法
    initDefaultBranch
  }
})