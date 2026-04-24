<script setup lang="ts">
import { ref, onUnmounted, watch, nextTick } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { NButton, NIcon, NSpace, NTag, NSwitch, NDrawer, NDrawerContent, NProgress } from 'naive-ui'
import { MicOutline, StopOutline, VolumeHighOutline, PulseOutline, PlayOutline, PauseOutline } from '@vicons/ionicons5'

const chatStore = useChatStore()
const canvasRef = ref<HTMLCanvasElement | null>(null)
const audioContextRef = ref<AudioContext | null>(null)
const analyserRef = ref<AnalyserNode | null>(null)
const sourceRef = ref<MediaStreamAudioSourceNode | null>(null)
const animationIdRef = ref<number>(0)

// 音频播放控制
const audioBufferRef = ref<AudioBuffer | null>(null)
const audioSourceRef = ref<AudioBufferSourceNode | null>(null)
const isPlayingRef = ref(false)

let mediaRecorder: MediaRecorder | null = null

// 初始化音频上下文
async function initAudioContext() {
  if (audioContextRef.value) return
  audioContextRef.value = new (window.AudioContext || (window as any).webkitAudioContext)()
  analyserRef.value = audioContextRef.value.createAnalyser()
  analyserRef.value.fftSize = 256
  drawWaveform()
}

// 初始化麦克风与音频分析
async function initMic() {
  if (!navigator.mediaDevices?.getUserMedia) {
    chatStore.micActive = false
    return
  }
  try {
    await initAudioContext()
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    chatStore.micActive = true
    
    sourceRef.value = audioContextRef.value!.createMediaStreamSource(stream)
    sourceRef.value.connect(analyserRef.value!)
    
    // 分块发送 (200ms)
    mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' })
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0 && chatStore.realtimeStatus === 'listening') {
        const reader = new FileReader()
        reader.onloadend = () => {
          const base64 = (reader.result as string).split(',')[1]
          // ✅ 修复：使用 chatStore 的 sendAudioChunk 方法
          if (typeof chatStore.sendAudioChunk === 'function') {
            chatStore.sendAudioChunk(base64, false)
          } else {
            console.warn('sendAudioChunk not available')
          }
        }
        reader.readAsDataURL(e.data)
      }
    }
    mediaRecorder.onstop = () => {
      if (typeof chatStore.sendAudioChunk === 'function') {
        chatStore.sendAudioChunk('', true)
      }
    }
    mediaRecorder.start(200)
  } catch (err) {
    console.error("Mic access denied", err) 
    chatStore.micActive = false
  }
}

// 停止麦克风
function stopMic() {
  mediaRecorder?.stop()
  sourceRef.value?.disconnect()
  cancelAnimationFrame(animationIdRef.value)
  chatStore.micActive = false
  // ✅ 修复：检查函数是否存在
  if (typeof chatStore.sendAudioChunk === 'function') {
    chatStore.sendAudioChunk('', true)
  }
}

// 绘制波形
function drawWaveform() {
  if (!analyserRef.value || !canvasRef.value) return
  const ctx = canvasRef.value.getContext('2d')!
  const bufferLength = analyserRef.value.frequencyBinCount
  const dataArray = new Uint8Array(bufferLength)
  
  function draw() {
    animationIdRef.value = requestAnimationFrame(draw)
    analyserRef.value!.getByteTimeDomainData(dataArray)
    
    ctx.fillStyle = '#18181c'
    ctx.fillRect(0, 0, canvasRef.value!.width, canvasRef.value!.height)
    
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

// 播放音频流
async function playAudioStream(base64Chunks: string[]) {
  if (!audioContextRef.value) await initAudioContext()
  
  for (const b64 of base64Chunks) {
    if (chatStore.realtimeStatus !== 'speaking') break
    
    try {
      const audioData = atob(b64)
      const buffer = new ArrayBuffer(audioData.length)
      const view = new Uint8Array(buffer)
      for (let i = 0; i < audioData.length; i++) {
        view[i] = audioData.charCodeAt(i)
      }
      
      // 解码 PCM (简化：假设 24kHz 16bit mono)
      const audioBuffer = await audioContextRef.value!.decodeAudioData(
        new Blob([buffer], { type: 'audio/wav' }).arrayBuffer()
      )
      
      const source = audioContextRef.value!.createBufferSource()
      source.buffer = audioBuffer
      source.connect(audioContextRef.value!.destination)
      source.start()
      
      await new Promise(resolve => source.onended = resolve)
    } catch (e) {
      console.warn("Audio play failed", e)
    }
  }
}
 
// 监听状态自动启停
watch(() => chatStore.realtimeMode, (val) => {
  if (val) initMic()
  else stopMic()
})

watch(() => chatStore.realtimeStatus, async (val) => {
  if (val === 'thinking' || val === 'speaking') {
    mediaRecorder?.pause?.()
  } else if (val === 'listening' && mediaRecorder?.state === 'paused') {
    mediaRecorder?.resume?.()
  }
})

// 监听音频回复
watch(() => chatStore.realtimeAudioChunks, async (chunks) => {
  if (chunks.length > 0 && chatStore.realtimeStatus === 'speaking') {
    await playAudioStream(chunks)
    chatStore.clearAudioChunks()
  }
})

onUnmounted(() => {
  stopMic()
  if (audioContextRef.value) {
    audioContextRef.value.close()
  }
})
</script>

<template>
  <Transition name="fade">
    <div v-if="chatStore.realtimeMode" class="realtime-overlay">
      <div class="realtime-panel">
        <div class="panel-header">
          <NIcon :component="PulseOutline" size="20" />
          <span>实时语音模式</span>
          <span class="close-btn" @click="chatStore.toggleRealtime()">×</span>
        </div>
        
        <canvas ref="canvasRef" width="300" height="120" class="waveform-canvas"></canvas>
        
        <div class="status-bar">
          <NTag :type="chatStore.realtimeStatus === 'listening' ? 'success' : chatStore.realtimeStatus === 'speaking' ? 'info' : 'warning'">
            {{ 
              chatStore.realtimeStatus === 'listening' ? '🎤 聆听中...' : 
              chatStore.realtimeStatus === 'thinking' ? '🧠 思考中...' : 
              chatStore.realtimeStatus === 'speaking' ? '🔊 播报中...' : '⏸️ 待机' 
            }}
          </NTag>
          <NSpace>
            <NButton circle size="small" @click="chatStore.interruptRealtime()" :disabled="chatStore.realtimeStatus !== 'speaking'">
              <template #icon><NIcon><StopOutline /></NIcon></template>
            </NButton>
          </NSpace>
        </div>

        <div v-if="chatStore.realtimeReply" class="reply-bubble">
          <span class="role">🤖 AI: </span>
          <p>{{ chatStore.realtimeReply }}</p>
        </div>
       
        <div v-if="chatStore.realtimeStatus === 'speaking'" class="progress-bar">
          <n-progress type="line" :percentage="chatStore.audioProgress" :show-indicator="false" />
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.realtime-overlay { position: fixed; bottom: 20px; right: 20px; z-index: 1000; }
.realtime-panel { 
  background: #1e1e22; 
  border: 1px solid #333; 
  border-radius: 16px; 
  padding: 16px; 
  width: 340px; 
  box-shadow: 0 8px 32px rgba(0,0,0,0.4); 
  backdrop-filter: blur(10px); 
}
.panel-header { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; color: #ccc; font-weight: 600; }
.close-btn { margin-left: auto; color: #888; font-size: 18px; cursor: pointer; }
.close-btn:hover { color: #fff; }
.waveform-canvas { width: 100%; height: 100px; background: #18181c; border-radius: 8px; margin-bottom: 12px; }
.status-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.reply-bubble { 
  background: #2a2a2d; 
  padding: 10px; 
  border-radius: 8px; 
  font-size: 13px; 
  color: #e0e0e0; 
  line-height: 1.5; 
  max-height: 100px; 
  overflow-y: auto; 
}
.role { font-weight: bold; color: #4facfe; margin-bottom: 4px; display: block; }
.progress-bar { margin-top: 8px; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease, transform 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: translateY(10px); }
</style>