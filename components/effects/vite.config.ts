import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { viteSingleFile } from 'vite-plugin-singlefile'
import { fileURLToPath } from 'node:url'

// One page per build: `vite build --mode hero` -> dist/hero.html,
// `vite build --mode banner` -> dist/banner.html.
// vite-plugin-singlefile inlines JS, CSS and fonts into that single HTML file.
const PAGES = ['hero', 'banner'] as const

export default defineConfig(({ mode }) => {
  const page = (PAGES as readonly string[]).includes(mode) ? mode : 'hero'
  return {
    base: './',
    plugins: [react(), viteSingleFile({ removeViteModuleLoader: true })],
    build: {
      outDir: 'dist',
      emptyOutDir: false,
      target: 'es2020',
      reportCompressedSize: false,
      chunkSizeWarningLimit: 4096,
      rollupOptions: {
        input: fileURLToPath(new URL(`./${page}.html`, import.meta.url)),
      },
    },
  }
})
