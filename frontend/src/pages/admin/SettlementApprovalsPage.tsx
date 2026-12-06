import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import { BackLink, EmptyState, LoadState } from '../../components/ui'
import { AllocationPanel } from '../../features/delegations/AllocationPanel'
import { canCancel } from '../../features/delegations/format'
import { delegationsApi } from '../../features/delegations/api'
import { DelegationView } from '../../features/delegations/DelegationView'
import { CancelDelegation } from '../../features/delegations/CancelDelegation'
import { PdfDownloadButton } from '../../features/delegations/PdfDownloadButton'
import { RequestTable } from '../../features/delegations/RequestTable'
import { DecisionPanel } from '../../features/delegations/Review'
import type { Stage } from '../../features/delegations/types'
import { useAsync } from '../../lib/useAsync'

const SETTLEMENT_STAGES: Stage[] = ['settlement_submitted', 'settlement_rejected']

function SettlementsList() {
  const { data, error, loading } = useAsync(() => delegationsApi.adminRequests(), [])
  const settlements = data?.filter((request) => SETTLEMENT_STAGES.includes(request.stage)) ?? []

  return (
    <>
      <PageHeader title="Rozliczenia" description="Rozliczenia złożone przez pracowników: czekające na decyzję i zwrócone do poprawy." />
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (settlements.length > 0 ? (
          <RequestTable
            requests={settlements}
            linkTo={(request) => `/rozliczenia/${request.id}`}
            showOwner
            amount="auto"
          />
        ) : (
          <EmptyState>Brak złożonych rozliczeń.</EmptyState>
        ))}
    </>
  )
}

export function SettlementReview({ id, backTo = '/rozliczenia', backLabel = 'Rozliczenia' }: { id: number; backTo?: string; backLabel?: string }) {
  const { data: request, error, loading, setData } = useAsync(() => delegationsApi.get(id), [id])
  return (
    <>
      <BackLink to={backTo}>{backLabel}</BackLink>
      <LoadState loading={loading && !request} error={error} />
      {request && (
        <DelegationView
          request={request}
          showOwner
          budgets={
            request.settlement?.allocation &&
            request.settlement.status === 'submitted' &&
            request.status !== 'cancelled' ? (
              <AllocationPanel request={request} allocation={request.settlement.allocation} onSaved={setData} />
            ) : undefined
          }
          actions={
            request.settlement?.status === 'approved' ? (
              <PdfDownloadButton id={id} />
            ) : (
              canCancel(request, true) && <CancelDelegation request={request} onDone={setData} />
            )
          }
        >
          {request.settlement?.status === 'submitted' && request.status !== 'cancelled' && (
            <DecisionPanel kind="settlement" request={request} onDone={setData} />
          )}
        </DelegationView>
      )}
    </>
  )
}

export function SettlementApprovalsPage({ subPath }: PageProps) {
  const id = Number(subPath)
  if (!subPath || !Number.isInteger(id)) return <SettlementsList />
  return <SettlementReview id={id} />
}
