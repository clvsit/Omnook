import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { resolve } from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  optimizeDeps: {
    entries: ['index.html'],
  },
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
      '@booklight': resolve(__dirname, 'src/booklight'),
      '@novel': resolve(__dirname, 'src/novel'),
    }
  },
  server: {
    host: '127.0.0.1',
    port: 5174,
    watch: {
      ignored: ['data', 'tmp', '.venv', '.pnpm-store', 'server'].map(
        dir => resolve(__dirname, dir).replaceAll('\\', '/') + '/**',
      ),
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: true,
        timeout: 0,
        proxyTimeout: 0,
      },
    },
  },
})
