import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
// Engineering Assumption (Phase 1):
//   The /api proxy forwards all frontend API calls to the FastAPI backend
//   running on port 8000. This avoids CORS issues during local development.
//   The proxy is set up now so Phase 6+ features can call /api/... without
//   any frontend configuration changes.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
