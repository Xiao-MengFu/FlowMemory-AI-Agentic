<!-- frontend/src/App.vue -->
<script setup lang="ts">
import { NConfigProvider, NMessageProvider, darkTheme, zhCN, dateZhCN } from 'naive-ui'
import ChatView from './views/ChatView.vue'
</script>

<template>
  <n-config-provider :locale="zhCN" :date-locale="dateZhCN" :theme="darkTheme">
    <n-message-provider>
      <div class="app-root">
        <ChatView />
      </div>
    </n-message-provider>
  </n-config-provider>
</template>

<style>
html, body { margin: 0; padding: 0; background: #18181c; color: #fff; }
.app-root { height: 100vh; width: 100vw; overflow: hidden; }
</style>