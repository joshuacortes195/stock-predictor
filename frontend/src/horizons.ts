// horizon options for the prediction tabs, kept out of App.tsx so that file only exports components

export type Horizon = '1d' | '1w' | '1m'

// tab order and labels for the horizon picker
export const HORIZONS: { key: Horizon; label: string }[] = [
  { key: '1d', label: 'Next day' },
  { key: '1w', label: 'Next week' },
  { key: '1m', label: 'Next month' },
]
