<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { NDrawer, NDrawerContent, NTabs, NTabPane, NForm, NFormItem, NInput, NSelect, NInputNumber, NSwitch, NSlider, NButton, NTable, NTag, useMessage, NAlert, NDivider } from 'naive-ui'
import { useConfigStore } from '@/stores/configStore'
import { useChatStore } from '@/stores/chatStore'
import TraceViewer from './chat/TraceViewer.vue'
import TokenStatPanel from './chat/TokenStatPanel.vue'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [val: boolean] }>()
const showDrawer = computed({ get: () => props.show, set: (val) => emit('update:show', val) })

const message = useMessage()
const configStore = useConfigStore()
const chatStore = useChatStore()
const activeTab = ref('models')

// 🔹 模型表单
const modelForm = ref({ name: '', type: 'llm', base_url: '', api_key: '', model_name: '' })
const modelTypeOptions = [
  { label: 'LLM (文本大模型)', value: 'llm' },
  { label: 'VLM (多模态模型)', value: 'vlm' },
  { label: 'Embedding', value: 'text_embed' },
  { label: 'Rerank', value: 'rerank' }
]

// 🔹 知识库表单
const kbForm = ref({ name: '', description: '', embed_model_id: null as number | null, rerank_model_id: null as number | null, chunk_size: 800, top_k: 5 })

// 🔹 Phase 4: 监听 Store 加载
watch(() => props.show, (val) => {
  if (val) {
    configStore.fetchModels()
    configStore.fetchKnowledgeBases()
  }
})

const handleCreateModel = async () => {
  try {
    await configStore.createModel(modelForm.value)
    message.success('模型配置已保存')
    configStore.fetchModels()
    modelForm.value = { name: '', type: 'llm', base_url: '', api_key: '', model_name: '' }
  } catch (e: any) { message.error(e.response?.data?.message || '创建失败') }
}

const handleCreateKB = async () => {
  try {
    await configStore.createKnowledgeBase(kbForm.value)
    message.success('知识库创建成功')
    configStore.fetchKnowledgeBases()
    kbForm.value = { name: '', description: '', embed_model_id: null, rerank_model_id: null, chunk_size: 800, top_k: 5 }
  } catch (e: any) { message.error(e.response?.data?.message || '创建失败') }
}
</script>

<template>
  <n-drawer v-model:show="showDrawer" width="450" placement="right">
    <n-drawer-content title="⚙️ 系统配置中心" closable>
      <n-tabs v-model:value="activeTab" type="line" animated>
        
        <!-- Tab 1: 模型配置 -->
        <n-tab-pane name="models" tab="模型配置">
          <div class="panel-section">
            <h3>➕ 新增模型</h3>
            <n-form :model="modelForm" label-placement="left" label-width="80">
              <n-form-item label="名称"><n-input v-model:value="modelForm.name" /></n-form-item>
              <n-form-item label="类型">
                <n-select v-model:value="modelForm.type" :options="modelTypeOptions" />
              </n-form-item>
              <n-form-item label="URL"><n-input v-model:value="modelForm.base_url" /></n-form-item>
              <n-form-item label="Key"><n-input v-model:value="modelForm.api_key" type="password" show-password-on="click" /></n-form-item>
              <n-form-item label="模型名"><n-input v-model:value="modelForm.model_name" /></n-form-item>
              <n-button type="primary" block @click="handleCreateModel">保存模型</n-button>
            </n-form>
          </div>
          <div class="panel-section">
            <h3>📦 已配置模型</h3>
            <n-empty v-if="configStore.models.length === 0" description="暂无模型配置" />
            <div v-else class="item-list">
              <div v-for="m in configStore.models" :key="m.id" class="list-item">
                <span>{{ m.name }} ({{ m.type }})</span>
                <n-tag size="small" :type="m.is_default ? 'success' : 'info'">{{ m.model_name }}</n-tag>
              </div>
            </div>
          </div>
        </n-tab-pane>

        <!-- Tab 2: 知识库配置 -->
        <n-tab-pane name="knowledge" tab="知识库配置">
          <div class="panel-section">
            <h3>🧠 创建知识库</h3>
            <n-form :model="kbForm" label-placement="left" label-width="80">
              <n-form-item label="名称"><n-input v-model:value="kbForm.name" /></n-form-item>
              <n-form-item label="描述"><n-input v-model:value="kbForm.description" type="textarea" :rows="2" /></n-form-item>
              <n-form-item label="Embed">
                <n-select v-model:value="kbForm.embed_model_id" :options="configStore.embedModels.map(m => ({label: m.name, value: m.id}))" placeholder="选择向量化模型" />
              </n-form-item>
              <n-form-item label="Rerank">
                <n-select v-model:value="kbForm.rerank_model_id" :options="configStore.rerankModels.map(m => ({label: m.name, value: m.id}))" placeholder="可选" />
              </n-form-item>
              <n-form-item label="分段大小"><n-input-number v-model:value="kbForm.chunk_size" :min="100" :max="2000" /></n-form-item>
              <n-form-item label="Top K"><n-input-number v-model:value="kbForm.top_k" :min="1" :max="20" /></n-form-item>
              <n-button type="primary" block @click="handleCreateKB">创建知识库</n-button>
            </n-form>
          </div>
        </n-tab-pane>

        <!-- 🔹 Phase 4: Tab 3: 记忆系统 -->
        <n-tab-pane name="memory" tab="记忆系统">
          <n-alert type="info" title="💡 记忆策略说明" style="margin-bottom: 16px">
            不同策略适用于不同场景：RingBuffer 适合短对话，LongTerm 适合长期记忆，Compressed 适合上下文压缩
          </n-alert>
          <div class="panel-section">
            <h3>🧩 短期记忆策略</h3>
            <n-form label-placement="left" label-width="100">
              <n-form-item label="策略类型">
                <n-select 
                  v-model:value="chatStore.memoryConfig.strategy" 
                  :options="[
                    {label: 'RingBuffer (固定窗口)', value: 'ring_buffer'},
                    {label: 'LongTerm (长期记忆)', value: 'long_term'},
                    {label: 'Compressed (LLM 压缩)', value: 'compressed'}
                  ]" 
                />
              </n-form-item>
              <n-form-item v-if="chatStore.memoryConfig.strategy === 'ring_buffer'" label="窗口大小">
                <n-slider v-model:value="chatStore.memoryConfig.ring_buffer_size" :min="2" :max="20" :step="1" />
                <span class="slider-value">{{ chatStore.memoryConfig.ring_buffer_size }} 轮</span>
              </n-form-item>
              <n-form-item v-else-if="chatStore.memoryConfig.strategy === 'long_term'" label="检索阈值">
                <n-slider v-model:value="chatStore.memoryConfig.retrieval_threshold" :min="0.3" :max="0.9" :step="0.05" />
                <span class="slider-value">{{ chatStore.memoryConfig.retrieval_threshold }}</span>
              </n-form-item>
              <n-form-item v-else label="说明">
                <n-tag type="warning">该策略需要 LLM 支持摘要功能，当前使用默认压缩逻辑</n-tag>
              </n-form-item>
            </n-form>
          </div>
        </n-tab-pane>

        <!-- 🔹 Phase 4: Tab 4: 执行追踪 & 统计 -->
        <n-tab-pane name="tracing" tab="执行追踪">
          <div class="panel-section">
            <h3>🔍 追踪设置</h3>
            <n-form>
              <n-form-item label="开启追踪">
                <n-switch v-model:value="chatStore.enableTracing">
                  <template #checked>已开启 (记录每一步推理)</template>
                  <template #unchecked>已关闭</template>
                </n-switch>
              </n-form-item>
              <n-form-item label="当前会话">
                <n-button size="small" @click="chatStore.showTraceDrawer = true" :disabled="chatStore.currentTraceSteps.length === 0">
                  查看最近一次推理步骤
                </n-button>
              </n-form-item>
            </n-form>
          </div>

          <n-divider />

          <!-- Token 统计面板 -->
          <TokenStatPanel 
            :total-tokens="1250" 
            :prompt-tokens="800" 
            :completion-tokens="450" 
            :request-count="3"
            :estimated-cost="0.0125"
          />

          <n-divider />

          <!-- 最近步骤预览 -->
          <div v-if="chatStore.currentTraceSteps.length > 0" class="trace-preview">
            <h3>📋 最近执行步骤</h3>
            <n-timeline size="small">
              <n-timeline-item 
                v-for="step in chatStore.currentTraceSteps.slice(-3)" 
                :key="step.id" 
                :type="step.step_type === 'act' ? 'success' : 'info'" 
                :title="step.step_type"
              >
                {{ step.output_data?.substring?.(0, 100) || '无输出' }}{{ (step.output_data?.length || 0) > 100 ? '...' : '' }}
              </n-timeline-item>
            </n-timeline>
            <n-button size="small" block @click="chatStore.showTraceDrawer = true" style="margin-top: 12px">
              查看全部 {{ chatStore.currentTraceSteps.length }} 个步骤 →
            </n-button>
          </div>
          <n-empty v-else description="暂无追踪记录，开启追踪后开始对话即可生成" />
        </n-tab-pane>

      </n-tabs>
    </n-drawer-content>
  </n-drawer>

  <!-- 🔹 集成 TraceViewer 抽屉 -->
  <TraceViewer v-model:show="chatStore.showTraceDrawer" :session-id="chatStore.activeBranch?.id" />
</template>

<style scoped>
.panel-section { margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #333; }
.panel-section:last-child { border-bottom: none; }
.panel-section h3 { margin: 0 0 12px; font-size: 15px; font-weight: 600; color: #e0e0e0; }
.item-list { display: flex; flex-direction: column; gap: 8px; }
.list-item { display: flex; justify-content: space-between; align-items: center; padding: 8px; background: #222; border-radius: 6px; font-size: 13px; }
.slider-value { margin-left: 12px; color: #888; font-size: 12px; }
.trace-preview { margin-top: 16px; }
.trace-preview h3 { margin: 0 0 12px; font-size: 14px; color: #ccc; }
</style>