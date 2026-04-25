<!-- frontend/src/App.vue -->
<script setup lang="ts">
import { ref, h } from 'vue'
import { 
  NConfigProvider, NMessageProvider, NDialogProvider, NNotificationProvider, 
  NLayout, NLayoutSider, NLayoutContent, NMenu, 
  darkTheme, zhCN, dateZhCN, type MenuOption 
} from 'naive-ui'

import { 
  ChatbubbleEllipsesOutline, 
  SettingsOutline, 
  BookOutline, 
  GitNetworkOutline, 
  ListOutline,
  HammerOutline,
  CubeOutline           // ✅ 导入技能管理图标
} from '@vicons/ionicons5'

import ChatView from './views/ChatView.vue'
import KnowledgeView from './views/KnowledgeView.vue'
import ConfigDrawer from './components/ConfigDrawer.vue'
import PipelineEditor from './components/pipeline/PipelineEditor.vue'
import AgentOrchestrator from './components/workflow/AgentOrchestrator.vue'
import PlanView from './views/PlanView.vue'
import ToolManager from './components/ToolManager.vue'
import SkillManager from './components/SkillManager.vue'   // ✅ 导入技能管理组件

const activeKey = ref('chat')
const showConfigDrawer = ref(false)

// 侧边栏菜单配置
const menuOptions: MenuOption[] = [
  { label: '💬 智能对话', key: 'chat', icon: () => h(ChatbubbleEllipsesOutline) },
  { label: '📚 知识库', key: 'knowledge', icon: () => h(BookOutline) },
  { label: '🤝 协同编排', key: 'workflow', icon: () => h(GitNetworkOutline) },
  { label: '🔄 工作流编排', key: 'pipeline', icon: () => h(GitNetworkOutline) },
  { label: '📋 自主规划', key: 'plan', icon: () => h(ListOutline) },
  { label: '🛠️ 工具管理', key: 'tools', icon: () => h(HammerOutline) },
  { label: '🧩 技能管理', key: 'skills', icon: () => h(CubeOutline) },  // ✅ 新增技能管理菜单
  { label: '⚙️ 系统配置', key: 'config', icon: () => h(SettingsOutline) }
]

// 菜单点击处理
const handleMenuClick = (key: string) => {
  if (key === 'config') {
    showConfigDrawer.value = true 
    return
  }
  activeKey.value = key
}
</script>

<template>
  <n-config-provider :theme="darkTheme" :locale="zhCN" :date-locale="dateZhCN">
    <n-notification-provider>
      <n-dialog-provider>
        <n-message-provider>
          <n-layout has-sider class="app-root">
            <!-- 侧边栏 -->
            <n-layout-sider 
              bordered 
              width="220" 
              :native-scrollbar="false" 
              class="sider"
            >
              <div class="logo">🤖 AI Agent 平台</div>
              <n-menu 
                :options="menuOptions" 
                :value="activeKey"
                @update:value="handleMenuClick"
                class="menu"
              />
            </n-layout-sider>

            <!-- 主内容区 -->
            <n-layout class="main-area">
              <n-layout-content :native-scrollbar="false" class="content-scroll">
                <ChatView v-if="activeKey === 'chat'" />
                <KnowledgeView v-if="activeKey === 'knowledge'" />
                <PipelineEditor v-if="activeKey === 'pipeline'" />
                <PlanView v-if="activeKey === 'plan'" />
                <AgentOrchestrator v-if="activeKey === 'workflow'" />
                <ToolManager v-if="activeKey === 'tools'" />
                <SkillManager v-if="activeKey === 'skills'" />  <!-- ✅ 技能管理视图 -->
              </n-layout-content>
            </n-layout>
          </n-layout>
          
          <!-- 全局配置抽屉 -->
          <ConfigDrawer v-model:show="showConfigDrawer" />
        </n-message-provider>
      </n-dialog-provider>
    </n-notification-provider>
  </n-config-provider>
</template>

<style>
.app-root { height: 100vh; width: 100vw; overflow: hidden; }
.sider { background: #1c1c21; }
.logo { height: 64px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 700; color: #fff; border-bottom: 1px solid #333; }
.menu { padding: 16px 0; }
.main-area { background: #18181c; }
.content-scroll { height: 100%; }
</style>