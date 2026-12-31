export type OpenCodeRole = 'assistant' | 'user' | 'system'

export type ChatMessage = {
  id: string
  role: OpenCodeRole
  text: string
  isComplete?: boolean
}

export type PermissionRequest = {
  id: string
  action: string
  metadata?: {
    input?: unknown
  }
}

type JsonRecord = Record<string, unknown>

function isRecord(value: unknown): value is JsonRecord {
  return typeof value === 'object' && value !== null
}

function unwrapData(value: unknown): unknown {
  return isRecord(value) && 'data' in value ? value.data : value
}

function readArray(value: unknown, endpoint: string): unknown[] {
  const data = unwrapData(value)
  if (data == null) return []
  if (!Array.isArray(data)) {
    throw new Error(`Réponse inattendue de l’API OpenCode (${endpoint}).`)
  }
  return data
}

function readText(value: unknown): string {
  if (typeof value === 'string') return value
  if (!Array.isArray(value)) return ''

  return value
    .map((part) => {
      if (
        !isRecord(part) ||
        typeof part.text !== 'string' ||
        (typeof part.type === 'string' && part.type !== 'text')
      ) {
        return ''
      }
      return part.text
    })
    .filter(Boolean)
    .join('\n')
}

export class OpenCodeClient {
  private async request(path: string, init?: RequestInit): Promise<unknown> {
    const method = init?.method ?? 'GET'
    const response = await fetch(`/api${path}`, {
      ...init,
      credentials: 'include',
      headers: {
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...(method === 'GET' ? {} : { 'X-Aura-Request': '1' }),
        ...init?.headers,
      },
    })
    const body = await response.text()
    let payload: unknown = body
    if (body) {
      try {
        payload = JSON.parse(body) as unknown
      } catch {
        payload = body
      }
    }

    if (!response.ok) {
      const error = isRecord(payload) ? payload.error : undefined
      const message =
        (isRecord(payload) && typeof payload.message === 'string'
          ? payload.message
          : typeof error === 'string'
            ? error
            : isRecord(error) && typeof error.message === 'string'
              ? error.message
            : typeof payload === 'string' && payload
              ? payload
              : response.statusText) || 'Erreur inconnue'
      throw new Error(`OpenCode (${response.status}) : ${message}`)
    }

    return payload
  }

  async checkConnection(): Promise<void> {
    await this.request('/mcp')
  }

  async createSession(): Promise<string> {
    const response = unwrapData(await this.request('/session', { method: 'POST', body: '{}' }))
    if (!isRecord(response) || typeof response.id !== 'string') {
      throw new Error('OpenCode n’a pas renvoyé d’identifiant de session.')
    }
    return response.id
  }

  async sendPrompt(sessionId: string, text: string): Promise<void> {
    await this.request(`/session/${encodeURIComponent(sessionId)}/prompt`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    })
  }

  async getMessages(sessionId: string): Promise<unknown[]> {
    return readArray(
      await this.request(`/session/${encodeURIComponent(sessionId)}/message`),
      '/session/{id}/message',
    )
  }

  async getPermissions(sessionId: string): Promise<PermissionRequest[]> {
    const values = readArray(
      await this.request(`/session/${encodeURIComponent(sessionId)}/permission`),
      '/session/{id}/permission',
    )
    return values.map((value) => {
      if (
        !isRecord(value) ||
        typeof value.id !== 'string' ||
        (typeof value.action !== 'string' && typeof value.permission !== 'string')
      ) {
        throw new Error('Réponse inattendue des demandes d’approbation OpenCode.')
      }
      const metadata = isRecord(value.metadata) ? value.metadata : undefined
      return {
        id: value.id,
        action: typeof value.action === 'string' ? value.action : String(value.permission),
        ...(metadata ? { metadata: { input: metadata.input } } : {}),
      }
    })
  }

  async replyToPermission(
    sessionId: string,
    permissionId: string,
    decision: 'once' | 'reject',
  ): Promise<void> {
    await this.request(
      `/session/${encodeURIComponent(sessionId)}/permission/${encodeURIComponent(permissionId)}/reply`,
      {
        method: 'POST',
        body: JSON.stringify({
          decision,
          message: decision === 'once' ? 'Autorisé par l’utilisateur.' : 'Refusé par l’utilisateur.',
        }),
      },
    )
  }
}

export function normalizeMessages(values: unknown[]): {
  messages: ChatMessage[]
  idleMessageIds: string[]
} {
  const idleMessageIds: string[] = []
  const messages = values
    .map((value, index): ChatMessage | null => {
      if (!isRecord(value)) return null
      const info = isRecord(value.info) ? value.info : undefined
      const type = value.type ?? info?.type
      const messageId = value.id ?? info?.id
      if (type === 'idle') {
        if (typeof messageId === 'string') idleMessageIds.push(messageId)
        if (value.outcome === 'succeeded') return null
        if (value.outcome === 'failed' || value.outcome === 'interrupted') {
          return {
            id: typeof messageId === 'string' ? messageId : `idle-${index}`,
            role: 'assistant',
            text:
              readMessageError(value.error) ||
              (value.outcome === 'failed'
                ? 'La génération a échoué.'
                : 'La génération a été interrompue.'),
            isComplete: true,
          }
        }
        return null
      }

      const roleValue =
        value.role ??
        info?.role ??
        (type === 'assistant' || type === 'user' || type === 'system' ? type : undefined)
      if (roleValue !== 'assistant' && roleValue !== 'user' && roleValue !== 'system') {
        return null
      }

      const content = value.content ?? value.parts ?? value.text
      const text = readText(content).trim()
      const messageTime = value.time ?? info?.time
      const time = isRecord(messageTime) ? messageTime : undefined
      const isComplete =
        roleValue === 'assistant' &&
        (typeof time?.completed === 'number' || typeof time?.completed === 'string')
      const messageError = value.error ?? info?.error
      if (!text && !(roleValue === 'assistant' && messageError)) return null

      return {
        id: typeof messageId === 'string' ? messageId : `message-${roleValue}-${index}`,
        role: roleValue,
        text: text || readMessageError(messageError) || 'Une erreur est survenue pendant la génération.',
        ...(roleValue === 'assistant' ? { isComplete } : {}),
      }
    })
    .filter((message): message is ChatMessage => message !== null)
    .reverse()

  return { messages, idleMessageIds }
}

function readMessageError(value: unknown): string {
  if (!isRecord(value)) return ''
  const message = value.message
  return typeof message === 'string' ? `Erreur OpenCode : ${message}` : ''
}
