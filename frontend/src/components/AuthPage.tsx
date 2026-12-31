import { useEffect, useState, type FormEvent } from 'react'
import {
  ArrowRight,
  BarChart3,
  Check,
  Database,
  LoaderCircle,
  LockKeyhole,
  MailCheck,
  ShieldCheck,
  Sparkles,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { InstallAppButton } from '@/components/InstallAppButton'
import {
  login,
  register,
  resendVerification,
  verifyEmail,
  type AuthUser,
} from '@/lib/auth'

type AuthMode = 'login' | 'register'

type AuthPageProps = {
  onAuthenticated: (user: AuthUser) => void
  serviceError: string
}

export function AuthPage({ onAuthenticated, serviceError }: AuthPageProps) {
  const [mode, setMode] = useState<AuthMode>('register')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(() => new URLSearchParams(window.location.search).has('token'))
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [verificationLink, setVerificationLink] = useState('')

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token')
    if (!token) return
    let cancelled = false
    window.history.replaceState({}, '', window.location.pathname)
    void verifyEmail(token)
      .then(({ message }) => {
        if (!cancelled) {
          setMode('login')
          setNotice(message)
        }
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setMode('login')
          setError(reason instanceof Error ? reason.message : 'La vérification a échoué.')
        }
      })
      .finally(() => {
        if (!cancelled) setBusy(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    setVerificationLink('')
    try {
      if (mode === 'register') {
        const result = await register(email, password)
        setMode('login')
        setPassword('')
        setNotice(result.message)
        setVerificationLink(result.devVerificationUrl ?? '')
      } else {
        const result = await login(email, password)
        onAuthenticated(result.user)
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'La demande a échoué.')
    } finally {
      setBusy(false)
    }
  }

  const resend = async () => {
    setBusy(true)
    setError('')
    setNotice('')
    setVerificationLink('')
    try {
      const result = await resendVerification(email)
      setNotice(result.message)
      setVerificationLink(result.devVerificationUrl ?? '')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Le renvoi a échoué.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="min-h-svh overflow-hidden bg-[#f8fafc] text-[#1e293b]">
      <div className="mx-auto flex min-h-svh max-w-7xl flex-col px-5 py-5 sm:px-8 lg:px-12">
        <header className="flex items-center justify-between">
          <a className="flex items-center gap-3" href="/" aria-label="AURA accueil">
            <span className="flex size-10 items-center justify-center rounded-2xl bg-primary text-white shadow-sm">
              <Sparkles className="size-5" />
            </span>
            <span className="text-lg font-semibold tracking-tight">AURA</span>
          </a>
          <div className="flex items-center gap-3">
            <InstallAppButton />
            <div className="hidden items-center gap-2 text-sm text-muted-foreground sm:flex">
              <ShieldCheck className="size-4 text-primary" />
              Un espace privé pour chaque compte
            </div>
          </div>
        </header>

        <div className="grid flex-1 items-center gap-12 py-12 lg:grid-cols-[1.05fr_0.95fr] lg:gap-20 lg:py-16">
          <section className="mx-auto w-full max-w-xl">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#dbeafe] bg-white px-3 py-1.5 text-xs font-medium text-primary shadow-sm">
              <span className="size-1.5 rounded-full bg-primary" />
              Votre copilote commercial
            </div>
            <h1 className="text-4xl font-semibold leading-[1.08] tracking-[-0.055em] sm:text-5xl lg:text-[3.6rem]">
              Vos données,
              <br />
              <span className="text-primary">des réponses claires.</span>
            </h1>
            <p className="mt-6 max-w-lg text-base leading-7 text-muted-foreground sm:text-lg sm:leading-8">
              Explorez vos ventes et votre catalogue en français. Chaque chiffre s’appuie sur une
              requête vérifiable, et chaque action d’écriture attend votre accord.
            </p>

            <div className="mt-10 grid gap-4 sm:grid-cols-2">
              <Feature icon={Database} title="Données fiables">
                Les réponses chiffrées sont contrôlées à la source.
              </Feature>
              <Feature icon={LockKeyhole} title="Espace personnel">
                Conversations, fichiers et mémoire isolés par compte.
              </Feature>
              <Feature icon={BarChart3} title="Analyse en français">
                Posez vos questions métier avec vos propres mots.
              </Feature>
              <Feature icon={UsersRound} title="Conçu pour votre équipe">
                Un compte vérifié pour accéder à votre espace AURA.
              </Feature>
            </div>

            <p className="mt-10 flex items-center gap-2 text-sm text-muted-foreground">
              <ShieldCheck className="size-4 text-primary" />
              Vos données restent dans votre espace de travail.
            </p>
          </section>

          <section className="mx-auto w-full max-w-md rounded-[28px] border border-[#e2e8f0] bg-white p-6 shadow-[0_24px_80px_-40px_rgba(30,64,175,0.14)] sm:p-8">
            <div className="mb-7">
              <div className="mb-5 flex size-11 items-center justify-center rounded-2xl bg-[#eff6ff] text-primary">
                {mode === 'register' ? <Sparkles className="size-5" /> : <MailCheck className="size-5" />}
              </div>
              <h2 className="text-2xl font-semibold tracking-tight">
                {mode === 'register' ? 'Créer votre compte' : 'Bon retour parmi nous'}
              </h2>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                {mode === 'register'
                  ? 'Inscrivez-vous gratuitement pour ouvrir votre espace privé.'
                  : 'Connectez-vous à votre espace AURA.'}
              </p>
            </div>

            <div className="mb-6 grid grid-cols-2 rounded-xl bg-[#f1f5f9] p-1">
              <ModeButton active={mode === 'register'} onClick={() => setMode('register')}>
                Inscription
              </ModeButton>
              <ModeButton active={mode === 'login'} onClick={() => setMode('login')}>
                Connexion
              </ModeButton>
            </div>

            {serviceError && (
              <p role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-5 text-red-800">
                {serviceError}
              </p>
            )}
            <form className="space-y-4" onSubmit={(event) => void submit(event)}>
              <label className="block space-y-1.5 text-sm font-medium">
                Adresse e-mail
                <input
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                  maxLength={320}
                  placeholder="vous@exemple.com"
                  className="h-12 w-full rounded-xl border border-input bg-white px-3.5 text-sm outline-none transition placeholder:text-muted-foreground/60 focus:border-primary focus:ring-3 focus:ring-primary/10"
                />
              </label>
              <label className="block space-y-1.5 text-sm font-medium">
                Mot de passe
                <input
                  type="password"
                  autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                  minLength={mode === 'register' ? 12 : 1}
                  maxLength={128}
                  placeholder={mode === 'register' ? '12 caractères minimum' : 'Votre mot de passe'}
                  className="h-12 w-full rounded-xl border border-input bg-white px-3.5 text-sm outline-none transition placeholder:text-muted-foreground/60 focus:border-primary focus:ring-3 focus:ring-primary/10"
                />
              </label>

              {error && (
                <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-5 text-red-800">
                  {error}
                </p>
              )}
              {notice && (
                <p role="status" className="rounded-xl border border-[#bfdbfe] bg-[#eff6ff] p-3 text-sm leading-5 text-[#1e40af]">
                  {notice}
                </p>
              )}
              {verificationLink && (
                <a
                  className="flex items-center justify-between rounded-xl border border-primary/20 bg-primary/5 px-3.5 py-3 text-sm font-medium text-primary hover:bg-primary/10"
                  href={verificationLink}
                >
                  Vérifier mon adresse e-mail
                  <ArrowRight className="size-4" />
                </a>
              )}

              <Button type="submit" className="h-12 w-full rounded-xl text-sm" disabled={busy}>
                {busy ? <LoaderCircle className="size-4 animate-spin" /> : <ArrowRight className="size-4" />}
                {busy ? 'Un instant…' : mode === 'register' ? 'Créer mon compte' : 'Se connecter'}
              </Button>
            </form>

            {mode === 'login' && (
              <button
                type="button"
                className="mt-4 w-full text-center text-sm font-medium text-primary hover:underline disabled:opacity-50"
                onClick={() => void resend()}
                disabled={busy || !email}
              >
                Renvoyer le lien de vérification
              </button>
            )}
            <p className="mt-6 text-center text-xs leading-5 text-muted-foreground">
              <LockKeyhole className="mr-1 inline size-3.5 align-[-2px]" />
              Mot de passe chiffré · Vérification e-mail requise
            </p>
          </section>
        </div>

        <footer className="flex flex-col justify-between gap-2 border-t border-[#e2e8f0] py-5 text-xs text-muted-foreground sm:flex-row">
          <span>© AURA · Votre copilote commercial</span>
          <span>Analyses vérifiables, décisions maîtrisées.</span>
        </footer>
      </div>
    </main>
  )
}

function Feature({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon
  title: string
  children: string
}) {
  return (
    <div className="flex gap-3">
      <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-xl border border-[#e2e8f0] bg-white text-primary">
        <Icon className="size-4" />
      </span>
      <div>
        <p className="text-sm font-semibold">{title}</p>
        <p className="mt-1 text-sm leading-5 text-muted-foreground">{children}</p>
      </div>
    </div>
  )
}

function ModeButton({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: string
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`h-9 rounded-lg text-sm font-medium transition ${
        active ? 'bg-white text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
      }`}
    >
      {active && <Check className="mr-1.5 inline size-3.5 text-primary" />}
      {children}
    </button>
  )
}
