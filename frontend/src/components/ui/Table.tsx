import type { ReactNode, TableHTMLAttributes } from 'react'
import { cx } from '../../lib/cx'
import styles from './Table.module.css'

interface TableProps extends TableHTMLAttributes<HTMLTableElement> {
  children: ReactNode
}

export function Table({ children, className, ...rest }: TableProps) {
  return (
    <div className={styles.wrap}>
      <table className={cx(styles.table, className)} {...rest}>
        {children}
      </table>
    </div>
  )
}
