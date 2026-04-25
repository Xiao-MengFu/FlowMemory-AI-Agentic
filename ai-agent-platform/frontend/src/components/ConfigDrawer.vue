<!-- frontend/src/components/ConfigDrawer.vue -->
<script setup lang="ts">
import { ref, watch, computed, onMounted } from 'vue'
import { 
  NDrawer, NDrawerContent, NTabs, NTabPane, NForm, NFormItem, 
  NInput, NSelect, NInputNumber, NSwitch, NSlider, NButton, 
  NTable, NTag, useMessage, NAlert, NDivider, NSpace, NEmpty
} from 'naive-ui'
import { useConfigStore } from '@/stores/configStore'
import { useChatStore } from '@/stores/chatStore'
import TraceViewer from './chat/TraceViewer.vue'
import TokenStatPanel from './chat/TokenStatPanel.vue'
import axios from 'axios'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [val: boolean] }>()
const showDrawer = computed({ get: () => props.show, set: (val) => emit('update:show', val) })

const message = useMessage()
const configStore = useConfigStore()
const chatStore = useChatStore()
const activeTab = ref('models')

// ========== 模型配置 ==========
const modelForm = ref({ name: '', type: 'llm', base_url: '', api_key: '', model_name: '' })
const modelTypeOptions = [
  { label: 'LLM (文本大模型)', value: 'llm' },
  { label: 'VLM (多模态模型)', value: 'vlm' },
  { label: 'Embedding', value: 'text_embed' },
  { label: 'Rerank', value: 'rerank' }
]

// ========== 知识库配置 ==========
const kbForm = ref({ name: '', description: '', embed_model_id: null as number | null, rerank_model_id: null as number | null, chunk_size: 800, top_k: 5 })

// ========== 智能体配置（新增）==========
const selectedAgentId = ref<number | null>(null)
const editingAgent = ref<any>(null)
const availableTools = ref<any[]>([])

const agentOptions = computed(() => 
  configStore.agents.map(a => ({ label: a.name, value: a.id }))
)

// 获取工具列表
const fetchToolsList = async () => {
  try {
    const res = await axios.get('/api/agents/tools')
    availableTools.value = res.data.data || []
  } catch (e) {
    console.error('Failed to fetch tools', e)
  }
}

// 编辑智能体
const editAgent = async () => {
  if (!selectedAgentId.value) return
  try {
    const res = await axios.get(`/api/agents/${selectedAgentId.value}`)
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

// 新建智能体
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

// 保存智能体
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
    } catch {
      message.warning('MCP 服务器配置格式错误，已忽略')
    }
    const payload = {
      name: editingAgent.value.name,
      model_id: editingAgent.value.model_id,
      sys_prompt: editingAgent.value.sys_prompt,
      tool_names: editingAgent.value.tool_names,
      mcp_servers
    }
    await configStore.saveAgent(payload)
    message.success('智能体保存成功')
    await configStore.fetchAgents()
    editingAgent.value = null
    selectedAgentId.value = null
  } catch (e: any) {
    message.error(e.response?.data?.detail || '保存失败')
  }
}

// ========== 生命周期 ==========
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

// ========== 模型和知识库的创建方法 ==========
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

const availableSkills = ref<any[]>([])
const fetchSkillsList = async () => {
  const res = await axios.get('/api/skills')
  availableSkills.value = res.data.data || []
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

        <!-- Tab 3: 智能体配置（新增） -->
        <n-tab-pane name="agents" tab="智能体配置">
          <div class="panel-section">
            <h3>📦 现有智能体</h3>
            <n-space align="center">
              <n-select v-model:value="selectedAgentId" :options="agentOptions" placeholder="选择智能体" style="width: 180px" />
              <n-button size="small" @click="editAgent">✏️ 编辑</n-button>
              <n-button size="small" type="primary" @click="createNewAgent">➕ 新建</n-button>
            </n-space>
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
              <n-form-item label="关联技能">
                <n-select v-model:value="editingAgent.skill_names" multiple :options="availableSkills.map(s => ({ label: s.name, value: s.name }))" />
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

        <!-- Tab 4: 记忆系统 -->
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
            </n-form>
          </div>
        </n-tab-pane>

        <!-- Tab 5: 执行追踪 & 统计 -->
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
            :total-tokens="1250" 
            :prompt-tokens="800" 
            :completion-tokens="450" 
            :request-count="3"
            :estimated-cost="0.0125"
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
              查看全部 {{ chatStore.currentTraceSteps.length }} 个步骤 →
            </n-button>
          </div>
          <n-empty v-else description="暂无追踪记录，开启追踪后开始对话即可生成" />
        </n-tab-pane>

      </n-tabs>
    </n-drawer-content>
  </n-drawer>

  <!-- 全局 TraceViewer -->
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