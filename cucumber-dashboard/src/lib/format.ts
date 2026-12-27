import type { CurvatureCategory, Grade } from '../types'

export const GRADE_LABEL: Record<Grade, string> = {
  A: 'Grade A',
  B: 'Grade B',
  C: 'Grade C',
}

export function formatPct(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`
}

export function formatRatio(value: number): string {
  return value.toFixed(4)
}

export function formatConfidence(value: number): string {
  return `${(value * 100).toFixed(1)}%`
}

export function formatTimestamp(iso: string): string {
  const d = new Date(iso)
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export function formatClock(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

/** Keep unavailable or retired categories distinct from current measurements. */
export function normalizeCurvatureCategory(value: string): CurvatureCategory {
  return value === 'STRAIGHT' || value === 'CROOKED' ? value : 'UNKNOWN'
}

export function formatCurvatureCategory(value: string): string {
  const category = normalizeCurvatureCategory(value)
  return category === 'STRAIGHT' ? 'Straight' : category === 'CROOKED' ? 'Crooked' : 'Unknown'
}
