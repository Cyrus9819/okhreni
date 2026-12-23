import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const proxy = { '/media/': process.env.MEDIA_PROXY_TARGET || 'http://localhost:8000' }

export default defineConfig({
  plugins: [react()],
  server: { host: '0.0.0.0', port: 5173, proxy },
  preview: { proxy },
})
