<!-- frontend/src/components/chat/RealtimeOverlay.vue -->
<script setup lang="ts">
import { ref, watch, onUnmounted, nextTick } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NIcon, NTag, NProgress } from 'naive-ui'
import { MicOutline, StopOutline, PulseOutline } from '@vicons/ionicons5'

const chatStore = useChatStore()
const canvasRef = ref<HTMLCanvasElement | null>(null)
let audioCtx: AudioContext | null = null
let analyser: AnalyserNode | null = null
let micStream: MediaStream | null = null
let recorder: MediaRecorder | null = null
let animId: number = 0
const audioQueue = ref<string[]>([])
const isPlaying = ref(false)
let currentSource: AudioBufferSourceNode | null = null

async function initAudioCtx() {
  if (audioCtx) return
  audioCtx = new (window.AudioContext || (window as any).webkitAudioContext)()
  analyser = audioCtx.createAnalyser()
  analyser.fftSize = 256
  drawWaveform()
}

async function startMic() {
  try {
    await initAudioCtx()
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const src = audioCtx!.createMediaStreamSource(micStream)
    src.connect(analyser!)
    drawWaveform()

    recorder = new MediaRecorder(micStream, { mimeType: 'audio/webm;codecs=opus' })
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0 && chatStore.realtimeStatus === 'listening') {
        const reader = new FileReader()
        reader.onloadend = () => {
          const b64 = (reader.result as string).split(',')[1]
          chatStore.sendAudioChunk(b64, false)
        }
        reader.readAsDataURL(e.data)
      }
    }
    recorder.onstop = () => chatStore.sendAudioChunk('', true)
    recorder.start(200)
  } catch (err) {
    console.error("Mic error:", err)
    chatStore.toggleRealtime()
  }
}

function stopMic() {
  recorder?.stop()
  micStream?.getTracks().forEach(t => t.stop())
  cancelAnimationFrame(animId)
  audioCtx?.close()
  audioCtx = null
}

function drawWaveform() {
  if (!analyser || !canvasRef.value) return
  const ctx = canvasRef.value.getContext('2d')!
  const bufLen = analyser.frequencyBinCount
  const dataArr = new Uint8Array(bufLen)
  const draw = () => {
    animId = requestAnimationFrame(draw)
    analyser!.getByteTimeDomainData(dataArr)
    ctx.fillStyle = '#18181c'
    ctx.fillRect(0, 0, canvasRef.value!.width, canvasRef.value!.height)
    ctx.lineWidth = 2
    ctx.strokeStyle = chatStore.realtimeStatus === 'speaking' ? '#4facfe' : '#00f2fe'
    ctx.beginPath()
    const sliceW = canvasRef.value!.width / bufLen
    let x = 0
    for (let i = 0; i < bufLen; i++) {
      const v = dataArr[i] / 128.0
      const y = v * canvasRef.value!.height / 2
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)
      x += sliceW
    }
    ctx.stroke()
  }
  draw()
}

async function playQueue() {
  if (isPlaying.value || audioQueue.value.length === 0) return
  isPlaying.value = true
  while (audioQueue.value.length > 0 && chatStore.realtimeStatus === 'speaking') {
    const b64 = audioQueue.value.shift()!
    if (!b64 || !audioCtx) continue
    try {
      const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0))
      const buffer = await audioCtx.decodeAudioData(bytes.buffer)
      const src = audioCtx.createBufferSource()
      src.buffer = buffer
      src.connect(audioCtx.destination)
      currentSource = src
      src.start()
      await new Promise(r => src.onended = r)
      currentSource = null
    } catch (e) { console.warn("Audio play failed", e) }
  }
  isPlaying.value = false
}

watch(() => chatStore.realtimeMode, v => v ? startMic() : stopMic())
watch(() => chatStore.realtimeStatus, v => {
  if ((v === 'thinking' || v === 'speaking') && recorder?.state === 'recording') recorder.pause()
  else if (v === 'listening' && recorder?.state === 'paused') recorder.resume()
})
watch(() => chatStore.realtimeAudioChunks.length, () => {
  if (chatStore.realtimeAudioChunks.length > 0 && chatStore.realtimeStatus === 'speaking') {
    audioQueue.value.push(...chatStore.realtimeAudioChunks)
    chatStore.clearAudioChunks()
    playQueue()
  }
})

onUnmounted(() => stopMic())
</script>

<template>
  <Transition name="fade">
    <div v-if="chatStore.realtimeMode" class="realtime-overlay">
      <div class="panel">
        <div class="header">
          <NIcon :component="PulseOutline" size="18" />
          <span>实时语音模式</span>
          <span class="close" @click="chatStore.toggleRealtime()">×</span>
        </div>
        <canvas ref="canvasRef" width="300" height="100" class="waveform"></canvas>
        <div class="status">
          <NTag :type="chatStore.realtimeStatus === 'listening' ? 'success' : chatStore.realtimeStatus === 'speaking' ? 'info' : 'warning'">
            {{ chatStore.realtimeStatus === 'listening' ? '🎤 聆听中' : chatStore.realtimeStatus === 'speaking' ? '🔊 播报中' : '⏳ 思考中' }}
          </NTag>
          <NButton circle size="small" @click="chatStore.interruptRealtime()" :disabled="chatStore.realtimeStatus !== 'speaking'">
            <template #icon><NIcon><StopOutline /></NIcon></template>
          </NButton>
        </div>
        <p v-if="chatStore.realtimeReply" class="reply">{{ chatStore.realtimeReply }}</p>
        <NProgress v-if="chatStore.realtimeStatus === 'speaking'" :percentage="chatStore.audioProgress" :show-indicator="false" stroke-width="4" />
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.realtime-overlay { position: fixed; bottom: 20px; right: 20px; z-index: 1000; }
.panel { background: #1e1e22; border: 1px solid #333; border-radius: 12px; padding: 12px; width: 320px; box-shadow: 0 8px 32px rgba(0,0,0,0.5); backdrop-filter: blur(8px); }
.header { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; color: #ccc; font-weight: 600; font-size: 14px; }
.close { margin-left: auto; cursor: pointer; font-size: 18px; color: #888; }
.close:hover { color: #fff; }
.waveform { width: 100%; height: 80px; background: #18181c; border-radius: 8px; margin-bottom: 10px; }
.status { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.reply { font-size: 13px; color: #e0e0e0; background: #2a2a2d; padding: 8px; border-radius: 6px; margin: 0 0 8px; max-height: 80px; overflow-y: auto; line-height: 1.4; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease, transform 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(10px); }
</style>