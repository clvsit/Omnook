import { defineConfig, mergeConfig } from 'vite'
import { defineConfig as defineElectronConfig } from 'electron-vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// 主进程配置
export default defineElectronConfig({
  main: {
    build: {
      lib: {
        entry: 'electron/main.js',
        formats: ['es'],
        fileName: () => '[name].js'
      },
      outDir: 'dist-electron/main',
      rollupOptions: {
        external: ['electron']
      }
    }
  },
  preload: {
    build: {
      lib: {
        entry: 'electron/preload.js',
        formats: ['es'],
        fileName: () => '[name].js'
      },
      outDir: 'dist-electron/preload'
    }
  },
  renderer: mergeConfig(
    defineConfig({
      plugins: [vue(), tailwindcss()],
      build: {
        outDir: 'dist'
      }
    }),
    {
      build: {
        rollupOptions: {
          input: 'index.html'
        }
      }
    }
  )
})
