// frontend/src/stores/chatStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Message { id: string; role: 'user' | 'assistant'; content: string; files?: string[]; timestamp: number }
export interface Branch { id: string; name: string; parentBranchId: string | null; divergeAtIndex: number | null; version: number; totalVersions: number; messages: Message[]; createdAt: number }
export interface RecycleItem { id: string; userMessage: Message; assistantMessage: Message | null; originalBranchId: string; indexInBranch: number; deletedAt: number }
export interface OutlineNode { id: string; summary: string; anchor: string; level: number; timestamp: number }
export interface TraceStep { id: number; step_index: number; step_type: string; input_data: any; output_data: any; token_usage: any; latency_ms: number; timestamp: string }
export interface Citation { index: number; content: string; source: string }

export const useChatStore = defineStore('chat', () => {
  const branches = ref<Map<string, Branch>>(new Map())
  const activeBranchId = ref('main')
  const outlineNodes = ref<OutlineNode[]>([])
  const isStreaming = ref(false)
  const recycleBin = ref<RecycleItem[]>([])
  
  const memoryConfig = ref({ strategy: 'ring_buffer', window_size: 5 })
  const enableTracing = ref(false)
  const currentTraceSteps = ref<TraceStep[]>([])
  const showTraceDrawer = ref(false)
  
  const realtimeMode = ref(false)
  const ws = ref<WebSocket | null>(null)
  const realtimeStatus = ref<'idle' | 'connecting' | 'listening' | 'thinking' | 'speaking'>('idle')
  const realtimeReply = ref('')
  const micActive = ref(false)
  const realtimeAudioChunks = ref<string[]>([])
  const audioProgress = ref(0)

  // 引用存储：key 为 assistant 消息 id，value 为引用列表
  const citationsMap = ref<Map<string, Citation[]>>(new Map())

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

  // 获取某个消息的引用列表
  function getCitations(messageId: string): Citation[] {
    return citationsMap.value.get(messageId) || []
  }

  // 清除所有引用（可选，用于重置会话）
  function clearCitations() {
    citationsMap.value.clear()
  }

  // 修改 sendMessage 方法，在 SSE 解析中添加 citations 事件处理
  async function sendMessage(content: string, files?: File[], kbId?: number | null) {
    const branch = activeBranch.value
    if (!branch || isStreaming.value) return

    isStreaming.value = true
    addMessage({ role: 'user', content, files: files?.map(f => f.name), timestamp: Date.now() })
    const assistantId = crypto.randomUUID()
    branch.messages.push({ id: assistantId, role: 'assistant', content: '', timestamp: Date.now() })

    try {
      const formData = new FormData()
      formData.append('agent_id', '1')
      formData.append('message', content)
      if (files) files.forEach(f => formData.append('files', f))
      if (kbId !== null && kbId !== undefined) formData.append('kb_id', String(kbId))
      formData.append('memory_strategy', memoryConfig.value.strategy)
      formData.append('ring_buffer_size', String(memoryConfig.value.window_size))
      formData.append('enable_tracing', String(enableTracing.value))

      const res = await fetch('/api/chat', { method: 'POST', body: formData })
      if (!res.body) throw new Error('ReadableStream not supported')
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const jsonStr = line.slice(6).trim()
          if (!jsonStr || jsonStr === '[DONE]') continue
          try {
            const event = JSON.parse(jsonStr)
            const assistantMsg = branch.messages.find(m => m.id === assistantId)
            if (event.type === 'token' && assistantMsg) {
              assistantMsg.content += event.content
            } else if (event.type === 'citations') {
              // 存储引用到 map
              citationsMap.value.set(assistantId, event.citations)
            } else if (event.type === 'trace_ready' && enableTracing.value) {
              fetchTrace(event.session_id)
            }
          } catch {}
        }
      }
    } catch (err: any) {
      console.error('SSE Stream Error:', err)
    } finally {
      isStreaming.value = false
      computeOutlineNodes()
    }
  }

  function softDelete(msgId: string) {
    const branch = activeBranch.value
    if (!branch) return
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1 || branch.messages[idx].role !== 'user') return
    const userMsg = branch.messages[idx]
    const nextMsg = branch.messages[idx + 1]
    const assistantMsg = nextMsg?.role === 'assistant' ? nextMsg : null
    branch.messages.splice(idx, assistantMsg ? 2 : 1)
    recycleBin.value.push({ id: crypto.randomUUID(), userMessage: userMsg, assistantMessage: assistantMsg, originalBranchId: branch.id, indexInBranch: idx, deletedAt: Date.now() })
    computeOutlineNodes()
  }

  function restoreFromRecycle(binId: string) {
    const idx = recycleBin.value.findIndex(i => i.id === binId)
    if (idx === -1) return
    const item = recycleBin.value[idx]
    const branch = branches.value.get(item.originalBranchId)
    if (!branch) { recycleBin.value.splice(idx, 1); return }
    branch.messages.splice(item.indexInBranch, 0, item.userMessage)
    if (item.assistantMessage) branch.messages.splice(item.indexInBranch + 1, 0, item.assistantMessage)
    recycleBin.value.splice(idx, 1)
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
      formData.append('memory_strategy', memoryConfig.value.strategy)
      formData.append('ring_buffer_size', String(memoryConfig.value.window_size))
      formData.append('enable_tracing', String(enableTracing.value))

      const res = await fetch('/api/chat', { method: 'POST', body: formData })
      if (!res.body) throw new Error('ReadableStream not supported')
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const jsonStr = line.slice(6).trim()
          if (!jsonStr || jsonStr === '[DONE]') continue
          try {
            const event = JSON.parse(jsonStr)
            const assistantMsg = forkBranch.messages.find(m => m.id === assistantId)
            if (event.type === 'token' && assistantMsg) assistantMsg.content += event.content
            else if (event.type === 'citations') {
              citationsMap.value.set(assistantId, event.citations)
            } else if (event.type === 'trace_ready' && enableTracing.value) {
              fetchTrace(event.session_id)
            }
          } catch {}
        }
      }
    } catch (err: any) {
      console.error('Fork SSE Error:', err)
    } finally {
      isStreaming.value = false
      computeOutlineNodes()
    }
  }

  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) { activeBranchId.value = branchId; computeOutlineNodes() }
  }

  function computeOutlineNodes() {
    outlineNodes.value = messages.value.filter(m => m.role === 'user').map(m => ({
      id: m.id, summary: m.content.slice(0, 25) + (m.content.length > 25 ? '...' : ''), anchor: `msg-${m.id}`, level: 0, timestamp: m.timestamp
    }))
  }
  function scrollToMessage(msgId: string) {
    const el = document.getElementById(`msg-${msgId}`)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
  async function fetchTrace(sessionId: string) {
    try {
      const res = await fetch(`/api/tracing/${sessionId}`)
      const data = await res.json()
      currentTraceSteps.value = data.data?.steps || []
      showTraceDrawer.value = true
    } catch (e) { console.error("Trace fetch failed", e) }
  }

  // 实时模式方法（省略，与原来相同）
  function addAudioChunk(b64: string) { /* ... */ }
  function clearAudioChunks() { /* ... */ }
  async function toggleRealtime(agentId: number = 1) { /* ... */ }
  function sendAudioChunk(b64: string, isFinal: boolean) { /* ... */ }
  function interruptRealtime() { /* ... */ }

  function initDefaultBranch() {
    if (branches.value.size === 0) {
      branches.value.set('main', { id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null, version: 1, totalVersions: 1, messages: [], createdAt: Date.now() })
      activeBranchId.value = 'main'
      computeOutlineNodes()
    }
  }
  initDefaultBranch()

  return {
    branches, activeBranchId, isStreaming, recycleBin, recoverableItems, outlineNodes,
    activeBranch, messages, branchVersionLabel, memoryConfig, enableTracing, currentTraceSteps, showTraceDrawer,
    realtimeMode, realtimeStatus, realtimeReply, micActive, realtimeAudioChunks, audioProgress,
    addMessage, softDelete, restoreFromRecycle, forkAndResend, sendMessage, switchBranch,
    computeOutlineNodes, scrollToMessage, initDefaultBranch, fetchTrace,
    toggleRealtime, sendAudioChunk, interruptRealtime, addAudioChunk, clearAudioChunks,
    getCitations, clearCitations   // 新增
  }
})