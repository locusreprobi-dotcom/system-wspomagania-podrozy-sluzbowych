import { Badge, Tabs as MantineTabs } from '@mantine/core'

interface TabItem<T extends string> {
  value: T
  label: string
  count?: number
}

interface TabsProps<T extends string> {
  items: TabItem<T>[]
  value: T
  onChange: (value: T) => void
  label: string
}

export function Tabs<T extends string>({ items, value, onChange, label }: TabsProps<T>) {
  return (
    <MantineTabs value={value} onChange={(next) => next && onChange(next as T)} mb="md">
      <MantineTabs.List aria-label={label}>
        {items.map((item) => (
          <MantineTabs.Tab
            key={item.value}
            value={item.value}
            rightSection={
              item.count !== undefined && (
                <Badge size="sm" variant={item.value === value ? 'filled' : 'light'} color="brand" circle={item.count < 10}>
                  {item.count}
                </Badge>
              )
            }
          >
            {item.label}
          </MantineTabs.Tab>
        ))}
      </MantineTabs.List>
    </MantineTabs>
  )
}
