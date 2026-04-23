<script setup lang="ts">
import { ref, onUnmounted, watch } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NIcon, NSpace, NTag, NSwitch, NDrawer, NDrawerContent } from 'naive-ui'
import { MicOutline, StopOutline, VolumeHighOutline, PulseOutline } from '@vicons/ionicons5'

const chatStore = useChatStore()
const canvasRef = ref<HTMLCanvasElement | null>(null)
let mediaRecorder: MediaRecorder | null = null
let audioContext: AudioContext | null = null
let analyser: AnalyserNode | null = null
let animationId: number = 0

// 初始化麦克风与音频分析
async function initAudio() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    chatStore.micActive = true
    
    audioContext = new AudioContext()
    analyser = audioContext.createAnalyser()
    analyser.fftSize = 256
    const source = audioContext.createMediaStreamSource(stream)
    source.connect(analyser)
    drawWaveform()

    // 分块发送 (200ms)
    mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' })
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0 && chatStore.realtimeStatus === 'listening') {
        const reader = new FileReader()
        reader.onloadend = () => {
          const base64 = (reader.result as string).split(',')[1]
          chatStore.sendAudioChunk(base64, false)
        }
        reader.readAsDataURL(e.data)
      }
    }
    // 自动停止时触发 is_final
    mediaRecorder.onstop = () => chatStore.sendAudioChunk('', true)
    
    mediaRecorder.start(200)
  } catch (err) {
    console.error("Mic access denied", err)
    chatStore.micActive = false
  }
}

function stopAudio() {
  mediaRecorder?.stop()
  audioContext?.close()
  cancelAnimationFrame(animationId)
  chatStore.micActive = false
  chatStore.sendAudioChunk('', true) // 最终触发
}

function drawWaveform() {
  if (!analyser || !canvasRef.value) return
  const ctx = canvasRef.value.getContext('2d')!
  const bufferLength = analyser.frequencyBinCount
  const dataArray = new Uint8Array(bufferLength)
  
  function draw() {
    animationId = requestAnimationFrame(draw)
    analyser!.getByteTimeDomainData(dataArray)
    ctx.clearRect(0, 0, canvasRef.value!.width, canvasRef.value!.height)
    ctx.lineWidth = 2
    ctx.strokeStyle = chatStore.realtimeStatus === 'speaking' ? '#4facfe' : '#00f2fe'
    ctx.beginPath()
    const sliceWidth = canvasRef.value!.width / bufferLength
    let x = 0
    for (let i = 0; i < bufferLength; i++) {
      const v = dataArray[i] / 128.0
      const y = v * canvasRef.value!.height / 2
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)
      x += sliceWidth
    }
    ctx.stroke()
  }
  draw()
}

// 监听状态自动启停
watch(() => chatStore.realtimeMode, (val) => {
  if (val) initAudio()
  else stopAudio()
})
watch(() => chatStore.realtimeStatus, (val) => {
  if (val === 'thinking' || val === 'speaking') mediaRecorder?.pause?.()
  else if (val === 'listening' && mediaRecorder?.state === 'paused') mediaRecorder?.resume?.()
})

onUnmounted(() => { stopAudio() })
</script>

<template>
  <Transition name="fade">
    <div v-if="chatStore.realtimeMode" class="realtime-overlay">
      <div class="realtime-panel">
        <div class="panel-header">
          <NIcon :component="PulseOutline" size="20" />
          <span>实时语音模式</span>
          <NButton text size="small" @click="chatStore.toggleRealtime()" class="close-btn">×</NButton>
        </div>
        
        <canvas ref="canvasRef" width="300" height="120" class="waveform-canvas"></canvas>
        
        <div class="status-bar">
          <NTag :type="chatStore.realtimeStatus === 'listening' ? 'success' : chatStore.realtimeStatus === 'speaking' ? 'info' : 'warning'">
            {{ chatStore.realtimeStatus === 'listening' ? '🎤 聆听中...' : chatStore.realtimeStatus === 'thinking' ? '🧠 思考中...' : chatStore.realtimeStatus === 'speaking' ? '🔊 播报中...' : '⏸️ 待机' }}
          </NTag>
          <NSpace>
            <NButton circle size="small" @click="chatStore.interruptRealtime()" :disabled="chatStore.realtimeStatus !== 'speaking'">
              <template #icon><NIcon><StopOutline /></NIcon></template>
            </NButton>
          </NSpace>
        </div>

        <div v-if="chatStore.realtimeReply" class="reply-bubble">
          <span class="role">🤖 AI:</span>
          <p>{{ chatStore.realtimeReply }}</p>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.realtime-overlay { position: fixed; bottom: 20px; right: 20px; z-index: 1000; }
.realtime-panel { background: #1e1e22; border: 1px solid #333; border-radius: 16px; padding: 16px; width: 340px; box-shadow: 0 8px 32px rgba(0,0,0,0.4); backdrop-filter: blur(10px); }
.panel-header { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; color: #ccc; font-weight: 600; }
.close-btn { margin-left: auto; color: #888; font-size: 18px; } .close-btn:hover { color: #fff; }
.waveform-canvas { width: 100%; height: 100px; background: #18181c; border-radius: 8px; margin-bottom: 12px; }
.status-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.reply-bubble { background: #2a2a2d; padding: 10px; border-radius: 8px; font-size: 13px; color: #e0e0e0; line-height: 1.5; }
.role { font-weight: bold; color: #4facfe; margin-bottom: 4px; display: block; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease, transform 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(10px); }
</style>