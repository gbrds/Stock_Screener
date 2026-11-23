import { Dialog, DialogBackdrop, DialogClose, DialogContent, DialogDescription, DialogTitle } from "@ui-sdk/react/dialog"
import { Field, FieldLabel } from "@ui-sdk/react/field"
import { Input } from "@ui-sdk/react/input"
import { NumberInput, NumberInputControl, NumberInputGroup } from "@ui-sdk/react/number-input"
import { toast } from "@ui-sdk/react/toast"
import { useState, type FormEvent } from "react"
import { api, messageOf } from "./api"

type Props = { onClose: () => void; onAdded: () => void }

// Number Input snaps a committed value to its `step`, so the step has to be finer than any real entry
// (fractional shares, prices with more than two decimals) or typing 1.5 would come back as 2.
const NUMBER_FORMAT = { maximumFractionDigits: 6, useGrouping: false }

/** Add a position. Mounted only while open, so its fields start fresh each time. */
export function AddHoldingDialog({ onClose, onAdded }: Props) {
  const [sym, setSym] = useState("")
  const [shares, setShares] = useState<number | null>(null)
  const [cost, setCost] = useState<number | null>(null)
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const ticker = sym.trim().toUpperCase()
    if (!ticker || shares == null || cost == null) { setError("All fields are required"); return }
    setSaving(true)
    try {
      await api.addHolding(ticker, shares, cost)
      onAdded()
      onClose()
      toast.success(`${ticker} added to holdings`)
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
            <DialogTitle>Add Holding</DialogTitle>
            <DialogClose aria-label="Close" className="dialog-x">×</DialogClose>
          </div>
          <DialogDescription className="sr-only">Enter a ticker symbol, the number of shares and your average buy price.</DialogDescription>
          {error && <div className="modal-error" role="alert">{error}</div>}
          <Field name="symbol">
            <FieldLabel>Symbol</FieldLabel>
            <Input value={sym} onValueChange={(v) => setSym(v.toUpperCase())} placeholder="AAPL" autoComplete="off" />
          </Field>
          <Field name="shares">
            <FieldLabel>Shares</FieldLabel>
            <NumberInput value={shares} onValueChange={setShares} min={0} step={0.0001} largeStep={1} format={NUMBER_FORMAT}>
              <NumberInputGroup><NumberInputControl placeholder="100" /></NumberInputGroup>
            </NumberInput>
          </Field>
          <Field name="avg_buy_price">
            <FieldLabel>Avg Buy Price ($)</FieldLabel>
            <NumberInput value={cost} onValueChange={setCost} min={0} step={0.0001} largeStep={1} format={NUMBER_FORMAT}>
              <NumberInputGroup><NumberInputControl placeholder="150.00" /></NumberInputGroup>
            </NumberInput>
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
