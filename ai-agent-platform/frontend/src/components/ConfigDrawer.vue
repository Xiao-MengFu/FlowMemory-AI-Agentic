<!-- frontend/src/components/ConfigDrawer.vue -->
<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { NDrawer, NDrawerContent, NTabs, NTabPane, NDataTable, NButton, NForm, NFormItem, NInput, NSelect, NInputNumber, useMessage } from 'naive-ui'
import { useConfigStore } from '@/stores/configStore'

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ 'update:show': [val: boolean] }>()

// ✅ 正确的双向绑定
const showDrawer = computed({
  get: () => props.show,
  set: (val) => emit('update:show', val)
})

const message = useMessage()
const configStore = useConfigStore()
const activeTab = ref('models')

// 模型表单
const modelForm = ref({ 
  name: '', 
  type: 'llm', 
  base_url: '', 
  api_key: '', 
  model_name: '' 
})

const modelTypeOptions = [
  { label: 'LLM (文本大模型)', value: 'llm' },
  { label: 'VLM (多模态模型)', value: 'vlm' },
  { label: 'Embedding (向量化)', value: 'text_embed' },
  { label: 'Rerank (重排序)', value: 'rerank' }
]

// 知识库表单
const kbForm = ref({ 
  name: '', 
  description: '', 
  embed_model_id: null as number | null, 
  rerank_model_id: null as number | null, 
  chunk_size: 800, 
  top_k: 5 
})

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
  } catch (e: any) { 
    message.error(e.response?.data?.message || '创建失败') 
  }
}

const handleCreateKB = async () => {
  try {
    await configStore.createKnowledgeBase(kbForm.value)
    message.success('知识库创建成功')
    configStore.fetchKnowledgeBases()
    kbForm.value = { name: '', description: '', embed_model_id: null, rerank_model_id: null, chunk_size: 800, top_k: 5 }
  } catch (e: any) { 
    message.error(e.response?.data?.message || '创建失败') 
  }
}
</script>

<template>
  <n-drawer v-model:show="showDrawer" width="720" placement="right">
    <n-drawer-content title="⚙️ 配置面板" closable>
      <n-tabs v-model:value="activeTab" type="line" animated>
        <!-- 模型配置 Tab -->
        <n-tab-pane name="models" tab="模型管理">
          <div class="panel-section">
            <h3>➕ 新增模型</h3>
            <n-form :model="modelForm" label-placement="left" label-width="80">
              <n-form-item label="名称">
                <n-input v-model:value="modelForm.name" />
              </n-form-item>
              <n-form-item label="类型">
                <n-select v-model:value="modelForm.type" :options="modelTypeOptions" />
              </n-form-item>
              <n-form-item label="模型名">
                <n-input v-model:value="modelForm.model_name" placeholder="如: Qwen/Qwen2.5-7B" />
              </n-form-item>
              <n-form-item label="Base URL">
                <n-input v-model:value="modelForm.base_url" />
              </n-form-item>
              <n-form-item label="API Key">
                <n-input v-model:value="modelForm.api_key" type="password" show-password-on="click" />
              </n-form-item>
              <n-button type="primary" block @click="handleCreateModel" :loading="configStore.isLoading">
                保存模型
              </n-button>
            </n-form>
          </div>
          <div class="panel-section">
            <h3>📦 已配置模型</h3>
            <n-data-table 
              size="small" 
              :columns="[
                { title: '名称', key: 'name' }, 
                { title: '类型', key: 'type' },
                { title: '默认', key: 'is_default', render: (row: any) => row.is_default ? '✅' : '❌' }
              ]" 
              :data="configStore.models" 
              :pagination="false" 
            />
          </div>
        </n-tab-pane>

        <!-- 知识库配置 Tab -->
        <n-tab-pane name="knowledge" tab="知识库配置">
          <div class="panel-section">
            <h3>🧠 创建知识库</h3>
            <n-form :model="kbForm" label-placement="left" label-width="80">
              <n-form-item label="名称">
                <n-input v-model:value="kbForm.name" />
              </n-form-item>
              <n-form-item label="描述">
                <n-input v-model:value="kbForm.description" type="textarea" :rows="2" />
              </n-form-item>
              <n-form-item label="Embed">
                <n-select 
                  v-model:value="kbForm.embed_model_id" 
                  :options="configStore.embedModels.map(m => ({label: m.name, value: m.id}))" 
                  placeholder="选择向量化模型" 
                />
              </n-form-item>
              <n-form-item label="Rerank">
                <n-select 
                  v-model:value="kbForm.rerank_model_id" 
                  :options="configStore.rerankModels.map(m => ({label: m.name, value: m.id}))" 
                  placeholder="可选：重排模型" 
                />
              </n-form-item>
              <n-form-item label="分段大小">
                <n-input-number v-model:value="kbForm.chunk_size" :min="100" :max="2000" />
              </n-form-item>
              <n-form-item label="Top K">
                <n-input-number v-model:value="kbForm.top_k" :min="1" :max="20" />
              </n-form-item>
              <n-button type="primary" block @click="handleCreateKB" :loading="configStore.isLoading">
                创建知识库
              </n-button>
            </n-form>
          </div>
        </n-tab-pane>
      </n-tabs>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.panel-section { 
  margin-bottom: 24px; 
}
.panel-section h3 { 
  margin: 0 0 12px; 
  font-size: 15px; 
  font-weight: 600; 
  color: #e0e0e0; 
}
</style>