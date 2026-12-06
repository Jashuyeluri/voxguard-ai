import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/auth': 'http://127.0.0.1:8000', '/health': 'http://127.0.0.1:8000', '/analytics': 'http://127.0.0.1:8000', '/audits': 'http://127.0.0.1:8000', '/conversations': 'http://127.0.0.1:8000', '/policies': 'http://127.0.0.1:8000', '/reviews': 'http://127.0.0.1:8000' } },
})
