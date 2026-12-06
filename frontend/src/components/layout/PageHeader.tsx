import { Group, Title } from '@mantine/core'
import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
}

export function PageHeader({ title, actions }: PageHeaderProps) {
  return (
    <Group justify="space-between" align="center" mb="lg" wrap="nowrap">
      <Title order={1}>{title}</Title>
      {actions && <Group gap="xs">{actions}</Group>}
    </Group>
  )
}
