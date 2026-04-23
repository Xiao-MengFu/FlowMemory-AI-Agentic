// frontend/src/stores/chatStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  files?: string[]
  timestamp: number
}

export interface Branch {
  id: string
  name: string
  parentBranchId: string | null
  divergeAtIndex: number | null
  version: number
  totalVersions: number
  messages: Message[]
  createdAt: number
}

export interface RecycleItem {
  id: string
  userMessage: Message
  assistantMessage: Message | null
  originalBranchId: string
  indexInBranch: number
  deletedAt: number
}

export interface OutlineNode { 
  id: string
  summary: string
  anchor: string
  level: number
  timestamp: number 
}

export const useChatStore = defineStore('chat', () => {
  const branches = ref<Map<string, Branch>>(new Map())
  const activeBranchId = ref('main')
  const outlineNodes = ref<OutlineNode[]>([])
  const isStreaming = ref(false)
  const recycleBin = ref<RecycleItem[]>([])

  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
  const branchVersionLabel = computed(() => {
    const b = activeBranch.value
    return b ? `${b.version}/${b.totalVersions}` : '1/1'
  })
  const recoverableItems = computed(() => recycleBin.value)

  function addMessage(msg: Omit<Message, 'id'>): string {
    const branch = activeBranch.value
    if (!branch) throw new Error('No active branch')
    const newMsg = { ...msg, id: crypto.randomUUID() }
    branch.messages.push(newMsg)
    computeOutlineNodes()
    return newMsg.id
  }

  // 🔹 修复：接收字符串 ID
  function softDelete(msgId: string) {
    const branch = activeBranch.value
    if (!branch) return
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1 || branch.messages[idx].role !== 'user') return

    const userMsg = branch.messages[idx]
    const nextMsg = branch.messages[idx + 1]
    const assistantMsg = nextMsg?.role === 'assistant' ? nextMsg : null

    branch.messages.splice(idx, assistantMsg ? 2 : 1)

    recycleBin.value.push({
      id: crypto.randomUUID(),
      userMessage: userMsg,
      assistantMessage: assistantMsg,
      originalBranchId: branch.id,
      indexInBranch: idx,
      deletedAt: Date.now()
    })
    computeOutlineNodes()
  }

  function restoreFromRecycle(binId: string) {
    const binIdx = recycleBin.value.findIndex(item => item.id === binId)
    if (binIdx === -1) return
    const item = recycleBin.value[binIdx]
    const branch = branches.value.get(item.originalBranchId)
    
    if (!branch) {
      recycleBin.value.splice(binIdx, 1)
      return
    }
    
    branch.messages.splice(item.indexInBranch, 0, item.userMessage)
    if (item.assistantMessage) {
      branch.messages.splice(item.indexInBranch + 1, 0, item.assistantMessage)
    }
    recycleBin.value.splice(binIdx, 1)
    computeOutlineNodes()
  }

  async function forkAndResend(msgIndex: number, newPrompt: string) {
    const branch = activeBranch.value
    if (!branch || isStreaming.value) return
    const history = branch.messages.slice(0, msgIndex)
    const newUserMsg: Message = { id: crypto.randomUUID(), role: 'user', content: newPrompt, timestamp: Date.now() }
    const newId = `fork_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`
    const newVer = branch.totalVersions + 1

    const forkBranch: Branch = {
      id: newId, name: `分支 ${newVer}`, parentBranchId: branch.id,
      divergeAtIndex: msgIndex, version: newVer, totalVersions: newVer,
      messages: [...history, newUserMsg], createdAt: Date.now()
    }

    branches.value.set(branch.id, { ...branch, totalVersions: newVer })
    branches.value.set(newId, forkBranch)
    activeBranchId.value = newId
    computeOutlineNodes()

    isStreaming.value = true
    const assistantId = crypto.randomUUID()
    forkBranch.messages.push({ id: assistantId, role: 'assistant', content: '', timestamp: Date.now() })

    try {
      const formData = new FormData()
      formData.append('agent_id', '1')
      formData.append('message', newPrompt)
      const response = await axios.post('/api/chat', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        responseType: 'stream'
      })
      const reader = response.data.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const dataStr = line.slice(6).trim()
          if (dataStr === '[DONE]') continue
          try {
            const event = JSON.parse(dataStr)
            if (event.type === 'token') {
              const msg = forkBranch.messages.find(m => m.id === assistantId)
              if (msg) msg.content += event.content
            }
          } catch {}
        }
      }
    } catch (err: any) {
      const msg = forkBranch.messages.find(m => m.id === assistantId)
      if (msg) msg.content += `\n\n⚠️ 生成失败: ${err.message}`
    } finally {
      isStreaming.value = false
      computeOutlineNodes()
    }
  }

  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) {
      activeBranchId.value = branchId
      computeOutlineNodes()
    }
  }

  function computeOutlineNodes() {
    outlineNodes.value = messages.value.filter(m => m.role === 'user').map(m => ({
      id: m.id, summary: m.content.slice(0, 20) + (m.content.length > 20 ? '...' : ''),
      anchor: `msg-${m.id}`, level: 0, timestamp: m.timestamp
    }))
  }

  function scrollToMessage(msgId: string) {
    const el = document.getElementById(`msg-${msgId}`)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  // 🔹 核心修复：定义并导出 initDefaultBranch
  function initDefaultBranch() {
    if (branches.value.size === 0) {
      branches.value.set('main', {
        id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null,
        version: 1, totalVersions: 1, messages: [], createdAt: Date.now()
      })
      activeBranchId.value = 'main'
      computeOutlineNodes()
    }
  }

  initDefaultBranch() // 初始化调用

  // 🔹 核心修复：确保所有方法都在 return 中
  return {
    branches, activeBranchId, isStreaming, recycleBin, recoverableItems, outlineNodes,
    activeBranch, messages, branchVersionLabel,
    addMessage, softDelete, restoreFromRecycle, forkAndResend, switchBranch,
    computeOutlineNodes, scrollToMessage, initDefaultBranch // <--- 确保这里包含 initDefaultBranch
  }
})