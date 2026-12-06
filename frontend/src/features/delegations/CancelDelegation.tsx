import { useState } from 'react'
import { Alert, Button, Modal, TextAreaField } from '../../components/ui'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage } from '../../lib/useAsync'
import { delegationsApi } from './api'
import { formatDateTime } from './format'
import type { TravelRequest } from './types'

interface CancelDelegationProps {
  request: TravelRequest
  onDone: (request: TravelRequest) => void
}

export function CancelDelegation({ request, onDone }: CancelDelegationProps) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [reasonError, setReasonError] = useState<string | undefined>()

  async function confirm() {
    setBusy(true)
    setError(null)
    setReasonError(undefined)
    try {
      onDone(await delegationsApi.cancel(request.id, reason))
      setOpen(false)
    } catch (caught) {
      const fields = fieldErrors(caught)
      if (fields.reason) setReasonError(fields.reason)
      else setError(errorMessage(caught))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="ghost" onClick={() => setOpen(true)}>
        Anuluj delegację
      </Button>
      {open && (
        <Modal
          title={`Anulować delegację ${request.number}?`}
          onClose={() => setOpen(false)}
          footer={
            <>
              <Button variant="ghost" onClick={() => setOpen(false)} disabled={busy}>
                Wróć
              </Button>
              <Button onClick={() => void confirm()} loading={busy}>
                Anuluj delegację
              </Button>
            </>
          }
        >
          <p>
            Delegacja nie będzie rozliczana, a jej numer zostanie w ewidencji jako anulowany. Jeśli zamiast niej
            odbędzie się inna podróż, złóż dla niej nowy wniosek.
          </p>
          {error && <Alert variant="error">{error}</Alert>}
          <TextAreaField
            label="Powód anulowania"
            placeholder="np. Spotkanie odwołane; zamiast tego wyjazd do Berlina - nowy wniosek"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            error={reasonError}
            rows={3}
          />
        </Modal>
      )}
    </>
  )
}

export function CancelledInfo({ request }: { request: TravelRequest }) {
  if (request.status !== 'cancelled') return null
  return (
    <Alert variant="warning" title="Delegacja anulowana">
      {[
        request.cancelled_by && `Anulowano przez: ${request.cancelled_by.full_name || request.cancelled_by.username}`,
        request.cancelled_at && formatDateTime(request.cancelled_at),
      ]
        .filter(Boolean)
        .join(', ')}
      {request.cancel_reason && (
        <>
          <br />
          Powód: {request.cancel_reason}
        </>
      )}
    </Alert>
  )
}
