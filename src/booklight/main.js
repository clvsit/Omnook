import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { installGlobalErrorMonitoring } from './services/monitoring'
import './style.css'

installGlobalErrorMonitoring()
createApp(App).use(createPinia()).use(router).mount('#app')
