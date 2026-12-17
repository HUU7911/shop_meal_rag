import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Backend chỉ cho phép CORS từ localhost:5173 và localhost:3000,
// nên cố định cổng 5173 để không bị lệch origin.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, strictPort: true },
})
