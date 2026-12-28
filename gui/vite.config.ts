import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// WebView2 从安装目录加载本地 ES 模块，资源始终使用相对路径。
export default defineConfig({
  plugins: [vue()],
  esbuild: { pure: ['console.log', 'console.debug', 'console.info'] },
  base: './',
  build: { target: 'es2020' },
})
