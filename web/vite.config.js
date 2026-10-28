import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// During development the FastAPI backend runs on :8765 and Vite proxies /api to it.
// In production `npm run build` writes web/dist, which FastAPI serves from "/".
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8765' },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
});
