import { Dialog, DialogBackdrop, DialogClose, DialogContent, DialogDescription, DialogTitle } from "@ui-sdk/react/dialog"
import { Field, FieldLabel } from "@ui-sdk/react/field"
import { Input } from "@ui-sdk/react/input"
import { toast } from "@ui-sdk/react/toast"
import { useState, type FormEvent } from "react"
import { api, messageOf } from "./api"

type Props = { prefill: string; onClose: () => void; onAdded: () => void }

/** Add a ticker to the watchlist. Mounted only while open, so its fields start fresh each time. */
export function AddWatchDialog({ prefill, onClose, onAdded }: Props) {
  const [sym, setSym] = useState(prefill)
  const [note, setNote] = useState("")
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const ticker = sym.trim().toUpperCase()
    if (!ticker) { setError("Symbol required"); return }
    setSaving(true)
    try {
      await api.addWatch(ticker, note.trim() || null)
      onAdded()
      onClose()
      toast.success(`${ticker} is on the watchlist`)
    } catch (err) {
      setError(messageOf(err))
      setSaving(false)
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogBackdrop />
      <DialogContent className="entry-dialog" initialFocus="input">
        <form onSubmit={submit} noValidate>
          <div className="dialog-head">
            <DialogTitle>Add to Watchlist</DialogTitle>
            <DialogClose aria-label="Close" className="dialog-x">×</DialogClose>
          </div>
          <DialogDescription className="sr-only">Enter a ticker symbol and an optional note.</DialogDescription>
          {error && <div className="modal-error" role="alert">{error}</div>}
          <Field name="symbol">
            <FieldLabel>Symbol</FieldLabel>
            <Input value={sym} onValueChange={(v) => setSym(v.toUpperCase())} placeholder="AAPL" autoComplete="off" />
          </Field>
          <Field name="note">
            <FieldLabel>Note (optional)</FieldLabel>
            <Input value={note} onValueChange={setNote} placeholder="Why you're watching…" autoComplete="off" />
          </Field>
          <div className="dialog-actions">
            <button type="button" className="btn" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-go" disabled={saving}>{saving ? "Adding…" : "Add"}</button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}
