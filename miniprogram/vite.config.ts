import { defineConfig, loadEnv, type Plugin } from 'vite'
import uniImport from '@dcloudio/vite-plugin-uni'

/**
 * Node 20 会把 CJS 的 exports.default 解包成函数；
 * Node 22+ / 24 / 26 的默认导入是整个 module.exports，真正的插件在 .default。
 */
function resolveUniPlugin(mod: unknown): () => Plugin[] {
  if (typeof mod === 'function') return mod as () => Plugin[]
  const nested = (mod as { default?: unknown } | null)?.default
  if (typeof nested === 'function') return nested as () => Plugin[]
  throw new Error('无法加载 @dcloudio/vite-plugin-uni')
}

const uni = resolveUniPlugin(uniImport)

/**
 * 开发端口固定 5174，与后端 PROMO_H5_BASE_URL 对齐。
 * 客户端通过 VITE_API_BASE / VITE_WS_BASE 覆盖接口与 WebSocket 源；
 * 留空时 H5 走当前域名（开发环境由下方代理转发），小程序回退到本机 8000 端口。
 */
function promoFallback(): Plugin {
  return {
    name: 'xijiaxi-promo-fallback',
    configureServer(server) {
      server.middlewares.use((req, _res, next) => {
        const raw = req.url || ''
        const qIndex = raw.indexOf('?')
        const pathname = (qIndex >= 0 ? raw.slice(0, qIndex) : raw).replace(/\/+$/, '') || '/'
        if (pathname === '/promo') {
          const search = qIndex >= 0 ? raw.slice(qIndex) : ''
          req.url = `/${search}`
        }
        next()
      })
    },
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const apiBase = env.VITE_API_BASE || ''
  const wsBase = env.VITE_WS_BASE || ''

  return {
    plugins: [promoFallback(), uni()],
    envPrefix: 'VITE_',
    define: {
      __XJ_API_BASE__: JSON.stringify(apiBase),
      __XJ_WS_BASE__: JSON.stringify(wsBase),
    },
    server: {
      port: 5174,
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/uploads': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/ws': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
          ws: true,
        },
      },
    },
  }
})
