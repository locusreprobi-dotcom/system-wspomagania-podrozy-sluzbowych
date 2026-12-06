import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import { BackLink, EmptyState, LoadState } from '../../components/ui'
import { delegationsApi } from '../../features/delegations/api'
import { canCancel } from '../../features/delegations/format'
import { DelegationView } from '../../features/delegations/DelegationView'
import { CancelDelegation } from '../../features/delegations/CancelDelegation'
import { RequestTable } from '../../features/delegations/RequestTable'
import { DecisionPanel } from '../../features/delegations/Review'
import type { Stage } from '../../features/delegations/types'
import { useAsync } from '../../lib/useAsync'

const REQUEST_STAGES: Stage[] = ['request_submitted', 'request_rejected']

function RequestsList() {
  const { data, error, loading } = useAsync(() => delegationsApi.adminRequests(), [])
  const requests = data?.filter((request) => REQUEST_STAGES.includes(request.stage)) ?? []

  return (
    <>
      <PageHeader title="Wnioski" description="Wnioski o delegację złożone przez pracowników." />
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (requests.length > 0 ? (
          <RequestTable requests={requests} linkTo={(request) => `/wnioski/${request.id}`} showOwner />
        ) : (
          <EmptyState>Brak wniosków czekających na decyzję.</EmptyState>
        ))}
    </>
  )
}

function RequestReview({ id }: { id: number }) {
  const { data: request, error, loading, setData } = useAsync(() => delegationsApi.get(id), [id])
  return (
    <>
      <BackLink to="/wnioski">Wnioski</BackLink>
      <LoadState loading={loading && !request} error={error} />
      {request && (
        <DelegationView
          request={request}
          showOwner
          actions={canCancel(request, true) && <CancelDelegation request={request} onDone={setData} />}
        >
          {request.status === 'submitted' && <DecisionPanel kind="request" request={request} onDone={setData} />}
        </DelegationView>
      )}
    </>
  )
}

export function ApprovalsPage({ subPath }: PageProps) {
  const id = Number(subPath)
  if (!subPath || !Number.isInteger(id)) return <RequestsList />
  return <RequestReview id={id} />
}
