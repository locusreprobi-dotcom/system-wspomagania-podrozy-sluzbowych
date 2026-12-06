import { useState } from 'react'
import { Button } from '../../components/ui'
import IconDownload from '@tabler/icons-react/icons/IconDownload'
import { errorMessage } from '../../lib/useAsync'
import { delegationsApi } from './api'
import styles from './delegations.module.css'

export function PdfDownloadButton({ id, size = 'md' }: { id: number; size?: 'sm' | 'md' }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run() {
    setLoading(true)
    setError(null)
    try {
      await delegationsApi.downloadPdf(id)
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setLoading(false)
    }
  }

  return (
    <span className={styles.downloadButton}>
      <Button
        variant="secondary"
        size={size}
        icon={<IconDownload stroke={1.8} size={16} />}
        loading={loading}
        onClick={() => void run()}
      >
        Pobierz PDF
      </Button>
      {error && <span className={styles.fieldError}>{error}</span>}
    </span>
  )
}
