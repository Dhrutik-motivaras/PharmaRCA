import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // The FastAPI backend only allows http://localhost:5173 through CORS.
    port: 5173,
    strictPort: true,
  },
});
