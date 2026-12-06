import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import { BackLink, EmptyState, LoadState } from '../../components/ui'
import { delegationsApi } from '../../features/delegations/api'
import { DelegationView } from '../../features/delegations/DelegationView'
import { PdfDownloadButton } from '../../features/delegations/PdfDownloadButton'
import { RequestTable } from '../../features/delegations/RequestTable'
import { useAsync } from '../../lib/useAsync'

function HistoryList() {
  const { data, error, loading } = useAsync(() => delegationsApi.list(), [])
  const closed = data?.filter((request) => request.stage === 'closed' || request.stage === 'cancelled') ?? []

  return (
    <>
      <PageHeader title="Historia" description="Rozliczone i anulowane delegacje." />
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (closed.length > 0 ? (
          <RequestTable
            requests={closed}
            linkTo={(request) => `/historia/${request.id}`}
            amount="settlement"
            actions={(request) => request.stage === 'closed' && <PdfDownloadButton id={request.id} size="sm" />}
          />
        ) : (
          <EmptyState>Brak historii</EmptyState>
        ))}
    </>
  )
}

function HistoryDetail({ id }: { id: number }) {
  const { data: request, error, loading } = useAsync(() => delegationsApi.get(id), [id])
  return (
    <>
      <BackLink to="/historia">Historia</BackLink>
      <LoadState loading={loading && !request} error={error} />
      {request && (
        <DelegationView
          request={request}
          actions={
            request.stage === 'closed' && (
              <PdfDownloadButton id={id} />
            )
          }
        />
      )}
    </>
  )
}

export function HistoryPage({ subPath }: PageProps) {
  const id = Number(subPath)
  if (!subPath || !Number.isInteger(id)) return <HistoryList />
  return <HistoryDetail id={id} />
}
