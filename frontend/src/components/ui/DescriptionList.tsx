import type { ReactNode } from 'react'
import styles from './DescriptionList.module.css'

interface DescriptionItem {
  label: string
  value: ReactNode
}

export function DescriptionList({ items }: { items: Array<DescriptionItem | false | null | undefined> }) {
  return (
    <dl className={styles.list}>
      {items.map(
        (item) =>
          item && (
            <div key={item.label} className={styles.item}>
              <dt className={styles.label}>{item.label}</dt>
              <dd className={styles.value}>{item.value}</dd>
            </div>
          ),
      )}
    </dl>
  )
}
