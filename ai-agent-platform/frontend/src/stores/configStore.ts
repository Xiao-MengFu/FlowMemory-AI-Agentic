// frontend/src/stores/configStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface ModelItem { 
  id: number; name: string; type: string; base_url: string; is_default: boolean; model_name: string;
  hyperparams?: Record<string, any>;
}
export interface KBItem { 
  id: number; name: string; description: string; vector_db_type: string; embed_model_id: number; created_at: string 
}
export interface SearchResult { 
  index: number; content: string; score: number; source: string; metadata: Record<string, any> 
}
export interface AgentItem {
  id: number; name: string; version: number; is_active: boolean; created_at: string;
  config_json: { model_id: number; sys_prompt: string; tool_names: string[]; mcp_servers: any[] }
}

export const useConfigStore = defineStore('config', () => {
  const models = ref<ModelItem[]>([])
  const knowledgeBases = ref<KBItem[]>([])
  const agents = ref<AgentItem[]>([])
  const isLoading = ref(false)
  const errorMsg = ref('')

  const embedModels = computed(() => models.value.filter(m => ['text_embed', 'TEXT_EMBED'].includes(m.type)))
  const rerankModels = computed(() => models.value.filter(m => ['rerank', 'RERANK'].includes(m.type)))

  async function fetchModels() {
    try {
      const res = await axios.get('/api/models')
      models.value = res.data.data || []
    } catch (e: any) { errorMsg.value = e.message }
  }

  async function fetchKnowledgeBases() {
    isLoading.value = true
    try {
      const res = await axios.get('/api/knowledge', { params: { page: 1, page_size: 100 } })
      knowledgeBases.value = res.data.data || []
    } catch (e: any) { errorMsg.value = e.message }
    finally { isLoading.value = false }
  }

  async function fetchAgents() {
    try {
      const res = await axios.get('/api/agents')
      agents.value = res.data.data || []
    } catch (e: any) { errorMsg.value = e.message }
  }

  async function createKnowledgeBase(payload: any) {
    const res = await axios.post('/api/knowledge', payload)
    return res.data
  }

  async function createModel(payload: any) {
    const res = await axios.post('/api/models', payload)
    return res.data
  }

  // ✅ 新增：更新模型
  async function updateModel(id: number, payload: any) {
    const res = await axios.put(`/api/models/${id}`, payload)
    return res.data
  }

  // ✅ 新增：删除模型
  async function deleteModel(id: number) {
    const res = await axios.delete(`/api/models/${id}`)
    return res.data
  }

  async function uploadFilesToKB(kbId: number, files: File[]) {
    const formData = new FormData()
    files.forEach(f => formData.append('files', f))
    const res = await axios.post(`/api/knowledge/${kbId}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    return res.data
  }

  async function testSearch(kbId: number, query: string, top_k = 5, threshold = 0.65, enable_rerank = true): Promise<SearchResult[]> {
    const formData = new FormData()
    formData.append('query', query)
    formData.append('top_k', String(top_k))
    formData.append('threshold', String(threshold))
    formData.append('enable_rerank', String(enable_rerank))
    const res = await axios.post(`/api/knowledge/${kbId}/search`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    return res.data.data?.results || []
  }

  async function saveAgent(agent: { id?: number; name: string; model_id: number; sys_prompt: string; tool_names: string[]; mcp_servers: any[] }) {
    if (agent.id) {
      const res = await axios.put(`/api/agents/${agent.id}`, {
        name: agent.name,
        model_id: agent.model_id,
        sys_prompt: agent.sys_prompt,
        tool_names: agent.tool_names,
        mcp_servers: agent.mcp_servers
      })
      return res.data
    } else {
      const res = await axios.post('/api/agents', {
        name: agent.name,
        model_id: agent.model_id,
        sys_prompt: agent.sys_prompt,
        tool_names: agent.tool_names,
        mcp_servers: agent.mcp_servers
      })
      return res.data
    }
  }

  async function deleteAgent(id: number) {
    const res = await axios.delete(`/api/agents/${id}`)
    return res.data
  }

  return { 
    models, knowledgeBases, agents, isLoading, errorMsg,
    embedModels, rerankModels,
    fetchModels, fetchKnowledgeBases, fetchAgents,
    createKnowledgeBase, createModel, updateModel, deleteModel,
    uploadFilesToKB, testSearch,
    saveAgent, deleteAgent
  }
})