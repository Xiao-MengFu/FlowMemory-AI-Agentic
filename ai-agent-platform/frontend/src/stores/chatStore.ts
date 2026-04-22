// frontend/src/stores/chatStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface Message {
  id: string; role: 'user' | 'assistant'; content: string; files?: string[]; timestamp: number
}
export interface Branch {
  id: string; name: string; parentBranchId: string | null
  divergeAtIndex: number | null // 🔹 记录该分支从第几条消息开始分叉
  version: number; totalVersions: number; messages: Message[]; createdAt: number
}
export interface OutlineNode { id: string; summary: string; anchor: string; level: number; timestamp: number }

export const useChatStore = defineStore('chat', () => {
  const branches = ref<Map<string, Branch>>(new Map())
  const activeBranchId = ref('main')
  const outlineNodes = ref<OutlineNode[]>([])
  const isStreaming = ref(false)

  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
  const branchVersionLabel = computed(() => {
    const b = activeBranch.value
    return b ? `${b.version}/${b.totalVersions}` : '1/1'
  })

  // ✅ 核心：创建分叉分支并准备重发
  function createForkBranch(msgIndex: number, newPrompt: string): string {
    const branch = activeBranch.value
    if (!branch) throw new Error('No active branch')

    const newId = `fork_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`
    const newVer = branch.totalVersions + 1

    // 截取到编辑节点之前的历史
    const history = branch.messages.slice(0, msgIndex)
    // 追加修改后的用户提示词
    const newUserMsg: Message = {
      id: crypto.randomUUID(), role: 'user', content: newPrompt,
      timestamp: Date.now(), branchId: newId, version: history.length + 1
    }

    const forkBranch: Branch = {
      id: newId, name: `分支 ${newVer}`, parentBranchId: branch.id,
      divergeAtIndex: msgIndex,
      version: newVer, totalVersions: newVer,
      messages: [...history, newUserMsg], createdAt: Date.now()
    }

    branches.value.set(branch.id, { ...branch, totalVersions: newVer })
    branches.value.set(newId, forkBranch)
    activeBranchId.value = newId // 自动切换到新分支
    computeOutlineNodes()
    return newId
  }

  // ✅ 核心：流式重发逻辑（适配新分支）
  async function streamResend(formData: FormData) {
    if (isStreaming.value) return
    isStreaming.value = true

    // 预先插入空助手消息占位
    const branch = activeBranch.value
    if (!branch) return
    const assistantId = crypto.randomUUID()
    branch.messages.push({
      id: assistantId, role: 'assistant', content: '',
      timestamp: Date.now(), branchId: activeBranchId.value, version: branch.messages.length + 1
    })

    try {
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
              const msg = branch.messages.find(m => m.id === assistantId)
              if (msg) msg.content += event.content
            }
          } catch {}
        }
      }
    } catch (err: any) {
      const msg = branch.messages.find(m => m.id === assistantId)
      if (msg) msg.content += `\n\n⚠️ 重发失败: ${err.message}`
    } finally {
      isStreaming.value = false
      computeOutlineNodes()
    }
  }

  // ✅ 修复：确保 addMessage 定义完整并导出
  function addMessage(msg: Omit<Message, 'id' | 'branchId' | 'version'>): string | undefined {
    const branch = activeBranch.value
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

  function updateMessage(msgId: string, content: string) {
    const branch = activeBranch.value
    if (!branch) return false
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1) return false
    branch.messages[idx].content = content
    computeOutlineNodes()
    return true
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

  function initDefaultBranch() {
    if (branches.value.size === 0) {
      branches.value.set('main', { id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null, version: 1, totalVersions: 1, messages: [], createdAt: Date.now() })
      activeBranchId.value = 'main'
    }
  }
  initDefaultBranch()

  // ✅ 修复：在 return 中补全 addMessage
  return {
    branches, activeBranchId, outlineNodes, isStreaming,
    activeBranch, messages, branchVersionLabel,
    addMessage, updateMessage, // <--- 关键修复
    createForkBranch, streamResend, switchBranch, computeOutlineNodes, initDefaultBranch
  }
})