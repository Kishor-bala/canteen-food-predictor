import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: {
    target: 'es2020',
    sourcemap: false,
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        entryFileNames: 'assets/app-[name]-[hash].js',
        chunkFileNames: 'assets/app-[name]-[hash].js',
        assetFileNames: 'assets/app-[name]-[hash][extname]',
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          if (id.includes('/react/') || id.includes('/react-dom/') || id.includes('/scheduler/')) {
            return 'react-vendor';
          }
          if (id.includes('/recharts/') || id.includes('/d3-') || id.includes('/victory-vendor/')) {
            return 'recharts-vendor';
          }
          if (id.includes('/firebase/') || id.includes('/@firebase/')) {
            return 'firebase-vendor';
          }
          if (id.includes('/gsap/')) {
            return 'gsap-vendor';
          }
          return undefined;
        },
      },
    },
  },
});
