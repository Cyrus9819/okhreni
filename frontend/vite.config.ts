
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const proxy = {
  '/api': {
    target: 'http://backend:8000',
    changeOrigin: true,
  },
  '/media/': {
    target: process.env.MEDIA_PROXY_TARGET || 'http://backend:8000',
    changeOrigin: true,
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy,
    allowedHosts: [
      '.trycloudflare.com',
    ],
  },
  preview: { proxy },
})
