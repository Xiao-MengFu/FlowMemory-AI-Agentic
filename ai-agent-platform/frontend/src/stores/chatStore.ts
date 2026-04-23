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
  message: Message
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
  const isStreaming = ref(false)
  const recycleBin = ref<RecycleItem[]>([])
  // ✅ 修复：明确定义并导出大纲节点
  const outlineNodes = ref<OutlineNode[]>([])

  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
  const recoverableItems = computed(() => recycleBin.value)

  const branchVersionLabel = computed(() => {
    const b = activeBranch.value
    return b ? `${b.version}/${b.totalVersions}` : '1/1'
  })

  function addMessage(msg: Omit<Message, 'id'>): string {
    const branch = activeBranch.value
    if (!branch) throw new Error('No active branch')
    const newMsg = { ...msg, id: crypto.randomUUID() }
    branch.messages.push(newMsg)
    computeOutlineNodes() // ✅ 同步更新大纲
    return newMsg.id
  }

  function softDelete(msgId: string) {
    const branch = activeBranch.value
    if (!branch) return
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1) return
    const removedMsg = branch.messages.splice(idx, 1)[0]
    recycleBin.value.push({
      message: removedMsg,
      originalBranchId: branch.id,
      indexInBranch: idx,
      deletedAt: Date.now()
    })
    computeOutlineNodes() // ✅ 同步更新大纲
  }

  function restoreFromRecycle(binIdx: number) {
    const item = recycleBin.value[binIdx]
    if (!item) return
    const branch = branches.value.get(item.originalBranchId)
    if (!branch) return
    branch.messages.splice(item.indexInBranch, 0, item.message)
    recycleBin.value.splice(binIdx, 1)
    computeOutlineNodes() // ✅ 同步更新大纲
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
    computeOutlineNodes() // ✅ 同步更新大纲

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
      computeOutlineNodes() // ✅ 同步更新大纲
    }
  }

  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) {
      activeBranchId.value = branchId
      computeOutlineNodes() // ✅ 同步更新大纲
    }
  }

  // ✅ 修复：计算大纲节点
  function computeOutlineNodes() {
    outlineNodes.value = messages.value.filter(m => m.role === 'user').map(m => ({
      id: m.id,
      summary: m.content.slice(0, 20) + (m.content.length > 20 ? '...' : ''),
      anchor: `msg-${m.id}`,
      level: 0,
      timestamp: m.timestamp
    }))
  }

  // ✅ 修复：滚动到指定消息
  function scrollToMessage(msgId: string) {
    const el = document.getElementById(`msg-${msgId}`)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  if (branches.value.size === 0) {
    branches.value.set('main', {
      id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null,
      version: 1, totalVersions: 1, messages: [], createdAt: Date.now()
    })
    computeOutlineNodes()
  }

  // ✅ 关键：确保所有响应式变量和函数都在 return 中导出
  return {
    branches, activeBranchId, isStreaming, recycleBin, recoverableItems, outlineNodes,
    activeBranch, messages, branchVersionLabel,
    addMessage, softDelete, restoreFromRecycle, forkAndResend, switchBranch,
    computeOutlineNodes, scrollToMessage
  }
})