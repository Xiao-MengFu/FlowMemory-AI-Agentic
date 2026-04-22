<!-- frontend/src/App.vue -->
<script setup lang="ts">
import { NConfigProvider, NMessageProvider, NDialogProvider, NNotificationProvider, darkTheme, zhCN, dateZhCN } from 'naive-ui'
import { onMounted } from 'vue'
import ChatView from './views/ChatView.vue'

// ✅ 修复：移除 useMessage。根组件不能直接消费自身的 Provider。

onMounted(() => {
  // ✅ 全局异常拦截器：仅保留日志记录，避免 UI 报错导致无限循环
  window.onerror = (msg, url, line, col, error) => {
    // 过滤掉 ResizeObserver 等无害浏览器内部警告
    if (typeof msg === 'string' && !msg.includes('ResizeObserver') && !msg.includes('error on')) {
      console.error('[Global Error]', { msg, url, line, error })
      // 可选：在这里你可以调用一个不依赖 Vue 的 toast 库，或者仅记录日志
    }
    return false // 允许默认行为（打印到控制台）
  }

  window.addEventListener('unhandledrejection', (e) => {
    console.error('[Unhandled Rejection]', e.reason)
  })
})
</script>

<template>
  <!-- 提供全局 Provider -->
  <n-config-provider :theme="darkTheme" :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <n-dialog-provider>
        <n-notification-provider>
          <!-- 主视图入口 -->
          <!-- 如果使用了 Vue Router -->
          <!-- <router-view v-if="$router" /> -->
          <!-- 如果没有使用 Vue Router，直接挂载 ChatView -->
          <ChatView/>
        </n-notification-provider>
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<!-- 引入 ChatView 用于无路由时的直接挂载 -->
<script lang="ts">
import ChatView from './views/ChatView.vue'
export default { components: { ChatView } }
</script>

<style>
html, body { margin: 0; padding: 0; background: #18181c; color: #fff; }
.app-root { height: 100vh; width: 100vw; overflow: hidden; }
</style>