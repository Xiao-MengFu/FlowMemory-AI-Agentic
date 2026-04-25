<!-- frontend/src/components/SkillManager.vue -->
<template>
  <div class="skill-manager">
    <n-card title="🧩 技能管理" size="small" class="skill-list-card">
      <template #header-extra>
        <n-button type="primary" size="small" @click="openCreateDrawer">+ 创建技能</n-button>
      </template>
      <n-empty v-if="skills.length === 0" description="暂无技能，点击上方按钮创建" />
      <n-list v-else>
        <n-list-item v-for="skill in skills" :key="skill.id">
          <div class="skill-item">
            <div class="skill-info">
              <n-tag type="info" size="small" class="skill-name">{{ skill.name }}</n-tag>
              <span class="skill-desc">{{ skill.description }}</span>
              <n-space size="small" class="skill-tags">
                <n-tag v-for="tag in skill.tags" :key="tag" size="tiny" type="warning">{{ tag }}</n-tag>
              </n-space>
              <n-tag size="tiny" :type="skill.skill_type === 'builtin' ? 'success' : 'default'">{{ skill.skill_type }}</n-tag>
            </div>
            <div class="skill-actions">
              <n-button size="tiny" @click="editSkill(skill)">编辑</n-button>
              <n-button size="tiny" type="error" @click="deleteSkill(skill.id)">删除</n-button>
            </div>
          </div>
        </n-list-item>
      </n-list>
    </n-card>

    <!-- 创建/编辑抽屉 -->
    <n-drawer v-model:show="showDrawer" width="600" placement="right">
      <n-drawer-content :title="editingSkill ? '编辑技能' : '创建技能'" closable>
        <n-form :model="form" label-placement="left" label-width="100">
          <n-form-item label="名称" required>
            <n-input v-model:value="form.name" :disabled="!!editingSkill" placeholder="唯一标识符" />
          </n-form-item>
          <n-form-item label="描述">
            <n-input v-model:value="form.description" type="textarea" :rows="2" />
          </n-form-item>
          <n-form-item label="类型">
            <n-select v-model:value="form.skill_type" :options="skillTypeOptions" />
          </n-form-item>
          <n-form-item label="标签">
            <n-select v-model:value="form.tags" multiple :options="tagOptions" tag placeholder="输入后回车添加" />
          </n-form-item>
          <n-form-item v-if="form.skill_type === 'python'" label="Python 代码">
            <n-input v-model:value="form.code" type="textarea" :rows="10" placeholder='def my_skill(param: str) -> str:\n    return f"处理结果: {param}"' />
          </n-form-item>
          <n-form-item label="参数 Schema (JSON)">
            <n-input v-model:value="form.parametersStr" type="textarea" :rows="4" placeholder='{"type":"object","properties":{}}' />
          </n-form-item>
          <n-form-item>
            <n-button type="primary" @click="saveSkill" :loading="saving">保存</n-button>
            <n-button style="margin-left: 8px" @click="closeDrawer">取消</n-button>
          </n-form-item>
        </n-form>
        <div class="code-hint" v-if="form.skill_type === 'python'">
          <p>💡 代码约定：函数名必须与技能名称相同，接受 JSON 可序列化参数，返回字符串或 JSON。</p>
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
const skills = ref<any[]>([])
const showDrawer = ref(false)
const editingSkill = ref<any>(null)
const saving = ref(false)

const form = ref({
  name: '',
  description: '',
  skill_type: 'python',
  tags: [] as string[],
  code: '',
  parametersStr: '{}'
})

const skillTypeOptions = [
  { label: 'Python 动态技能', value: 'python' },
  { label: '内置技能', value: 'builtin' }
]
const tagOptions = ref([
  { label: '文本处理', value: 'text' },
  { label: '代码执行', value: 'code' },
  { label: '文件操作', value: 'file' },
  { label: '网络请求', value: 'web' }
])

const fetchSkills = async () => {
  try {
    const res = await axios.get('/api/skills')
    skills.value = res.data.data || []
  } catch (e) {
    message.error('获取技能列表失败')
  }
}

const openCreateDrawer = () => {
  editingSkill.value = null
  form.value = { name: '', description: '', skill_type: 'python', tags: [], code: '', parametersStr: '{}' }
  showDrawer.value = true
}

const editSkill = (skill: any) => {
  editingSkill.value = skill
  form.value = {
    name: skill.name,
    description: skill.description,
    skill_type: skill.skill_type,
    tags: skill.tags || [],
    code: skill.code || '',
    parametersStr: JSON.stringify(skill.parameters || {}, null, 2)
  }
  showDrawer.value = true
}

const closeDrawer = () => {
  showDrawer.value = false
  editingSkill.value = null
}

const saveSkill = async () => {
  if (!form.value.name.trim()) {
    message.warning('技能名称不能为空')
    return
  }
  saving.value = true
  try {
    let parameters = {}
    try {
      parameters = JSON.parse(form.value.parametersStr || '{}')
    } catch { /* ignore */ }
    const payload = {
      name: form.value.name,
      description: form.value.description,
      skill_type: form.value.skill_type,
      tags: form.value.tags,
      code: form.value.code,
      parameters
    }
    if (editingSkill.value) {
      await axios.put(`/api/skills/${editingSkill.value.id}`, payload)
      message.success('技能更新成功')
    } else {
      await axios.post('/api/skills', payload)
      message.success('技能创建成功')
    }
    await fetchSkills()
    closeDrawer()
  } catch (e: any) {
    message.error(e.response?.data?.detail || '操作失败')
  } finally {
    saving.value = false
  }
}

const deleteSkill = async (id: number) => {
  try {
    await axios.delete(`/api/skills/${id}`)
    message.success('技能已删除')
    await fetchSkills()
  } catch (e) {
    message.error('删除失败')
  }
}

onMounted(() => {
  fetchSkills()
})
</script>

<style scoped>
.skill-manager { max-width: 1000px; margin: 20px auto; padding: 0 20px; }
.skill-list-card { background: #1e1e22; border: 1px solid #333; }
.skill-item { display: flex; justify-content: space-between; align-items: center; width: 100%; }
.skill-info { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.skill-name { font-weight: bold; font-family: monospace; }
.skill-desc { color: #aaa; font-size: 13px; }
.skill-tags { margin-left: 8px; }
.skill-actions { display: flex; gap: 8px; }
.code-hint { margin-top: 16px; background: #2a2a2e; padding: 12px; border-radius: 8px; font-size: 12px; color: #ccc; }
</style>