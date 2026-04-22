// frontend/src/stores/configStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface ModelItem { id: number; name: string; type: string; base_url: string; is_default: boolean; model_name: string }
export interface KBItem { id: number; name: string; description: string; vector_db_type: string; embed_model_id: number; created_at: string }
export interface SearchResult { index: number; content: string; score: number; source: string; metadata: Record<string, any> }

export const useConfigStore = defineStore('config', () => {
  const models = ref<ModelItem[]>([])
  const knowledgeBases = ref<KBItem[]>([])
  const isLoading = ref(false)
  const errorMsg = ref('')

  // ✅ 动态过滤：供前端表单下拉框使用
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

  async function createKnowledgeBase(payload: any) {
    const res = await axios.post('/api/knowledge', payload)
    return res.data
  }

  async function createModel(payload: any) {
    const res = await axios.post('/api/models', payload)
    return res.data
  }

  // ✅ 两步上传流：接收 File 对象数组，构建 FormData 批量提交
  async function uploadFilesToKB(kbId: number, files: File[]) {
    const formData = new FormData()
    files.forEach(f => formData.append('files', f))
    const res = await axios.post(`/api/knowledge/${kbId}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    return res.data
  }

  // ✅ 检索测试：返回带分数的引用结果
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

  return { 
    models, knowledgeBases, isLoading, errorMsg, 
    embedModels, rerankModels, 
    fetchModels, fetchKnowledgeBases, 
    createKnowledgeBase, createModel, 
    uploadFilesToKB, testSearch 
  }
})