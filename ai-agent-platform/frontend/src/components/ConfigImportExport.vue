<!-- frontend/src/components/ConfigImportExport.vue -->
<template>
  <div class="import-export-bar">
    <n-button-group>
      <n-button size="small" @click="handleExport" :loading="exporting">
        <template #icon><n-icon><DownloadOutline /></n-icon></template>
        导出全部配置
      </n-button>
      <n-upload
        :show-file-list="false"
        :before-upload="handleBeforeUpload"
        accept=".json"
        :custom-request="customRequest"
      >
        <n-button size="small" :loading="importing">
          <template #icon><n-icon><CloudUploadOutline /></n-icon></template>
          导入配置
        </n-button>
      </n-upload>
    </n-button-group>

    <n-modal v-model:show="showOverwriteDialog" preset="dialog" title="导入选项" positive-text="覆盖导入" negative-text="跳过重复" @positive-click="doImport(true)" @negative-click="doImport(false)">
      检测到同名配置，请选择导入策略：
      <n-radio-group v-model:value="overwriteStrategy" style="margin-top: 12px">
        <n-radio :value="true">覆盖已有配置（清空后导入）</n-radio>
        <n-radio :value="false">跳过重复，仅添加新配置</n-radio>
      </n-radio-group>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { NButton, NButtonGroup, NUpload, NIcon, NModal, NRadioGroup, NRadio, useMessage } from 'naive-ui'
import { DownloadOutline, CloudUploadOutline } from '@vicons/ionicons5'
import axios from 'axios'

const message = useMessage()
const exporting = ref(false)
const importing = ref(false)
const showOverwriteDialog = ref(false)
let pendingFile: File | null = null
const overwriteStrategy = ref(true)

const handleExport = async () => {
  exporting.value = true
  try {
    const res = await axios.get('/api/config/export', { responseType: 'blob' })
    const blob = new Blob([res.data], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `ai_agent_config_${new Date().toISOString().slice(0,19)}.json`
    a.click()
    URL.revokeObjectURL(url)
    message.success('配置导出成功')
  } catch (e: any) {
    message.error('导出失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    exporting.value = false
  }
}

const handleBeforeUpload = (file: File) => {
  if (!file.name.endsWith('.json')) {
    message.error('请上传 JSON 文件')
    return false
  }
  pendingFile = file
  showOverwriteDialog.value = true
  return false
}

const customRequest = async ({ file }: { file: File }) => {
  // 由于 beforeUpload 已经处理了文件选择，这里不再重复处理，直接返回
  // 实际上上传动作由 doImport 触发，此函数留空即可
}

const doImport = async (overwrite: boolean) => {
  if (!pendingFile) return
  importing.value = true
  showOverwriteDialog.value = false
  try {
    const formData = new FormData()
    formData.append('file', pendingFile)
    formData.append('overwrite', String(overwrite))
    await axios.post('/api/config/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    message.success('配置导入成功，请刷新页面查看')
    // 可选：刷新页面或重新加载配置
    window.location.reload()
  } catch (e: any) {
    message.error('导入失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    importing.value = false
    pendingFile = null
  }
}
</script>

<style scoped>
.import-export-bar {
  display: inline-flex;
  gap: 8px;
}
</style>