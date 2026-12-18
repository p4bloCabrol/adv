import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// /api goes to the local API (stage 4), so the phone on the LAN needs no CORS (D-26).
export default defineConfig({
  plugins: [react()],
  // One .env for the repo. Only VITE_* variables reach the browser: the Anthropic and Places
  // keys stay on the server.
  envDir: '..',
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'],
  },
})
