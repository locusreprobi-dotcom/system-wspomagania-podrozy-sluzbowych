import { Group, Paper, Stack, Text, Title } from '@mantine/core'
import type { HTMLAttributes, ReactNode } from 'react'

interface CardProps extends Omit<HTMLAttributes<HTMLElement>, 'title'> {
  title?: ReactNode
  description?: ReactNode
  icon?: ReactNode
  footer?: ReactNode
  padding?: 'md' | 'lg'
}

export function Card({ title, description, icon, footer, padding = 'md', children, ...rest }: CardProps) {
  return (
    <Paper component="section" p={padding === 'lg' ? 'xl' : 'md'} {...rest}>
      <Stack gap="md">
        {(title || icon) && (
          <Group gap="sm" wrap="nowrap" align="flex-start">
            {icon && <Text c="dimmed" display="flex">{icon}</Text>}
            <div>
              {title && <Title order={3}>{title}</Title>}
              {description && (
                <Text size="sm" c="dimmed" mt={2}>
                  {description}
                </Text>
              )}
            </div>
          </Group>
        )}
        {children}
        {footer && (
          <Group
            justify="space-between"
            gap="xs"
            pt="sm"
            style={{ borderTop: '1px solid var(--color-border)' }}
          >
            {footer}
          </Group>
        )}
      </Stack>
    </Paper>
  )
}
