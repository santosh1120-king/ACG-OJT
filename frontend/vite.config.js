import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Configure Vite, the tool that runs and builds the React frontend.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Send browser calls beginning with `/auth` to the local Python backend during development.
    proxy: {
      '/auth': 'http://localhost:8000'
    }
  },
  // Component and unit tests run in a simulated browser (jsdom).
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.js'],
    css: false,
  },
})
