import { defineConfig } from 'vite';
import { nodePolyfills } from 'vite-plugin-node-polyfills';

export default defineConfig({
  plugins: [nodePolyfills({ protocolImports: true })],
  server: { host: '0.0.0.0', allowedHosts: true },
  build: { target: 'es2020' },
});
