import { Alert } from './Alert'
import { Spinner } from './Spinner'
import styles from './LoadState.module.css'

export function LoadState({ loading, error }: { loading: boolean; error: string | null }) {
  if (error) return <Alert variant="error">{error}</Alert>
  if (loading)
    return (
      <div className={styles.loading}>
        <Spinner size="lg" />
      </div>
    )
  return null
}
