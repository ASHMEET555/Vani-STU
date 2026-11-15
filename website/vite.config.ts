import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The site is a static two-page app. The only server-side piece is the small
// Gemini sidecar (server/main.py) which holds the API key, so the browser never
// sees it. Every call to it goes through the relative /api path below.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '0.0.0.0',
    port: 3000,
    strictPort: true,
    // The preview ingress reaches this dev server through a generated hostname,
    // so the host check has to allow it.
    allowedHosts: true,
    proxy: {
      // The platform ingress forwards /api/* to port 8001 inside the pod, so the
      // sidecar listens there and the browser keeps using relative /api paths.
      '/api': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
