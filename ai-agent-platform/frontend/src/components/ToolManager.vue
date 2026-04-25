<!-- frontend/src/components/ToolManager.vue -->
<template>
  <div class="tool-manager">
    <n-card title="🛠️ 已注册工具" size="small" class="tool-list-card">
      <template #header-extra>
        <n-button type="primary" size="small" @click="openRegisterDrawer">+ 注册新工具</n-button>
      </template>
      <n-empty v-if="tools.length === 0" description="暂无工具，点击上方按钮注册" />
      <n-list v-else>
        <n-list-item v-for="tool in tools" :key="tool.name">
          <div class="tool-item">
            <div class="tool-info">
              <n-tag type="info" size="small" class="tool-name">{{ tool.name }}</n-tag>
              <span class="tool-desc">{{ tool.description }}</span>
              <n-space size="small" class="tool-tags">
                <n-tag v-for="tag in tool.tags" :key="tag" size="tiny" type="warning">{{ tag }}</n-tag>
              </n-space>
              <n-tag :type="tool.is_async ? 'success' : 'default'" size="tiny">{{ tool.is_async ? '异步' : '同步' }}</n-tag>
              <n-tag v-if="tool.is_stream" size="tiny" type="info">流式</n-tag>
            </div>
            <n-button size="tiny" type="error" @click="deleteTool(tool.name)">删除</n-button>
          </div>
        </n-list-item>
      </n-list>
    </n-card>

    <n-drawer v-model:show="showRegisterDrawer" width="600" placement="right">
      <n-drawer-content title="注册新工具" closable>
        <n-form :model="newTool" label-placement="left" label-width="100">
          <n-form-item label="工具名称" required>
            <n-input v-model:value="newTool.name" placeholder="例如: search_web" />
          </n-form-item>
          <n-form-item label="描述">
            <n-input v-model:value="newTool.description" type="textarea" :rows="2" placeholder="工具功能描述" />
          </n-form-item>
          <n-form-item label="标签">
            <n-select v-model:value="newTool.tags" multiple :options="tagOptions" tag placeholder="输入后回车添加" />
          </n-form-item>
          <n-form-item label="参数 Schema (JSON)" :show-feedback="false">
            <n-input
              v-model:value="newTool.parametersStr"
              type="textarea"
              :rows="4"
              placeholder='{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}'
            />
          </n-form-item>
          <n-form-item label="Python 代码" required>
            <n-input
              v-model:value="newTool.code"
              type="textarea"
              :rows="12"
              placeholder='def search_web(query: str) -> str:\n    """搜索互联网"""\n    return f"搜索结果: {query}"'
            />
          </n-form-item>
          <n-form-item>
            <n-button type="primary" @click="registerTool" :loading="registering">注册</n-button>
          </n-form-item>
        </n-form>
        <div class="code-hint">
          <p>💡 代码模板：</p>
          <pre><code>def search_web(query: str) -> str:
    """搜索互联网"""
    return f"搜索结果: {query}"</code></pre>
        </div>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NCard, NButton, NList, NListItem, NTag, NEmpty, NSpace, NDrawer, NDrawerContent, NForm, NFormItem, NInput, NSelect, useMessage } from 'naive-ui'
import axios from 'axios'

const message = useMessage()
const tools = ref<any[]>([])
const showRegisterDrawer = ref(false)
const registering = ref(false)

const newTool = ref({
  name: '',
  description: '',
  tags: [] as string[],
  parametersStr: '{}',
  code: ''
})

const tagOptions = ref([
  { label: '搜索', value: 'search' },
  { label: '计算', value: 'calc' },
  { label: '文件', value: 'file' },
  { label: '网络', value: 'web' },
  { label: '自定义', value: 'custom' }
])

const fetchTools = async () => {
  try {
    const res = await axios.get('/api/agents/tools')
    tools.value = res.data.data || []
  } catch (e: any) {
    message.error('获取工具列表失败')
  }
}

const openRegisterDrawer = () => {
  showRegisterDrawer.value = true
}

const registerTool = async () => {
  if (!newTool.value.name.trim() || !newTool.value.code.trim()) {
    message.warning('工具名称和代码不能为空')
    return
  }
  registering.value = true
  try {
    let parameters = {}
    if (newTool.value.parametersStr.trim()) {
      parameters = JSON.parse(newTool.value.parametersStr)
    }
    await axios.post('/api/agents/tools/register', {
      name: newTool.value.name,
      description: newTool.value.description,
      tags: newTool.value.tags,
      parameters,
      code: newTool.value.code
    })
    message.success('工具注册成功')
    showRegisterDrawer.value = false
    newTool.value = { name: '', description: '', tags: [], parametersStr: '{}', code: '' }
    await fetchTools()
  } catch (e: any) {
    message.error(e.response?.data?.detail || '注册失败')
  } finally {
    registering.value = false
  }
}

const deleteTool = async (name: string) => {
  // 后端暂未实现删除接口，此处仅前端提示
  message.info('删除功能暂未实现，请手动在数据库删除或后续扩展')
}

onMounted(() => {
  fetchTools()
})
</script>

<style scoped>
.tool-manager { max-width: 1000px; margin: 20px auto; padding: 0 20px; }
.tool-list-card { background: #1e1e22; border: 1px solid #333; }
.tool-item { display: flex; justify-content: space-between; align-items: center; width: 100%; }
.tool-info { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.tool-name { font-weight: bold; font-family: monospace; }
.tool-desc { color: #aaa; font-size: 13px; }
.tool-tags { margin-left: 8px; }
.code-hint { margin-top: 16px; background: #2a2a2e; padding: 12px; border-radius: 8px; font-size: 12px; color: #ccc; }
pre { margin: 4px 0; white-space: pre-wrap; }
</style>