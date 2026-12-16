import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Backend chỉ cho phép CORS từ localhost:5173 và localhost:3000,
// nên cố định cổng 5173 để không bị lệch origin.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
})
