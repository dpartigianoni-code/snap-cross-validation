import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// I file compilati finiscono fra le risorse statiche del backend, che li serve.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../src/main/resources/static',
    emptyOutDir: true,
    sourcemap: false,
  },
  server: {
    port: 5173,
    proxy: {
      // In sviluppo le chiamate ai servizi REST vanno al backend.
      '/api': 'http://localhost:8080',
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/predisposizione.ts'],
    css: false,
    include: ['src/**/*.test.{ts,tsx}'],
  },
});
