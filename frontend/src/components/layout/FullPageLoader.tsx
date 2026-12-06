import { Center, Loader } from '@mantine/core'

export function FullPageLoader() {
  return (
    <Center style={{ flex: 1 }}>
      <Loader />
    </Center>
  )
}
