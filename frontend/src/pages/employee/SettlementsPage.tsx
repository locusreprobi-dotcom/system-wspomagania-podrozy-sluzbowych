import { useState } from 'react'
import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import { Alert, BackLink, EmptyState, LoadState } from '../../components/ui'
import { delegationsApi } from '../../features/delegations/api'
import { canCancel } from '../../features/delegations/format'
import { DelegationView } from '../../features/delegations/DelegationView'
import { PdfDownloadButton } from '../../features/delegations/PdfDownloadButton'
import { RequestTable } from '../../features/delegations/RequestTable'
import { SettlementForm } from '../../features/delegations/SettlementForm'
import { CancelDelegation } from '../../features/delegations/CancelDelegation'
import { StageBadge } from '../../features/delegations/StageBadge'
import type { Stage, TravelRequest } from '../../features/delegations/types'
import styles from '../../features/delegations/delegations.module.css'
import { useAsync } from '../../lib/useAsync'
import { navigate } from '../../lib/useHashRoute'

const EDITABLE: Stage[] = ['to_settle', 'settlement_draft', 'settlement_rejected']
const linkTo = (request: TravelRequest) => `/rozliczenia/${request.id}`

function SettlementsList() {
  const { data, error, loading } = useAsync(() => delegationsApi.list(), [])
  const settlements =
    data?.filter((request) => [...EDITABLE, 'settlement_submitted'].includes(request.stage)) ?? []

  return (
    <>
      <PageHeader
        title="Rozliczenia"
        description="Zaakceptowane delegacje do rozliczenia. Dane z wniosku uzupełnią się same."
      />
      <LoadState loading={loading && !data} error={error} />
      {data && (
        <div className={styles.stack}>
          {settlements.length > 0 ? (
            <RequestTable requests={settlements} linkTo={linkTo} amount="auto" />
          ) : (
            <EmptyState>
              Brak rozliczeń.
            </EmptyState>
          )}
        </div>
      )}
    </>
  )
}

function SettlementEditor({ request }: { request: TravelRequest }) {
  const { data, error, loading, setData } = useAsync(() => delegationsApi.settlementForm(request.id), [request.id])
  const [cancelled, setCancelled] = useState<TravelRequest | null>(null)
  if (cancelled) return <DelegationView request={cancelled} />

  return (
    <>
      <PageHeader
        title={
          <span className={styles.titleRow}>
            Rozliczenie delegacji {request.number} <StageBadge stage={data?.request.stage ?? request.stage} />
          </span>
        }
        description="Sprawdź godziny, zaznacz posiłki i dodaj rachunki. Resztę przenieśliśmy z wniosku."
        actions={canCancel(request) && <CancelDelegation request={request} onDone={setCancelled} />}
      />
      <LoadState loading={loading && !data} error={error} />
      {data && (
        <SettlementForm
          data={data}
          onSaved={(response, submitted) => {
            if (submitted) navigate('/rozliczenia')
            else setData(response)
          }}
          onCancel={() => navigate('/rozliczenia')}
        />
      )}
    </>
  )
}

function SettlementView({ id }: { id: number }) {
  const { data: request, error, loading } = useAsync(() => delegationsApi.get(id), [id])

  if (!request) {
    return (
      <>
        <BackLink to="/rozliczenia">Rozliczenia</BackLink>
        <LoadState loading={loading} error={error} />
      </>
    )
  }

  if (EDITABLE.includes(request.stage)) {
    return (
      <>
        <BackLink to="/rozliczenia">Rozliczenia</BackLink>
        <SettlementEditor request={request} />
      </>
    )
  }

  if (request.status === 'cancelled') {
    return (
      <>
        <BackLink to="/rozliczenia">Rozliczenia</BackLink>
        <DelegationView request={request} />
      </>
    )
  }

  if (request.status !== 'approved') {
    return (
      <>
        <BackLink to="/rozliczenia">Rozliczenia</BackLink>
        <Alert variant="warning">Delegację można rozliczyć dopiero po zaakceptowaniu wniosku.</Alert>
      </>
    )
  }

  return (
    <>
      <BackLink to="/rozliczenia">Rozliczenia</BackLink>
      <DelegationView
        request={request}
        actions={
          request.stage === 'closed' && (
            <PdfDownloadButton id={id} />
          )
        }
      />
    </>
  )
}

export function SettlementsPage({ subPath }: PageProps) {
  const id = Number(subPath)
  if (!subPath || !Number.isInteger(id)) return <SettlementsList />
  return <SettlementView id={id} />
}
