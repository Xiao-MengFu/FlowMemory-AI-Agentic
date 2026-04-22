<!-- frontend/src/App.vue -->
<script setup lang="ts">
import { ref, h } from 'vue'
import { 
  NConfigProvider, NMessageProvider, NDialogProvider, NNotificationProvider, 
  NLayout, NLayoutSider, NLayoutContent, NMenu, 
  darkTheme, zhCN, dateZhCN, type MenuOption 
} from 'naive-ui'
import { ChatbubbleEllipsesOutline, SettingsOutline, BookOutline } from '@vicons/ionicons5'
import ChatView from './views/ChatView.vue'
import KnowledgeView from './views/KnowledgeView.vue'
import ConfigDrawer from './components/ConfigDrawer.vue'

const activeKey = ref('chat')
const showConfigDrawer = ref(false)

// 侧边栏菜单配置
const menuOptions: MenuOption[] = [
  { label: '💬 智能对话', key: 'chat', icon: () => h(ChatbubbleEllipsesOutline) },
  { label: '📚 知识库', key: 'knowledge', icon: () => h(BookOutline) },
  { label: '⚙️ 系统配置', key: 'config', icon: () => h(SettingsOutline) }
]

// 菜单点击处理
const handleMenuClick = (key: string) => {
  if (key === 'config') {
    showConfigDrawer.value = true // 配置项保持抽屉交互，不切换主视图
    return
  }
  activeKey.value = key
}
</script>

<template>
  <n-config-provider :theme="darkTheme" :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <n-dialog-provider>
        <n-notification-provider>
          <n-layout has-sider class="app-root">
            <!-- 左侧边栏 -->
            <n-layout-sider bordered :width="220" :native-scrollbar="false" class="sider">
              <div class="logo">🤖 AI Agent 平台</div>
              <n-menu :options="menuOptions" :value="activeKey" @update:value="handleMenuClick" />
            </n-layout-sider>
            
            <!-- 主内容区 -->
            <n-layout class="main-area">
              <n-layout-content :native-scrollbar="false" class="content-scroll">
                <ChatView v-if="activeKey === 'chat'" />
                <KnowledgeView v-if="activeKey === 'knowledge'" />
              </n-layout-content>
            </n-layout>
          </n-layout>
          
          <!-- 全局配置抽屉 -->
          <ConfigDrawer v-model:show="showConfigDrawer" />
        </n-notification-provider>
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<style scoped>
.app-root { height: 100vh; width: 100vw; }
.sider { background: #1c1c21; }
.logo { 
  height: 64px; 
  display: flex; 
  align-items: center; 
  justify-content: center; 
  font-size: 18px; 
  font-weight: 700; 
  color: #fff; 
  border-bottom: 1px solid #333; 
  letter-spacing: 1px;
}
.main-area { background: #18181c; }
.content-scroll { height: 100%; }
</style>