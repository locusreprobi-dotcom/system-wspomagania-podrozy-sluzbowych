import { Group, Modal as MantineModal, Stack } from '@mantine/core'
import type { ReactNode } from 'react'

interface ModalProps {
  title: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
}

export function Modal({ title, onClose, children, footer }: ModalProps) {
  return (
    <MantineModal opened onClose={onClose} title={title} size="lg">
      <Stack gap="md">
        {children}
        {footer && (
          <Group justify="flex-end" gap="xs">
            {footer}
          </Group>
        )}
      </Stack>
    </MantineModal>
  )
}
