import { X } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { errorMessage } from './api'

type DialogProps = {
  title: string
  onClose: () => void
  busy?: boolean
  children: ReactNode
}

export function Dialog({ title, onClose, busy = false, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current!
    const trigger = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus()
    }
  }, [])

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={event => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <div className="flex items-start justify-between gap-4">
        <h2 id={titleId}>{title}</h2>
        <button className="icon-button" type="button" aria-label="Close" onClick={onClose} disabled={busy}>
          <X size={20} aria-hidden />
        </button>
      </div>
      {children}
    </dialog>
  )
}

export function ErrorNotice({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="error-notice" role="alert">
      <p>{message}</p>
      {retry && <button className="secondary-button" onClick={retry}>Try again</button>}
    </div>
  )
}

type ConfirmProps = {
  title: string
  description: string
  confirmLabel: string
  closeLabel: string
  onClose: () => void
  onConfirm: () => Promise<void>
}

export function ConfirmDialog({ title, description, confirmLabel, closeLabel, onClose, onConfirm }: ConfirmProps) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    setBusy(true)
    setError('')
    try {
      await onConfirm()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog title={title} onClose={onClose} busy={busy}>
      <p className="dialog-meta">{description}</p>
      {error && <ErrorNotice message={error} />}
      <div className="dialog-actions">
        <button className="secondary-button" onClick={onClose} disabled={busy}>{closeLabel}</button>
        <button className="danger-button" onClick={confirm} disabled={busy}>
          {busy ? 'Please wait…' : confirmLabel}
        </button>
      </div>
    </Dialog>
  )
}
