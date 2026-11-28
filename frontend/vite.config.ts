import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    // /api vai para o FastAPI. No Docker Compose o alvo é o serviço "backend".
    proxy: { '/api': process.env.VITE_API_PROXY ?? 'http://localhost:8000' },
    // No Docker, com o código montado do host, só polling detecta as mudanças.
    watch: process.env.VITE_USE_POLLING ? { usePolling: true, interval: 300 } : undefined,
  },
})
