import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

export function InstallAppButton() {
  const [installEvent, setInstallEvent] = useState<InstallPromptEvent | null>(null)

  useEffect(() => {
    const captureInstallPrompt = (event: Event) => {
      event.preventDefault()
      setInstallEvent(event as InstallPromptEvent)
    }
    const clearInstallPrompt = () => setInstallEvent(null)
    window.addEventListener('beforeinstallprompt', captureInstallPrompt)
    window.addEventListener('appinstalled', clearInstallPrompt)
    return () => {
      window.removeEventListener('beforeinstallprompt', captureInstallPrompt)
      window.removeEventListener('appinstalled', clearInstallPrompt)
    }
  }, [])

  if (!installEvent) return null

  const install = async () => {
    const prompt = installEvent
    setInstallEvent(null)
    await prompt.prompt()
    await prompt.userChoice
  }

  return (
    <button
      type="button"
      onClick={() => void install()}
      className="inline-flex h-9 items-center justify-center gap-2 rounded-xl border border-border bg-white px-3 text-xs font-medium text-foreground transition hover:bg-muted"
    >
      <Download className="size-3.5 text-primary" />
      Installer AURA
    </button>
  )
}
