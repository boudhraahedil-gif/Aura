import assert from 'node:assert/strict'
import { test } from 'node:test'
import { getCurrentUser, login, register, verifyEmail } from '../src/lib/auth.ts'

test('register, verify and login use the same-origin session API', async () => {
  const requests = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, init = {}) => {
    requests.push({ url: String(url), init })
    if (String(url) === '/auth/register') {
      return Response.json({
        message: 'Vérifiez votre adresse e-mail.',
        devVerificationUrl: 'http://localhost:5173/verify?token=opaque-token',
      })
    }
    if (String(url) === '/auth/verify') {
      return Response.json({ message: 'Adresse vérifiée.' })
    }
    if (String(url) === '/auth/login') {
      return Response.json({ user: { id: 'user-1', email: 'aura@example.com', role: 'admin' } })
    }
    throw new Error(`Unexpected request: ${url}`)
  }

  try {
    const registration = await register('aura@example.com', 'long-enough-password')
    assert.match(registration.devVerificationUrl, /token=opaque-token/)
    assert.equal((await verifyEmail('opaque-token')).message, 'Adresse vérifiée.')
    assert.deepEqual(await login('aura@example.com', 'long-enough-password'), {
      user: { id: 'user-1', email: 'aura@example.com', role: 'admin' },
    })

    assert.deepEqual(
      requests.map(({ url }) => url),
      ['/auth/register', '/auth/verify', '/auth/login'],
    )
    for (const { init } of requests) {
      assert.equal(init.credentials, 'include')
      assert.equal(init.headers['X-Aura-Request'], '1')
      assert.equal('Authorization' in init.headers, false)
    }
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('missing session is unauthenticated, while backend errors remain visible', async () => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => Response.json({ detail: 'Connectez-vous pour continuer.' }, { status: 401 })
  try {
    assert.equal(await getCurrentUser(), null)

    globalThis.fetch = async () =>
      Response.json({ detail: 'Service AURA indisponible.' }, { status: 503 })
    await assert.rejects(getCurrentUser, /Service AURA indisponible/)
  } finally {
    globalThis.fetch = originalFetch
  }
})
