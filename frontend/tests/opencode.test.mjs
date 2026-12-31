import assert from 'node:assert/strict'
import { test } from 'node:test'
import { normalizeMessages, OpenCodeClient } from '../src/lib/opencode.ts'

test('normalizes OpenCode v2 messages and recognizes the idle marker', () => {
  const snapshot = normalizeMessages([
    { id: 'idle_1', type: 'idle', outcome: 'succeeded', time: { created: 3 } },
    {
      id: 'msg_assistant',
      type: 'assistant',
      content: [{ type: 'text', text: 'Total : 42' }],
      time: { created: 2, completed: 3 },
    },
    { id: 'msg_user', type: 'user', text: 'Quel est le total ?', time: { created: 1 } },
  ])

  assert.deepEqual(snapshot.idleMessageIds, ['idle_1'])
  assert.deepEqual(
    snapshot.messages.map(({ role, text }) => ({ role, text })),
    [
      { role: 'user', text: 'Quel est le total ?' },
      { role: 'assistant', text: 'Total : 42' },
    ],
  )
  assert.equal(snapshot.messages[1].isComplete, true)
})

test('normalizes legacy OpenCode message envelopes', () => {
  const snapshot = normalizeMessages([
    {
      info: { id: 'assistant_legacy', role: 'assistant', time: { completed: 2 } },
      parts: [{ type: 'text', text: 'Réponse historique.' }],
    },
  ])

  assert.equal(snapshot.messages[0].id, 'assistant_legacy')
  assert.equal(snapshot.messages[0].text, 'Réponse historique.')
  assert.equal(snapshot.messages[0].isComplete, true)
})

test('does not display model reasoning as an assistant response', () => {
  const snapshot = normalizeMessages([
    {
      id: 'assistant_reasoning',
      type: 'assistant',
      content: [
        { type: 'reasoning', text: 'Internal planning that should remain hidden.' },
        { type: 'text', text: 'Réponse destinée à l’utilisateur.' },
      ],
      time: { created: 1, completed: 2 },
    },
  ])

  assert.equal(snapshot.messages[0].text, 'Réponse destinée à l’utilisateur.')
})

test('surfaces failed OpenCode turns instead of leaving the thread waiting', () => {
  const snapshot = normalizeMessages([
    {
      id: 'idle_failed',
      type: 'idle',
      outcome: 'failed',
      error: { type: 'ProviderError', message: 'Provider indisponible.' },
    },
  ])

  assert.deepEqual(snapshot.idleMessageIds, ['idle_failed'])
  assert.equal(snapshot.messages[0].text, 'Erreur OpenCode : Provider indisponible.')
})

test('uses the OpenCode v2 session and permission endpoints', async () => {
  const requests = []
  const originalFetch = globalThis.fetch
  globalThis.fetch = async (url, init = {}) => {
    const path = String(url)
    requests.push({ path, init })

    if (path.endsWith('/api/mcp')) {
      return Response.json({ location: { directory: '/workspace' }, data: [] })
    }
    if (path.endsWith('/api/session') && init.method === 'POST') {
      return Response.json({ data: { id: 'ses_test' } })
    }
    if (path.endsWith('/ses_test/prompt')) {
      return Response.json({ data: { id: 'msg_user', type: 'user' } })
    }
    if (path.endsWith('/ses_test/message')) {
      return Response.json({ data: [], cursor: { previous: null, next: null } })
    }
    if (path.endsWith('/ses_test/permission') && init.method !== 'POST') {
      return Response.json({ data: [{ id: 'perm_test', action: 'tracer', metadata: { input: { x: 1 } } }] })
    }
    if (path.endsWith('/perm_test/reply')) return new Response(null, { status: 204 })
    throw new Error(`Unexpected request: ${path}`)
  }

  try {
    const client = new OpenCodeClient()
    await client.checkConnection()
    const sessionId = await client.createSession()
    await client.sendPrompt(sessionId, 'Test d’intégration')
    assert.deepEqual(await client.getMessages(sessionId), [])
    assert.deepEqual(await client.getPermissions(sessionId), [
      { id: 'perm_test', action: 'tracer', metadata: { input: { x: 1 } } },
    ])
    await client.replyToPermission(sessionId, 'perm_test', 'once')

    assert.deepEqual(
      requests.map(({ path }) => path),
      [
        '/api/mcp',
        '/api/session',
        '/api/session/ses_test/prompt',
        '/api/session/ses_test/message',
        '/api/session/ses_test/permission',
        '/api/session/ses_test/permission/perm_test/reply',
      ],
    )
    assert.deepEqual(JSON.parse(requests[2].init.body), { text: 'Test d’intégration' })
    assert.deepEqual(JSON.parse(requests[5].init.body).decision, 'once')
    assert.equal(requests[0].init.credentials, 'include')
    assert.equal(requests[2].init.headers['X-Aura-Request'], '1')
    assert.equal('Authorization' in requests[2].init.headers, false)
  } finally {
    globalThis.fetch = originalFetch
  }
})
