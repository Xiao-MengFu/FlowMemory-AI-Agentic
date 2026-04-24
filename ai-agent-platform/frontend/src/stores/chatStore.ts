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
export interface MemoryConfig {
  strategy: 'ring_buffer' | 'long_term' | 'compressed'
  ring_buffer_size: number
}
export interface TraceStep {
  id: number
  step_index: number
  step_type: string
  input_ string
  output_data: string
  token_usage: any
  latency_ms: number
  timestamp: string
}
export const useChatStore = defineStore('chat', () => {
// 🔹 基础状态
const branches = ref<Map<string, Branch>>(new Map())
const activeBranchId = ref('main')
const outlineNodes = ref<OutlineNode[]>([])
const isStreaming = ref(false)
const recycleBin = ref<RecycleItem[]>([])
// 🔹 Phase 4 & 5 状态
const memoryConfig = ref({ strategy: 'ring_buffer', ring_buffer_size: 5 })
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
const activeBranch = computed(() => branches.value.get(activeBranchId.value))
const messages = computed(() => activeBranch.value?.messages || [])
const branchVersionLabel = computed(() => {
  const b = activeBranch.value
  return b ? `${b.version}/${b.totalVersions}` : '1/1'
})
const recoverableItems = computed(() => recycleBin.value)

// ================= 核心消息操作 =================
function addMessage(msg: Omit<Message, 'id'>): string {
  const branch = activeBranch.value
  if (!branch) throw new Error('No active branch')
  const newMsg = { ...msg, id: crypto.randomUUID() }
  branch.messages.push(newMsg)
  computeOutlineNodes()
  return newMsg.id
}
function softDelete(msgId: string) {
  const branch = activeBranch.value
  if (!branch) return
  const idx = branch.messages.findIndex(m => m.id === msgId)
  if (idx === -1 || branch.messages[idx].role !== 'user') return

  const userMessage = branch.messages[idx]
  const nextMsg = branch.messages[idx + 1]
  const assistantMessage = nextMsg?.role === 'assistant' ? nextMsg : null

  branch.messages.splice(idx, assistantMessage ? 2 : 1)
  recycleBin.value.push({
    id: crypto.randomUUID(),
    userMessage,
    assistantMessage,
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
  if (item.assistantMessage) branch.messages.splice(item.indexInBranch + 1, 0, item.assistantMessage)
  recycleBin.value.splice(binIdx, 1)
  computeOutlineNodes()
}

// ✅ 新增：真实 SSE 流式发送方法
async function sendMessage(content: string, files?: File[], kbId?: number | null) {
  const branch = activeBranch.value
  if (!branch || isStreaming.value) return

  isStreaming.value = true
  const userMsgId = addMessage({ role: 'user', content, files: files?.map(f => f.name), timestamp: Date.now() })
  
  const assistantId = crypto.randomUUID()
  branch.messages.push({ id: assistantId, role: 'assistant', content: '', timestamp: Date.now() })

  try {
    const formData = new FormData()
    formData.append('agent_id', '1') // 默认智能体，后续可从 Header/Store 动态获取
    formData.append('message', content)
    if (files) files.forEach(f => formData.append('files', f))
    if (kbId) formData.append('kb_id', String(kbId))
    formData.append('memory_strategy', memoryConfig.value.strategy)
    formData.append('ring_buffer_size', String(memoryConfig.value.ring_buffer_size))
    formData.append('enable_tracing', String(enableTracing.value))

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
        if (!line.startsWith(' ')) continue
        const dataStr = line.slice(6).trim()
        if (dataStr === '[DONE]') continue
        try {
          const event = JSON.parse(dataStr)
          if (event.type === 'token') {
            const msg = branch.messages.find(m => m.id === assistantId)
            if (msg) msg.content += event.content
          } else if (event.type === 'session_start' && enableTracing.value) {
            fetchTrace(event.session_id)
          }
        } catch {}
      }
    }
  } catch (err: any) {
    const msg = branch.messages.find(m => m.id === assistantId)
    if (msg) msg.content += `\n\n⚠️ 生成失败: ${err.message || err}`
  } finally {
    isStreaming.value = false
    computeOutlineNodes()
  }
}

// ================= 分支与编辑 =================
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

  // 复用流式逻辑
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
        if (!line.startsWith(' ')) continue
        const dataStr = line.slice(6).trim()
        if (dataStr === '[DONE]') continue
        try {
          const event = JSON.parse(dataStr)
          if (event.type === 'token') {
            const msg = forkBranch.messages.find(m => m.id === assistantId)
            if (msg) msg.content += event.content
          } else if (event.type === 'session_start' && enableTracing.value) {
            fetchTrace(event.session_id)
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
  if (branches.value.has(branchId)) { activeBranchId.value = branchId; computeOutlineNodes() }
}
function createBranch(parentId: string, baseMessages: Message[] = []) {
  const parent = branches.value.get(parentId)
  if (!parent) return
  const newVer = parent.totalVersions + 1
  const newId = `branch_${Date.now()}`
  branches.value.set(newId, {
    id: newId, name: `分支 ${newVer}`, parentBranchId: parentId,
    divergeAtIndex: parent.messages.length, version: newVer, totalVersions: newVer,
    messages: [...baseMessages], createdAt: Date.now()
  })
  branches.value.set(parentId, { ...parent, totalVersions: newVer })
  activeBranchId.value = newId
}

// ================= 大纲与导航 =================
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
// ================= 执行追踪 =================
async function fetchTrace(sessionId: string) {
  try {
    const res = await axios.get(`/api/tracing/${sessionId}`)
    currentTraceSteps.value = res.data.data?.steps || []
    showTraceDrawer.value = true
  } catch (e) { console.error("Trace fetch failed", e) }
}
// ================= Phase 5: 实时语音 =================
function addAudioChunk(b64: string) {
  if (b64) { realtimeAudioChunks.value.push(b64); audioProgress.value = Math.min(100, audioProgress.value + 5) }
}
function clearAudioChunks() { realtimeAudioChunks.value = []; audioProgress.value = 0 }
async function toggleRealtime(agentId: number = 1) {
  if (realtimeMode.value) { ws.value?.close(); realtimeMode.value = false; realtimeStatus.value = 'idle'; return }
  realtimeMode.value = true; realtimeStatus.value = 'connecting'
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${proto}://${window.location.host}/ws/realtime`
  ws.value = new WebSocket(wsUrl)
  ws.value.onopen = () => { ws.value?.send(JSON.stringify({ cmd: 'init', agent_id: agentId, asr_config: {}, tts_config: {}, enable_trace: enableTracing.value })); realtimeStatus.value = 'idle' }
  ws.value.onmessage = async (e) => {
    const data = JSON.parse(e.data)
    if (data.cmd === 'ready') realtimeStatus.value = 'listening'
    else if (data.cmd === 'response') { realtimeStatus.value = 'speaking'; realtimeReply.value = data.reply || data.text || ''; if (data.audio_base64) addAudioChunk(data.audio_base64) }
    else if (data.cmd === 'audio_chunk') { if (data.audio_base64) addAudioChunk(data.audio_base64); if (data.is_final) { audioProgress.value = 100; setTimeout(() => { realtimeStatus.value = 'listening'; clearAudioChunks() }, 500) } }
    else if (data.cmd === 'error') { realtimeStatus.value = 'idle'; realtimeReply.value = `⚠️ ${data.message}` }
  }
  ws.value.onclose = () => { realtimeMode.value = false; realtimeStatus.value = 'idle' }
}
function sendAudioChunk(b64: string, isFinal: boolean) { if (ws.value?.readyState === WebSocket.OPEN) { ws.value.send(JSON.stringify({ cmd: 'audio_chunk', audio_base64: b64, is_final: isFinal })) } }
function interruptRealtime() { if (ws.value?.readyState === WebSocket.OPEN) { ws.value.send(JSON.stringify({ cmd: 'interrupt' })); if ('speechSynthesis' in window) speechSynthesis.cancel(); realtimeStatus.value = 'listening' } }
// ================= 初始化 =================
function initDefaultBranch() {
  if (branches.value.size === 0) {
    branches.value.set('main', { id: 'main', name: '主对话', parentBranchId: null, divergeAtIndex: null, version: 1, totalVersions: 1, messages: [], createdAt: Date.now() })
    activeBranchId.value = 'main'; computeOutlineNodes()
  }
}
initDefaultBranch()
return {
  branches, activeBranchId, isStreaming, recycleBin, recoverableItems, outlineNodes,
  activeBranch, messages, branchVersionLabel,
  memoryConfig, enableTracing, currentTraceSteps, showTraceDrawer,
  realtimeMode, realtimeStatus, realtimeReply, micActive, realtimeAudioChunks, audioProgress,
  addMessage, softDelete, restoreFromRecycle, forkAndResend, sendMessage, switchBranch, createBranch,
  computeOutlineNodes, scrollToMessage, initDefaultBranch, fetchTrace,
  toggleRealtime, sendAudioChunk, interruptRealtime, addAudioChunk, clearAudioChunks
}
})