const endpoints: Record<string, RegExp> = {
  GET: /^(me|leaderboard|round|setup\/status)$/,
  POST: /^(register|login|logout|forgot|reset|account\/(username|password|email)|round|round\/[a-f0-9-]{36}\/move|setup\/(test-key|test-email|save))$/,
}

export default defineEventHandler((event) => {
  const path = getRouterParam(event, 'path') || ''
  const method = getMethod(event)
  if (!endpoints[method]?.test(path)) throw createError({ statusCode: 404 })
  const host = getRequestHeader(event, 'host')
  if (!['localhost:3010', '127.0.0.1:3010'].includes(host || '')) {
    throw createError({ statusCode: 403 })
  }
  if (method === 'POST' && getRequestHeader(event, 'origin') !== 'http://' + host) {
    throw createError({ statusCode: 403 })
  }
  return proxyRequest(event, 'http://127.0.0.1:8401/api/' + path, {
    headers: { host: '127.0.0.1:8401', origin: 'http://127.0.0.1:8401' },
  })
})
