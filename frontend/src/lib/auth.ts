export type AuthUser = {
  id: string
  email: string
  role: 'admin' | 'user'
}

export type AuthResult = {
  user: AuthUser
}

export type RegistrationResult = {
  message: string
  devVerificationUrl?: string
}

class AuthenticationRequiredError extends Error {}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function readUser(value: unknown): AuthUser {
  const envelope = isRecord(value) && isRecord(value.user) ? value.user : null
  if (
    !envelope ||
    typeof envelope.id !== 'string' ||
    typeof envelope.email !== 'string' ||
    (envelope.role !== 'admin' && envelope.role !== 'user')
  ) {
    throw new Error('Réponse inattendue du service AURA.')
  }
  return { id: envelope.id, email: envelope.email, role: envelope.role }
}

function readRegistration(value: unknown): RegistrationResult {
  if (!isRecord(value) || typeof value.message !== 'string') {
    throw new Error('Réponse inattendue du service AURA.')
  }
  return {
    message: value.message,
    ...(typeof value.devVerificationUrl === 'string'
      ? { devVerificationUrl: value.devVerificationUrl }
      : {}),
  }
}

async function request(path: string, body?: unknown): Promise<unknown> {
  const response = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    credentials: 'include',
    headers: {
      ...(body === undefined ? {} : { 'Content-Type': 'application/json', 'X-Aura-Request': '1' }),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.status === 204) return undefined

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 401 && path === '/auth/me') {
      throw new AuthenticationRequiredError('Connectez-vous pour continuer.')
    }
    const detail =
      typeof payload === 'object' &&
      payload !== null &&
      'detail' in payload &&
      typeof payload.detail === 'string'
        ? payload.detail
        : `Erreur du service AURA (${response.status}).`
    throw new Error(detail)
  }
  return payload
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  try {
    return readUser(await request('/auth/me'))
  } catch (error) {
    if (error instanceof AuthenticationRequiredError) return null
    throw error
  }
}

export async function register(email: string, password: string): Promise<RegistrationResult> {
  return readRegistration(await request('/auth/register', { email, password }))
}

export async function login(email: string, password: string): Promise<AuthResult> {
  const user = readUser(await request('/auth/login', { email, password }))
  return { user }
}

export async function verifyEmail(token: string): Promise<{ message: string }> {
  const result = await request('/auth/verify', { token })
  if (!isRecord(result) || typeof result.message !== 'string') {
    throw new Error('Réponse inattendue du service AURA.')
  }
  return { message: result.message }
}

export async function resendVerification(email: string): Promise<RegistrationResult> {
  return readRegistration(await request('/auth/verification', { email }))
}

export async function logout(): Promise<void> {
  await request('/auth/logout', {})
}
