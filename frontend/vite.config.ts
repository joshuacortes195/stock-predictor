import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // the saved top 20 lives in models/, one folder up
    fs: { allow: ['.', '../models'] },
    proxy: {
      '/api': 'http://127.0.0.1:5001',
    },
  },
})
