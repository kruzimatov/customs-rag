// Vercel Routing Middleware: proxies /api/* to the backend (Vercel env BACKEND_URL, e.g. https://api.example.uz)
// and adds the proxy secret, which a plain vercel.json rewrite cannot. The ngrok header is harmless elsewhere.
const BACKEND = (process.env.BACKEND_URL ?? '').replace(/\/$/, '')

export const config = { matcher: '/api/:path*' }

export default async function middleware(request: Request): Promise<Response> {
  const url = new URL(request.url)
  const headers = new Headers(request.headers)
  headers.set('ngrok-skip-browser-warning', '1')
  headers.delete('host')
  // the backend trusts only these two from us (app/api/gate.py); set here, so a caller's own values are overwritten
  headers.set('X-Proxy-Secret', process.env.PROXY_SECRET ?? '')
  headers.set('X-Client-IP', request.headers.get('x-real-ip') ?? '')
  const hasBody = request.method !== 'GET' && request.method !== 'HEAD'
  return fetch(BACKEND + url.pathname + url.search, {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    redirect: 'manual', // Google sign-in redirects must reach the browser, not be followed here
    // @ts-expect-error duplex is required by fetch for streamed request bodies but missing from the types
    duplex: 'half',
  })
}
