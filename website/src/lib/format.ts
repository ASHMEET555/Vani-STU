export function pct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`
}

export function count(fires: number, total: number): string {
  return `${fires} / ${total}`
}

export function ms(value: number | null, digits = 1): string {
  return value === null ? 'not reported in brief' : `${value.toFixed(digits)} ms`
}

export function decimal(value: number, digits = 4): string {
  return value.toFixed(digits)
}

export function seconds(value: number): string {
  return `${value.toFixed(2)} s`
}

export function numeric(value: number): string {
  return value.toLocaleString('en-US')
}

/** The exact JSON value, shown next to a rounded presentation so nothing is hidden. */
export function raw(value: unknown): string {
  if (value === null || value === undefined) return 'null'
  if (typeof value === 'number') return String(value)
  if (typeof value === 'string') return value
  return JSON.stringify(value)
}

export function clockFromSeconds(value: number): string {
  const total = Math.max(0, value)
  const minutes = Math.floor(total / 60)
  const rest = total - minutes * 60
  return `${String(minutes).padStart(2, '0')}:${rest.toFixed(2).padStart(5, '0')}`
}
