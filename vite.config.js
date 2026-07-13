import { defineConfig } from 'vite';

export default defineConfig({
    // '/' for local dev; the Pages workflow builds with VITE_BASE=/<repo>/ so
    // assets resolve correctly on a GitHub Pages project subpath.
    base: process.env.VITE_BASE || '/',
    server: {
        proxy: {
            '/api': {
                target: 'http://127.0.0.1:8001',
                changeOrigin: true,
            },
        },
    },
});
