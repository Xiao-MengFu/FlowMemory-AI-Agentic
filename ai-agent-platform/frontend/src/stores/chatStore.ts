import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface Message {
  id: string; role: 'user' | 'assistant'; content: string; files?: string[]; timestamp: number
}
export interface Branch {
  id: string; name: string; parentBranchId: string | null
  divergeAtIndex: number | null; version: number; totalVersions: number
  messages: Message[]; createdAt: number
}
export interface OutlineNode { id: string; summary: string; anchor: string; level: number; timestamp: number }
export interface MemoryConfig { strategy: 'ring_buffer' | 'long_term' | 'compressed'; ring_buffer_size: number }
export interface TraceStep {
  id: number; step_index: number; step_type: string; input_data: string; output_data: string; token_usage: any; latency_ms: number; timestamp: string
}

export const useChatStore = defineStore('chat', () => {
  // 基础状态
  const branches = ref<Map<string, Branch>>(new Map())
  const activeBranchId = ref('main')
  const outlineNodes = ref<OutlineNode[]>([])
  const isStreaming = ref(false)
  
  // 🔹 Phase 4: 记忆与追踪
  const memoryConfig = ref<MemoryConfig>({ strategy: 'ring_buffer', ring_buffer_size: 5 })
  const enableTracing = ref(false)
  const currentTraceSteps = ref<TraceStep[]>([])
  const showTraceDrawer = ref(false)

  // 🔹 Phase 5: 实时智能体
  const realtimeMode = ref(false)
  const ws = ref<WebSocket | null>(null)
  const realtimeStatus = ref<'idle' | 'connecting' | 'listening' | 'thinking' | 'speaking'>('idle')
  const realtimeReply = ref('')
  const micActive = ref(false)

  const activeBranch = computed(() => branches.value.get(activeBranchId.value))
  const messages = computed(() => activeBranch.value?.messages || [])
  const branchVersionLabel = computed(() => {
    const b = activeBranch.value; return b ? `${b.version}/${b.totalVersions}` : '1/1'
  })

  function addMessage(msg: Omit<Message, 'id'>): string {
    const branch = activeBranch.value; if (!branch) throw new Error('No active branch')
    const newMsg = { ...msg, id: crypto.randomUUID() }
    branch.messages.push(newMsg); computeOutlineNodes(); return newMsg.id
  }

  function softDelete(msgId: string) {
    const branch = activeBranch.value; if (!branch) return
    const idx = branch.messages.findIndex(m => m.id === msgId)
    if (idx === -1 || branch.messages[idx].role !== 'user') return
    const userMsg = branch.messages[idx]
    const nextMsg = branch.messages[idx + 1]
    const assistantMsg = nextMsg?.role === 'assistant' ? nextMsg : null
    branch.messages.splice(idx, assistantMsg ? 2 : 1)
    computeOutlineNodes()
  }

  async function forkAndResend(msgIndex: number, newPrompt: string) {
    const branch = activeBranch.value; if (!branch || isStreaming.value) return
    const history = branch.messages.slice(0, msgIndex)
    const newUserMsg: Message = { id: crypto.randomUUID(), role: 'user', content: newPrompt, timestamp: Date.now() }
    const newId = `fork_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`
    const newVer = branch.totalVersions + 1
    const forkBranch: Branch = {
      id: newId, name: `分支 ${newVer}`, parentBranchId: branch.id, divergeAtIndex: msgIndex,
      version: newVer, totalVersions: newVer, messages: [...history, newUserMsg], createdAt: Date.now()
    }
    branches.value.set(branch.id, { ...branch, totalVersions: newVer })
    branches.value.set(newId, forkBranch); activeBranchId.value = newId; computeOutlineNodes()

    isStreaming.value = true
    const assistantId = crypto.randomUUID()
    forkBranch.messages.push({ id: assistantId, role: 'assistant', content: '', timestamp: Date.now() })

    try {
      const formData = new FormData()
      formData.append('agent_id', '1')
      formData.append('message', newPrompt)
      formData.append('memory_strategy', memoryConfig.value.strategy)
      formData.append('ring_buffer_size', String(memoryConfig.value.ring_buffer_size))
      formData.append('enable_tracing', String(enableTracing.value))

      const response = await axios.post('/api/chat', formData, { headers: { 'Content-Type': 'multipart/form-data' }, responseType: 'stream' })
      const reader = response.data.getReader(); const decoder = new TextDecoder('utf-8'); let buffer = ''
      while (true) {
        const { done, value } = await reader.read(); if (done) break
        buffer += decoder.decode(value, { stream: true }); const lines = buffer.split('\n'); buffer = lines.pop() || ''
        for (const line of lines) {
          if (!line.startsWith(' ')) continue
          const dataStr = line.slice(6).trim(); if (dataStr === '[DONE]') continue
          try {
            const event = JSON.parse(dataStr)
            if (event.type === 'token') { const msg = forkBranch.messages.find(m => m.id === assistantId); if (msg) msg.content += event.content }
            else if (event.type === 'session_start' && enableTracing.value) fetchTrace(event.session_id)
          } catch {}
        }
      }
    } catch (err: any) {
      const msg = forkBranch.messages.find(m => m.id === assistantId)
      if (msg) msg.content += `\n\n⚠️ 生成失败: ${err.message}`
    } finally { isStreaming.value = false; computeOutlineNodes() }
  }

  async function fetchTrace(sessionId: string) {
    try {
      const res = await axios.get(`/api/tracing/${sessionId}`)
      currentTraceSteps.value = res.data.data?.steps || []
      showTraceDrawer.value = true
    } catch (e) { console.error("Trace fetch failed", e) }
  }

  function switchBranch(branchId: string) {
    if (branches.value.has(branchId)) { activeBranchId.value = branchId; computeOutlineNodes() }
  }

  function computeOutlineNodes() {
    outlineNodes.value = messages.value.filter(m => m.role === 'user').map(m => ({
      id: m.id, summary: m.content.slice(0, 20) + (m.content.length > 20 ? '...' : ''),
      anchor: `msg-${m.id}`, level: 0, timestamp: m.timestamp
    }))
  }

  function scrollToMessage(msgId: string) {
    const el = document.getElementById(`msg-${msgId}`); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  function initDefaultBranch() {
    if (branches.value.size === 0) {
      branches.value.set('main', { id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null, version: 1, totalVersions: 1, messages: [], createdAt: Date.now() })
      activeBranchId.value = 'main'; computeOutlineNodes()
    }
  }

  // 🔹 Phase 5: 实时模式控制
  async function toggleRealtime(agentId: number = 1) {
    if (realtimeMode.value) {
      // 断开连接
      ws.value?.close()
      realtimeMode.value = false
      realtimeStatus.value = 'idle'
      return
    }
    realtimeMode.value = true
    realtimeStatus.value = 'connecting'
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const wsUrl = `${proto}://${window.location.host}/ws/realtime`
    
    ws.value = new WebSocket(wsUrl)
    ws.value.onopen = () => {
      ws.value?.send(JSON.stringify({ cmd: 'init', agent_id: agentId, asr_config: {}, tts_config: {}, enable_trace: enableTracing.value }))
      realtimeStatus.value = 'idle'
    }
    ws.value.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.cmd === 'ready') realtimeStatus.value = 'listening'
      else if (data.cmd === 'response') {
        realtimeStatus.value = 'speaking'
        realtimeReply.value = data.reply || data.text || ''
        // 播放语音（浏览器 TTS 占位）
        if ('speechSynthesis' in window) {
          const utter = new SpeechSynthesisUtterance(data.reply)
          utter.lang = 'zh-CN'
          utter.onend = () => realtimeStatus.value = 'listening'
          speechSynthesis.speak(utter)
        } else {
          realtimeStatus.value = 'listening'
        }
        // 将语音对话同步到普通消息流（可选）
        addMessage({ role: 'assistant', content: data.reply || data.text || '', timestamp: Date.now() })
      }
      else if (data.cmd === 'error') {
        realtimeStatus.value = 'idle'
        realtimeReply.value = `⚠️ ${data.message}`
      }
    }
    ws.value.onclose = () => { realtimeMode.value = false; realtimeStatus.value = 'idle' }
  }

  function sendAudioChunk(b64: string, isFinal: boolean) {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify({ cmd: 'audio_chunk', audio_base64: b64, is_final: isFinal }))
    }
  }

  function sendTextFallback(text: string) {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify({ cmd: 'text_fallback', text }))
    }
  }

  function interruptRealtime() {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify({ cmd: 'interrupt' }))
      if ('speechSynthesis' in window) speechSynthesis.cancel()
      realtimeStatus.value = 'listening'
    }
  }

  initDefaultBranch()

  return {
    branches, activeBranchId, isStreaming, recycleBin: ref([]), recoverableItems: ref([]), outlineNodes,
    activeBranch, messages, branchVersionLabel,
    // 🔹 Phase 4
    memoryConfig, enableTracing, currentTraceSteps, showTraceDrawer,
    // 🔹 Phase 5
    realtimeMode, realtimeStatus, realtimeReply, micActive,
    addMessage, softDelete, forkAndResend, switchBranch,
    computeOutlineNodes, scrollToMessage, initDefaultBranch, fetchTrace,
    toggleRealtime, sendAudioChunk, sendTextFallback, interruptRealtime
  }
})