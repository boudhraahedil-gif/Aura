export type OpenCodeRole = 'assistant' | 'user' | 'system'

export type ChatMessage = {
  id: string
  role: OpenCodeRole
  text: string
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
      if (!isRecord(part) || typeof part.text !== 'string') return ''
      return part.text
    })
    .filter(Boolean)
    .join('\n')
}

function basicAuthorization(username: string, password: string): string {
  const bytes = new TextEncoder().encode(`${username}:${password}`)
  const binary = Array.from(bytes, (byte) => String.fromCharCode(byte)).join('')
  return `Basic ${btoa(binary)}`
}

export class OpenCodeClient {
  private readonly baseUrl: string
  private readonly authorization: string

  constructor(baseUrl: string, username: string, password: string) {
    this.baseUrl = baseUrl.trim().replace(/\/+$/, '')
    this.authorization = basicAuthorization(username, password)
  }

  private async request(path: string, init?: RequestInit): Promise<unknown> {
    const url = `${this.baseUrl}/api${path}`
    const response = await fetch(url, {
      ...init,
      credentials: 'omit',
      headers: {
        Authorization: this.authorization,
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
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
      if (!isRecord(value) || typeof value.id !== 'string' || typeof value.action !== 'string') {
        throw new Error('Réponse inattendue des demandes d’approbation OpenCode.')
      }
      const metadata = isRecord(value.metadata) ? value.metadata : undefined
      return {
        id: value.id,
        action: value.action,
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
  isIdle: boolean
} {
  const isIdle = values.some((value) => isRecord(value) && value.type === 'idle')
  const messages = values
    .map((value, index): ChatMessage | null => {
      if (!isRecord(value)) return null
      const info = isRecord(value.info) ? value.info : undefined
      const roleValue = value.role ?? info?.role
      if (roleValue !== 'assistant' && roleValue !== 'user' && roleValue !== 'system') {
        return null
      }

      const content = value.content ?? value.parts
      const text = readText(content).trim()
      if (!text) return null

      const messageId = value.id ?? info?.id
      return {
        id: typeof messageId === 'string' ? messageId : `message-${roleValue}-${index}`,
        role: roleValue,
        text,
      }
    })
    .filter((message): message is ChatMessage => message !== null)
    .reverse()

  return { messages, isIdle }
}
