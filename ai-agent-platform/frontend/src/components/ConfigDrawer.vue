<!-- frontend/src/components/ConfigDrawer.vue -->
<template>
  <n-drawer v-model:show="showDrawer" width="500" placement="right">
    <n-drawer-content title="⚙️ 系统配置中心" closable>
      <!-- 导入导出按钮区域 -->
      <div style="margin-bottom: 12px; text-align: right;">
        <ConfigImportExport />
      </div>

      <n-tabs v-model:value="activeTab" type="line" animated>

        <!-- ===================== 模型配置（含超参数） ===================== -->
        <n-tab-pane name="models" tab="模型配置">
          <div class="panel-section">
            <h3>➕ 新增/编辑模型</h3>
            <n-form :model="modelForm" label-placement="left" label-width="100">
              <n-form-item label="名称" required>
                <n-input v-model:value="modelForm.name" :disabled="!!editingModelId" placeholder="唯一标识" />
              </n-form-item>
              <n-form-item label="类型">
                <n-select v-model:value="modelForm.type" :options="modelTypeOptions" />
              </n-form-item>
              <n-form-item label="URL">
                <n-input v-model:value="modelForm.base_url" placeholder="https://api.openai.com/v1" />
              </n-form-item>
              <n-form-item label="API Key">
                <n-input v-model:value="modelForm.api_key" type="password" show-password-on="click" placeholder="sk-..." />
              </n-form-item>
              <n-form-item label="模型名">
                <n-input v-model:value="modelForm.model_name" placeholder="gpt-4, Qwen/Qwen-7B-Chat" />
              </n-form-item>

              <n-divider>生成超参数</n-divider>
              <n-form-item label="Temperature">
                <n-slider v-model:value="modelForm.hyperparams.temperature" :min="0" :max="2" :step="0.01" />
                <span class="slider-value">{{ modelForm.hyperparams.temperature }}</span>
              </n-form-item>
              <n-form-item label="Top P">
                <n-slider v-model:value="modelForm.hyperparams.top_p" :min="0" :max="1" :step="0.01" />
                <span class="slider-value">{{ modelForm.hyperparams.top_p }}</span>
              </n-form-item>
              <n-form-item label="Max Tokens">
                <n-input-number v-model:value="modelForm.hyperparams.max_tokens" :min="1" :max="4096" style="width: 100%" />
              </n-form-item>
              <n-form-item label="Frequency Penalty">
                <n-slider v-model:value="modelForm.hyperparams.frequency_penalty" :min="-2" :max="2" :step="0.1" />
                <span class="slider-value">{{ modelForm.hyperparams.frequency_penalty }}</span>
              </n-form-item>
              <n-form-item label="Presence Penalty">
                <n-slider v-model:value="modelForm.hyperparams.presence_penalty" :min="-2" :max="2" :step="0.1" />
                <span class="slider-value">{{ modelForm.hyperparams.presence_penalty }}</span>
              </n-form-item>

              <n-form-item label="默认模型">
                <n-switch v-model:value="modelForm.is_default" />
              </n-form-item>

              <div class="form-actions">
                <n-button type="primary" @click="handleSaveModel" :loading="savingModel">
                  {{ editingModelId ? '更新模型' : '保存模型' }}
                </n-button>
                <n-button v-if="editingModelId" text @click="cancelEditModel">取消编辑</n-button>
              </div>
            </n-form>
          </div>

          <div class="panel-section">
            <h3>📦 已配置模型</h3>
            <n-empty v-if="configStore.models.length === 0" description="暂无模型配置" />
            <div v-else class="item-list">
              <div v-for="m in configStore.models" :key="m.id" class="list-item">
                <div class="model-info">
                  <span class="model-name">{{ m.name }}</span>
                  <n-tag size="small" :type="m.type === 'llm' ? 'info' : 'warning'">{{ m.type }}</n-tag>
                  <n-tag v-if="m.is_default" size="small" type="success">默认</n-tag>
                  <span class="model-detail">{{ m.model_name }}</span>
                </div>
                <div class="model-actions">
                  <n-button size="tiny" @click="editModel(m)">编辑</n-button>
                  <n-popconfirm @positive-click="deleteModel(m.id)">
                    <template #trigger>
                      <n-button size="tiny" type="error">删除</n-button>
                    </template>
                    确定要删除模型 "{{ m.name }}" 吗？
                  </n-popconfirm>
                </div>
              </div>
            </div>
          </div>
        </n-tab-pane>

        <!-- ===================== 知识库配置 ===================== -->
        <n-tab-pane name="knowledge" tab="知识库配置">
          <div class="panel-section">
            <h3>🧠 创建知识库</h3>
            <n-form :model="kbForm" label-placement="left" label-width="100">
              <n-form-item label="名称"><n-input v-model:value="kbForm.name" /></n-form-item>
              <n-form-item label="描述"><n-input v-model:value="kbForm.description" type="textarea" :rows="2" /></n-form-item>
              <n-form-item label="Embed 模型">
                <n-select v-model:value="kbForm.embed_model_id" :options="configStore.embedModels.map(m => ({ label: m.name, value: m.id }))" placeholder="选择向量化模型" />
              </n-form-item>
              <n-form-item label="Rerank 模型">
                <n-select v-model:value="kbForm.rerank_model_id" :options="configStore.rerankModels.map(m => ({ label: m.name, value: m.id }))" placeholder="可选" />
              </n-form-item>
              <n-form-item label="分段大小"><n-input-number v-model:value="kbForm.chunk_size" :min="100" :max="2000" /></n-form-item>
              <n-form-item label="Top K"><n-input-number v-model:value="kbForm.top_k" :min="1" :max="20" /></n-form-item>
              <n-button type="primary" block @click="handleCreateKB">创建知识库</n-button>
            </n-form>
          </div>

          <div class="panel-section">
            <h3>📁 已有知识库</h3>
            <n-empty v-if="configStore.knowledgeBases.length === 0" description="暂无知识库" />
            <div class="item-list">
              <div v-for="kb in configStore.knowledgeBases" :key="kb.id" class="list-item">
                <span>{{ kb.name }}</span>
                <n-tag size="small">{{ kb.vector_db_type }}</n-tag>
                <n-button size="tiny" type="error" @click="deleteKnowledgeBase(kb.id)">删除</n-button>
              </div>
            </div>
          </div>
        </n-tab-pane>

        <!-- ===================== 智能体配置（带删除功能） ===================== -->
        <n-tab-pane name="agents" tab="智能体配置">
          <div class="panel-section">
            <h3>📦 现有智能体</h3>
            <n-empty v-if="configStore.agents.length === 0" description="暂无智能体，请点击下方按钮创建" />
            <div class="item-list">
              <div v-for="agent in configStore.agents" :key="agent.id" class="list-item">
                <div class="model-info">
                  <span class="model-name">{{ agent.name }}</span>
                  <n-tag size="small">v{{ agent.version }}</n-tag>
                  <n-tag v-if="agent.is_active" size="small" type="success">活跃</n-tag>
                </div>
                <div class="model-actions">
                  <n-button size="tiny" @click="selectAndEditAgent(agent.id)">编辑</n-button>
                  <n-popconfirm @positive-click="deleteAgent(agent.id)">
                    <template #trigger>
                      <n-button size="tiny" type="error">删除</n-button>
                    </template>
                    确定要删除智能体 "{{ agent.name }}" 吗？此操作不可恢复。
                  </n-popconfirm>
                </div>
              </div>
            </div>
            <n-button type="primary" size="small" @click="createNewAgent" style="margin-top: 12px">➕ 新建智能体</n-button>
          </div>

          <div v-if="editingAgent" class="panel-section">
            <h3>✏️ 编辑智能体</h3>
            <n-form label-placement="left" label-width="100">
              <n-form-item label="名称" required>
                <n-input v-model:value="editingAgent.name" />
              </n-form-item>
              <n-form-item label="系统提示词">
                <n-input v-model:value="editingAgent.sys_prompt" type="textarea" :rows="4" />
              </n-form-item>
              <n-form-item label="关联模型">
                <n-select v-model:value="editingAgent.model_id" :options="configStore.models.map(m => ({ label: m.name, value: m.id }))" />
              </n-form-item>
              <n-form-item label="关联工具">
                <n-select v-model:value="editingAgent.tool_names" multiple :options="availableTools.map(t => ({ label: t.name, value: t.name }))" />
              </n-form-item>
              <n-form-item label="MCP 服务器 (JSON)">
                <n-input v-model:value="editingAgent.mcp_servers_str" type="textarea" :rows="3" placeholder='[{"name": "weather", "url": "http://localhost:8080"}]' />
              </n-form-item>
              <n-button type="primary" @click="saveAgent">💾 保存智能体</n-button>
              <n-button text style="margin-left: 8px" @click="editingAgent = null">取消</n-button>
            </n-form>
          </div>
        </n-tab-pane>

        <!-- ===================== 记忆系统 ===================== -->
        <n-tab-pane name="memory" tab="记忆系统">
          <n-alert type="info" title="💡 记忆策略说明" style="margin-bottom: 16px">
            RingBuffer 适合短对话，LongTerm 适合长期记忆（需配置 Embedding 模型），Compressed 需 LLM 支持。
          </n-alert>
          <div class="panel-section">
            <h3>🧩 记忆策略</h3>
            <n-form label-placement="left" label-width="100">
              <n-form-item label="策略类型">
                <n-select
                  v-model:value="chatStore.memoryConfig.strategy"
                  :options="[
                    { label: 'RingBuffer (固定窗口)', value: 'ring_buffer' },
                    { label: 'LongTerm (长期记忆)', value: 'long_term' },
                    { label: 'Compressed (LLM 压缩)', value: 'compressed' }
                  ]"
                />
              </n-form-item>
              <n-form-item v-if="chatStore.memoryConfig.strategy === 'ring_buffer'" label="窗口大小">
                <n-slider v-model:value="chatStore.memoryConfig.ring_buffer_size" :min="2" :max="20" :step="1" />
                <span class="slider-value">{{ chatStore.memoryConfig.ring_buffer_size }} 轮</span>
              </n-form-item>
              <n-form-item v-else-if="chatStore.memoryConfig.strategy === 'long_term'" label="检索阈值">
                <n-slider v-model:value="chatStore.memoryConfig.retrieval_threshold" :min="0.3" :max="0.9" :step="0.05" />
              </n-form-item>
              <n-form-item v-else label="说明">
                <n-tag type="warning">该策略需要 LLM 支持摘要功能，当前使用默认压缩逻辑</n-tag>
              </n-form-item>
            </n-form>
          </div>
        </n-tab-pane>

        <!-- ===================== 执行追踪 & 统计 ===================== -->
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

          <TokenStatPanel
            :total-tokens="chatStore.tokenStats.totalTokens"
            :prompt-tokens="chatStore.tokenStats.promptTokens"
            :completion-tokens="chatStore.tokenStats.completionTokens"
            :request-count="chatStore.tokenStats.requestCount"
          />

          <n-divider />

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
              查看全部 {{ chatStore.currentTraceSteps.length }} 个步骤
            </n-button>
          </div>
          <n-empty v-else description="暂无追踪记录，开启追踪后开始对话即可生成" />
        </n-tab-pane>

      </n-tabs>
    </n-drawer-content>
  </n-drawer>

  <TraceViewer v-model:show="chatStore.showTraceDrawer" :session-id="chatStore.activeBranch?.id" />
</template>

<script setup lang="ts">
import { ref, watch, computed, onMounted } from 'vue'
import {
  NDrawer, NDrawerContent, NTabs, NTabPane, NForm, NFormItem,
  NInput, NSelect, NInputNumber, NSwitch, NSlider, NButton,
  NTag, useMessage, NAlert, NDivider, NSpace, NEmpty, NPopconfirm
} from 'naive-ui'
import { useConfigStore } from '@/stores/configStore'
import { useChatStore } from '@/stores/chatStore'
import TraceViewer from './chat/TraceViewer.vue'
import TokenStatPanel from './chat/TokenStatPanel.vue'
import ConfigImportExport from './ConfigImportExport.vue'
import axios from 'axios'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [val: boolean] }>()
const showDrawer = computed({ get: () => props.show, set: (val) => emit('update:show', val) })

const message = useMessage()
const configStore = useConfigStore()
const chatStore = useChatStore()
const activeTab = ref('models')

// ===================== 模型配置 =====================
const modelTypeOptions = [
  { label: 'LLM (文本大模型)', value: 'llm' },
  { label: 'VLM (多模态模型)', value: 'vlm' },
  { label: 'Embedding', value: 'text_embed' },
  { label: 'Rerank', value: 'rerank' }
]
const defaultHyperparams = {
  temperature: 0.7,
  top_p: 0.9,
  max_tokens: 2048,
  frequency_penalty: 0,
  presence_penalty: 0
}
const modelForm = ref({
  name: '',
  type: 'llm',
  base_url: '',
  api_key: '',
  model_name: '',
  hyperparams: { ...defaultHyperparams },
  is_default: false
})
const editingModelId = ref<number | null>(null)
const savingModel = ref(false)

const resetModelForm = () => {
  modelForm.value = {
    name: '',
    type: 'llm',
    base_url: '',
    api_key: '',
    model_name: '',
    hyperparams: { ...defaultHyperparams },
    is_default: false
  }
  editingModelId.value = null
}

const editModel = (model: any) => {
  editingModelId.value = model.id
  modelForm.value = {
    name: model.name,
    type: model.type,
    base_url: model.base_url,
    api_key: model.api_key,
    model_name: model.model_name,
    hyperparams: model.hyperparams || { ...defaultHyperparams },
    is_default: model.is_default || false
  }
}

const cancelEditModel = () => resetModelForm()

const handleSaveModel = async () => {
  if (!modelForm.value.name.trim()) {
    message.warning('模型名称不能为空')
    return
  }
  savingModel.value = true
  try {
    const payload = {
      name: modelForm.value.name,
      type: modelForm.value.type,
      base_url: modelForm.value.base_url,
      api_key: modelForm.value.api_key,
      model_name: modelForm.value.model_name,
      hyperparams: modelForm.value.hyperparams,
      is_default: modelForm.value.is_default
    }
    if (editingModelId.value) {
      await configStore.updateModel(editingModelId.value, payload)
      message.success('模型配置已更新，热生效')
    } else {
      await configStore.createModel(payload)
      message.success('模型配置已创建')
    }
    await configStore.fetchModels()
    resetModelForm()
  } catch (e: any) {
    message.error(e.response?.data?.message || '操作失败')
  } finally {
    savingModel.value = false
  }
}

const deleteModel = async (id: number) => {
  try {
    await configStore.deleteModel(id)
    message.success('模型已删除')
    await configStore.fetchModels()
  } catch (e: any) {
    message.error(e.response?.data?.message || '删除失败')
  }
}

// ===================== 知识库配置 =====================
const kbForm = ref({
  name: '',
  description: '',
  embed_model_id: null as number | null,
  rerank_model_id: null as number | null,
  chunk_size: 800,
  top_k: 5
})

const handleCreateKB = async () => {
  if (!kbForm.value.name) {
    message.warning('知识库名称不能为空')
    return
  }
  try {
    await configStore.createKnowledgeBase(kbForm.value)
    message.success('知识库创建成功')
    await configStore.fetchKnowledgeBases()
    kbForm.value = { name: '', description: '', embed_model_id: null, rerank_model_id: null, chunk_size: 800, top_k: 5 }
  } catch (e: any) {
    message.error(e.response?.data?.message || '创建失败')
  }
}

const deleteKnowledgeBase = async (id: number) => {
  try {
    await axios.delete(`/api/knowledge/${id}`)
    message.success('知识库已删除')
    await configStore.fetchKnowledgeBases()
  } catch (e: any) {
    message.error(e.response?.data?.message || '删除失败')
  }
}

// ===================== 智能体配置（新增删除功能） =====================
const editingAgent = ref<any>(null)
const availableTools = ref<any[]>([])

const fetchToolsList = async () => {
  try {
    const res = await axios.get('/api/agents/tools')
    availableTools.value = res.data.data || []
  } catch (e) { console.error(e) }
}

const selectAndEditAgent = async (agentId: number) => {
  try {
    const res = await axios.get(`/api/agents/${agentId}`)
    const agent = res.data.data
    editingAgent.value = {
      id: agent.id,
      name: agent.name,
      sys_prompt: agent.config_json?.sys_prompt || '',
      model_id: agent.config_json?.model_id || null,
      tool_names: agent.config_json?.tool_names || [],
      mcp_servers_str: JSON.stringify(agent.config_json?.mcp_servers || [], null, 2)
    }
  } catch (e) {
    message.error('加载智能体失败')
  }
}

const createNewAgent = () => {
  editingAgent.value = {
    id: null,
    name: '',
    sys_prompt: '',
    model_id: configStore.models[0]?.id || null,
    tool_names: [],
    mcp_servers_str: '[]'
  }
}

const saveAgent = async () => {
  if (!editingAgent.value.name.trim()) {
    message.warning('智能体名称不能为空')
    return
  }
  if (!editingAgent.value.model_id) {
    message.warning('请选择关联模型')
    return
  }
  try {
    let mcp_servers = []
    try {
      mcp_servers = JSON.parse(editingAgent.value.mcp_servers_str || '[]')
    } catch { /* ignore */ }
    const payload = {
      name: editingAgent.value.name,
      model_id: editingAgent.value.model_id,
      sys_prompt: editingAgent.value.sys_prompt,
      tool_names: editingAgent.value.tool_names,
      mcp_servers
    }
    if (editingAgent.value.id) {
      await configStore.saveAgent({ ...payload, id: editingAgent.value.id })
      message.success('智能体已更新')
    } else {
      await configStore.saveAgent(payload)
      message.success('智能体已创建')
    }
    await configStore.fetchAgents()
    editingAgent.value = null
  } catch (e: any) {
    const err = e.response?.data?.detail || {}
    const msg = typeof err === 'string' ? err : (err.suggestion || err.message || '保存失败')
    message.error(msg)
  }
}

const deleteAgent = async (id: number) => {
  try {
    await configStore.deleteAgent(id)
    message.success('智能体已删除')
    await configStore.fetchAgents()
    if (editingAgent.value?.id === id) editingAgent.value = null
  } catch (e: any) {
    message.error(e.response?.data?.detail?.message || '删除失败')
  }
}

// ===================== 生命周期 =====================
watch(() => props.show, (val) => {
  if (val) {
    configStore.fetchModels()
    configStore.fetchKnowledgeBases()
    configStore.fetchAgents()
    fetchToolsList()
  }
})
onMounted(() => {
  configStore.fetchAgents()
  fetchToolsList()
})
</script>

<style scoped>
.panel-section { margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #333; }
.panel-section:last-child { border-bottom: none; }
.panel-section h3 { margin: 0 0 12px; font-size: 15px; font-weight: 600; color: #e0e0e0; }
.item-list { display: flex; flex-direction: column; gap: 8px; }
.list-item { display: flex; justify-content: space-between; align-items: center; padding: 8px; background: #222; border-radius: 6px; font-size: 13px; }
.model-info { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.model-name { font-weight: 500; }
.model-detail { color: #888; font-size: 11px; }
.model-actions { display: flex; gap: 6px; }
.slider-value { margin-left: 12px; color: #888; font-size: 12px; min-width: 40px; }
.form-actions { display: flex; gap: 12px; margin-top: 8px; }
.trace-preview { margin-top: 16px; }
.trace-preview h3 { margin: 0 0 12px; font-size: 14px; color: #ccc; }
</style>