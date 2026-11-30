import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

/**
 * Dev server and build configuration.
 *
 * The proxy exists so `VITE_API_BASE_URL` can be left empty in development:
 * requests then go to the same origin and Vite forwards them, which sidesteps
 * CORS entirely. Setting the variable bypasses the proxy and calls the backend
 * directly, which is what a deployed build does.
 */
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
    },
  },
})
