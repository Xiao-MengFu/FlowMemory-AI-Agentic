<!-- frontend/src/views/KnowledgeView.vue -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { NSelect, NButton, NUpload, NCard, NSpace, NInput, NSlider, NSwitch, NTag, useMessage, type UploadFileInfo } from 'naive-ui'
import { useConfigStore, type SearchResult } from '@/stores/configStore'

const message = useMessage()
const configStore = useConfigStore()
const selectedKbId = ref<number | null>(null)
const queuedFiles = ref<UploadFileInfo[]>([])
const isUploading = ref(false)
const searchQuery = ref('')
const searchResults = ref<SearchResult[]>([])
const top_k = ref(5)
const threshold = ref(0.65)
const enable_rerank = ref(true)
const isSearching = ref(false)

// 监听 Store 加载状态
watch(() => configStore.knowledgeBases, (list) => {
  if (list.length > 0 && !selectedKbId.value) selectedKbId.value = list[0].id
}, { immediate: true })

// ✅ 两步上传流：拦截默认请求，改为手动提交
const handleBeforeUpload = ({ file }: { file: UploadFileInfo }) => {
  if (!selectedKbId.value) { message.warning('请先选择知识库'); return false }
  queuedFiles.value.push(file)
  return false // 阻止自动上传
}

const handleStartUpload = async () => {
  if (!selectedKbId.value || queuedFiles.value.length === 0) return
  isUploading.value = true
  try {
    const files = queuedFiles.value.map(f => f.file as File)
    await configStore.uploadFilesToKB(selectedKbId.value, files)
    message.success('文档向量化处理完成')
    queuedFiles.value = []
  } catch (e: any) {
    message.error(e.response?.data?.message || '上传失败')
  } finally { isUploading.value = false }
}

// ✅ 检索测试
const handleSearch = async () => {
  if (!selectedKbId.value || !searchQuery.value.trim()) return
  isSearching.value = true
  try {
    searchResults.value = await configStore.testSearch(
      selectedKbId.value, searchQuery.value, top_k.value, threshold.value, enable_rerank.value
    )
    message.info(`检索完成，返回 ${searchResults.value.length} 条相关片段`)
  } catch (e: any) {
    message.error('检索失败，请检查知识库状态')
  } finally { isSearching.value = false }
}
</script>

<template>
  <div class="knowledge-view">
    <div class="view-header">
      <h2>📚 RAG 知识库管理</h2>
      <n-space align="center">
        <span>当前知识库:</span>
        <n-select v-model:value="selectedKbId" :options="configStore.knowledgeBases.map(kb => ({label: kb.name, value: kb.id}))" style="width: 200px" />
        <n-button @click="configStore.fetchKnowledgeBases()">🔄 刷新</n-button>
      </n-space>
    </div>

    <n-divider />

    <!-- 1. 文档上传区 -->
    <n-card title="📤 文档上传与处理" size="small">
      <n-upload multiple :show-file-list="false" :before-upload="handleBeforeUpload" accept=".txt,.md,.pdf">
        <n-button>选择文件 (.txt/.md/.pdf)</n-button>
      </n-upload>
      <div v-if="queuedFiles.length > 0" class="file-queue">
        <n-tag v-for="f in queuedFiles" :key="f.id" type="info" size="small" style="margin: 4px">📎 {{ f.name }}</n-tag>
        <n-button type="primary" size="small" :loading="isUploading" @click="handleStartUpload" style="margin-left: 12px">
          {{ isUploading ? '处理中...' : '开始向量化' }}
        </n-button>
      </div>
      <p class="hint">💡 两步流：文件仅加入队列 → 点击「开始向量化」后批量提交后端处理</p>
    </n-card>

    <!-- 2. 检索测试区 -->
    <n-card title="🔍 检索测试" size="small" style="margin-top: 16px">
      <n-input v-model:value="searchQuery" placeholder="输入测试问题..." @keydown.enter="handleSearch" style="margin-bottom: 16px" />
      
      <!-- ✅ 修复：优化布局，分行显示参数，增加间距 -->
      <div class="search-controls">
        <!-- 第一行：数值调节参数 -->
        <div class="control-row">
          <div class="control-item">
            <span class="label">Top K:</span>
            <span class="value">{{ top_k }}</span>
            <n-slider v-model:value="top_k" :min="1" :max="10" class="slider" />
          </div>
          <div class="control-item">
            <span class="label">阈值:</span>
            <span class="value">{{ threshold }}</span>
            <n-slider v-model:value="threshold" :min="0.1" :max="0.9" :step="0.05" class="slider" />
          </div>
        </div>
        
        <!-- 第二行：操作区 -->
        <div class="control-row actions">
          <n-switch v-model:value="enable_rerank">
            <template #checked>开启 Rerank</template>
            <template #unchecked>关闭 Rerank</template>
          </n-switch>
          <n-button type="primary" @click="handleSearch" :loading="isSearching" class="search-btn">
            执行检索
          </n-button>
        </div>
      </div>

      <!-- 结果卡片流 -->
      <n-space v-if="searchResults.length > 0" vertical style="margin-top: 16px">
        <n-card v-for="res in searchResults" :key="res.index" size="small" :bordered="false">
          <template #header>
            <n-space align="center">
              <n-tag type="success" size="small">[{{ res.index }}]</n-tag>
              <span class="source-tag">来源: {{ res.source }}</span>
              <n-tag :type="res.score > 0.8 ? 'success' : 'warning'" size="small">相关度: {{ res.score.toFixed(3) }}</n-tag>
            </n-space>
          </template>
          <p class="content-text">{{ res.content }}</p>
        </n-card>
      </n-space>
      <n-empty v-else-if="!isSearching" description="输入问题并点击检索查看引用结果" style="margin-top: 24px" />
    </n-card>
  </div>
</template>

<style scoped>
.knowledge-view { max-width: 900px; margin: 0 auto; padding: 20px; }
.view-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.file-queue { display: flex; align-items: center; flex-wrap: wrap; margin-top: 12px; }
.hint { font-size: 12px; color: #888; margin-top: 8px; }
.source-tag { color: #888; font-size: 12px; }
.content-text { font-size: 13px; line-height: 1.6; color: #ccc; white-space: pre-wrap; }

/* ✅ 修复：检索控件布局样式 */
.search-controls {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.control-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.control-item {
  display: flex;
  align-items: center;
  flex: 1;
  gap: 12px;
}

.label {
  min-width: 50px;
  font-size: 13px;
  color: #a0a0a0;
}

.value {
  min-width: 30px;
  font-weight: bold;
  color: #e0e0e0;
}

.slider {
  flex: 1;
  min-width: 120px;
}

.actions {
  justify-content: flex-end;
  gap: 12px;
}

.search-btn {
  min-width: 100px;
}
</style>