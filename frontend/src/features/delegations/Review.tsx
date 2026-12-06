import { useState } from 'react'
import { Alert, Button, Card, Checkbox, TextAreaField } from '../../components/ui'
import IconCheck from '@tabler/icons-react/icons/IconCheck'
import IconX from '@tabler/icons-react/icons/IconX'
import { fieldErrors } from '../../lib/fieldErrors'
import { errorMessage } from '../../lib/useAsync'
import { delegationsApi } from './api'
import type { Consents } from './api'
import { formatDateTime } from './format'
import type { Person, TravelRequest } from './types'
import styles from './delegations.module.css'

interface ReviewInfoProps {
  subject: string
  status: string
  reviewedBy: Person | null
  reviewedAt: string | null
  comment: string
}

export function ReviewInfo({ subject, status, reviewedBy, reviewedAt, comment }: ReviewInfoProps) {
  if (status !== 'rejected') return null
  const who = reviewedBy ? ` - ${reviewedBy.full_name}, ${formatDateTime(reviewedAt)}` : ''
  return (
    <Alert variant="error" title={`${subject}: odrzucono${who}`}>
      {comment || undefined}
    </Alert>
  )
}

interface DecisionPanelProps {
  kind: 'request' | 'settlement'
  request: TravelRequest
  onDone: (updated: TravelRequest) => void
}

export function DecisionPanel({ kind, request, onDone }: DecisionPanelProps) {
  const [comment, setComment] = useState('')
  const [overLimit, setOverLimit] = useState(request.lodging_over_limit_approved)
  const [privateVehicle, setPrivateVehicle] = useState(request.private_vehicle_approved)
  const [localTickets, setLocalTickets] = useState(request.local_transport_documents_approved)
  const [busy, setBusy] = useState<'approve' | 'reject' | 'consent' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [commentError, setCommentError] = useState<string | undefined>()

  const modes = kind === 'settlement' ? (request.settlement?.modes ?? request) : request
  const canAllowOverLimit =
    modes.lodging_mode === 'invoice' && (kind !== 'settlement' || !!request.settlement?.lodging_exceeds_limit)
  const canAllowPrivateVehicle = modes.transport_mode === 'private_car'
  const canAllowLocalTickets = modes.local_transport_mode === 'documented'
  const changedInSettlement =
    kind === 'settlement' &&
    (modes.transport_mode !== request.transport_mode ||
      modes.lodging_mode !== request.lodging_mode ||
      modes.local_transport_mode !== request.local_transport_mode)

  async function changeConsent(field: keyof Consents, value: boolean) {
    const apply = {
      lodging_over_limit_approved: setOverLimit,
      private_vehicle_approved: setPrivateVehicle,
      local_transport_documents_approved: setLocalTickets,
    }[field]
    apply(value)
    if (kind !== 'settlement') return
    setError(null)
    setBusy('consent')
    try {
      onDone(await delegationsApi.settlementConsents(request.id, { [field]: value }))
    } catch (caught) {
      apply(!value)
      setError(errorMessage(caught))
    } finally {
      setBusy(null)
    }
  }

  async function decide(decision: 'approve' | 'reject') {
    setError(null)
    setCommentError(undefined)
    if (decision === 'reject' && !comment.trim()) {
      setCommentError('Podaj powód odrzucenia - pracownik zobaczy go przy swoim wniosku.')
      return
    }
    setBusy(decision)
    try {
      const payload = {
        decision,
        comment: comment.trim(),
        lodging_over_limit_approved: overLimit,
        private_vehicle_approved: privateVehicle,
        local_transport_documents_approved: localTickets,
      }
      const updated =
        kind === 'request'
          ? await delegationsApi.decideRequest(request.id, payload)
          : await delegationsApi.decideSettlement(request.id, payload)
      onDone(updated)
    } catch (caught) {
      setCommentError(fieldErrors(caught).comment)
      setError(errorMessage(caught))
      setBusy(null)
    }
  }

  return (
    <Card title="Decyzja">
      <div className={styles.decision}>
        {changedInSettlement && (
          <Alert variant="warning" title="Podróż przebiegła inaczej niż we wniosku">
            Pracownik zmienił w rozliczeniu środek transportu, nocleg lub dojazdy miejscowe. Sprawdź sekcję
            „Rozliczenie” i zdecyduj o zgodach poniżej.
          </Alert>
        )}
        {(canAllowPrivateVehicle || canAllowOverLimit || canAllowLocalTickets) && (
          <div>
            <p className={styles.subheading}>Zgody</p>
            <p className={styles.hint}>
              {kind === 'settlement'
                ? 'Zaznaczenie od razu przelicza należności w rozliczeniu.'
                : 'Obowiązują po akceptacji wniosku; można je zmienić przy akceptacji rozliczenia.'}
            </p>
          </div>
        )}
        {canAllowPrivateVehicle && (
          <Checkbox
            label="Zgoda na użycie pojazdu prywatnego"
            checked={privateVehicle}
            disabled={busy !== null}
            onChange={(event) => void changeConsent('private_vehicle_approved', event.target.checked)}
          />
        )}
        {canAllowLocalTickets && (
          <Checkbox
            label="Zgoda na zwrot kosztów dojazdów miejscowych według biletów"
            checked={localTickets}
            disabled={busy !== null}
            onChange={(event) => void changeConsent('local_transport_documents_approved', event.target.checked)}
          />
        )}
        {canAllowOverLimit && (
          <Checkbox
            label="Zgoda na zwrot kosztów noclegu ponad limit"
            checked={overLimit}
            disabled={busy !== null}
            onChange={(event) => void changeConsent('lodging_over_limit_approved', event.target.checked)}
          />
        )}
        <TextAreaField
          label="Komentarz dla pracownika"
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          error={commentError}
          rows={2}
        />
        {error && !commentError && <Alert variant="error">{error}</Alert>}
        <div className={styles.actions}>
          <Button
            variant="danger"
            icon={<IconX stroke={1.8} size={16} />}
            loading={busy === 'reject'}
            disabled={busy !== null}
            onClick={() => void decide('reject')}
          >
            Odrzuć
          </Button>
          <Button
            icon={<IconCheck stroke={1.8} size={16} />}
            loading={busy === 'approve'}
            disabled={busy !== null}
            onClick={() => void decide('approve')}
          >
            Zaakceptuj
          </Button>
        </div>
      </div>
    </Card>
  )
}
