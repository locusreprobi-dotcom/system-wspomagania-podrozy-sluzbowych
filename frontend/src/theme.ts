import { createTheme } from '@mantine/core'
import type { CSSVariablesResolver, MantineColorsTuple } from '@mantine/core'

const brand: MantineColorsTuple = [
  '#edf4f9',
  '#d9e8f2',
  '#b1dae7',
  '#8bbbd8',
  '#68a4ca',
  '#4b88b3',
  '#2f6690',
  '#285878',
  '#1e4964',
  '#143b52',
]

const dark: MantineColorsTuple = [
  '#f5f6f4',
  '#b1dae7',
  '#9dbccb',
  '#6f8fa0',
  '#2f5568',
  '#21404f',
  '#183039',
  '#12252f',
  '#0c1a23',
  '#08131a',
]

export const theme = createTheme({
  primaryColor: 'brand',
  primaryShade: { light: 6, dark: 6 },
  colors: { brand, dark },

  fontFamily: 'Roboto, system-ui, -apple-system, "Segoe UI", Arial, sans-serif',
  fontFamilyMonospace: 'ui-monospace, Consolas, monospace',
  headings: {
    fontFamily: 'Roboto, system-ui, -apple-system, "Segoe UI", Arial, sans-serif',
    fontWeight: '500',
    sizes: {
      h1: { fontSize: '1.375rem', lineHeight: '1.3' },
      h2: { fontSize: '1.125rem', lineHeight: '1.3' },
      h3: { fontSize: '1rem', lineHeight: '1.35' },
    },
  },

  fontSizes: { xs: '0.75rem', sm: '0.8125rem', md: '0.875rem', lg: '1rem', xl: '1.125rem' },
  lineHeights: { xs: '1.4', sm: '1.45', md: '1.5', lg: '1.5', xl: '1.5' },
  spacing: { xs: '0.5rem', sm: '0.75rem', md: '1rem', lg: '1.25rem', xl: '1.75rem' },

  defaultRadius: 'xs',
  radius: { xs: '2px', sm: '3px', md: '4px', lg: '6px', xl: '8px' },
  shadows: {
    xs: 'none',
    sm: 'none',
    md: '0 2px 6px rgba(20, 59, 82, 0.12)',
    lg: '0 4px 12px rgba(20, 59, 82, 0.14)',
    xl: '0 8px 24px rgba(20, 59, 82, 0.18)',
  },

  cursorType: 'pointer',
  focusRing: 'auto',

  components: {
    Button: { defaultProps: { size: 'sm' } },
    ActionIcon: { defaultProps: { size: 'md', variant: 'subtle' } },
    TextInput: { defaultProps: { size: 'sm' } },
    PasswordInput: { defaultProps: { size: 'sm' } },
    NativeSelect: { defaultProps: { size: 'sm' } },
    Textarea: { defaultProps: { size: 'sm' } },
    Checkbox: { defaultProps: { size: 'sm' } },
    Badge: { defaultProps: { variant: 'outline', radius: 'xs', size: 'md' } },
    Paper: { defaultProps: { withBorder: true, shadow: 'none' } },
    Modal: { defaultProps: { centered: true, shadow: 'xl' } },
    Tabs: { defaultProps: { variant: 'default' } },
    Loader: { defaultProps: { type: 'oval' } },
  },
})

const shared = {
  '--mantine-color-dimmed': 'var(--color-text-muted)',
  '--mantine-color-default-border': 'var(--color-border-strong)',
}
export const cssVariablesResolver: CSSVariablesResolver = () => ({
  variables: {},
  light: shared,
  dark: shared,
})
