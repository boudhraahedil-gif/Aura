import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig, type PluginOption } from 'vite'

const pwaPlugin = VitePWA({
  registerType: 'autoUpdate',
  manifest: {
    name: 'AURA — Copilote commercial',
    short_name: 'AURA',
    description: 'Votre espace privé pour explorer vos données commerciales.',
    lang: 'fr',
    theme_color: '#f7f8f5',
    background_color: '#f7f8f5',
    display: 'standalone',
    scope: '/',
    start_url: '/',
    icons: [
      { src: '/pwa-192x192.png', sizes: '192x192', type: 'image/png' },
      { src: '/pwa-512x512.png', sizes: '512x512', type: 'image/png' },
      {
        src: '/pwa-maskable-512x512.png',
        sizes: '512x512',
        type: 'image/png',
        purpose: 'maskable',
      },
    ],
  },
  workbox: {
    globPatterns: ['**/*.{css,html,ico,png,svg,woff2,js}'],
    navigateFallbackDenylist: [/^\/(?:api|auth)(?:\/|$)/],
  },
}) as PluginOption

export default defineConfig({
  plugins: [react(), tailwindcss(), pwaPlugin],
  resolve: {
    alias: {
      '@': path.resolve(fileURLToPath(new URL('.', import.meta.url)), 'src'),
    },
  },
  server: {
    proxy: {
      '/api': {
        target: process.env.AURA_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/auth': {
        target: process.env.AURA_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
