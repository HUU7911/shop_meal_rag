import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Backend chỉ cho phép CORS từ localhost:5173 và localhost:3000,
// nên cố định cổng 5173 để không bị lệch origin.
export default defineConfig({
  plugins: [react(), tailwindcss({ optimize: false })],
  // Tailwind 4 targets Chrome 111+, Firefox 128+ and Safari 16.4+.
  css: {
    lightningcss: {
      targets: { chrome: 111 << 16, firefox: 128 << 16, safari: (16 << 16) | (4 << 8) },
    },
  },
  build: {
    // Let Lightning CSS handle nesting and minification in one pass.
    cssMinify: 'lightningcss',
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (/\/node_modules\/(react|react-dom|scheduler|react-router|react-router-dom)\//.test(id)) {
            return 'react-core'
          }
        },
      },
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/v1/chat': {
        target: 'http://localhost:8888',
        configure: (proxy) => {
          proxy.on('proxyReq', (req) => req.removeHeader('origin'))
        },
      },
    },
  },
})
