import type { DefectResult, DefectCategory } from '../types'

export function defectGradeLabel({ category }: DefectResult): string {
  return category === 'UNKNOWN' ? 'Unknown' : `Grade ${category}`
}

export function defectGradeDistribution(counts: Record<string, number>): Record<DefectCategory, number> {
  return { A: counts.A ?? 0, B: counts.B ?? 0, C: counts.C ?? 0, UNKNOWN: counts.UNKNOWN ?? 0 }
}
