import { useState } from 'react'
import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import {
  Alert,
  BackLink,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  LoadState,
} from '../../components/ui'
import IconPlus from '@tabler/icons-react/icons/IconPlus'
import { delegationsApi } from '../../features/delegations/api'
import { canCancel } from '../../features/delegations/format'
import { RequestForm } from '../../features/delegations/RequestForm'
import { RequestTable } from '../../features/delegations/RequestTable'
import { CancelDelegation, CancelledInfo } from '../../features/delegations/CancelDelegation'
import { ReviewInfo } from '../../features/delegations/Review'
import { StageBadge } from '../../features/delegations/StageBadge'
import { EstimateView, RequestDetails } from '../../features/delegations/Summaries'
import type { TravelRequest } from '../../features/delegations/types'
import styles from '../../features/delegations/delegations.module.css'
import { errorMessage, useAsync } from '../../lib/useAsync'
import { navigate } from '../../lib/useHashRoute'

const SETTLEMENT_STAGES = ['to_settle', 'settlement_draft', 'settlement_submitted', 'settlement_rejected']

function linkTo(request: TravelRequest): string {
  return SETTLEMENT_STAGES.includes(request.stage) ? `/rozliczenia/${request.id}` : `/delegacje/${request.id}`
}

function TripsList() {
  const { data, error, loading } = useAsync(() => delegationsApi.list(), [])
  const active = data?.filter((request) => request.stage.startsWith('request_')) ?? []

  return (
    <>
      <PageHeader
        title="Wnioski"
        description="Wnioski robocze, oczekujące na akceptację i odrzucone."
        actions={
          <Button icon={<IconPlus stroke={1.8} size={16} />} onClick={() => navigate('/delegacje/nowy')}>
            Nowy wniosek
          </Button>
        }
      />
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (active.length > 0 ? (
          <RequestTable requests={active} linkTo={linkTo} />
        ) : (
          <EmptyState>Brak wniosków</EmptyState>
        ))}
    </>
  )
}

function NewRequest() {
  return (
    <>
      <BackLink to="/delegacje">Wnioski</BackLink>
      <PageHeader title="Nowy wniosek o delegację" description="Te dane posłużą później do rozliczenia podróży." />
      <RequestForm onSaved={(saved) => navigate(`/delegacje/${saved.id}`)} onCancel={() => navigate('/delegacje')} />
    </>
  )
}

function RequestView({ id, editing }: { id: number; editing: boolean }) {
  const { data: request, error, loading, setData } = useAsync(() => delegationsApi.get(id), [id])
  const [busy, setBusy] = useState<'submit' | 'delete' | 'withdraw' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [confirming, setConfirming] = useState<'delete' | 'withdraw' | null>(null)

  async function run(action: 'submit' | 'delete' | 'withdraw') {
    setBusy(action)
    setActionError(null)
    try {
      if (action === 'delete') {
        await delegationsApi.remove(id)
        navigate('/delegacje')
      } else if (action === 'withdraw') {
        setData(await delegationsApi.withdraw(id))
        setConfirming(null)
      } else {
        setData(await delegationsApi.submit(id))
      }
    } catch (caught) {
      setActionError(errorMessage(caught))
      setConfirming(null)
    } finally {
      setBusy(null)
    }
  }

  if (!request) {
    return (
      <>
        <BackLink to="/delegacje">Wnioski</BackLink>
        <LoadState loading={loading} error={error} />
      </>
    )
  }

  const editable = request.status === 'draft' || request.status === 'rejected'

  if (editing && editable) {
    return (
      <>
        <BackLink to={`/delegacje/${id}`}>{request.number ? `Wniosek ${request.number}` : 'Wniosek roboczy'}</BackLink>
        <PageHeader title={request.number ? `Edycja wniosku ${request.number}` : 'Edycja wniosku roboczego'} />
        <RequestForm
          request={request}
          onSaved={() => navigate(`/delegacje/${id}`)}
          onCancel={() => navigate(`/delegacje/${id}`)}
        />
      </>
    )
  }

  return (
    <>
      <BackLink to="/delegacje">Wnioski</BackLink>
      <PageHeader
        title={
          <span className={styles.titleRow}>
            {request.number ? `Wniosek ${request.number}` : 'Wniosek roboczy'} <StageBadge stage={request.stage} />
          </span>
        }
        actions={
          request.status === 'submitted' ? (
            <Button variant="ghost" disabled={busy !== null} onClick={() => setConfirming('withdraw')}>
              Wycofaj wniosek
            </Button>
          ) : canCancel(request) ? (
            <CancelDelegation request={request} onDone={setData} />
          ) : (
            editable && (
            <>
              <Button variant="ghost" disabled={busy !== null} onClick={() => setConfirming('delete')}>
                Usuń
              </Button>
              <Button variant="secondary" disabled={busy !== null} onClick={() => navigate(`/delegacje/${id}/edycja`)}>
                Edytuj
              </Button>
              <Button loading={busy === 'submit'} disabled={busy !== null} onClick={() => void run('submit')}>
                {request.status === 'rejected' ? 'Złóż ponownie' : 'Złóż wniosek'}
              </Button>
            </>
            )
          )
        }
      />
      {confirming === 'delete' && (
        <ConfirmDialog
          title="Usunąć wniosek?"
          confirmLabel="Usuń wniosek"
          danger
          busy={busy === 'delete'}
          onConfirm={() => void run('delete')}
          onCancel={() => setConfirming(null)}
        >
          Wniosek zostanie trwale usunięty. Tej operacji nie można cofnąć.
        </ConfirmDialog>
      )}
      {confirming === 'withdraw' && (
        <ConfirmDialog
          title="Wycofać wniosek?"
          confirmLabel="Wycofaj wniosek"
          busy={busy === 'withdraw'}
          onConfirm={() => void run('withdraw')}
          onCancel={() => setConfirming(null)}
        >
          Wniosek wróci do wersji roboczej - możesz go poprawić i złożyć ponownie albo usunąć.
        </ConfirmDialog>
      )}
      <div className={styles.stack}>
        {actionError && <Alert variant="error">{actionError}</Alert>}
        <CancelledInfo request={request} />
        {request.status === 'submitted' && (
          <Alert variant="info">
            Wniosek czeka na decyzję administratora.
          </Alert>
        )}
        <ReviewInfo
          subject="Wniosek"
          status={request.status}
          reviewedBy={request.reviewed_by}
          reviewedAt={request.reviewed_at}
          comment={request.review_comment}
        />
        {request.status === 'approved' && (
          <div className={`${styles.actions} ${styles.actionsStart}`}>
            <Button onClick={() => navigate(`/rozliczenia/${id}`)}>Rozlicz delegację</Button>
          </div>
        )}
        <RequestDetails request={request} />
        {request.estimate && (
          <Card title="Szacowany koszt podróży">
            <EstimateView
              estimate={request.estimate}
            />
          </Card>
        )}
      </div>
    </>
  )
}

export function MyTripsPage({ subPath }: PageProps) {
  if (!subPath) return <TripsList />
  if (subPath === 'nowy') return <NewRequest />
  const [idPart, mode] = subPath.split('/')
  const id = Number(idPart)
  if (!Number.isInteger(id)) return <TripsList />
  return <RequestView id={id} editing={mode === 'edycja'} />
}
