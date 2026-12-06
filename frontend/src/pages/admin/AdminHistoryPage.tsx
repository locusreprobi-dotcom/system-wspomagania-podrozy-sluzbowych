import type { PageProps } from '../../app/navigation'
import { PageHeader } from '../../components/layout'
import { EmptyState, LoadState } from '../../components/ui'
import { delegationsApi } from '../../features/delegations/api'
import { PdfDownloadButton } from '../../features/delegations/PdfDownloadButton'
import { RequestTable } from '../../features/delegations/RequestTable'
import type { Stage } from '../../features/delegations/types'
import { useAsync } from '../../lib/useAsync'
import { SettlementReview } from './SettlementApprovalsPage'

const FINISHED: Stage[] = ['closed', 'cancelled']

function HistoryList() {
  const { data, error, loading } = useAsync(() => delegationsApi.adminRequests(), [])
  const finished = data?.filter((request) => FINISHED.includes(request.stage)) ?? []

  return (
    <>
      <PageHeader title="Historia" description="Rozliczone i anulowane delegacje pracowników." />
      <LoadState loading={loading && !data} error={error} />
      {data &&
        (finished.length > 0 ? (
          <RequestTable
            requests={finished}
            linkTo={(request) => `/historia/${request.id}`}
            showOwner
            amount="settlement"
            actions={(request) => request.stage === 'closed' && <PdfDownloadButton id={request.id} size="sm" />}
          />
        ) : (
          <EmptyState>Brak rozliczonych delegacji.</EmptyState>
        ))}
    </>
  )
}

export function AdminHistoryPage({ subPath }: PageProps) {
  const id = Number(subPath)
  if (!subPath || !Number.isInteger(id)) return <HistoryList />
  return <SettlementReview id={id} backTo="/historia" backLabel="Historia" />
}
