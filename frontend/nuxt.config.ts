import { fileURLToPath } from 'node:url'

const sourceRoot = fileURLToPath(new URL('..', import.meta.url))

export default defineNuxtConfig({
  ssr: false,
  telemetry: false,
  app: { head: { title: 'Twenty Questions Arena' } },
  vite: { server: { fs: { allow: [sourceRoot] } } },
  nitro: { prerender: { routes: ['/'] } },
})
