import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AssistantRuntimeProvider,
  ComposerPrimitive,
  MessagePrimitive,
  ThreadPrimitive,
  useExternalStoreRuntime,
  type AppendMessage,
} from '@assistant-ui/react'
import {
  AlertCircle,
  ArrowUp,
  BarChart3,
  Check,
  CircleHelp,
  Database,
  Globe2,
  LoaderCircle,
  LogOut,
  MessageSquare,
  Music2,
  Plus,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { Button } from '@/components/ui/button'
import { AuthPage } from '@/components/AuthPage'
import { InstallAppButton } from '@/components/InstallAppButton'
import { getCurrentUser, logout, type AuthUser } from '@/lib/auth'
import {
  OpenCodeClient,
  normalizeMessages,
  type ChatMessage,
  type PermissionRequest,
} from '@/lib/opencode'

const suggestions = [
  {
    icon: Music2,
    title: 'Explorer le catalogue',
    prompt: 'Quels sont les 5 artistes qui ont le plus d’albums ?',
  },
  {
    icon: TrendingUp,
    title: 'Analyser les ventes',
    prompt: 'Quel est le chiffre d’affaires par pays ?',
  },
  {
    icon: Globe2,
    title: 'Comparer les marchés',
    prompt: 'Quels genres musicaux génèrent le plus de ventes ?',
  },
  {
    icon: BarChart3,
    title: 'Trouver une tendance',
    prompt: 'Comment les ventes évoluent-elles par année ?',
  },
]

const wait = (milliseconds: number) =>
  new Promise((resolve) => window.setTimeout(resolve, milliseconds))

function App() {
  const [client, setClient] = useState<OpenCodeClient | null>(null)
  const [authUser, setAuthUser] = useState<AuthUser | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [authError, setAuthError] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [permissions, setPermissions] = useState<PermissionRequest[]>([])
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState('')
  const [busyPermission, setBusyPermission] = useState('')
  const sessionId = useRef<string | null>(null)
  const runInProgress = useRef(false)

  useEffect(() => {
    let active = true
    void getCurrentUser()
      .then((user) => {
        if (!active) return
        if (user) {
          setAuthUser(user)
          setClient(new OpenCodeClient())
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setAuthError(reason instanceof Error ? reason.message : 'Service AURA indisponible.')
        }
      })
      .finally(() => {
        if (active) setAuthReady(true)
      })
    return () => {
      active = false
    }
  }, [])

  const sendMessage = useCallback(
    async (rawText: string) => {
      const text = rawText.trim()
      if (!text || !client || runInProgress.current) return

      runInProgress.current = true
      setIsRunning(true)
      setError('')
      setMessages((current) => [
        ...current,
        { id: `local-${crypto.randomUUID()}`, role: 'user', text },
      ])

      try {
        if (!sessionId.current) sessionId.current = await client.createSession()
        const activeSessionId = sessionId.current
        const previousSnapshot = normalizeMessages(await client.getMessages(activeSessionId))
        const previousAssistantIds = new Set(
          previousSnapshot.messages
            .filter((message) => message.role === 'assistant')
            .map((message) => message.id),
        )
        const previousIdleMessageIds = new Set(previousSnapshot.idleMessageIds)
        await client.sendPrompt(activeSessionId, text)

        const deadline = Date.now() + 180_000
        let isCompleted = false
        while (Date.now() < deadline) {
          const [rawMessages, pendingPermissions] = await Promise.all([
            client.getMessages(activeSessionId),
            client.getPermissions(activeSessionId),
          ])
          const normalized = normalizeMessages(rawMessages)
          if (normalized.messages.length) setMessages(normalized.messages)
          setPermissions(pendingPermissions)
          const hasNewCompletedAssistant = normalized.messages.some(
            (message) =>
              message.role === 'assistant' &&
              message.isComplete === true &&
              !previousAssistantIds.has(message.id),
          )
          const hasNewIdleMessage = normalized.idleMessageIds.some(
            (messageId) => !previousIdleMessageIds.has(messageId),
          )
          if (hasNewIdleMessage || hasNewCompletedAssistant) {
            isCompleted = true
            break
          }
          await wait(1000)
        }

        if (!isCompleted) {
          throw new Error('Le délai de réponse est dépassé. Vous pouvez réessayer.')
        }
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : 'Une erreur OpenCode est survenue.')
      } finally {
        runInProgress.current = false
        setIsRunning(false)
      }
    },
    [client],
  )

  const onNew = useCallback(
    async (message: AppendMessage) => {
      const text = message.content
        .filter((part) => part.type === 'text')
        .map((part) => part.text)
        .join('\n')
      await sendMessage(text)
    },
    [sendMessage],
  )

  const runtime = useExternalStoreRuntime<ChatMessage>({
    messages,
    convertMessage: (message) => ({
      id: message.id,
      role: message.role,
      content: [{ type: 'text', text: message.text }],
    }),
    onNew,
    isRunning,
    isSendDisabled: !client || isRunning,
  })

  const onAuthenticated = (user: AuthUser) => {
    setAuthUser(user)
    setClient(new OpenCodeClient())
    setAuthError('')
    sessionId.current = null
    setMessages([])
    setPermissions([])
  }

  const signOut = async () => {
    try {
      await logout()
      setAuthUser(null)
      setClient(null)
      sessionId.current = null
      setMessages([])
      setPermissions([])
      setError('')
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'La déconnexion a échoué.')
    }
  }

  const startNewChat = () => {
    if (isRunning) return
    sessionId.current = null
    setMessages([])
    setPermissions([])
    setError('')
  }

  const respondToPermission = async (
    permission: PermissionRequest,
    decision: 'once' | 'reject',
  ) => {
    if (!client || !sessionId.current) return
    setBusyPermission(permission.id)
    setError('')
    try {
      await client.replyToPermission(sessionId.current, permission.id, decision)
      setPermissions((current) => current.filter((item) => item.id !== permission.id))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'La réponse à l’approbation a échoué.')
    } finally {
      setBusyPermission('')
    }
  }

  if (!authReady) {
    return (
      <div className="flex min-h-svh items-center justify-center bg-background text-muted-foreground">
        <LoaderCircle className="mr-2 size-5 animate-spin" />
        Chargement de votre espace…
      </div>
    )
  }

  if (!authUser || !client) {
    return <AuthPage onAuthenticated={onAuthenticated} serviceError={authError} />
  }

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <div className="flex h-svh min-h-[560px] overflow-hidden bg-background text-foreground">
        <aside className="hidden w-[260px] shrink-0 flex-col border-r border-border/70 bg-[#f3f5f1] px-4 py-5 md:flex">
          <a className="mb-8 flex items-center gap-3 px-2" href="#" aria-label="AURA accueil">
            <span className="flex size-10 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-sm">
              <Sparkles className="size-5" />
            </span>
            <span>
              <span className="block text-lg font-semibold tracking-tight">AURA</span>
              <span className="block text-xs text-muted-foreground">Votre copilote commercial</span>
            </span>
          </a>

          <Button
            className="h-11 justify-start gap-3 rounded-xl px-3 shadow-sm"
            onClick={startNewChat}
            disabled={isRunning}
          >
            <Plus className="size-4" />
            Nouvelle conversation
          </Button>

          <div className="mt-8">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Espace de travail
            </p>
            <button
              type="button"
              className="mt-3 flex w-full items-center gap-3 rounded-xl bg-white px-3 py-2.5 text-sm font-medium text-foreground shadow-sm ring-1 ring-border/70"
            >
              <MessageSquare className="size-4 text-primary" />
              Assistant
            </button>
          </div>

          <div className="mt-8 flex-1">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Récent
            </p>
            {messages.length > 0 ? (
              <div className="mt-3 flex w-full items-center gap-3 truncate rounded-xl px-3 py-2.5 text-sm text-muted-foreground">
                <MessageSquare className="size-4 shrink-0" />
                <span className="truncate">
                  {messages.find((message) => message.role === 'user')?.text}
                </span>
              </div>
            ) : (
              <p className="px-3 pt-3 text-sm leading-6 text-muted-foreground">
                Vos conversations récentes apparaîtront ici.
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-border/80 bg-white/70 p-3.5">
            <div className="flex items-center gap-2 text-sm font-medium">
              <Database className="size-4 text-primary" />
              Base Chinook
            </div>
            <p className="mt-1.5 text-xs leading-5 text-muted-foreground">
              Analyse en lecture seule. Les actions d’écriture demandent votre accord.
            </p>
          </div>

          <Button
            variant="ghost"
            className="mt-3 h-10 justify-start gap-3 rounded-xl px-3 text-muted-foreground"
            onClick={() => void signOut()}
          >
            <LogOut className="size-4" />
            Se déconnecter
          </Button>
        </aside>

        <main className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-[72px] shrink-0 items-center justify-between border-b border-border/70 bg-background/90 px-4 backdrop-blur md:px-8">
            <div className="flex items-center gap-3">
              <span className="flex size-9 items-center justify-center rounded-xl bg-primary/10 text-primary md:hidden">
                <Sparkles className="size-5" />
              </span>
              <div>
                <p className="text-sm font-semibold">Assistant AURA</p>
                <p className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                  {client ? (
                    <>
                      <span className="size-1.5 rounded-full bg-emerald-500" />
                      Espace privé actif
                    </>
                  ) : (
                    <>
                      <span className="size-1.5 rounded-full bg-amber-500" />
                      Connexion requise
                    </>
                  )}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {messages.length > 0 && (
                <Button
                  variant="ghost"
                  size="icon"
                  className="rounded-xl md:hidden"
                  aria-label="Nouvelle conversation"
                  disabled={isRunning}
                  onClick={startNewChat}
                >
                  <Plus className="size-4" />
                </Button>
              )}
              <div className="hidden items-center gap-2 rounded-full border border-border/70 bg-white px-3 py-1.5 text-xs text-muted-foreground sm:flex">
                <ShieldCheck className="size-3.5 text-primary" />
                Données protégées
              </div>
              <InstallAppButton />
              <span className="hidden max-w-48 truncate text-xs text-muted-foreground sm:block">
                {authUser.email}
              </span>
              <span className="hidden rounded-full bg-primary/10 px-2.5 py-1 text-[11px] font-medium text-primary md:inline">
                {authUser.role === 'admin' ? 'Administrateur' : 'Utilisateur'}
              </span>
              <Button
                variant="outline"
                size="sm"
                className="rounded-xl bg-white"
                onClick={() => void signOut()}
              >
                <LogOut className="size-3.5" />
                Quitter
              </Button>
            </div>
          </header>

          <ThreadPrimitive.Root className="flex min-h-0 flex-1 flex-col">
            <ThreadPrimitive.Viewport className="flex min-h-0 flex-1 flex-col overflow-y-auto">
              {messages.length === 0 ? (
                <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-start px-5 pb-8 pt-8 sm:justify-center sm:pt-12 md:px-10">
                  <div className="mb-8 flex size-14 items-center justify-center rounded-[20px] bg-primary text-primary-foreground shadow-lg shadow-primary/15">
                    <Sparkles className="size-7" />
                  </div>
                  <p className="mb-3 text-sm font-medium text-primary">Bonjour, je suis AURA</p>
                  <h1 className="max-w-2xl text-3xl font-semibold leading-tight tracking-[-0.04em] text-foreground sm:text-4xl md:text-[2.75rem]">
                    Qu’aimeriez-vous découvrir dans vos données ?
                  </h1>
                  <p className="mt-4 max-w-xl text-sm leading-6 text-muted-foreground sm:text-base">
                    Posez votre question en français. Je peux explorer le catalogue et les ventes de la base Chinook, avec des réponses vérifiables.
                  </p>

                  <div className="mt-9 grid gap-3 sm:grid-cols-2">
                    {suggestions.map(({ icon: Icon, title, prompt }, index) => (
                      <button
                        key={title}
                        type="button"
                        disabled={!client || isRunning}
                        onClick={() => void sendMessage(prompt)}
                        className={`group flex min-h-[92px] items-start gap-3 rounded-2xl border border-border/80 bg-white p-4 text-left transition hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-md disabled:cursor-not-allowed disabled:opacity-55 ${index > 1 ? 'hidden sm:flex' : ''}`}
                      >
                        <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-xl bg-[#eff5f0] text-primary transition group-hover:bg-primary group-hover:text-white">
                          <Icon className="size-4" />
                        </span>
                        <span>
                          <span className="block text-sm font-semibold">{title}</span>
                          <span className="mt-1 block text-sm leading-5 text-muted-foreground">{prompt}</span>
                        </span>
                      </button>
                    ))}
                  </div>

                </div>
              ) : (
                <div className="mx-auto flex w-full max-w-3xl flex-col px-4 pb-8 pt-6 sm:px-6">
                  <ThreadPrimitive.Messages>
                    {({ message }) => {
                      const isUser = message.role === 'user'
                      return (
                        <MessagePrimitive.Root
                          key={message.id}
                          className={`flex w-full gap-3 py-5 ${isUser ? 'justify-end' : 'justify-start'}`}
                        >
                          {!isUser && (
                            <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground">
                              <Sparkles className="size-4" />
                            </span>
                          )}
                          <div
                            className={`min-w-0 max-w-[88%] ${
                              isUser
                                ? 'rounded-2xl rounded-br-md bg-[#eaf1eb] px-4 py-3 text-foreground'
                                : 'flex-1 pt-1 text-foreground'
                            }`}
                          >
                            {!isUser && (
                              <p className="mb-2 text-xs font-semibold tracking-wide text-primary">AURA</p>
                            )}
                            <div className="markdown-content text-sm leading-7">
                              <MessagePrimitive.Parts
                                components={{
                                  Text: ({ text }) =>
                                    isUser ? (
                                      <p className="whitespace-pre-wrap">{text}</p>
                                    ) : (
                                      <ReactMarkdown>{text}</ReactMarkdown>
                                    ),
                                }}
                              />
                            </div>
                          </div>
                        </MessagePrimitive.Root>
                      )
                    }}
                  </ThreadPrimitive.Messages>
                  {isRunning && (
                    <div className="flex items-center gap-3 py-4 text-sm text-muted-foreground">
                      <span className="flex size-8 items-center justify-center rounded-xl bg-primary/10 text-primary">
                        <LoaderCircle className="size-4 animate-spin" />
                      </span>
                      {permissions.length
                        ? 'En attente de votre approbation…'
                        : 'AURA analyse votre question…'}
                    </div>
                  )}
                </div>
              )}
            </ThreadPrimitive.Viewport>

            {error && (
              <div
                role="alert"
                className="mx-auto mb-3 flex w-[min(100%-2rem,48rem)] items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
              >
                <AlertCircle className="mt-0.5 size-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="shrink-0 px-4 pb-4 pt-2 sm:px-8 sm:pb-6">
              <ComposerPrimitive.Root className="mx-auto max-w-3xl rounded-[22px] border border-border bg-white p-3 shadow-[0_8px_35px_-20px_rgba(27,45,34,0.28)] transition focus-within:border-primary/35 focus-within:shadow-[0_10px_40px_-20px_rgba(47,109,84,0.4)]">
                <ComposerPrimitive.Input
                  aria-label="Votre question"
                  placeholder={client ? 'Posez votre question à AURA…' : 'Connectez-vous pour commencer…'}
                  disabled={!client || isRunning}
                  rows={2}
                  className="max-h-40 min-h-12 w-full resize-none border-0 bg-transparent px-1 py-1 text-sm leading-6 outline-none placeholder:text-muted-foreground/70 focus-visible:ring-0 disabled:cursor-not-allowed"
                />
                <div className="mt-2 flex items-center justify-between border-t border-border/60 pt-2">
                  <span className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                    <CircleHelp className="size-3.5" />
                    Entrée pour envoyer · Maj+Entrée pour une nouvelle ligne
                  </span>
                  <ComposerPrimitive.Send className="flex size-9 items-center justify-center rounded-xl bg-primary text-primary-foreground transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-40">
                    <ArrowUp className="size-4" />
                  </ComposerPrimitive.Send>
                </div>
              </ComposerPrimitive.Root>
              <p className="mx-auto mt-3 max-w-3xl text-center text-[11px] leading-5 text-muted-foreground">
                AURA peut se tromper. Vérifiez les chiffres importants avec les sources indiquées.
              </p>
            </div>
          </ThreadPrimitive.Root>
        </main>

        {permissions[0] && (
          <div className="fixed inset-0 z-[60] flex items-center justify-center bg-[#16231c]/55 p-4 backdrop-blur-sm">
            <section
              aria-labelledby="permission-title"
              aria-modal="true"
              className="w-full max-w-lg rounded-3xl border border-border bg-background p-6 shadow-2xl"
              role="alertdialog"
            >
              <span className="mb-4 flex size-11 items-center justify-center rounded-2xl bg-amber-100 text-amber-800">
                <ShieldCheck className="size-5" />
              </span>
              <p className="text-xs font-semibold uppercase tracking-[0.12em] text-amber-800">
                Votre approbation est requise
              </p>
              <h2 id="permission-title" className="mt-2 text-xl font-semibold tracking-tight">
                Autoriser cette action ?
              </h2>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                OpenCode demande l’autorisation d’exécuter{' '}
                <span className="font-medium text-foreground">{permissions[0].action}</span>.
                Vous pouvez autoriser cette action une seule fois ou la refuser.
              </p>
              {permissions[0].metadata?.input !== undefined && (
                <pre className="mt-4 max-h-48 overflow-auto rounded-xl bg-[#f3f5f1] p-3 text-xs leading-5 text-foreground">
                  {JSON.stringify(permissions[0].metadata.input, null, 2).slice(0, 4000)}
                </pre>
              )}
              {error && (
                <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">
                  {error}
                </p>
              )}
              <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                <Button
                  variant="outline"
                  className="h-10 rounded-xl"
                  disabled={busyPermission === permissions[0].id}
                  onClick={() => void respondToPermission(permissions[0], 'reject')}
                >
                  Refuser
                </Button>
                <Button
                  className="h-10 rounded-xl"
                  disabled={busyPermission === permissions[0].id}
                  onClick={() => void respondToPermission(permissions[0], 'once')}
                >
                  {busyPermission === permissions[0].id ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : (
                    <Check className="size-4" />
                  )}
                  Autoriser une fois
                </Button>
              </div>
            </section>
          </div>
        )}
      </div>
    </AssistantRuntimeProvider>
  )
}

export default App
